"""
Download Scheduler for OpenHelm Smart Network.

Schedules large downloads (GRIB files, updates, media) for when on free
shore WiFi to minimize expensive Starlink data usage.
"""

import asyncio
import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
import threading
import aiohttp

logger = logging.getLogger(__name__)


class DownloadPriority(Enum):
    """Download priority levels."""
    CRITICAL = 1  # Safety-critical (weather, NOTAMs) - download on any connection
    HIGH = 2      # Important updates - download on unmetered or low-cost
    NORMAL = 3    # Regular downloads - prefer free connections
    LOW = 4       # Media, large files - only on free connections
    BACKGROUND = 5  # Lowest priority - only when idle on free connection


class DownloadState(Enum):
    """Download task states."""
    PENDING = "pending"
    WAITING = "waiting"  # Waiting for suitable connection
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class DownloadTask:
    """Download task configuration."""
    id: str
    url: str
    destination: str
    priority: DownloadPriority = DownloadPriority.NORMAL
    max_cost_per_gb: float = 0.0  # 0 = free only, >0 = max acceptable cost
    size_bytes: int = 0  # 0 = unknown
    category: str = "general"  # grib, update, media, etc.
    headers: Dict[str, str] = field(default_factory=dict)
    retry_count: int = 3
    timeout_seconds: int = 300

    # Runtime state
    state: DownloadState = DownloadState.PENDING
    bytes_downloaded: int = 0
    progress_percent: float = 0.0
    error_message: str = ""
    retries_remaining: int = 3
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None

    def __post_init__(self):
        self.retries_remaining = self.retry_count


@dataclass
class ScheduledDownload:
    """Recurring scheduled download."""
    id: str
    name: str
    url_template: str  # Can include {date}, {time}, etc.
    destination_template: str
    schedule: str  # cron-like or interval
    priority: DownloadPriority = DownloadPriority.NORMAL
    max_cost_per_gb: float = 0.0
    category: str = "general"
    enabled: bool = True
    last_run: Optional[float] = None
    next_run: Optional[float] = None


@dataclass
class SchedulerConfig:
    """Download scheduler configuration."""
    queue_file: str = "/var/lib/openhelm/download_queue.json"
    download_dir: str = "/var/lib/openhelm/downloads"
    max_concurrent: int = 2
    max_queue_size: int = 100
    check_interval: float = 30.0
    scheduled_downloads: List[ScheduledDownload] = field(default_factory=list)


class DownloadScheduler:
    """
    Intelligent download scheduler.

    Queues downloads and executes them when appropriate based on connection
    type, cost, and priority. Ensures critical downloads happen immediately
    while deferring large/low-priority downloads for free connections.
    """

    def __init__(
        self,
        config: SchedulerConfig,
        wan_manager: Optional[Any] = None,
        bandwidth_monitor: Optional[Any] = None,
        mqtt_client: Optional[Any] = None,
        on_download_complete: Optional[Callable[[DownloadTask], None]] = None,
    ):
        """
        Initialize download scheduler.

        Args:
            config: Scheduler configuration
            wan_manager: WAN manager for connection info
            bandwidth_monitor: Bandwidth monitor for quota checking
            mqtt_client: Optional MQTT client
            on_download_complete: Callback when download completes
        """
        self.config = config
        self.wan_manager = wan_manager
        self.bandwidth = bandwidth_monitor
        self.mqtt = mqtt_client
        self.on_download_complete = on_download_complete

        self.queue: Dict[str, DownloadTask] = {}
        self.scheduled: Dict[str, ScheduledDownload] = {}
        self.active_downloads: Dict[str, asyncio.Task] = {}

        self._running = False
        self._lock = threading.Lock()
        self._scheduler_task: Optional[asyncio.Task] = None
        self._session: Optional[aiohttp.ClientSession] = None

        # Load scheduled downloads from config
        for scheduled in config.scheduled_downloads:
            self.scheduled[scheduled.id] = scheduled

        # Ensure download directory exists
        Path(config.download_dir).mkdir(parents=True, exist_ok=True)

        # Load persisted queue
        self._load_queue()

        logger.info("DownloadScheduler initialized")

    async def start(self) -> None:
        """Start the download scheduler."""
        self._running = True
        self._session = aiohttp.ClientSession()
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Download scheduler started")

    async def stop(self) -> None:
        """Stop the download scheduler."""
        self._running = False

        # Cancel active downloads
        for task_id, task in self.active_downloads.items():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass

        if self._session:
            await self._session.close()

        self._save_queue()
        logger.info("Download scheduler stopped")

    def add_download(self, task: DownloadTask) -> str:
        """
        Add a download to the queue.

        Args:
            task: Download task to add

        Returns:
            Task ID
        """
        with self._lock:
            if len(self.queue) >= self.config.max_queue_size:
                # Remove oldest low-priority completed/failed tasks
                self._cleanup_queue()

            self.queue[task.id] = task
            self._save_queue()

        logger.info(f"Added download task: {task.id} - {task.url}")
        self._publish_queue_update()
        return task.id

    def schedule_grib_download(
        self,
        url: str,
        destination: str,
        priority: DownloadPriority = DownloadPriority.HIGH,
    ) -> str:
        """
        Schedule a GRIB weather file download.

        Args:
            url: GRIB file URL
            destination: Local destination path
            priority: Download priority (default HIGH for weather data)

        Returns:
            Task ID
        """
        task = DownloadTask(
            id=f"grib_{int(time.time())}_{hashlib.md5(url.encode()).hexdigest()[:8]}",
            url=url,
            destination=destination,
            priority=priority,
            category="grib",
            max_cost_per_gb=5.0,  # Weather is important, allow some cost
        )
        return self.add_download(task)

    def schedule_update(
        self,
        url: str,
        destination: str,
        priority: DownloadPriority = DownloadPriority.NORMAL,
    ) -> str:
        """
        Schedule a software update download.

        Args:
            url: Update URL
            destination: Local destination path
            priority: Download priority

        Returns:
            Task ID
        """
        task = DownloadTask(
            id=f"update_{int(time.time())}_{hashlib.md5(url.encode()).hexdigest()[:8]}",
            url=url,
            destination=destination,
            priority=priority,
            category="update",
            max_cost_per_gb=0.0,  # Updates should be free
        )
        return self.add_download(task)

    def schedule_media(
        self,
        url: str,
        destination: str,
    ) -> str:
        """
        Schedule a media file download (lowest priority, free only).

        Args:
            url: Media URL
            destination: Local destination path

        Returns:
            Task ID
        """
        task = DownloadTask(
            id=f"media_{int(time.time())}_{hashlib.md5(url.encode()).hexdigest()[:8]}",
            url=url,
            destination=destination,
            priority=DownloadPriority.LOW,
            category="media",
            max_cost_per_gb=0.0,
        )
        return self.add_download(task)

    def cancel_download(self, task_id: str) -> bool:
        """Cancel a download."""
        with self._lock:
            if task_id in self.queue:
                task = self.queue[task_id]
                if task.state == DownloadState.DOWNLOADING:
                    if task_id in self.active_downloads:
                        self.active_downloads[task_id].cancel()
                task.state = DownloadState.CANCELLED
                self._save_queue()
                self._publish_queue_update()
                return True
        return False

    def pause_download(self, task_id: str) -> bool:
        """Pause a download."""
        with self._lock:
            if task_id in self.queue:
                task = self.queue[task_id]
                if task.state in (DownloadState.PENDING, DownloadState.WAITING):
                    task.state = DownloadState.PAUSED
                    self._save_queue()
                    return True
        return False

    def resume_download(self, task_id: str) -> bool:
        """Resume a paused download."""
        with self._lock:
            if task_id in self.queue:
                task = self.queue[task_id]
                if task.state == DownloadState.PAUSED:
                    task.state = DownloadState.PENDING
                    self._save_queue()
                    return True
        return False

    def get_queue(self) -> List[DownloadTask]:
        """Get all queued downloads sorted by priority."""
        return sorted(self.queue.values(), key=lambda x: (x.priority.value, x.created_at))

    def get_task(self, task_id: str) -> Optional[DownloadTask]:
        """Get a specific task."""
        return self.queue.get(task_id)

    async def _scheduler_loop(self) -> None:
        """Main scheduler loop."""
        while self._running:
            try:
                # Check scheduled downloads
                await self._check_scheduled_downloads()

                # Process queue
                await self._process_queue()

                # Publish status
                await self._publish_status()

            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")

            await asyncio.sleep(self.config.check_interval)

    async def _check_scheduled_downloads(self) -> None:
        """Check and trigger scheduled downloads."""
        now = time.time()

        for scheduled in self.scheduled.values():
            if not scheduled.enabled:
                continue

            if scheduled.next_run and now >= scheduled.next_run:
                # Time to run this scheduled download
                url = self._expand_template(scheduled.url_template)
                dest = self._expand_template(scheduled.destination_template)

                task = DownloadTask(
                    id=f"scheduled_{scheduled.id}_{int(now)}",
                    url=url,
                    destination=dest,
                    priority=scheduled.priority,
                    max_cost_per_gb=scheduled.max_cost_per_gb,
                    category=scheduled.category,
                )

                self.add_download(task)
                scheduled.last_run = now
                scheduled.next_run = self._calculate_next_run(scheduled.schedule)

    def _expand_template(self, template: str) -> str:
        """Expand template variables in URL or path."""
        now = datetime.now()
        return template.format(
            date=now.strftime("%Y%m%d"),
            time=now.strftime("%H%M"),
            year=now.strftime("%Y"),
            month=now.strftime("%m"),
            day=now.strftime("%d"),
            hour=now.strftime("%H"),
        )

    def _calculate_next_run(self, schedule: str) -> float:
        """Calculate next run time from schedule string."""
        # Simple interval parsing: "1h", "30m", "6h", etc.
        if schedule.endswith("h"):
            hours = int(schedule[:-1])
            return time.time() + hours * 3600
        elif schedule.endswith("m"):
            minutes = int(schedule[:-1])
            return time.time() + minutes * 60
        elif schedule.endswith("d"):
            days = int(schedule[:-1])
            return time.time() + days * 86400
        else:
            # Default to 6 hours
            return time.time() + 6 * 3600

    async def _process_queue(self) -> None:
        """Process pending downloads based on connection availability."""
        # Get current connection info
        current_wan = None
        is_metered = True
        cost_per_gb = float('inf')

        if self.wan_manager:
            current_wan = self.wan_manager.get_active_wan()
            if current_wan:
                is_metered = current_wan.metered
                cost_per_gb = current_wan.cost_per_gb

        # Check bandwidth quota
        over_quota = False
        if self.bandwidth and current_wan:
            over_quota = self.bandwidth.is_over_quota(current_wan.interface)

        # Get pending tasks sorted by priority
        pending = [
            t for t in self.queue.values()
            if t.state in (DownloadState.PENDING, DownloadState.WAITING)
        ]
        pending.sort(key=lambda x: (x.priority.value, x.created_at))

        for task in pending:
            # Check if we have room for more downloads
            if len(self.active_downloads) >= self.config.max_concurrent:
                break

            # Check if download can proceed
            can_download = self._can_download(task, is_metered, cost_per_gb, over_quota)

            if can_download:
                task.state = DownloadState.DOWNLOADING
                task.started_at = time.time()

                # Start download task
                download_task = asyncio.create_task(self._download(task))
                self.active_downloads[task.id] = download_task
            else:
                task.state = DownloadState.WAITING

    def _can_download(
        self,
        task: DownloadTask,
        is_metered: bool,
        cost_per_gb: float,
        over_quota: bool,
    ) -> bool:
        """Check if a task can be downloaded now."""
        # Critical priority always downloads
        if task.priority == DownloadPriority.CRITICAL:
            return True

        # Don't download if over quota (except critical)
        if over_quota:
            return False

        # Check cost threshold
        if task.max_cost_per_gb == 0 and is_metered:
            return False  # Requires free connection

        if cost_per_gb > task.max_cost_per_gb and task.max_cost_per_gb > 0:
            return False  # Too expensive

        # Background priority only on free connections
        if task.priority == DownloadPriority.BACKGROUND and is_metered:
            return False

        # Low priority only on free or very cheap connections
        if task.priority == DownloadPriority.LOW and cost_per_gb > 1.0:
            return False

        return True

    async def _download(self, task: DownloadTask) -> None:
        """Execute a download."""
        try:
            dest_path = Path(task.destination)
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            # Support resume if partial file exists
            resume_from = 0
            if dest_path.exists():
                resume_from = dest_path.stat().st_size
                task.bytes_downloaded = resume_from

            headers = task.headers.copy()
            if resume_from > 0:
                headers["Range"] = f"bytes={resume_from}-"

            timeout = aiohttp.ClientTimeout(total=task.timeout_seconds)

            async with self._session.get(
                task.url,
                headers=headers,
                timeout=timeout,
            ) as response:
                if response.status not in (200, 206):
                    raise Exception(f"HTTP {response.status}: {response.reason}")

                # Get total size
                total_size = response.content_length
                if total_size:
                    task.size_bytes = resume_from + total_size

                # Download with progress tracking
                mode = "ab" if resume_from > 0 else "wb"
                async with asyncio.Lock():
                    with open(dest_path, mode) as f:
                        async for chunk in response.content.iter_chunked(8192):
                            f.write(chunk)
                            task.bytes_downloaded += len(chunk)

                            if task.size_bytes > 0:
                                task.progress_percent = (
                                    task.bytes_downloaded / task.size_bytes
                                ) * 100

                            # Check if cancelled
                            if task.state == DownloadState.CANCELLED:
                                return

            # Download complete
            task.state = DownloadState.COMPLETED
            task.completed_at = time.time()
            task.progress_percent = 100.0

            logger.info(f"Download completed: {task.id}")

            if self.on_download_complete:
                self.on_download_complete(task)

            self._publish_download_complete(task)

        except asyncio.CancelledError:
            task.state = DownloadState.CANCELLED
            logger.info(f"Download cancelled: {task.id}")

        except Exception as e:
            task.retries_remaining -= 1
            if task.retries_remaining > 0:
                task.state = DownloadState.PENDING
                task.error_message = str(e)
                logger.warning(f"Download failed, will retry: {task.id} - {e}")
            else:
                task.state = DownloadState.FAILED
                task.error_message = str(e)
                logger.error(f"Download failed: {task.id} - {e}")

        finally:
            # Remove from active downloads
            if task.id in self.active_downloads:
                del self.active_downloads[task.id]
            self._save_queue()

    def _cleanup_queue(self) -> None:
        """Remove old completed/failed tasks to make room."""
        removable = [
            t for t in self.queue.values()
            if t.state in (DownloadState.COMPLETED, DownloadState.FAILED,
                          DownloadState.CANCELLED)
        ]
        removable.sort(key=lambda x: x.created_at)

        # Remove oldest 20%
        to_remove = removable[:max(1, len(removable) // 5)]
        for task in to_remove:
            del self.queue[task.id]

    def _load_queue(self) -> None:
        """Load queue from disk."""
        try:
            queue_path = Path(self.config.queue_file)
            if queue_path.exists():
                data = json.loads(queue_path.read_text())

                for task_data in data.get("queue", []):
                    task = DownloadTask(
                        id=task_data["id"],
                        url=task_data["url"],
                        destination=task_data["destination"],
                        priority=DownloadPriority(task_data.get("priority", 3)),
                        max_cost_per_gb=task_data.get("max_cost_per_gb", 0),
                        size_bytes=task_data.get("size_bytes", 0),
                        category=task_data.get("category", "general"),
                        state=DownloadState(task_data.get("state", "pending")),
                        bytes_downloaded=task_data.get("bytes_downloaded", 0),
                        created_at=task_data.get("created_at", time.time()),
                    )

                    # Reset downloading tasks to pending
                    if task.state == DownloadState.DOWNLOADING:
                        task.state = DownloadState.PENDING

                    self.queue[task.id] = task

                logger.info(f"Loaded {len(self.queue)} tasks from queue")
        except Exception as e:
            logger.warning(f"Could not load download queue: {e}")

    def _save_queue(self) -> None:
        """Save queue to disk."""
        try:
            queue_path = Path(self.config.queue_file)
            queue_path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                "queue": [],
                "saved_at": time.time(),
            }

            for task in self.queue.values():
                data["queue"].append({
                    "id": task.id,
                    "url": task.url,
                    "destination": task.destination,
                    "priority": task.priority.value,
                    "max_cost_per_gb": task.max_cost_per_gb,
                    "size_bytes": task.size_bytes,
                    "category": task.category,
                    "state": task.state.value,
                    "bytes_downloaded": task.bytes_downloaded,
                    "created_at": task.created_at,
                })

            queue_path.write_text(json.dumps(data, indent=2))
        except Exception as e:
            logger.error(f"Could not save download queue: {e}")

    async def _publish_status(self) -> None:
        """Publish scheduler status to MQTT."""
        if not self.mqtt:
            return

        try:
            status = {
                "timestamp": time.time(),
                "active_downloads": len(self.active_downloads),
                "queued": len([t for t in self.queue.values()
                              if t.state == DownloadState.PENDING]),
                "waiting": len([t for t in self.queue.values()
                               if t.state == DownloadState.WAITING]),
                "completed": len([t for t in self.queue.values()
                                 if t.state == DownloadState.COMPLETED]),
                "failed": len([t for t in self.queue.values()
                              if t.state == DownloadState.FAILED]),
            }

            # Include active download details
            status["downloads"] = []
            for task in self.queue.values():
                if task.state == DownloadState.DOWNLOADING:
                    status["downloads"].append({
                        "id": task.id,
                        "category": task.category,
                        "progress": task.progress_percent,
                        "bytes": task.bytes_downloaded,
                        "size": task.size_bytes,
                    })

            self.mqtt.publish(
                "openhelm/network/downloads/status",
                status,
                retain=True,
            )
        except Exception as e:
            logger.error(f"Error publishing download status: {e}")

    def _publish_queue_update(self) -> None:
        """Publish queue update to MQTT."""
        if not self.mqtt:
            return

        try:
            queue_data = []
            for task in sorted(self.queue.values(),
                             key=lambda x: (x.priority.value, x.created_at))[:20]:
                queue_data.append({
                    "id": task.id,
                    "state": task.state.value,
                    "priority": task.priority.name,
                    "category": task.category,
                    "progress": task.progress_percent,
                })

            self.mqtt.publish(
                "openhelm/network/downloads/queue",
                {"tasks": queue_data, "timestamp": time.time()},
            )
        except Exception as e:
            logger.error(f"Error publishing queue update: {e}")

    def _publish_download_complete(self, task: DownloadTask) -> None:
        """Publish download complete event."""
        if not self.mqtt:
            return

        try:
            self.mqtt.publish(
                "openhelm/network/downloads/complete",
                {
                    "id": task.id,
                    "category": task.category,
                    "destination": task.destination,
                    "size_bytes": task.bytes_downloaded,
                    "duration": (task.completed_at or 0) - (task.started_at or 0),
                    "timestamp": time.time(),
                },
            )
        except Exception as e:
            logger.error(f"Error publishing download complete: {e}")

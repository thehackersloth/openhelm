"""
Smart media sync for OpenHelm.

Handles intelligent media downloading when on free WiFi (marina, port),
with bandwidth-aware throttling to avoid using Starlink data.
Supports download queues, podcast auto-downloads, and music playlist syncing.
"""

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

import aiohttp
import aiofiles

logger = logging.getLogger(__name__)


class SyncPriority(Enum):
    """Download priority levels."""
    CRITICAL = 1   # Crew requested urgently
    HIGH = 2       # Crew watchlist items
    NORMAL = 3     # Auto-synced content
    LOW = 4        # Background/suggested content


class DownloadStatus(Enum):
    """Download status states."""
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ConnectionType(Enum):
    """Network connection types."""
    MARINA_WIFI = "marina_wifi"       # Free WiFi at marina
    PORT_WIFI = "port_wifi"           # Free WiFi at port
    MOBILE_HOTSPOT = "mobile_hotspot" # Crew mobile data
    STARLINK = "starlink"             # Satellite (metered)
    OFFLINE = "offline"               # No connection


@dataclass
class DownloadItem:
    """Represents an item in the download queue."""
    id: str
    media_id: str
    name: str
    url: str
    destination: str
    size_bytes: int
    priority: SyncPriority
    status: DownloadStatus = DownloadStatus.QUEUED
    progress: float = 0.0
    downloaded_bytes: int = 0
    speed_bytes_per_sec: float = 0.0
    eta_seconds: Optional[float] = None
    added_time: datetime = field(default_factory=datetime.now)
    started_time: Optional[datetime] = None
    completed_time: Optional[datetime] = None
    error_message: Optional[str] = None
    requested_by: Optional[str] = None  # Crew member name
    retry_count: int = 0
    max_retries: int = 3

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "media_id": self.media_id,
            "name": self.name,
            "url": self.url,
            "destination": self.destination,
            "size_bytes": self.size_bytes,
            "priority": self.priority.name,
            "status": self.status.value,
            "progress": self.progress,
            "downloaded_bytes": self.downloaded_bytes,
            "speed_bytes_per_sec": self.speed_bytes_per_sec,
            "eta_seconds": self.eta_seconds,
            "added_time": self.added_time.isoformat(),
            "started_time": self.started_time.isoformat() if self.started_time else None,
            "completed_time": self.completed_time.isoformat() if self.completed_time else None,
            "error_message": self.error_message,
            "requested_by": self.requested_by,
            "retry_count": self.retry_count,
        }


@dataclass
class PodcastFeed:
    """Podcast subscription for auto-download."""
    id: str
    name: str
    feed_url: str
    auto_download: bool = True
    keep_episodes: int = 5
    download_new: bool = True
    last_checked: Optional[datetime] = None
    latest_episode: Optional[str] = None


@dataclass
class MusicPlaylist:
    """Music playlist for offline sync."""
    id: str
    name: str
    track_ids: List[str]
    sync_enabled: bool = True
    owner: Optional[str] = None
    last_synced: Optional[datetime] = None


class BandwidthMonitor:
    """Monitor network bandwidth and connection type."""

    def __init__(
        self,
        starlink_interface: str = "eth0",
        wifi_interface: str = "wlan0",
    ):
        self.starlink_interface = starlink_interface
        self.wifi_interface = wifi_interface
        self._current_type = ConnectionType.OFFLINE
        self._bandwidth_limit: Optional[int] = None
        self._usage_today: int = 0
        self._usage_limit_daily: Optional[int] = None

    async def detect_connection_type(self) -> ConnectionType:
        """Detect current network connection type."""
        # Would check network interfaces and WiFi SSID in production
        # For now, return a simulated type based on interface status

        # Check if we have WiFi connection
        wifi_up = await self._check_interface_up(self.wifi_interface)
        if wifi_up:
            ssid = await self._get_wifi_ssid()
            if ssid:
                # Marina/port detection based on known SSIDs or location
                if any(term in ssid.lower() for term in ["marina", "port", "harbor", "yacht"]):
                    self._current_type = ConnectionType.MARINA_WIFI
                else:
                    # Could also be a crew hotspot
                    self._current_type = ConnectionType.MOBILE_HOTSPOT
                return self._current_type

        # Check Starlink connection
        starlink_up = await self._check_interface_up(self.starlink_interface)
        if starlink_up:
            self._current_type = ConnectionType.STARLINK
            return self._current_type

        self._current_type = ConnectionType.OFFLINE
        return self._current_type

    async def _check_interface_up(self, interface: str) -> bool:
        """Check if a network interface is up."""
        try:
            with open(f"/sys/class/net/{interface}/operstate", "r") as f:
                return f.read().strip() == "up"
        except FileNotFoundError:
            return False

    async def _get_wifi_ssid(self) -> Optional[str]:
        """Get current WiFi SSID."""
        try:
            proc = await asyncio.create_subprocess_exec(
                "iwgetid", "-r",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            return stdout.decode().strip() if stdout else None
        except Exception:
            return None

    def is_free_wifi(self) -> bool:
        """Check if currently on free WiFi (safe for downloads)."""
        return self._current_type in (
            ConnectionType.MARINA_WIFI,
            ConnectionType.PORT_WIFI,
        )

    def is_metered(self) -> bool:
        """Check if on metered connection (Starlink/mobile)."""
        return self._current_type in (
            ConnectionType.STARLINK,
            ConnectionType.MOBILE_HOTSPOT,
        )

    def should_pause_downloads(self) -> bool:
        """Check if downloads should be paused."""
        if self._current_type == ConnectionType.OFFLINE:
            return True
        if self.is_metered():
            return True
        return False

    def get_bandwidth_limit(self) -> Optional[int]:
        """Get current bandwidth limit in bytes/sec."""
        return self._bandwidth_limit

    def set_bandwidth_limit(self, limit: Optional[int]) -> None:
        """Set bandwidth limit in bytes/sec."""
        self._bandwidth_limit = limit


class DownloadQueue:
    """Manages the download queue with priority ordering."""

    def __init__(self, state_file: str = "/var/lib/openhelm/download_queue.json"):
        self.state_file = Path(state_file)
        self._items: Dict[str, DownloadItem] = {}
        self._active_downloads: Set[str] = set()
        self._max_concurrent: int = 2

    async def load_state(self) -> None:
        """Load queue state from file."""
        if self.state_file.exists():
            try:
                async with aiofiles.open(self.state_file, "r") as f:
                    data = json.loads(await f.read())
                    for item_data in data.get("items", []):
                        item = self._dict_to_item(item_data)
                        self._items[item.id] = item
                logger.info(f"Loaded {len(self._items)} items from queue state")
            except Exception as e:
                logger.error(f"Failed to load queue state: {e}")

    async def save_state(self) -> None:
        """Save queue state to file."""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = {"items": [item.to_dict() for item in self._items.values()]}
            async with aiofiles.open(self.state_file, "w") as f:
                await f.write(json.dumps(data, indent=2))
        except Exception as e:
            logger.error(f"Failed to save queue state: {e}")

    def _dict_to_item(self, data: Dict[str, Any]) -> DownloadItem:
        """Convert dictionary to DownloadItem."""
        return DownloadItem(
            id=data["id"],
            media_id=data["media_id"],
            name=data["name"],
            url=data["url"],
            destination=data["destination"],
            size_bytes=data["size_bytes"],
            priority=SyncPriority[data["priority"]],
            status=DownloadStatus(data["status"]),
            progress=data.get("progress", 0.0),
            downloaded_bytes=data.get("downloaded_bytes", 0),
            added_time=datetime.fromisoformat(data["added_time"]),
            requested_by=data.get("requested_by"),
            retry_count=data.get("retry_count", 0),
        )

    def add(self, item: DownloadItem) -> None:
        """Add item to queue."""
        self._items[item.id] = item
        logger.info(f"Added to download queue: {item.name} (priority: {item.priority.name})")

    def remove(self, item_id: str) -> bool:
        """Remove item from queue."""
        if item_id in self._items:
            del self._items[item_id]
            self._active_downloads.discard(item_id)
            return True
        return False

    def get(self, item_id: str) -> Optional[DownloadItem]:
        """Get item by ID."""
        return self._items.get(item_id)

    def get_all(self) -> List[DownloadItem]:
        """Get all items sorted by priority."""
        return sorted(
            self._items.values(),
            key=lambda x: (x.priority.value, x.added_time),
        )

    def get_queued(self) -> List[DownloadItem]:
        """Get queued items ready for download."""
        return [
            item for item in self.get_all()
            if item.status == DownloadStatus.QUEUED
        ]

    def get_active(self) -> List[DownloadItem]:
        """Get actively downloading items."""
        return [
            item for item in self._items.values()
            if item.status == DownloadStatus.DOWNLOADING
        ]

    def get_completed(self) -> List[DownloadItem]:
        """Get completed downloads."""
        return [
            item for item in self._items.values()
            if item.status == DownloadStatus.COMPLETED
        ]

    def get_next_downloadable(self) -> Optional[DownloadItem]:
        """Get next item to download based on priority."""
        if len(self._active_downloads) >= self._max_concurrent:
            return None

        for item in self.get_all():
            if item.status == DownloadStatus.QUEUED and item.id not in self._active_downloads:
                return item
        return None

    def pause(self, item_id: str) -> bool:
        """Pause a download."""
        item = self._items.get(item_id)
        if item and item.status in (DownloadStatus.QUEUED, DownloadStatus.DOWNLOADING):
            item.status = DownloadStatus.PAUSED
            self._active_downloads.discard(item_id)
            return True
        return False

    def resume(self, item_id: str) -> bool:
        """Resume a paused download."""
        item = self._items.get(item_id)
        if item and item.status == DownloadStatus.PAUSED:
            item.status = DownloadStatus.QUEUED
            return True
        return False

    def cancel(self, item_id: str) -> bool:
        """Cancel a download."""
        item = self._items.get(item_id)
        if item:
            item.status = DownloadStatus.CANCELLED
            self._active_downloads.discard(item_id)
            return True
        return False

    def set_priority(self, item_id: str, priority: SyncPriority) -> bool:
        """Change download priority."""
        item = self._items.get(item_id)
        if item:
            item.priority = priority
            return True
        return False

    def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        items = list(self._items.values())
        return {
            "total": len(items),
            "queued": sum(1 for i in items if i.status == DownloadStatus.QUEUED),
            "downloading": sum(1 for i in items if i.status == DownloadStatus.DOWNLOADING),
            "paused": sum(1 for i in items if i.status == DownloadStatus.PAUSED),
            "completed": sum(1 for i in items if i.status == DownloadStatus.COMPLETED),
            "failed": sum(1 for i in items if i.status == DownloadStatus.FAILED),
            "total_size": sum(i.size_bytes for i in items),
            "downloaded_size": sum(i.downloaded_bytes for i in items),
        }


class MediaSync:
    """
    Smart media synchronization manager.

    Handles downloading media when on free WiFi, with intelligent
    prioritization based on crew requests and voyage planning.
    """

    def __init__(
        self,
        media_server_url: str = "http://storage-node:8096",
        download_path: str = "/media/downloads",
        api_key: Optional[str] = None,
    ):
        """
        Initialize media sync manager.

        Args:
            media_server_url: Jellyfin server URL
            download_path: Path for downloaded media
            api_key: Jellyfin API key
        """
        self.media_server_url = media_server_url.rstrip("/")
        self.download_path = Path(download_path)
        self.api_key = api_key or os.environ.get("JELLYFIN_API_KEY")

        self.queue = DownloadQueue()
        self.bandwidth = BandwidthMonitor()

        self._session: Optional[aiohttp.ClientSession] = None
        self._running = False
        self._sync_task: Optional[asyncio.Task] = None

        # Podcast feeds
        self._podcast_feeds: Dict[str, PodcastFeed] = {}

        # Music playlists for offline sync
        self._playlists: Dict[str, MusicPlaylist] = {}

        # Callbacks
        self._on_download_progress: List[Callable[[DownloadItem], None]] = []
        self._on_download_complete: List[Callable[[DownloadItem], None]] = []
        self._on_connection_change: List[Callable[[ConnectionType], None]] = []

    async def start(self) -> None:
        """Start the sync manager."""
        if self._running:
            return

        self._session = aiohttp.ClientSession()
        await self.queue.load_state()
        self._running = True
        self._sync_task = asyncio.create_task(self._sync_loop())
        logger.info("Media sync manager started")

    async def stop(self) -> None:
        """Stop the sync manager."""
        self._running = False
        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass

        await self.queue.save_state()

        if self._session:
            await self._session.close()
            self._session = None

        logger.info("Media sync manager stopped")

    async def _sync_loop(self) -> None:
        """Main sync loop - monitors connection and processes downloads."""
        last_connection_type = ConnectionType.OFFLINE

        while self._running:
            try:
                # Check connection type
                connection_type = await self.bandwidth.detect_connection_type()

                if connection_type != last_connection_type:
                    logger.info(f"Connection changed: {last_connection_type.value} -> {connection_type.value}")
                    last_connection_type = connection_type
                    for callback in self._on_connection_change:
                        try:
                            callback(connection_type)
                        except Exception as e:
                            logger.error(f"Error in connection change callback: {e}")

                # Process downloads if on free WiFi
                if self.bandwidth.is_free_wifi():
                    await self._process_downloads()

                # Check for new podcast episodes periodically
                if self.bandwidth.is_free_wifi():
                    await self._check_podcast_feeds()

                await asyncio.sleep(5)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in sync loop: {e}")
                await asyncio.sleep(10)

    async def _process_downloads(self) -> None:
        """Process queued downloads."""
        while True:
            item = self.queue.get_next_downloadable()
            if not item:
                break

            # Check if still on free WiFi
            if not self.bandwidth.is_free_wifi():
                logger.info("Lost free WiFi connection, pausing downloads")
                break

            await self._download_item(item)

    async def _download_item(self, item: DownloadItem) -> None:
        """Download a single item."""
        item.status = DownloadStatus.DOWNLOADING
        item.started_time = datetime.now()
        self.queue._active_downloads.add(item.id)

        try:
            # Prepare destination
            dest_path = Path(item.destination)
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            # Check for resume support
            resume_position = 0
            if dest_path.exists():
                resume_position = dest_path.stat().st_size
                item.downloaded_bytes = resume_position

            headers = {}
            if self.api_key:
                headers["X-Emby-Token"] = self.api_key
            if resume_position > 0:
                headers["Range"] = f"bytes={resume_position}-"

            async with self._session.get(item.url, headers=headers) as resp:
                if resp.status not in (200, 206):
                    raise Exception(f"HTTP {resp.status}")

                # Get total size from response
                content_length = resp.headers.get("Content-Length")
                if content_length:
                    if resp.status == 206:
                        item.size_bytes = resume_position + int(content_length)
                    else:
                        item.size_bytes = int(content_length)

                mode = "ab" if resp.status == 206 else "wb"
                async with aiofiles.open(dest_path, mode) as f:
                    last_update = time.time()
                    chunk_bytes = 0

                    async for chunk in resp.content.iter_chunked(65536):
                        if not self._running or self.bandwidth.should_pause_downloads():
                            item.status = DownloadStatus.PAUSED
                            await self.queue.save_state()
                            return

                        await f.write(chunk)
                        item.downloaded_bytes += len(chunk)
                        chunk_bytes += len(chunk)

                        # Update progress
                        now = time.time()
                        if now - last_update >= 1.0:
                            elapsed = now - last_update
                            item.speed_bytes_per_sec = chunk_bytes / elapsed
                            chunk_bytes = 0
                            last_update = now

                            if item.size_bytes > 0:
                                item.progress = (item.downloaded_bytes / item.size_bytes) * 100
                                remaining = item.size_bytes - item.downloaded_bytes
                                if item.speed_bytes_per_sec > 0:
                                    item.eta_seconds = remaining / item.speed_bytes_per_sec

                            for callback in self._on_download_progress:
                                try:
                                    callback(item)
                                except Exception as e:
                                    logger.error(f"Error in progress callback: {e}")

            # Download complete
            item.status = DownloadStatus.COMPLETED
            item.progress = 100.0
            item.completed_time = datetime.now()
            logger.info(f"Download complete: {item.name}")

            for callback in self._on_download_complete:
                try:
                    callback(item)
                except Exception as e:
                    logger.error(f"Error in complete callback: {e}")

        except Exception as e:
            item.retry_count += 1
            if item.retry_count >= item.max_retries:
                item.status = DownloadStatus.FAILED
                item.error_message = str(e)
                logger.error(f"Download failed permanently: {item.name} - {e}")
            else:
                item.status = DownloadStatus.QUEUED
                logger.warning(f"Download failed, will retry: {item.name} - {e}")

        finally:
            self.queue._active_downloads.discard(item.id)
            await self.queue.save_state()

    # Queue Management

    async def queue_movie(
        self,
        media_id: str,
        name: str,
        priority: SyncPriority = SyncPriority.NORMAL,
        requested_by: Optional[str] = None,
    ) -> DownloadItem:
        """Add a movie to the download queue."""
        url = f"{self.media_server_url}/Videos/{media_id}/stream"
        destination = str(self.download_path / "movies" / f"{media_id}.mp4")

        # Get file size
        size_bytes = await self._get_media_size(media_id)

        item = DownloadItem(
            id=f"movie_{media_id}_{int(time.time())}",
            media_id=media_id,
            name=name,
            url=url,
            destination=destination,
            size_bytes=size_bytes,
            priority=priority,
            requested_by=requested_by,
        )
        self.queue.add(item)
        await self.queue.save_state()
        return item

    async def queue_episode(
        self,
        media_id: str,
        name: str,
        series_name: str,
        season: int,
        episode: int,
        priority: SyncPriority = SyncPriority.NORMAL,
        requested_by: Optional[str] = None,
    ) -> DownloadItem:
        """Add a TV episode to the download queue."""
        url = f"{self.media_server_url}/Videos/{media_id}/stream"
        destination = str(
            self.download_path / "tvshows" / series_name /
            f"S{season:02d}" / f"S{season:02d}E{episode:02d}.mp4"
        )

        size_bytes = await self._get_media_size(media_id)

        item = DownloadItem(
            id=f"episode_{media_id}_{int(time.time())}",
            media_id=media_id,
            name=f"{series_name} - {name}",
            url=url,
            destination=destination,
            size_bytes=size_bytes,
            priority=priority,
            requested_by=requested_by,
        )
        self.queue.add(item)
        await self.queue.save_state()
        return item

    async def queue_music_track(
        self,
        media_id: str,
        name: str,
        artist: str,
        album: str,
        priority: SyncPriority = SyncPriority.LOW,
    ) -> DownloadItem:
        """Add a music track to the download queue."""
        url = f"{self.media_server_url}/Audio/{media_id}/stream"
        destination = str(
            self.download_path / "music" / artist / album / f"{name}.mp3"
        )

        size_bytes = await self._get_media_size(media_id)

        item = DownloadItem(
            id=f"track_{media_id}_{int(time.time())}",
            media_id=media_id,
            name=f"{artist} - {name}",
            url=url,
            destination=destination,
            size_bytes=size_bytes,
            priority=priority,
        )
        self.queue.add(item)
        await self.queue.save_state()
        return item

    async def _get_media_size(self, media_id: str) -> int:
        """Get media file size from server."""
        headers = {}
        if self.api_key:
            headers["X-Emby-Token"] = self.api_key

        try:
            async with self._session.head(
                f"{self.media_server_url}/Items/{media_id}/File",
                headers=headers,
            ) as resp:
                return int(resp.headers.get("Content-Length", 0))
        except Exception:
            return 0

    # Podcast Management

    async def add_podcast_feed(
        self,
        feed_url: str,
        name: str,
        auto_download: bool = True,
        keep_episodes: int = 5,
    ) -> PodcastFeed:
        """Add a podcast feed for auto-download."""
        feed_id = f"podcast_{hash(feed_url) % 10000000}"
        feed = PodcastFeed(
            id=feed_id,
            name=name,
            feed_url=feed_url,
            auto_download=auto_download,
            keep_episodes=keep_episodes,
        )
        self._podcast_feeds[feed_id] = feed
        logger.info(f"Added podcast feed: {name}")
        return feed

    def remove_podcast_feed(self, feed_id: str) -> bool:
        """Remove a podcast feed."""
        if feed_id in self._podcast_feeds:
            del self._podcast_feeds[feed_id]
            return True
        return False

    def get_podcast_feeds(self) -> List[PodcastFeed]:
        """Get all podcast feeds."""
        return list(self._podcast_feeds.values())

    async def _check_podcast_feeds(self) -> None:
        """Check podcast feeds for new episodes."""
        for feed in self._podcast_feeds.values():
            if not feed.auto_download:
                continue

            # Check if enough time has passed since last check
            if feed.last_checked:
                elapsed = datetime.now() - feed.last_checked
                if elapsed < timedelta(hours=1):
                    continue

            try:
                # Would parse RSS feed here and queue new episodes
                feed.last_checked = datetime.now()
                logger.debug(f"Checked podcast feed: {feed.name}")
            except Exception as e:
                logger.error(f"Failed to check podcast feed {feed.name}: {e}")

    # Playlist Sync

    async def sync_playlist(
        self,
        playlist_id: str,
        name: str,
        track_ids: List[str],
        owner: Optional[str] = None,
    ) -> MusicPlaylist:
        """Sync a music playlist for offline playback."""
        playlist = MusicPlaylist(
            id=playlist_id,
            name=name,
            track_ids=track_ids,
            owner=owner,
        )
        self._playlists[playlist_id] = playlist

        # Queue tracks for download
        for track_id in track_ids:
            # Check if already downloaded or queued
            existing = self.queue.get(f"track_{track_id}")
            if not existing:
                # Would need to fetch track metadata
                await self.queue_music_track(
                    media_id=track_id,
                    name=f"Track {track_id}",  # Would get actual name
                    artist="Unknown",
                    album="Unknown",
                    priority=SyncPriority.LOW,
                )

        playlist.last_synced = datetime.now()
        logger.info(f"Syncing playlist: {name} ({len(track_ids)} tracks)")
        return playlist

    def get_playlists(self) -> List[MusicPlaylist]:
        """Get all sync-enabled playlists."""
        return list(self._playlists.values())

    # Crew Request Prioritization

    def prioritize_by_crew(self, item_id: str, crew_member: str) -> bool:
        """
        Prioritize a download based on crew request.

        Items requested by crew get HIGH priority.
        """
        item = self.queue.get(item_id)
        if item:
            item.priority = SyncPriority.HIGH
            item.requested_by = crew_member
            logger.info(f"Prioritized download for {crew_member}: {item.name}")
            return True
        return False

    async def queue_from_watchlist(
        self,
        crew_member: str,
        watchlist_items: List[Dict[str, Any]],
    ) -> List[DownloadItem]:
        """Queue items from a crew member's watchlist."""
        queued = []
        for item_data in watchlist_items:
            media_id = item_data.get("id")
            media_type = item_data.get("type")
            name = item_data.get("name", "Unknown")

            if media_type == "movie":
                item = await self.queue_movie(
                    media_id=media_id,
                    name=name,
                    priority=SyncPriority.HIGH,
                    requested_by=crew_member,
                )
                queued.append(item)
            elif media_type == "episode":
                item = await self.queue_episode(
                    media_id=media_id,
                    name=name,
                    series_name=item_data.get("series", "Unknown"),
                    season=item_data.get("season", 1),
                    episode=item_data.get("episode", 1),
                    priority=SyncPriority.HIGH,
                    requested_by=crew_member,
                )
                queued.append(item)

        logger.info(f"Queued {len(queued)} items from {crew_member}'s watchlist")
        return queued

    # Statistics

    def get_sync_stats(self) -> Dict[str, Any]:
        """Get synchronization statistics."""
        queue_stats = self.queue.get_queue_stats()
        return {
            "connection_type": self.bandwidth._current_type.value,
            "is_free_wifi": self.bandwidth.is_free_wifi(),
            "is_metered": self.bandwidth.is_metered(),
            "queue": queue_stats,
            "podcast_feeds": len(self._podcast_feeds),
            "playlists": len(self._playlists),
        }

    # Event Callbacks

    def on_download_progress(self, callback: Callable[[DownloadItem], None]) -> None:
        """Register callback for download progress updates."""
        self._on_download_progress.append(callback)

    def on_download_complete(self, callback: Callable[[DownloadItem], None]) -> None:
        """Register callback for download completion."""
        self._on_download_complete.append(callback)

    def on_connection_change(self, callback: Callable[[ConnectionType], None]) -> None:
        """Register callback for connection type changes."""
        self._on_connection_change.append(callback)

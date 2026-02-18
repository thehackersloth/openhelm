"""
Video recording for the Voyage Data Recorder.

Provides continuous camera recording with loop buffer,
automatic incident capture, and position/timestamp overlay.
"""

import asyncio
import logging
import os
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class VideoCodec(Enum):
    """Supported video codecs."""
    H264 = "h264"
    H265 = "hevc"
    VP9 = "vp9"
    MJPEG = "mjpeg"


class VideoQuality(Enum):
    """Video quality presets."""
    LOW = "low"         # 480p, high compression
    MEDIUM = "medium"   # 720p, balanced
    HIGH = "high"       # 1080p, good quality
    ULTRA = "ultra"     # 4K, best quality


@dataclass
class CameraConfig:
    """Configuration for a single camera."""

    id: str
    name: str
    url: str  # RTSP URL or device path
    enabled: bool = True

    # Video settings
    resolution: Tuple[int, int] = (1920, 1080)
    fps: int = 15
    codec: VideoCodec = VideoCodec.H264
    quality: VideoQuality = VideoQuality.MEDIUM

    # Recording settings
    segment_duration: int = 60  # Seconds per segment
    hardware_acceleration: bool = True

    # Overlay settings
    overlay_enabled: bool = True
    overlay_position: str = "bottom-left"  # top-left, top-right, bottom-left, bottom-right
    overlay_font_size: int = 18

    @property
    def bitrate(self) -> str:
        """Get bitrate based on quality preset."""
        bitrates = {
            VideoQuality.LOW: "500k",
            VideoQuality.MEDIUM: "1500k",
            VideoQuality.HIGH: "4000k",
            VideoQuality.ULTRA: "15000k",
        }
        return bitrates.get(self.quality, "1500k")


@dataclass
class VideoSegment:
    """Represents a recorded video segment."""

    id: str
    camera_id: str
    start_time: float
    end_time: Optional[float]
    file_path: Path
    file_size: int = 0
    preserved: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


class VideoOverlay:
    """
    Generates text overlay for video frames.

    Displays timestamp, position, heading, and speed.
    """

    def __init__(
        self,
        vessel_name: str = "Vessel",
        font_path: Optional[str] = None,
    ):
        """
        Initialize video overlay generator.

        Args:
            vessel_name: Name to display on overlay
            font_path: Path to TTF font file
        """
        self.vessel_name = vessel_name
        self.font_path = font_path or "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

        # Current data (updated externally)
        self.position: Optional[Dict[str, float]] = None
        self.heading: Optional[float] = None
        self.speed: Optional[float] = None
        self.depth: Optional[float] = None

    def update(
        self,
        position: Optional[Dict[str, float]] = None,
        heading: Optional[float] = None,
        speed: Optional[float] = None,
        depth: Optional[float] = None,
    ) -> None:
        """Update overlay data."""
        if position is not None:
            self.position = position
        if heading is not None:
            self.heading = heading
        if speed is not None:
            self.speed = speed
        if depth is not None:
            self.depth = depth

    def get_text(self) -> str:
        """Generate overlay text."""
        lines = []

        # Timestamp
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        lines.append(timestamp)

        # Vessel name
        lines.append(self.vessel_name)

        # Position
        if self.position:
            lat = self.position.get("latitude", 0)
            lon = self.position.get("longitude", 0)
            lat_dir = "N" if lat >= 0 else "S"
            lon_dir = "E" if lon >= 0 else "W"
            lat_str = f"{abs(lat):.4f}{lat_dir}"
            lon_str = f"{abs(lon):.4f}{lon_dir}"
            lines.append(f"{lat_str} {lon_str}")

        # Heading and speed
        nav_info = []
        if self.heading is not None:
            # Convert from radians to degrees
            hdg_deg = (self.heading * 180 / 3.14159) % 360
            nav_info.append(f"HDG {hdg_deg:.0f}")

        if self.speed is not None:
            # Convert from m/s to knots
            speed_kts = self.speed * 1.94384
            nav_info.append(f"SOG {speed_kts:.1f}kts")

        if self.depth is not None:
            nav_info.append(f"D {self.depth:.1f}m")

        if nav_info:
            lines.append(" | ".join(nav_info))

        return "\\n".join(lines)

    def get_ffmpeg_filter(
        self,
        position: str = "bottom-left",
        font_size: int = 18,
    ) -> str:
        """
        Get FFmpeg drawtext filter string.

        Args:
            position: Overlay position (top-left, top-right, bottom-left, bottom-right)
            font_size: Font size in pixels

        Returns:
            FFmpeg filter string
        """
        # Position coordinates
        positions = {
            "top-left": ("10", "10"),
            "top-right": ("w-tw-10", "10"),
            "bottom-left": ("10", "h-th-10"),
            "bottom-right": ("w-tw-10", "h-th-10"),
        }
        x, y = positions.get(position, ("10", "h-th-10"))

        # Build filter
        filter_parts = [
            f"drawtext=fontfile='{self.font_path}'",
            f"fontsize={font_size}",
            "fontcolor=white",
            "borderw=2",
            "bordercolor=black",
            f"x={x}",
            f"y={y}",
            f"text='{self.get_text()}'",
        ]

        return ":".join(filter_parts)


class CameraRecorder:
    """Records video from a single camera."""

    def __init__(
        self,
        config: CameraConfig,
        output_dir: Path,
        overlay: Optional[VideoOverlay] = None,
    ):
        """
        Initialize camera recorder.

        Args:
            config: Camera configuration
            output_dir: Directory to store video segments
            overlay: Optional overlay generator
        """
        self.config = config
        self.output_dir = output_dir / config.id
        self.overlay = overlay

        self._running = False
        self._process: Optional[subprocess.Popen] = None
        self._current_segment: Optional[VideoSegment] = None
        self._segments: List[VideoSegment] = []
        self._lock = threading.Lock()

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def start(self) -> None:
        """Start recording."""
        if self._running:
            return

        self._running = True
        self._start_recording()
        logger.info(f"Started recording camera: {self.config.name}")

    def stop(self) -> None:
        """Stop recording."""
        self._running = False
        self._stop_recording()
        logger.info(f"Stopped recording camera: {self.config.name}")

    def _start_recording(self) -> None:
        """Start FFmpeg recording process."""
        if self._process is not None:
            self._stop_recording()

        # Create new segment
        segment_id = str(uuid.uuid4())
        segment_file = self.output_dir / f"{segment_id}.mp4"

        self._current_segment = VideoSegment(
            id=segment_id,
            camera_id=self.config.id,
            start_time=time.time(),
            end_time=None,
            file_path=segment_file,
        )

        # Build FFmpeg command
        cmd = self._build_ffmpeg_command(segment_file)

        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except Exception as e:
            logger.error(f"Failed to start FFmpeg for camera {self.config.id}: {e}")

    def _stop_recording(self) -> None:
        """Stop FFmpeg recording process."""
        if self._process is not None:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            finally:
                self._process = None

        # Finalize current segment
        if self._current_segment is not None:
            self._current_segment.end_time = time.time()
            if self._current_segment.file_path.exists():
                self._current_segment.file_size = self._current_segment.file_path.stat().st_size

            with self._lock:
                self._segments.append(self._current_segment)

            self._current_segment = None

    def _build_ffmpeg_command(self, output_file: Path) -> List[str]:
        """Build FFmpeg command for recording."""
        cmd = ["ffmpeg", "-y"]

        # Hardware acceleration
        if self.config.hardware_acceleration:
            # Try VAAPI (Intel/AMD) or NVENC (NVIDIA)
            if os.path.exists("/dev/dri/renderD128"):
                cmd.extend(["-hwaccel", "vaapi", "-hwaccel_device", "/dev/dri/renderD128"])

        # Input
        if self.config.url.startswith("rtsp://"):
            cmd.extend(["-rtsp_transport", "tcp"])
        cmd.extend(["-i", self.config.url])

        # Video encoding
        cmd.extend([
            "-c:v", "libx264",
            "-preset", "fast",
            "-b:v", self.config.bitrate,
            "-r", str(self.config.fps),
        ])

        # Resolution
        cmd.extend([
            "-s", f"{self.config.resolution[0]}x{self.config.resolution[1]}",
        ])

        # Overlay
        if self.config.overlay_enabled and self.overlay:
            filter_str = self.overlay.get_ffmpeg_filter(
                position=self.config.overlay_position,
                font_size=self.config.overlay_font_size,
            )
            cmd.extend(["-vf", filter_str])

        # Segment duration
        cmd.extend([
            "-t", str(self.config.segment_duration),
        ])

        # Output
        cmd.extend([
            "-f", "mp4",
            "-movflags", "+faststart",
            str(output_file),
        ])

        return cmd

    def rotate_segment(self) -> None:
        """Rotate to a new segment."""
        self._stop_recording()
        if self._running:
            self._start_recording()

    def get_segments(self) -> List[VideoSegment]:
        """Get list of recorded segments."""
        with self._lock:
            return list(self._segments)

    def preserve_segment(self, segment_id: str) -> bool:
        """Mark a segment as preserved (won't be auto-deleted)."""
        with self._lock:
            for segment in self._segments:
                if segment.id == segment_id:
                    segment.preserved = True
                    return True
        return False


class VideoRecorder:
    """
    Main video recorder managing multiple cameras.

    Provides continuous recording with loop buffer and
    automatic incident capture.
    """

    def __init__(
        self,
        storage_path: Path = Path("/mnt/nas/vdr/video"),
        buffer_minutes: int = 60,
        max_storage_gb: float = 500.0,
        vessel_name: str = "Vessel",
    ):
        """
        Initialize video recorder.

        Args:
            storage_path: Path to store video files
            buffer_minutes: Minutes of video to keep in loop buffer
            max_storage_gb: Maximum storage to use
            vessel_name: Vessel name for overlay
        """
        self.storage_path = storage_path
        self.buffer_minutes = buffer_minutes
        self.max_storage_gb = max_storage_gb

        self._cameras: Dict[str, CameraRecorder] = {}
        self._overlay = VideoOverlay(vessel_name=vessel_name)
        self._running = False
        self._tasks: List[asyncio.Task] = []

        # Ensure storage directory exists
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def add_camera(self, config: CameraConfig) -> None:
        """Add a camera for recording."""
        if config.id in self._cameras:
            logger.warning(f"Camera {config.id} already exists")
            return

        recorder = CameraRecorder(
            config=config,
            output_dir=self.storage_path,
            overlay=self._overlay if config.overlay_enabled else None,
        )
        self._cameras[config.id] = recorder

        if self._running and config.enabled:
            recorder.start()

    def remove_camera(self, camera_id: str) -> None:
        """Remove a camera."""
        if camera_id in self._cameras:
            self._cameras[camera_id].stop()
            del self._cameras[camera_id]

    async def start(self) -> None:
        """Start video recording for all cameras."""
        if self._running:
            return

        self._running = True

        # Start all enabled cameras
        for camera_id, recorder in self._cameras.items():
            if recorder.config.enabled:
                recorder.start()

        # Start maintenance tasks
        self._tasks = [
            asyncio.create_task(self._segment_rotation_task()),
            asyncio.create_task(self._cleanup_task()),
            asyncio.create_task(self._overlay_update_task()),
        ]

        logger.info("Video recorder started")

    async def stop(self) -> None:
        """Stop video recording."""
        self._running = False

        # Cancel tasks
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        # Stop all cameras
        for recorder in self._cameras.values():
            recorder.stop()

        logger.info("Video recorder stopped")

    async def _segment_rotation_task(self) -> None:
        """Rotate video segments periodically."""
        while self._running:
            try:
                for recorder in self._cameras.values():
                    if recorder.config.enabled:
                        recorder.rotate_segment()
            except Exception as e:
                logger.error(f"Error rotating segments: {e}")

            # Wait for segment duration
            await asyncio.sleep(60)  # Check every minute

    async def _cleanup_task(self) -> None:
        """Clean up old video segments."""
        while self._running:
            try:
                self._cleanup_old_segments()
            except Exception as e:
                logger.error(f"Error cleaning up segments: {e}")

            await asyncio.sleep(60)  # Check every minute

    def _cleanup_old_segments(self) -> None:
        """Delete old video segments exceeding buffer time."""
        cutoff_time = time.time() - (self.buffer_minutes * 60)

        for recorder in self._cameras.values():
            segments_to_remove = []
            for segment in recorder.get_segments():
                # Don't delete preserved segments
                if segment.preserved:
                    continue

                # Delete segments older than buffer time
                if segment.end_time and segment.end_time < cutoff_time:
                    try:
                        if segment.file_path.exists():
                            segment.file_path.unlink()
                        segments_to_remove.append(segment)
                    except Exception as e:
                        logger.error(f"Error deleting segment {segment.id}: {e}")

            # Remove from list
            with recorder._lock:
                for segment in segments_to_remove:
                    if segment in recorder._segments:
                        recorder._segments.remove(segment)

        # Check total storage
        self._check_storage_limit()

    def _check_storage_limit(self) -> None:
        """Ensure storage doesn't exceed limit."""
        total_size = 0
        all_segments: List[Tuple[float, VideoSegment, CameraRecorder]] = []

        for recorder in self._cameras.values():
            for segment in recorder.get_segments():
                if segment.file_path.exists():
                    size = segment.file_path.stat().st_size
                    total_size += size
                    if not segment.preserved and segment.end_time:
                        all_segments.append((segment.end_time, segment, recorder))

        # Sort by end time (oldest first)
        all_segments.sort(key=lambda x: x[0])

        # Delete oldest segments until under limit
        max_bytes = self.max_storage_gb * 1024 * 1024 * 1024
        while total_size > max_bytes and all_segments:
            _, segment, recorder = all_segments.pop(0)
            try:
                if segment.file_path.exists():
                    size = segment.file_path.stat().st_size
                    segment.file_path.unlink()
                    total_size -= size

                with recorder._lock:
                    if segment in recorder._segments:
                        recorder._segments.remove(segment)
            except Exception as e:
                logger.error(f"Error deleting segment for storage limit: {e}")

    async def _overlay_update_task(self) -> None:
        """Update overlay data periodically."""
        # This would be connected to the VDR recorder for live data
        while self._running:
            await asyncio.sleep(1)

    def update_overlay(
        self,
        position: Optional[Dict[str, float]] = None,
        heading: Optional[float] = None,
        speed: Optional[float] = None,
        depth: Optional[float] = None,
    ) -> None:
        """Update overlay data."""
        self._overlay.update(
            position=position,
            heading=heading,
            speed=speed,
            depth=depth,
        )

    def preserve_timerange(
        self,
        start_time: float,
        end_time: float,
        camera_ids: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Preserve video segments in a time range.

        Args:
            start_time: Start of time range (Unix timestamp)
            end_time: End of time range (Unix timestamp)
            camera_ids: Specific cameras to preserve (None = all)

        Returns:
            List of preserved segment IDs
        """
        preserved = []
        cameras = camera_ids or list(self._cameras.keys())

        for camera_id in cameras:
            if camera_id not in self._cameras:
                continue

            recorder = self._cameras[camera_id]
            for segment in recorder.get_segments():
                # Check if segment overlaps with time range
                seg_start = segment.start_time
                seg_end = segment.end_time or time.time()

                if seg_start <= end_time and seg_end >= start_time:
                    segment.preserved = True
                    preserved.append(segment.id)

        logger.info(f"Preserved {len(preserved)} video segments for incident")
        return preserved

    def get_segments_for_timerange(
        self,
        start_time: float,
        end_time: float,
        camera_ids: Optional[List[str]] = None,
    ) -> Dict[str, List[VideoSegment]]:
        """
        Get video segments for a time range.

        Args:
            start_time: Start of time range
            end_time: End of time range
            camera_ids: Specific cameras (None = all)

        Returns:
            Dict mapping camera ID to list of segments
        """
        result: Dict[str, List[VideoSegment]] = {}
        cameras = camera_ids or list(self._cameras.keys())

        for camera_id in cameras:
            if camera_id not in self._cameras:
                continue

            recorder = self._cameras[camera_id]
            matching = []

            for segment in recorder.get_segments():
                seg_start = segment.start_time
                seg_end = segment.end_time or time.time()

                if seg_start <= end_time and seg_end >= start_time:
                    matching.append(segment)

            if matching:
                result[camera_id] = matching

        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get video recording statistics."""
        total_segments = 0
        total_size = 0
        camera_stats = {}

        for camera_id, recorder in self._cameras.items():
            segments = recorder.get_segments()
            size = sum(
                s.file_path.stat().st_size
                for s in segments
                if s.file_path.exists()
            )
            total_segments += len(segments)
            total_size += size

            camera_stats[camera_id] = {
                "name": recorder.config.name,
                "enabled": recorder.config.enabled,
                "segments": len(segments),
                "size_mb": size / (1024 * 1024),
                "recording": recorder._process is not None,
            }

        return {
            "running": self._running,
            "camera_count": len(self._cameras),
            "total_segments": total_segments,
            "total_size_mb": total_size / (1024 * 1024),
            "total_size_gb": total_size / (1024 * 1024 * 1024),
            "buffer_minutes": self.buffer_minutes,
            "max_storage_gb": self.max_storage_gb,
            "cameras": camera_stats,
        }

    def take_snapshot(
        self,
        camera_id: str,
        output_path: Optional[Path] = None,
    ) -> Optional[Path]:
        """
        Take a snapshot from a camera.

        Args:
            camera_id: Camera to capture from
            output_path: Output file path (auto-generated if None)

        Returns:
            Path to snapshot file or None on error
        """
        if camera_id not in self._cameras:
            logger.error(f"Camera not found: {camera_id}")
            return None

        recorder = self._cameras[camera_id]

        if output_path is None:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            output_path = self.storage_path / "snapshots" / f"{camera_id}_{timestamp}.jpg"
            output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            cmd = [
                "ffmpeg", "-y",
                "-i", recorder.config.url,
                "-vframes", "1",
                "-q:v", "2",
            ]

            # Add overlay if enabled
            if recorder.config.overlay_enabled and self._overlay:
                filter_str = self._overlay.get_ffmpeg_filter(
                    position=recorder.config.overlay_position,
                    font_size=recorder.config.overlay_font_size,
                )
                cmd.extend(["-vf", filter_str])

            cmd.append(str(output_path))

            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=10,
            )

            if result.returncode == 0 and output_path.exists():
                return output_path
            else:
                logger.error(f"Snapshot failed: {result.stderr.decode()}")
                return None

        except Exception as e:
            logger.error(f"Error taking snapshot: {e}")
            return None

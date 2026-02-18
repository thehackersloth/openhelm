"""
Audio recording for the Voyage Data Recorder.

Provides VHF radio audio recording (via SDR) and optional
bridge audio recording with privacy considerations.
"""

import asyncio
import logging
import os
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


class AudioSource(Enum):
    """Types of audio sources."""
    VHF = "vhf"           # VHF radio via SDR
    BRIDGE = "bridge"     # Bridge microphone
    ENGINE = "engine"     # Engine room audio
    INTERCOM = "intercom" # Intercom system
    CUSTOM = "custom"     # Custom audio source


class AudioFormat(Enum):
    """Audio recording formats."""
    WAV = "wav"
    MP3 = "mp3"
    OGG = "ogg"
    FLAC = "flac"
    OPUS = "opus"


class PrivacyMode(Enum):
    """Privacy modes for audio recording."""
    OFF = "off"                   # No recording
    INCIDENT_ONLY = "incident"    # Only record during incidents
    CONTINUOUS = "continuous"     # Always record
    VOICE_ACTIVATED = "vox"       # Voice-activated recording


@dataclass
class AudioConfig:
    """Configuration for an audio source."""

    id: str
    name: str
    source_type: AudioSource
    enabled: bool = True

    # Audio settings
    sample_rate: int = 44100
    channels: int = 1
    format: AudioFormat = AudioFormat.OGG
    bitrate: str = "64k"

    # Device settings
    device: Optional[str] = None  # ALSA device or SDR device
    device_index: Optional[int] = None  # PulseAudio device index

    # SDR settings (for VHF)
    sdr_frequency: float = 156.8e6  # VHF Channel 16
    sdr_gain: float = 40.0
    sdr_squelch: float = -30.0  # dB

    # Recording settings
    segment_duration: int = 300  # 5 minutes per segment
    privacy_mode: PrivacyMode = PrivacyMode.CONTINUOUS

    # Voice activation settings
    vox_threshold: float = -40.0  # dB
    vox_delay: float = 2.0  # seconds after voice stops


@dataclass
class AudioSegment:
    """Represents a recorded audio segment."""

    id: str
    source_id: str
    start_time: float
    end_time: Optional[float]
    file_path: Path
    file_size: int = 0
    preserved: bool = False
    has_voice: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


class VHFRecorder:
    """
    Records VHF radio audio using an SDR receiver.

    Requires rtl_fm or similar SDR software.
    """

    def __init__(
        self,
        config: AudioConfig,
        output_dir: Path,
    ):
        """
        Initialize VHF recorder.

        Args:
            config: Audio configuration
            output_dir: Directory to store audio files
        """
        self.config = config
        self.output_dir = output_dir / config.id
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._running = False
        self._rtl_process: Optional[subprocess.Popen] = None
        self._encoder_process: Optional[subprocess.Popen] = None
        self._current_segment: Optional[AudioSegment] = None
        self._segments: List[AudioSegment] = []
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start VHF recording."""
        if self._running:
            return

        self._running = True
        self._start_recording()
        logger.info(f"Started VHF recording on {self.config.sdr_frequency / 1e6:.3f} MHz")

    def stop(self) -> None:
        """Stop VHF recording."""
        self._running = False
        self._stop_recording()
        logger.info("Stopped VHF recording")

    def _start_recording(self) -> None:
        """Start SDR and encoder processes."""
        self._stop_recording()

        # Create new segment
        segment_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        segment_file = self.output_dir / f"{timestamp}_{segment_id}.{self.config.format.value}"

        self._current_segment = AudioSegment(
            id=segment_id,
            source_id=self.config.id,
            start_time=time.time(),
            end_time=None,
            file_path=segment_file,
        )

        try:
            # Start rtl_fm for SDR reception
            rtl_cmd = [
                "rtl_fm",
                "-f", str(int(self.config.sdr_frequency)),
                "-g", str(self.config.sdr_gain),
                "-s", str(self.config.sample_rate),
                "-l", str(abs(self.config.sdr_squelch)),
                "-M", "fm",
                "-r", str(self.config.sample_rate),
                "-",
            ]

            self._rtl_process = subprocess.Popen(
                rtl_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )

            # Start encoder (ffmpeg)
            enc_cmd = [
                "ffmpeg", "-y",
                "-f", "s16le",
                "-ar", str(self.config.sample_rate),
                "-ac", str(self.config.channels),
                "-i", "pipe:0",
                "-c:a", "libopus" if self.config.format == AudioFormat.OPUS else "libvorbis",
                "-b:a", self.config.bitrate,
                "-t", str(self.config.segment_duration),
                str(segment_file),
            ]

            self._encoder_process = subprocess.Popen(
                enc_cmd,
                stdin=self._rtl_process.stdout,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        except Exception as e:
            logger.error(f"Failed to start VHF recording: {e}")
            self._stop_recording()

    def _stop_recording(self) -> None:
        """Stop recording processes."""
        if self._rtl_process:
            try:
                self._rtl_process.terminate()
                self._rtl_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._rtl_process.kill()
            self._rtl_process = None

        if self._encoder_process:
            try:
                self._encoder_process.terminate()
                self._encoder_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._encoder_process.kill()
            self._encoder_process = None

        if self._current_segment:
            self._current_segment.end_time = time.time()
            if self._current_segment.file_path.exists():
                self._current_segment.file_size = self._current_segment.file_path.stat().st_size

            with self._lock:
                self._segments.append(self._current_segment)
            self._current_segment = None

    def set_frequency(self, frequency: float) -> None:
        """Change the VHF frequency."""
        self.config.sdr_frequency = frequency
        if self._running:
            self._start_recording()

    def get_segments(self) -> List[AudioSegment]:
        """Get list of recorded segments."""
        with self._lock:
            return list(self._segments)


class BridgeAudioRecorder:
    """
    Records bridge audio with privacy considerations.

    Uses ALSA or PulseAudio for audio capture.
    """

    def __init__(
        self,
        config: AudioConfig,
        output_dir: Path,
    ):
        """
        Initialize bridge audio recorder.

        Args:
            config: Audio configuration
            output_dir: Directory to store audio files
        """
        self.config = config
        self.output_dir = output_dir / config.id
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._running = False
        self._process: Optional[subprocess.Popen] = None
        self._current_segment: Optional[AudioSegment] = None
        self._segments: List[AudioSegment] = []
        self._lock = threading.Lock()

        # Voice activation state
        self._voice_active = False
        self._last_voice_time = 0.0

    def start(self) -> None:
        """Start audio recording."""
        if self._running:
            return

        if self.config.privacy_mode == PrivacyMode.OFF:
            logger.info(f"Audio recording disabled for {self.config.name}")
            return

        self._running = True

        if self.config.privacy_mode == PrivacyMode.CONTINUOUS:
            self._start_recording()

        logger.info(f"Started bridge audio recording: {self.config.name}")

    def stop(self) -> None:
        """Stop audio recording."""
        self._running = False
        self._stop_recording()
        logger.info(f"Stopped bridge audio recording: {self.config.name}")

    def _start_recording(self) -> None:
        """Start FFmpeg recording process."""
        self._stop_recording()

        # Create new segment
        segment_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        segment_file = self.output_dir / f"{timestamp}_{segment_id}.{self.config.format.value}"

        self._current_segment = AudioSegment(
            id=segment_id,
            source_id=self.config.id,
            start_time=time.time(),
            end_time=None,
            file_path=segment_file,
        )

        try:
            # Build FFmpeg command
            cmd = ["ffmpeg", "-y"]

            # Input device
            if self.config.device:
                # ALSA device
                cmd.extend([
                    "-f", "alsa",
                    "-i", self.config.device,
                ])
            elif self.config.device_index is not None:
                # PulseAudio device
                cmd.extend([
                    "-f", "pulse",
                    "-i", str(self.config.device_index),
                ])
            else:
                # Default audio input
                cmd.extend([
                    "-f", "pulse",
                    "-i", "default",
                ])

            # Audio encoding
            codec = {
                AudioFormat.WAV: "pcm_s16le",
                AudioFormat.MP3: "libmp3lame",
                AudioFormat.OGG: "libvorbis",
                AudioFormat.FLAC: "flac",
                AudioFormat.OPUS: "libopus",
            }.get(self.config.format, "libvorbis")

            cmd.extend([
                "-ar", str(self.config.sample_rate),
                "-ac", str(self.config.channels),
                "-c:a", codec,
            ])

            if codec not in ("pcm_s16le", "flac"):
                cmd.extend(["-b:a", self.config.bitrate])

            # Segment duration
            cmd.extend(["-t", str(self.config.segment_duration)])

            # Output
            cmd.append(str(segment_file))

            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

        except Exception as e:
            logger.error(f"Failed to start bridge audio recording: {e}")

    def _stop_recording(self) -> None:
        """Stop recording process."""
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None

        if self._current_segment:
            self._current_segment.end_time = time.time()
            if self._current_segment.file_path.exists():
                self._current_segment.file_size = self._current_segment.file_path.stat().st_size

            with self._lock:
                self._segments.append(self._current_segment)
            self._current_segment = None

    def trigger_incident_recording(self) -> None:
        """Start recording for an incident (if in INCIDENT_ONLY mode)."""
        if self.config.privacy_mode == PrivacyMode.INCIDENT_ONLY:
            self._start_recording()

    def stop_incident_recording(self) -> None:
        """Stop incident recording."""
        if self.config.privacy_mode == PrivacyMode.INCIDENT_ONLY:
            self._stop_recording()

    def get_segments(self) -> List[AudioSegment]:
        """Get list of recorded segments."""
        with self._lock:
            return list(self._segments)


class AudioRecorder:
    """
    Main audio recorder managing multiple audio sources.

    Coordinates VHF and bridge audio recording.
    """

    def __init__(
        self,
        storage_path: Path = Path("/mnt/nas/vdr/audio"),
        buffer_minutes: int = 60,
        max_storage_gb: float = 50.0,
    ):
        """
        Initialize audio recorder.

        Args:
            storage_path: Path to store audio files
            buffer_minutes: Minutes of audio to keep in loop buffer
            max_storage_gb: Maximum storage to use
        """
        self.storage_path = storage_path
        self.buffer_minutes = buffer_minutes
        self.max_storage_gb = max_storage_gb

        self._sources: Dict[str, Any] = {}  # VHFRecorder or BridgeAudioRecorder
        self._running = False
        self._tasks: List[asyncio.Task] = []

        self.storage_path.mkdir(parents=True, exist_ok=True)

    def add_source(self, config: AudioConfig) -> None:
        """Add an audio source for recording."""
        if config.id in self._sources:
            logger.warning(f"Audio source {config.id} already exists")
            return

        if config.source_type == AudioSource.VHF:
            recorder = VHFRecorder(config=config, output_dir=self.storage_path)
        else:
            recorder = BridgeAudioRecorder(config=config, output_dir=self.storage_path)

        self._sources[config.id] = recorder

        if self._running and config.enabled:
            recorder.start()

    def remove_source(self, source_id: str) -> None:
        """Remove an audio source."""
        if source_id in self._sources:
            self._sources[source_id].stop()
            del self._sources[source_id]

    async def start(self) -> None:
        """Start audio recording for all sources."""
        if self._running:
            return

        self._running = True

        # Start all enabled sources
        for source_id, recorder in self._sources.items():
            if recorder.config.enabled:
                recorder.start()

        # Start maintenance tasks
        self._tasks = [
            asyncio.create_task(self._segment_rotation_task()),
            asyncio.create_task(self._cleanup_task()),
        ]

        logger.info("Audio recorder started")

    async def stop(self) -> None:
        """Stop audio recording."""
        self._running = False

        # Cancel tasks
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        # Stop all sources
        for recorder in self._sources.values():
            recorder.stop()

        logger.info("Audio recorder stopped")

    async def _segment_rotation_task(self) -> None:
        """Rotate audio segments periodically."""
        while self._running:
            try:
                for recorder in self._sources.values():
                    if recorder.config.enabled and recorder._running:
                        recorder._start_recording()
            except Exception as e:
                logger.error(f"Error rotating audio segments: {e}")

            # Wait for segment duration (use shortest)
            min_duration = min(
                r.config.segment_duration
                for r in self._sources.values()
                if r.config.enabled
            ) if self._sources else 300

            await asyncio.sleep(min_duration)

    async def _cleanup_task(self) -> None:
        """Clean up old audio segments."""
        while self._running:
            try:
                self._cleanup_old_segments()
            except Exception as e:
                logger.error(f"Error cleaning up audio segments: {e}")

            await asyncio.sleep(60)

    def _cleanup_old_segments(self) -> None:
        """Delete old audio segments exceeding buffer time."""
        cutoff_time = time.time() - (self.buffer_minutes * 60)

        for recorder in self._sources.values():
            segments_to_remove = []
            for segment in recorder.get_segments():
                if segment.preserved:
                    continue

                if segment.end_time and segment.end_time < cutoff_time:
                    try:
                        if segment.file_path.exists():
                            segment.file_path.unlink()
                        segments_to_remove.append(segment)
                    except Exception as e:
                        logger.error(f"Error deleting audio segment {segment.id}: {e}")

            with recorder._lock:
                for segment in segments_to_remove:
                    if segment in recorder._segments:
                        recorder._segments.remove(segment)

    def preserve_timerange(
        self,
        start_time: float,
        end_time: float,
        source_ids: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Preserve audio segments in a time range.

        Args:
            start_time: Start of time range
            end_time: End of time range
            source_ids: Specific sources (None = all)

        Returns:
            List of preserved segment IDs
        """
        preserved = []
        sources = source_ids or list(self._sources.keys())

        for source_id in sources:
            if source_id not in self._sources:
                continue

            recorder = self._sources[source_id]
            for segment in recorder.get_segments():
                seg_start = segment.start_time
                seg_end = segment.end_time or time.time()

                if seg_start <= end_time and seg_end >= start_time:
                    segment.preserved = True
                    preserved.append(segment.id)

        return preserved

    def trigger_incident_recording(self) -> None:
        """Trigger incident recording for all INCIDENT_ONLY sources."""
        for recorder in self._sources.values():
            if hasattr(recorder, "trigger_incident_recording"):
                recorder.trigger_incident_recording()

    def stop_incident_recording(self) -> None:
        """Stop incident recording for all INCIDENT_ONLY sources."""
        for recorder in self._sources.values():
            if hasattr(recorder, "stop_incident_recording"):
                recorder.stop_incident_recording()

    def set_vhf_frequency(self, source_id: str, frequency: float) -> bool:
        """
        Set VHF frequency for a source.

        Args:
            source_id: VHF source ID
            frequency: Frequency in Hz

        Returns:
            True if successful
        """
        if source_id not in self._sources:
            return False

        recorder = self._sources[source_id]
        if isinstance(recorder, VHFRecorder):
            recorder.set_frequency(frequency)
            return True

        return False

    def get_stats(self) -> Dict[str, Any]:
        """Get audio recording statistics."""
        total_segments = 0
        total_size = 0
        source_stats = {}

        for source_id, recorder in self._sources.items():
            segments = recorder.get_segments()
            size = sum(
                s.file_path.stat().st_size
                for s in segments
                if s.file_path.exists()
            )
            total_segments += len(segments)
            total_size += size

            source_stats[source_id] = {
                "name": recorder.config.name,
                "type": recorder.config.source_type.value,
                "enabled": recorder.config.enabled,
                "privacy_mode": recorder.config.privacy_mode.value,
                "segments": len(segments),
                "size_mb": size / (1024 * 1024),
                "recording": recorder._running,
            }

        return {
            "running": self._running,
            "source_count": len(self._sources),
            "total_segments": total_segments,
            "total_size_mb": total_size / (1024 * 1024),
            "buffer_minutes": self.buffer_minutes,
            "max_storage_gb": self.max_storage_gb,
            "sources": source_stats,
        }

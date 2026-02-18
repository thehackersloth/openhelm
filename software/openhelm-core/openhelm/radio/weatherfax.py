"""
HF Weatherfax Decoder for OpenHelm.

Provides comprehensive weatherfax reception and decoding:
- Automatic schedule-based recording
- Fax decoding with multiple modes (IOC 576/288)
- Image cleanup and enhancement
- Archive management with metadata
- Regional schedule databases

Designed for COMPLETELY OFFLINE operation with automatic
schedule-based recording.
"""

import asyncio
import logging
import json
import math
import wave
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, time as dtime
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Tuple, Iterator
import hashlib

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    from PIL import Image, ImageFilter, ImageEnhance
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

logger = logging.getLogger(__name__)


class FaxMode(Enum):
    """Weatherfax transmission modes."""
    IOC_576 = auto()  # 576 lines per minute (most common)
    IOC_288 = auto()  # 288 lines per minute
    IOC_120 = auto()  # 120 lines per minute (high resolution)
    AUTO = auto()     # Auto-detect mode


class FaxType(Enum):
    """Types of weatherfax content."""
    SURFACE_ANALYSIS = auto()
    SURFACE_FORECAST = auto()
    WAVE_ANALYSIS = auto()
    WAVE_FORECAST = auto()
    SEA_STATE = auto()
    SATELLITE_IMAGE = auto()
    ICE_CHART = auto()
    WIND_WAVE = auto()
    STREAMLINE = auto()
    OTHER = auto()


class DecoderState(Enum):
    """Fax decoder states."""
    IDLE = auto()
    WAITING_START = auto()
    RECEIVING_PHASING = auto()
    RECEIVING_IMAGE = auto()
    RECEIVING_STOP = auto()
    COMPLETE = auto()
    ERROR = auto()


@dataclass
class FaxSchedule:
    """Represents a scheduled weatherfax broadcast."""
    station_id: str
    station_name: str
    frequency_khz: float
    time_utc: dtime
    duration_minutes: int
    mode: FaxMode
    fax_type: FaxType
    region: str
    description: str
    days: List[int] = field(default_factory=lambda: list(range(7)))  # 0=Monday
    valid_hours: int = 0  # Forecast valid time in hours

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "station_id": self.station_id,
            "station_name": self.station_name,
            "frequency_khz": self.frequency_khz,
            "time_utc": self.time_utc.isoformat(),
            "duration_minutes": self.duration_minutes,
            "mode": self.mode.name,
            "fax_type": self.fax_type.name,
            "region": self.region,
            "description": self.description,
            "days": self.days,
            "valid_hours": self.valid_hours,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FaxSchedule":
        """Create from dictionary."""
        time_parts = data["time_utc"].split(":")
        return cls(
            station_id=data["station_id"],
            station_name=data["station_name"],
            frequency_khz=data["frequency_khz"],
            time_utc=dtime(int(time_parts[0]), int(time_parts[1])),
            duration_minutes=data["duration_minutes"],
            mode=FaxMode[data.get("mode", "IOC_576")],
            fax_type=FaxType[data.get("fax_type", "OTHER")],
            region=data["region"],
            description=data["description"],
            days=data.get("days", list(range(7))),
            valid_hours=data.get("valid_hours", 0),
        )


@dataclass
class ReceivedFax:
    """Represents a received weatherfax image."""
    fax_id: str
    schedule: Optional[FaxSchedule]
    received_at: datetime
    frequency_khz: float
    mode: FaxMode
    image_path: Path
    audio_path: Optional[Path] = None
    thumbnail_path: Optional[Path] = None
    width: int = 0
    height: int = 0
    quality_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "fax_id": self.fax_id,
            "schedule": self.schedule.to_dict() if self.schedule else None,
            "received_at": self.received_at.isoformat(),
            "frequency_khz": self.frequency_khz,
            "mode": self.mode.name,
            "image_path": str(self.image_path),
            "audio_path": str(self.audio_path) if self.audio_path else None,
            "thumbnail_path": str(self.thumbnail_path) if self.thumbnail_path else None,
            "width": self.width,
            "height": self.height,
            "quality_score": self.quality_score,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ReceivedFax":
        """Create from dictionary."""
        return cls(
            fax_id=data["fax_id"],
            schedule=FaxSchedule.from_dict(data["schedule"]) if data.get("schedule") else None,
            received_at=datetime.fromisoformat(data["received_at"]),
            frequency_khz=data["frequency_khz"],
            mode=FaxMode[data["mode"]],
            image_path=Path(data["image_path"]),
            audio_path=Path(data["audio_path"]) if data.get("audio_path") else None,
            thumbnail_path=Path(data["thumbnail_path"]) if data.get("thumbnail_path") else None,
            width=data.get("width", 0),
            height=data.get("height", 0),
            quality_score=data.get("quality_score", 0.0),
            metadata=data.get("metadata", {}),
        )


class AudioRecorder:
    """Records audio from SDR or sound card for fax decoding."""

    def __init__(
        self,
        sample_rate: int = 11025,
        channels: int = 1,
        device: Optional[str] = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.device = device
        self._recording = False
        self._buffer: List[bytes] = []

    async def start_recording(self) -> bool:
        """Start audio recording."""
        try:
            self._recording = True
            self._buffer = []
            logger.info("Started audio recording")
            return True
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            return False

    async def stop_recording(self) -> bytes:
        """Stop recording and return audio data."""
        self._recording = False
        audio_data = b"".join(self._buffer)
        self._buffer = []
        logger.info(f"Stopped recording, captured {len(audio_data)} bytes")
        return audio_data

    def add_samples(self, samples: bytes) -> None:
        """Add samples to recording buffer."""
        if self._recording:
            self._buffer.append(samples)

    def save_wav(self, audio_data: bytes, filepath: Path) -> None:
        """Save audio data as WAV file."""
        with wave.open(str(filepath), "wb") as wav:
            wav.setnchannels(self.channels)
            wav.setsampwidth(2)  # 16-bit
            wav.setframerate(self.sample_rate)
            wav.writeframes(audio_data)


class FaxDecoder:
    """
    Decodes weatherfax audio to images.

    Implements APT (Automatic Picture Transmission) decoding
    for HF radiofax reception.
    """

    # Standard fax parameters
    CARRIER_FREQ = 1900  # Hz
    DEVIATION = 400      # Hz (+/- from carrier)
    WHITE_FREQ = 2300    # Hz
    BLACK_FREQ = 1500    # Hz

    # Line timing
    IOC_576_LPM = 120    # Lines per minute for IOC 576
    IOC_288_LPM = 60     # Lines per minute for IOC 288

    # Start/stop tones
    START_FREQ = 300     # Hz (phasing signal)
    STOP_FREQ = 450      # Hz (stop signal)

    def __init__(
        self,
        sample_rate: int = 11025,
        mode: FaxMode = FaxMode.IOC_576,
    ):
        self.sample_rate = sample_rate
        self.mode = mode
        self.state = DecoderState.IDLE
        self._image_lines: List[List[int]] = []
        self._current_line: List[int] = []
        self._phase_offset = 0

        # Calculate samples per line based on mode
        if mode == FaxMode.IOC_576:
            self.samples_per_line = int(sample_rate * 60 / self.IOC_576_LPM)
            self.pixels_per_line = 1809  # Standard for IOC 576
        else:
            self.samples_per_line = int(sample_rate * 60 / self.IOC_288_LPM)
            self.pixels_per_line = 905

    def decode_audio(self, audio_data: bytes) -> Optional[List[List[int]]]:
        """
        Decode audio data to fax image lines.

        Args:
            audio_data: Raw audio bytes (16-bit signed PCM)

        Returns:
            List of image lines (each line is list of pixel values 0-255)
        """
        if not HAS_NUMPY:
            logger.warning("NumPy not available, using fallback decoder")
            return self._decode_fallback(audio_data)

        # Convert bytes to numpy array
        samples = np.frombuffer(audio_data, dtype=np.int16)

        # Normalize to -1 to 1
        samples = samples.astype(np.float64) / 32768.0

        self.state = DecoderState.WAITING_START
        self._image_lines = []

        # Process in line-sized chunks
        line_samples = self.samples_per_line
        num_lines = len(samples) // line_samples

        for line_idx in range(num_lines):
            start = line_idx * line_samples
            end = start + line_samples
            line_data = samples[start:end]

            # Detect start/stop tones
            if self._detect_start_tone(line_data):
                self.state = DecoderState.RECEIVING_PHASING
                continue

            if self._detect_stop_tone(line_data):
                self.state = DecoderState.COMPLETE
                break

            if self.state in [DecoderState.RECEIVING_PHASING, DecoderState.RECEIVING_IMAGE]:
                self.state = DecoderState.RECEIVING_IMAGE
                pixels = self._decode_line(line_data)
                self._image_lines.append(pixels)

        if self._image_lines:
            logger.info(f"Decoded {len(self._image_lines)} lines")
            return self._image_lines

        return None

    def _decode_line(self, samples: "np.ndarray") -> List[int]:
        """Decode a single line of fax data."""
        pixels = []

        # Resample to pixels_per_line
        samples_per_pixel = len(samples) / self.pixels_per_line

        for px in range(self.pixels_per_line):
            start = int(px * samples_per_pixel)
            end = int((px + 1) * samples_per_pixel)
            segment = samples[start:end]

            # FM demodulation - frequency to amplitude
            freq = self._estimate_frequency(segment)

            # Map frequency to grayscale
            if freq <= self.BLACK_FREQ:
                pixel = 0
            elif freq >= self.WHITE_FREQ:
                pixel = 255
            else:
                # Linear interpolation
                pixel = int(255 * (freq - self.BLACK_FREQ) / (self.WHITE_FREQ - self.BLACK_FREQ))

            pixels.append(pixel)

        return pixels

    def _estimate_frequency(self, samples: "np.ndarray") -> float:
        """Estimate instantaneous frequency using zero-crossing."""
        if len(samples) < 4:
            return self.CARRIER_FREQ

        # Count zero crossings
        zero_crossings = 0
        for i in range(1, len(samples)):
            if samples[i-1] * samples[i] < 0:
                zero_crossings += 1

        # Convert to frequency
        duration = len(samples) / self.sample_rate
        frequency = zero_crossings / (2 * duration)

        return frequency

    def _detect_start_tone(self, samples: "np.ndarray") -> bool:
        """Detect phasing/start signal."""
        freq = self._estimate_frequency(samples)
        return abs(freq - self.START_FREQ) < 50

    def _detect_stop_tone(self, samples: "np.ndarray") -> bool:
        """Detect stop signal."""
        freq = self._estimate_frequency(samples)
        return abs(freq - self.STOP_FREQ) < 50

    def _decode_fallback(self, audio_data: bytes) -> Optional[List[List[int]]]:
        """Fallback decoder without NumPy."""
        # Simple implementation for systems without NumPy
        samples = struct.unpack(f"<{len(audio_data)//2}h", audio_data)

        self._image_lines = []
        line_samples = self.samples_per_line

        for line_idx in range(len(samples) // line_samples):
            start = line_idx * line_samples
            end = start + line_samples

            pixels = []
            samples_per_pixel = line_samples / self.pixels_per_line

            for px in range(self.pixels_per_line):
                px_start = int(start + px * samples_per_pixel)
                px_end = int(start + (px + 1) * samples_per_pixel)

                # Simple amplitude-based decoding
                segment = samples[px_start:px_end]
                if segment:
                    avg = sum(abs(s) for s in segment) / len(segment)
                    pixel = min(255, int(avg / 128))
                else:
                    pixel = 128

                pixels.append(pixel)

            self._image_lines.append(pixels)

        return self._image_lines if self._image_lines else None


class FaxImageProcessor:
    """
    Processes and enhances decoded fax images.

    Provides image cleanup, contrast enhancement, and
    artifact removal.
    """

    def __init__(self, output_path: Path):
        self.output_path = output_path
        self.output_path.mkdir(parents=True, exist_ok=True)

    def create_image(
        self,
        lines: List[List[int]],
        output_name: str,
    ) -> Optional[Path]:
        """
        Create image from decoded fax lines.

        Args:
            lines: List of pixel rows
            output_name: Output filename (without extension)

        Returns:
            Path to created image
        """
        if not lines:
            return None

        if not HAS_PIL:
            logger.warning("PIL not available, saving raw data")
            return self._save_raw(lines, output_name)

        # Create image
        width = len(lines[0]) if lines else 0
        height = len(lines)

        if width == 0 or height == 0:
            return None

        img = Image.new("L", (width, height))

        for y, row in enumerate(lines):
            for x, pixel in enumerate(row):
                img.putpixel((x, y), pixel)

        # Apply enhancements
        img = self.enhance_image(img)

        # Save
        output_file = self.output_path / f"{output_name}.png"
        img.save(output_file)

        logger.info(f"Saved fax image to {output_file}")
        return output_file

    def enhance_image(self, img: "Image.Image") -> "Image.Image":
        """Apply image enhancements."""
        if not HAS_PIL:
            return img

        # Auto-contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.5)

        # Sharpen
        img = img.filter(ImageFilter.SHARPEN)

        # Remove noise
        img = img.filter(ImageFilter.MedianFilter(size=3))

        return img

    def create_thumbnail(
        self,
        image_path: Path,
        size: Tuple[int, int] = (200, 300),
    ) -> Optional[Path]:
        """Create thumbnail of fax image."""
        if not HAS_PIL:
            return None

        try:
            img = Image.open(image_path)
            img.thumbnail(size, Image.Resampling.LANCZOS)

            thumb_path = image_path.with_suffix(".thumb.png")
            img.save(thumb_path)

            return thumb_path
        except Exception as e:
            logger.error(f"Failed to create thumbnail: {e}")
            return None

    def _save_raw(self, lines: List[List[int]], output_name: str) -> Path:
        """Save raw pixel data as JSON."""
        output_file = self.output_path / f"{output_name}.json"
        with open(output_file, "w") as f:
            json.dump(lines, f)
        return output_file

    def calculate_quality_score(self, lines: List[List[int]]) -> float:
        """
        Calculate quality score for decoded image.

        Returns value 0-1 indicating reception quality.
        """
        if not lines:
            return 0.0

        if not HAS_NUMPY:
            # Simple quality check without NumPy
            total_contrast = 0
            for line in lines:
                if line:
                    total_contrast += max(line) - min(line)
            avg_contrast = total_contrast / len(lines) if lines else 0
            return min(1.0, avg_contrast / 200)

        # Analyze image statistics
        arr = np.array(lines)

        # Check contrast
        contrast = arr.std() / 128  # Normalize

        # Check for noise (high-frequency content)
        diff = np.abs(np.diff(arr, axis=1))
        noise_level = diff.mean() / 128

        # Check for sync errors (horizontal striping)
        line_means = arr.mean(axis=1)
        line_variance = line_means.std() / 128

        # Combined score
        score = contrast * 0.5 + (1 - noise_level) * 0.3 + (1 - line_variance) * 0.2
        return max(0.0, min(1.0, score))


class FaxArchive:
    """
    Manages archive of received weatherfax images.

    Provides storage, indexing, and retrieval of historical faxes.
    """

    def __init__(self, archive_path: Path):
        self.archive_path = archive_path
        self.archive_path.mkdir(parents=True, exist_ok=True)
        self.index_file = archive_path / "index.json"
        self._index: Dict[str, ReceivedFax] = {}
        self._load_index()

    def _load_index(self) -> None:
        """Load archive index from disk."""
        if self.index_file.exists():
            try:
                with open(self.index_file) as f:
                    data = json.load(f)
                    for fax_id, fax_data in data.items():
                        self._index[fax_id] = ReceivedFax.from_dict(fax_data)
            except Exception as e:
                logger.error(f"Failed to load archive index: {e}")

    def _save_index(self) -> None:
        """Save archive index to disk."""
        data = {fax_id: fax.to_dict() for fax_id, fax in self._index.items()}
        with open(self.index_file, "w") as f:
            json.dump(data, f, indent=2)

    def add_fax(self, fax: ReceivedFax) -> None:
        """Add fax to archive."""
        self._index[fax.fax_id] = fax
        self._save_index()

    def get_fax(self, fax_id: str) -> Optional[ReceivedFax]:
        """Get fax by ID."""
        return self._index.get(fax_id)

    def get_recent(self, count: int = 20) -> List[ReceivedFax]:
        """Get most recent faxes."""
        sorted_faxes = sorted(
            self._index.values(),
            key=lambda f: f.received_at,
            reverse=True
        )
        return sorted_faxes[:count]

    def get_by_type(self, fax_type: FaxType) -> List[ReceivedFax]:
        """Get faxes by type."""
        return [
            f for f in self._index.values()
            if f.schedule and f.schedule.fax_type == fax_type
        ]

    def get_by_region(self, region: str) -> List[ReceivedFax]:
        """Get faxes by region."""
        return [
            f for f in self._index.values()
            if f.schedule and f.schedule.region.lower() == region.lower()
        ]

    def get_by_date_range(
        self,
        start: datetime,
        end: datetime,
    ) -> List[ReceivedFax]:
        """Get faxes received within date range."""
        return [
            f for f in self._index.values()
            if start <= f.received_at <= end
        ]

    def cleanup_old(self, max_age_days: int = 30) -> int:
        """
        Remove faxes older than max_age_days.

        Returns number of faxes removed.
        """
        cutoff = datetime.utcnow() - timedelta(days=max_age_days)
        to_remove = [
            fax_id for fax_id, fax in self._index.items()
            if fax.received_at < cutoff
        ]

        for fax_id in to_remove:
            fax = self._index.pop(fax_id)
            # Remove associated files
            for path in [fax.image_path, fax.audio_path, fax.thumbnail_path]:
                if path and path.exists():
                    try:
                        path.unlink()
                    except Exception as e:
                        logger.warning(f"Failed to remove {path}: {e}")

        if to_remove:
            self._save_index()

        return len(to_remove)


class ScheduleDatabase:
    """
    Database of weatherfax broadcast schedules.

    Stores and queries schedules by station, region, and time.
    """

    def __init__(self, data_path: Path):
        self.data_path = data_path
        self._schedules: List[FaxSchedule] = []
        self._load_schedules()

    def _load_schedules(self) -> None:
        """Load schedules from JSON file."""
        schedule_file = self.data_path / "weatherfax_schedules.json"
        if schedule_file.exists():
            try:
                with open(schedule_file) as f:
                    data = json.load(f)
                    for sched_data in data.get("schedules", []):
                        self._schedules.append(FaxSchedule.from_dict(sched_data))
                logger.info(f"Loaded {len(self._schedules)} fax schedules")
            except Exception as e:
                logger.error(f"Failed to load fax schedules: {e}")

    def get_schedules_for_region(self, region: str) -> List[FaxSchedule]:
        """Get schedules for a specific region."""
        return [s for s in self._schedules if s.region.lower() == region.lower()]

    def get_schedules_for_station(self, station_id: str) -> List[FaxSchedule]:
        """Get schedules for a specific station."""
        return [s for s in self._schedules if s.station_id == station_id]

    def get_upcoming(
        self,
        within_hours: int = 6,
        region: Optional[str] = None,
    ) -> List[Tuple[FaxSchedule, datetime]]:
        """
        Get upcoming fax broadcasts.

        Returns list of (schedule, next_broadcast_time) tuples.
        """
        now = datetime.utcnow()
        current_time = now.time()
        current_day = now.weekday()
        results = []

        for schedule in self._schedules:
            if region and schedule.region.lower() != region.lower():
                continue

            # Check if broadcast is today
            if current_day in schedule.days:
                broadcast_time = datetime.combine(now.date(), schedule.time_utc)

                # If already passed today, check tomorrow
                if broadcast_time < now:
                    broadcast_time += timedelta(days=1)

                if (broadcast_time - now).total_seconds() < within_hours * 3600:
                    results.append((schedule, broadcast_time))

        return sorted(results, key=lambda x: x[1])

    def get_all_regions(self) -> List[str]:
        """Get list of all regions with schedules."""
        return list(set(s.region for s in self._schedules))

    def get_all_stations(self) -> List[Dict[str, Any]]:
        """Get list of all stations."""
        stations = {}
        for sched in self._schedules:
            if sched.station_id not in stations:
                stations[sched.station_id] = {
                    "station_id": sched.station_id,
                    "station_name": sched.station_name,
                    "frequencies": [],
                }
            if sched.frequency_khz not in stations[sched.station_id]["frequencies"]:
                stations[sched.station_id]["frequencies"].append(sched.frequency_khz)
        return list(stations.values())


class WeatherfaxDecoder:
    """
    Main weatherfax decoder for OpenHelm.

    Coordinates recording, decoding, and archiving of weatherfax
    transmissions with automatic schedule-based operation.
    """

    def __init__(
        self,
        storage_path: Path,
        data_path: Path,
        sample_rate: int = 11025,
    ):
        self.storage_path = storage_path
        self.data_path = data_path
        self.sample_rate = sample_rate

        self.recorder = AudioRecorder(sample_rate=sample_rate)
        self.archive = FaxArchive(storage_path / "archive")
        self.processor = FaxImageProcessor(storage_path / "images")
        self.schedule_db = ScheduleDatabase(data_path)

        self._recording_task: Optional[asyncio.Task] = None
        self._scheduled_recordings: List[Dict[str, Any]] = []
        self._current_schedule: Optional[FaxSchedule] = None
        self._callbacks: Dict[str, List[Callable]] = {
            "recording_started": [],
            "recording_complete": [],
            "decoding_complete": [],
            "error": [],
        }

    def on(self, event: str, callback: Callable) -> None:
        """Register event callback."""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    def _emit(self, event: str, *args, **kwargs) -> None:
        """Emit event to callbacks."""
        for callback in self._callbacks.get(event, []):
            try:
                callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Callback error for {event}: {e}")

    async def start_recording(
        self,
        schedule: Optional[FaxSchedule] = None,
        duration_minutes: int = 12,
        frequency_khz: float = 0,
    ) -> bool:
        """
        Start recording a fax broadcast.

        Args:
            schedule: Optional schedule entry for this recording
            duration_minutes: Recording duration
            frequency_khz: Frequency to record (0 = current tuned frequency)

        Returns:
            True if recording started successfully
        """
        if self._recording_task and not self._recording_task.done():
            logger.warning("Recording already in progress")
            return False

        self._current_schedule = schedule

        if await self.recorder.start_recording():
            self._emit("recording_started", schedule)

            # Schedule end of recording
            self._recording_task = asyncio.create_task(
                self._recording_timer(duration_minutes)
            )

            logger.info(f"Started fax recording for {duration_minutes} minutes")
            return True

        return False

    async def _recording_timer(self, duration_minutes: int) -> None:
        """Timer for automatic recording stop."""
        await asyncio.sleep(duration_minutes * 60)
        await self.stop_recording()

    async def stop_recording(self) -> Optional[ReceivedFax]:
        """
        Stop recording and decode the fax.

        Returns:
            ReceivedFax object if successful
        """
        audio_data = await self.recorder.stop_recording()

        if not audio_data:
            logger.warning("No audio data recorded")
            return None

        self._emit("recording_complete", len(audio_data))

        # Generate fax ID
        fax_id = hashlib.sha256(
            f"{datetime.utcnow().isoformat()}{len(audio_data)}".encode()
        ).hexdigest()[:16]

        # Save audio
        audio_path = self.storage_path / "audio" / f"{fax_id}.wav"
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        self.recorder.save_wav(audio_data, audio_path)

        # Decode
        mode = self._current_schedule.mode if self._current_schedule else FaxMode.IOC_576
        decoder = FaxDecoder(self.sample_rate, mode)
        lines = decoder.decode_audio(audio_data)

        if not lines:
            logger.warning("Failed to decode fax")
            return None

        # Create image
        image_path = self.processor.create_image(lines, fax_id)

        if not image_path:
            logger.warning("Failed to create fax image")
            return None

        # Create thumbnail
        thumb_path = self.processor.create_thumbnail(image_path)

        # Calculate quality
        quality = self.processor.calculate_quality_score(lines)

        # Create record
        fax = ReceivedFax(
            fax_id=fax_id,
            schedule=self._current_schedule,
            received_at=datetime.utcnow(),
            frequency_khz=self._current_schedule.frequency_khz if self._current_schedule else 0,
            mode=mode,
            image_path=image_path,
            audio_path=audio_path,
            thumbnail_path=thumb_path,
            width=len(lines[0]) if lines else 0,
            height=len(lines),
            quality_score=quality,
        )

        # Archive
        self.archive.add_fax(fax)

        self._emit("decoding_complete", fax)
        self._current_schedule = None

        logger.info(f"Decoded fax {fax_id} with quality {quality:.2f}")
        return fax

    def schedule_recording(
        self,
        schedule: FaxSchedule,
    ) -> None:
        """Schedule automatic recording for a fax broadcast."""
        self._scheduled_recordings.append({
            "schedule": schedule,
            "next_time": self._get_next_broadcast_time(schedule),
        })

    def _get_next_broadcast_time(self, schedule: FaxSchedule) -> datetime:
        """Calculate next broadcast time for schedule."""
        now = datetime.utcnow()
        broadcast_time = datetime.combine(now.date(), schedule.time_utc)

        if broadcast_time <= now:
            broadcast_time += timedelta(days=1)

        # Find next valid day
        while broadcast_time.weekday() not in schedule.days:
            broadcast_time += timedelta(days=1)

        return broadcast_time

    async def run_scheduler(self) -> None:
        """
        Run the automatic recording scheduler.

        This should be run as a background task.
        """
        logger.info("Starting fax recording scheduler")

        while True:
            try:
                now = datetime.utcnow()

                # Check for upcoming recordings
                for rec in self._scheduled_recordings:
                    schedule = rec["schedule"]
                    next_time = rec["next_time"]

                    # Start recording 30 seconds before scheduled time
                    if (next_time - now).total_seconds() < 30:
                        await self.start_recording(
                            schedule=schedule,
                            duration_minutes=schedule.duration_minutes,
                            frequency_khz=schedule.frequency_khz,
                        )
                        # Update next time
                        rec["next_time"] = self._get_next_broadcast_time(schedule)

                await asyncio.sleep(10)  # Check every 10 seconds

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                await asyncio.sleep(60)

    def get_upcoming_schedules(
        self,
        within_hours: int = 24,
        region: Optional[str] = None,
    ) -> List[Tuple[FaxSchedule, datetime]]:
        """Get upcoming fax broadcasts."""
        return self.schedule_db.get_upcoming(within_hours, region)

    def get_recent_faxes(self, count: int = 20) -> List[ReceivedFax]:
        """Get recently received faxes."""
        return self.archive.get_recent(count)

    def get_fax_by_id(self, fax_id: str) -> Optional[ReceivedFax]:
        """Get fax by ID."""
        return self.archive.get_fax(fax_id)

    async def get_status(self) -> Dict[str, Any]:
        """Get decoder status."""
        return {
            "recording": self._recording_task is not None and not self._recording_task.done(),
            "current_schedule": self._current_schedule.to_dict() if self._current_schedule else None,
            "scheduled_recordings": len(self._scheduled_recordings),
            "archived_faxes": len(self.archive._index),
            "regions": self.schedule_db.get_all_regions(),
        }

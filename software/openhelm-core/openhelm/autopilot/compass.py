"""
Compass and Heading Management for Autopilot

Handles heading sources, calibration, and deviation correction.
"""

import asyncio
import logging
import math
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Callable
import json

logger = logging.getLogger(__name__)


class HeadingSource(Enum):
    """Available heading sources"""
    INTERNAL_COMPASS = "internal"       # IMU on Marine HAT
    NMEA_HDG = "nmea_hdg"              # NMEA 0183 heading
    NMEA2000_HDG = "n2k_hdg"           # NMEA 2000 heading
    GPS_COG = "gps_cog"                # GPS course over ground
    FLUXGATE = "fluxgate"              # External fluxgate
    COMBINED = "combined"              # Fused from multiple sources


@dataclass
class HeadingReading:
    """Single heading reading"""
    heading: float          # Magnetic heading (degrees)
    source: HeadingSource
    timestamp: float        # Unix timestamp
    quality: float = 1.0    # 0-1 quality indicator
    variation: float = 0.0  # Magnetic variation (positive = East)
    deviation: float = 0.0  # Compass deviation at this heading

    @property
    def true_heading(self) -> float:
        """Calculate true heading from magnetic"""
        return (self.heading + self.variation) % 360


@dataclass
class DeviationTable:
    """Compass deviation correction table"""
    points: Dict[int, float] = field(default_factory=dict)  # heading -> deviation

    def get_deviation(self, heading: float) -> float:
        """Interpolate deviation for given heading"""
        if not self.points:
            return 0.0

        # Find surrounding points
        headings = sorted(self.points.keys())

        # Handle wraparound
        h = int(heading) % 360

        # Find lower and upper bounds
        lower = max([x for x in headings if x <= h], default=headings[-1] - 360)
        upper = min([x for x in headings if x > h], default=headings[0] + 360)

        # Get deviation values
        d_lower = self.points.get(lower % 360, self.points[headings[0]])
        d_upper = self.points.get(upper % 360, self.points[headings[-1]])

        # Interpolate
        if upper == lower:
            return d_lower

        t = (h - lower) / (upper - lower)
        return d_lower + t * (d_upper - d_lower)

    def to_json(self) -> str:
        """Serialize to JSON"""
        return json.dumps({"points": {str(k): v for k, v in self.points.items()}})

    @classmethod
    def from_json(cls, data: str) -> 'DeviationTable':
        """Deserialize from JSON"""
        obj = json.loads(data)
        return cls(points={int(k): v for k, v in obj.get("points", {}).items()})


class CompassCalibration:
    """
    Compass calibration and deviation management.

    Performs swing calibration and manages deviation curves.

    Usage:
        cal = CompassCalibration()

        # Start calibration (slowly rotate boat through all headings)
        await cal.start_calibration()

        # Record readings at known headings
        cal.record_calibration_point(known_heading=90, compass_reading=87)

        # Complete and compute deviation
        await cal.finish_calibration()
    """

    def __init__(self):
        self.deviation_table = DeviationTable()
        self._calibrating = False
        self._cal_points: List[tuple] = []  # (known, observed)
        self._heading_sources: Dict[HeadingSource, Callable[[], float]] = {}
        self._current_source = HeadingSource.INTERNAL_COMPASS
        self._variation = 0.0  # Local magnetic variation

        # Heading fusion weights
        self._source_weights = {
            HeadingSource.INTERNAL_COMPASS: 0.3,
            HeadingSource.NMEA_HDG: 0.4,
            HeadingSource.NMEA2000_HDG: 0.5,
            HeadingSource.GPS_COG: 0.2,  # Only useful when moving
            HeadingSource.FLUXGATE: 0.6,
        }

    def register_source(self, source: HeadingSource, callback: Callable[[], float]):
        """Register a heading source"""
        self._heading_sources[source] = callback

    def set_variation(self, variation: float):
        """Set local magnetic variation (positive = East)"""
        self._variation = variation

    def set_primary_source(self, source: HeadingSource):
        """Set primary heading source"""
        self._current_source = source

    def get_heading(self) -> Optional[HeadingReading]:
        """Get current heading from primary source"""
        if self._current_source == HeadingSource.COMBINED:
            return self._get_fused_heading()

        callback = self._heading_sources.get(self._current_source)
        if not callback:
            return None

        try:
            raw_heading = callback()
            deviation = self.deviation_table.get_deviation(raw_heading)
            corrected = (raw_heading - deviation) % 360

            return HeadingReading(
                heading=corrected,
                source=self._current_source,
                timestamp=asyncio.get_event_loop().time(),
                quality=1.0,
                variation=self._variation,
                deviation=deviation
            )
        except Exception as e:
            logger.error(f"Failed to get heading: {e}")
            return None

    def _get_fused_heading(self) -> Optional[HeadingReading]:
        """Fuse multiple heading sources"""
        readings = []
        weights = []

        for source, callback in self._heading_sources.items():
            try:
                heading = callback()
                weight = self._source_weights.get(source, 0.1)
                readings.append(heading)
                weights.append(weight)
            except Exception:
                pass

        if not readings:
            return None

        # Circular mean for heading
        sin_sum = sum(w * math.sin(math.radians(h)) for h, w in zip(readings, weights))
        cos_sum = sum(w * math.cos(math.radians(h)) for h, w in zip(readings, weights))

        fused = math.degrees(math.atan2(sin_sum, cos_sum)) % 360

        return HeadingReading(
            heading=fused,
            source=HeadingSource.COMBINED,
            timestamp=asyncio.get_event_loop().time(),
            quality=0.9,
            variation=self._variation
        )

    async def start_calibration(self):
        """Start compass swing calibration"""
        self._calibrating = True
        self._cal_points = []
        logger.info("Compass calibration started - rotate boat slowly through all headings")

    def record_calibration_point(self, known_heading: float, compass_reading: Optional[float] = None):
        """
        Record a calibration point.

        Args:
            known_heading: True/known heading (from GPS COG, landmarks, etc.)
            compass_reading: Compass reading (or None to read current)
        """
        if not self._calibrating:
            logger.warning("Not in calibration mode")
            return

        if compass_reading is None:
            callback = self._heading_sources.get(HeadingSource.INTERNAL_COMPASS)
            if callback:
                compass_reading = callback()
            else:
                logger.error("No compass source available")
                return

        self._cal_points.append((known_heading, compass_reading))
        deviation = compass_reading - known_heading
        logger.info(f"Cal point: known={known_heading:.1f}, compass={compass_reading:.1f}, deviation={deviation:.1f}")

    async def finish_calibration(self) -> bool:
        """Finish calibration and compute deviation table"""
        if not self._calibrating:
            return False

        if len(self._cal_points) < 4:
            logger.error("Need at least 4 calibration points")
            return False

        # Build deviation table
        self.deviation_table = DeviationTable()

        for known, observed in self._cal_points:
            # Deviation = observed - known (how much compass is off)
            deviation = observed - known

            # Normalize
            while deviation > 180:
                deviation -= 360
            while deviation < -180:
                deviation += 360

            # Store at 10-degree intervals
            bucket = int(round(known / 10) * 10) % 360
            self.deviation_table.points[bucket] = deviation

        # Interpolate missing points
        self._interpolate_deviation_table()

        self._calibrating = False
        logger.info(f"Calibration complete with {len(self.deviation_table.points)} points")

        return True

    def _interpolate_deviation_table(self):
        """Fill in missing deviation table points"""
        if not self.deviation_table.points:
            return

        existing = sorted(self.deviation_table.points.keys())

        for heading in range(0, 360, 10):
            if heading not in self.deviation_table.points:
                # Interpolate from nearest points
                self.deviation_table.points[heading] = \
                    self.deviation_table.get_deviation(heading)

    def load_deviation_table(self, data: str):
        """Load deviation table from JSON"""
        self.deviation_table = DeviationTable.from_json(data)

    def save_deviation_table(self) -> str:
        """Save deviation table to JSON"""
        return self.deviation_table.to_json()

    def get_deviation_at(self, heading: float) -> float:
        """Get deviation for a specific heading"""
        return self.deviation_table.get_deviation(heading)

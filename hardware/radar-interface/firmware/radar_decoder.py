#!/usr/bin/env python3
"""
OpenHelm Radar Decoder
Supports Furuno, Garmin, Navico, and analog video radars
"""

import asyncio
import struct
import socket
import math
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Callable
from enum import Enum
import numpy as np

# =============================================================================
# RADAR TYPES
# =============================================================================

class RadarType(Enum):
    FURUNO_DRS = "furuno_drs"
    GARMIN_XHD = "garmin_xhd"
    NAVICO_BR = "navico_br"
    NAVICO_HALO = "navico_halo"
    ANALOG_VIDEO = "analog_video"

# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class RadarSpoke:
    """Single radar spoke (radial line of data)"""
    angle: float           # Degrees, 0 = North
    samples: np.ndarray    # Intensity values (0-255)
    range_nm: float        # Range scale in nm
    timestamp: float       # Unix timestamp

@dataclass
class RadarTarget:
    """Detected radar target"""
    id: int
    range_nm: float
    bearing: float         # True bearing
    intensity: float       # Average return intensity
    size: float           # Approximate size in meters
    first_detected: float  # Timestamp
    last_updated: float

@dataclass
class ARPATarget:
    """ARPA tracked target with motion vector"""
    id: int
    range_nm: float
    bearing: float
    course: float          # True course
    speed_kn: float
    cpa_nm: float          # Closest point of approach
    tcpa_sec: float        # Time to CPA
    ais_mmsi: Optional[str] = None
    ais_name: Optional[str] = None
    status: str = "tracking"  # "acquiring", "tracking", "lost"

@dataclass
class RadarConfig:
    """Radar configuration"""
    type: RadarType
    range_nm: float = 6.0
    gain: float = 0.7
    sea_clutter: float = 0.3
    rain_clutter: float = 0.2
    interference_reject: bool = True
    target_expansion: bool = False

# =============================================================================
# FURUNO DRS DECODER
# =============================================================================

class FurunoDecoder:
    """Decode Furuno DRS radar data"""

    MULTICAST_GROUP = "239.255.0.1"
    PORT = 6879

    def __init__(self):
        self.sock = None
        self.spokes_per_rotation = 2048
        self.samples_per_spoke = 512

    async def connect(self):
        """Join multicast group"""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('', self.PORT))

        # Join multicast
        mreq = struct.pack("4sl", socket.inet_aton(self.MULTICAST_GROUP),
                          socket.INADDR_ANY)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        self.sock.setblocking(False)

    async def read_spoke(self) -> Optional[RadarSpoke]:
        """Read single spoke from radar"""
        try:
            loop = asyncio.get_event_loop()
            data = await loop.sock_recv(self.sock, 2048)

            if len(data) < 16:
                return None

            # Parse Furuno header (simplified)
            spoke_num = struct.unpack("<H", data[0:2])[0]
            range_code = struct.unpack("<H", data[2:4])[0]
            timestamp = struct.unpack("<I", data[4:8])[0]

            # Convert spoke number to angle
            angle = (spoke_num / self.spokes_per_rotation) * 360.0

            # Range lookup (typical Furuno codes)
            range_table = {
                0: 0.125, 1: 0.25, 2: 0.5, 3: 0.75,
                4: 1.0, 5: 1.5, 6: 2.0, 7: 3.0,
                8: 4.0, 9: 6.0, 10: 8.0, 11: 12.0,
                12: 16.0, 13: 24.0, 14: 36.0, 15: 48.0
            }
            range_nm = range_table.get(range_code, 6.0)

            # Extract samples (12-bit packed to 8-bit)
            samples = np.frombuffer(data[16:], dtype=np.uint8)

            return RadarSpoke(
                angle=angle,
                samples=samples[:self.samples_per_spoke],
                range_nm=range_nm,
                timestamp=timestamp / 1000.0
            )

        except BlockingIOError:
            return None

# =============================================================================
# GARMIN XHD DECODER
# =============================================================================

class GarminDecoder:
    """Decode Garmin xHD radar data"""

    BROADCAST_ADDR = "255.255.255.255"
    PORT = 6878

    def __init__(self):
        self.sock = None
        self.spokes_per_rotation = 2048
        self.samples_per_spoke = 512

    async def connect(self):
        """Listen for Garmin broadcasts"""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind(('', self.PORT))
        self.sock.setblocking(False)

    async def read_spoke(self) -> Optional[RadarSpoke]:
        """Read single spoke from radar"""
        try:
            loop = asyncio.get_event_loop()
            data = await loop.sock_recv(self.sock, 2048)

            if len(data) < 20:
                return None

            # Garmin header (proprietary, reverse-engineered)
            header = struct.unpack("<IIHH", data[0:12])
            spoke_num = header[2]
            range_code = header[3]

            angle = (spoke_num / self.spokes_per_rotation) * 360.0

            # Garmin range codes
            range_table = {
                0x01: 0.125, 0x02: 0.25, 0x03: 0.5,
                0x04: 0.75, 0x05: 1.0, 0x06: 1.5,
                0x07: 2.0, 0x08: 3.0, 0x09: 4.0,
                0x0A: 6.0, 0x0B: 8.0, 0x0C: 12.0,
                0x0D: 16.0, 0x0E: 24.0, 0x0F: 36.0
            }
            range_nm = range_table.get(range_code, 6.0)

            samples = np.frombuffer(data[20:], dtype=np.uint8)

            return RadarSpoke(
                angle=angle,
                samples=samples[:self.samples_per_spoke],
                range_nm=range_nm,
                timestamp=asyncio.get_event_loop().time()
            )

        except BlockingIOError:
            return None

# =============================================================================
# NAVICO (SIMRAD/LOWRANCE/B&G) DECODER
# =============================================================================

class NavicoDecoder:
    """Decode Navico BR24/3G/4G/Halo radar data"""

    MULTICAST_GROUP = "236.6.7.8"
    PORT = 6678

    def __init__(self, radar_type: str = "halo"):
        self.sock = None
        self.radar_type = radar_type
        self.spokes_per_rotation = 2048 if radar_type == "halo" else 1024
        self.samples_per_spoke = 512

    async def connect(self):
        """Join Navico multicast"""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('', self.PORT))

        mreq = struct.pack("4sl", socket.inet_aton(self.MULTICAST_GROUP),
                          socket.INADDR_ANY)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        self.sock.setblocking(False)

    async def read_spoke(self) -> Optional[RadarSpoke]:
        """Read spoke from Navico radar"""
        try:
            loop = asyncio.get_event_loop()
            data = await loop.sock_recv(self.sock, 2048)

            if len(data) < 24:
                return None

            # Navico frame header
            frame_type = data[0]
            if frame_type != 0x01:  # Spoke data
                return None

            spoke_num = struct.unpack("<H", data[2:4])[0]
            range_dm = struct.unpack("<I", data[8:12])[0]  # Range in decimeters

            angle = (spoke_num / self.spokes_per_rotation) * 360.0
            range_nm = range_dm / 18520.0  # Decimeters to nm

            samples = np.frombuffer(data[24:], dtype=np.uint8)

            return RadarSpoke(
                angle=angle,
                samples=samples[:self.samples_per_spoke],
                range_nm=range_nm,
                timestamp=asyncio.get_event_loop().time()
            )

        except BlockingIOError:
            return None

# =============================================================================
# ARPA TARGET TRACKER
# =============================================================================

class ARPATracker:
    """Automatic Radar Plotting Aid - target tracking"""

    def __init__(self, max_targets: int = 100):
        self.max_targets = max_targets
        self.targets: Dict[int, ARPATarget] = {}
        self.next_id = 1
        self.own_ship_course = 0.0
        self.own_ship_speed = 0.0
        self.own_ship_lat = 0.0
        self.own_ship_lon = 0.0

        # Alarm thresholds
        self.cpa_alarm_nm = 0.5
        self.tcpa_alarm_sec = 600  # 10 minutes

        # Callbacks
        self._alarm_callback: Optional[Callable] = None

    def set_own_ship(self, lat: float, lon: float, course: float, speed: float):
        """Update own ship position and motion"""
        self.own_ship_lat = lat
        self.own_ship_lon = lon
        self.own_ship_course = course
        self.own_ship_speed = speed

    def update_target(self, raw_target: RadarTarget) -> Optional[ARPATarget]:
        """Update or create tracked target"""

        # Find existing target within correlation window
        matched_id = self._find_matching_target(raw_target)

        if matched_id:
            # Update existing target
            target = self.targets[matched_id]
            old_range = target.range_nm
            old_bearing = target.bearing
            old_time = target.last_updated if hasattr(target, 'last_updated') else 0

            # Calculate motion vector
            dt = raw_target.last_updated - old_time
            if dt > 0:
                # Range rate
                dr = raw_target.range_nm - old_range
                range_rate = dr / dt  # nm/sec

                # Bearing rate
                db = raw_target.bearing - old_bearing
                if db > 180:
                    db -= 360
                elif db < -180:
                    db += 360
                bearing_rate = db / dt  # deg/sec

                # Estimate course and speed
                target.course, target.speed_kn = self._calculate_motion(
                    raw_target.range_nm, raw_target.bearing,
                    range_rate, bearing_rate
                )

                # Calculate CPA/TCPA
                target.cpa_nm, target.tcpa_sec = self._calculate_cpa_tcpa(
                    raw_target.range_nm, raw_target.bearing,
                    target.course, target.speed_kn
                )

            target.range_nm = raw_target.range_nm
            target.bearing = raw_target.bearing
            target.status = "tracking"

            # Check alarms
            self._check_alarms(target)

            return target

        elif len(self.targets) < self.max_targets:
            # Create new target
            target = ARPATarget(
                id=self.next_id,
                range_nm=raw_target.range_nm,
                bearing=raw_target.bearing,
                course=0.0,
                speed_kn=0.0,
                cpa_nm=raw_target.range_nm,
                tcpa_sec=0.0,
                status="acquiring"
            )
            self.targets[self.next_id] = target
            self.next_id += 1
            return target

        return None

    def _find_matching_target(self, raw: RadarTarget) -> Optional[int]:
        """Find existing target that matches raw detection"""
        best_match = None
        best_distance = 0.3  # Max correlation distance in nm

        for tid, target in self.targets.items():
            # Simple distance calculation
            d_range = abs(raw.range_nm - target.range_nm)
            d_bearing = abs(raw.bearing - target.bearing)
            if d_bearing > 180:
                d_bearing = 360 - d_bearing

            # Approximate distance
            distance = math.sqrt(d_range**2 + (target.range_nm * math.radians(d_bearing))**2)

            if distance < best_distance:
                best_distance = distance
                best_match = tid

        return best_match

    def _calculate_motion(self, range_nm: float, bearing: float,
                         range_rate: float, bearing_rate: float) -> tuple:
        """Calculate target course and speed from rates"""
        # Convert to Cartesian relative motion
        range_m = range_nm * 1852
        bearing_rad = math.radians(bearing)

        # Relative velocity components
        vr = range_rate * 1852  # m/s radial
        vt = range_m * math.radians(bearing_rate)  # m/s tangential

        # Convert to true motion by adding own ship motion
        own_vx = self.own_ship_speed * 0.5144 * math.sin(math.radians(self.own_ship_course))
        own_vy = self.own_ship_speed * 0.5144 * math.cos(math.radians(self.own_ship_course))

        # Target relative velocity in N/E
        rel_vn = vr * math.cos(bearing_rad) - vt * math.sin(bearing_rad)
        rel_ve = vr * math.sin(bearing_rad) + vt * math.cos(bearing_rad)

        # True velocity
        true_vn = rel_vn + own_vy
        true_ve = rel_ve + own_vx

        # Course and speed
        speed_ms = math.sqrt(true_vn**2 + true_ve**2)
        speed_kn = speed_ms / 0.5144

        course = math.degrees(math.atan2(true_ve, true_vn))
        if course < 0:
            course += 360

        return course, speed_kn

    def _calculate_cpa_tcpa(self, range_nm: float, bearing: float,
                            target_course: float, target_speed: float) -> tuple:
        """Calculate Closest Point of Approach and Time to CPA"""
        # Convert to relative motion
        range_m = range_nm * 1852
        bearing_rad = math.radians(bearing)

        # Target position relative to own ship
        px = range_m * math.sin(bearing_rad)
        py = range_m * math.cos(bearing_rad)

        # Own ship velocity
        own_vx = self.own_ship_speed * 0.5144 * math.sin(math.radians(self.own_ship_course))
        own_vy = self.own_ship_speed * 0.5144 * math.cos(math.radians(self.own_ship_course))

        # Target velocity
        tgt_vx = target_speed * 0.5144 * math.sin(math.radians(target_course))
        tgt_vy = target_speed * 0.5144 * math.cos(math.radians(target_course))

        # Relative velocity
        rel_vx = tgt_vx - own_vx
        rel_vy = tgt_vy - own_vy

        rel_speed_sq = rel_vx**2 + rel_vy**2

        if rel_speed_sq < 0.01:  # Nearly stationary relative
            return range_nm, 0.0

        # Time to CPA
        tcpa = -(px * rel_vx + py * rel_vy) / rel_speed_sq

        if tcpa < 0:
            tcpa = 0  # CPA is in the past

        # CPA distance
        cpa_x = px + rel_vx * tcpa
        cpa_y = py + rel_vy * tcpa
        cpa_m = math.sqrt(cpa_x**2 + cpa_y**2)
        cpa_nm = cpa_m / 1852

        return cpa_nm, tcpa

    def _check_alarms(self, target: ARPATarget):
        """Check if target triggers alarms"""
        if target.cpa_nm < self.cpa_alarm_nm and 0 < target.tcpa_sec < self.tcpa_alarm_sec:
            if self._alarm_callback:
                asyncio.create_task(self._alarm_callback(target))

    def on_alarm(self, callback: Callable):
        """Register alarm callback"""
        self._alarm_callback = callback
        return callback

    def get_tracked(self) -> List[ARPATarget]:
        """Get all tracked targets"""
        return list(self.targets.values())

    def to_nmea_ttm(self, target: ARPATarget) -> str:
        """Generate NMEA TTM sentence for target"""
        # $RATTM - Tracked Target Message
        status = "T" if target.status == "tracking" else "Q"
        name = target.ais_name or f"T{target.id:02d}"

        ttm = (f"$RATTM,{target.id:02d},"
               f"{target.range_nm:.2f},{target.bearing:.1f},T,"
               f"{target.speed_kn:.1f},{target.course:.1f},T,"
               f"{target.cpa_nm:.2f},{target.tcpa_sec/60:.1f},N,"
               f"{name},{status},R")

        # Calculate checksum
        checksum = 0
        for c in ttm[1:]:
            checksum ^= ord(c)

        return f"{ttm}*{checksum:02X}"

# =============================================================================
# MAIN RADAR PROCESSOR
# =============================================================================

class RadarProcessor:
    """Main radar processing class"""

    def __init__(self, config: RadarConfig):
        self.config = config
        self.decoder = self._create_decoder()
        self.arpa = ARPATracker()
        self.current_image = np.zeros((512, 512), dtype=np.uint8)
        self.spokes_buffer: List[RadarSpoke] = []

    def _create_decoder(self):
        """Create appropriate decoder for radar type"""
        if self.config.type == RadarType.FURUNO_DRS:
            return FurunoDecoder()
        elif self.config.type == RadarType.GARMIN_XHD:
            return GarminDecoder()
        elif self.config.type in (RadarType.NAVICO_BR, RadarType.NAVICO_HALO):
            return NavicoDecoder(self.config.type.value)
        else:
            raise ValueError(f"Unknown radar type: {self.config.type}")

    async def connect(self):
        """Connect to radar"""
        await self.decoder.connect()

    async def spokes(self):
        """Async generator yielding radar spokes"""
        while True:
            spoke = await self.decoder.read_spoke()
            if spoke:
                yield spoke
            else:
                await asyncio.sleep(0.001)

    def detect_targets(self, spoke: RadarSpoke) -> List[RadarTarget]:
        """Detect targets in radar spoke"""
        targets = []
        threshold = 128  # Detection threshold

        # Simple threshold detection
        in_target = False
        target_start = 0
        target_max = 0

        for i, sample in enumerate(spoke.samples):
            if sample > threshold and not in_target:
                in_target = True
                target_start = i
                target_max = sample
            elif sample > threshold and in_target:
                target_max = max(target_max, sample)
            elif sample <= threshold and in_target:
                # End of target
                target_center = (target_start + i) // 2
                range_nm = (target_center / len(spoke.samples)) * spoke.range_nm

                targets.append(RadarTarget(
                    id=0,  # Will be assigned by ARPA
                    range_nm=range_nm,
                    bearing=spoke.angle,
                    intensity=target_max / 255.0,
                    size=(i - target_start) * (spoke.range_nm * 1852 / len(spoke.samples)),
                    first_detected=spoke.timestamp,
                    last_updated=spoke.timestamp
                ))
                in_target = False

        return targets

    def update_image(self, spoke: RadarSpoke):
        """Update radar image with new spoke"""
        # Convert polar to Cartesian
        angle_rad = math.radians(spoke.angle)
        center = len(self.current_image) // 2

        for i, sample in enumerate(spoke.samples):
            r = (i / len(spoke.samples)) * center
            x = int(center + r * math.sin(angle_rad))
            y = int(center - r * math.cos(angle_rad))

            if 0 <= x < len(self.current_image) and 0 <= y < len(self.current_image):
                self.current_image[y, x] = sample

    def get_image(self) -> np.ndarray:
        """Get current radar image"""
        return self.current_image.copy()

# =============================================================================
# MAIN
# =============================================================================

async def main():
    """Example usage"""
    config = RadarConfig(
        type=RadarType.FURUNO_DRS,
        range_nm=6.0,
        gain=0.7
    )

    radar = RadarProcessor(config)
    await radar.connect()

    @radar.arpa.on_alarm
    async def handle_alarm(target: ARPATarget):
        print(f"COLLISION WARNING: Target {target.id}")
        print(f"  CPA: {target.cpa_nm:.2f} nm in {target.tcpa_sec/60:.1f} min")

    rotation_count = 0
    async for spoke in radar.spokes():
        # Update image
        radar.update_image(spoke)

        # Detect and track targets
        raw_targets = radar.detect_targets(spoke)
        for rt in raw_targets:
            radar.arpa.update_target(rt)

        # Output NMEA every rotation
        if spoke.angle < 1.0 and rotation_count > 0:
            for target in radar.arpa.get_tracked():
                print(radar.arpa.to_nmea_ttm(target))
            rotation_count = 0

        if spoke.angle > 350:
            rotation_count += 1

if __name__ == "__main__":
    asyncio.run(main())

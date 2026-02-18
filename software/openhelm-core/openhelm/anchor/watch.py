"""
Core Anchor Watch System for OpenHelm.

Monitors GPS position against a defined boundary and detects anchor drag
using position history and optional accelerometer/IMU data.

Features:
- Circular or polygon boundary support
- Multi-level alarms (warning, alert, emergency)
- Drag detection using position drift analysis
- Snubber load estimation
- MQTT integration for status updates and alarms
- Audio alarm output
"""

import json
import logging
import math
import threading
import time
import subprocess
from collections import deque
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Earth radius in meters for distance calculations
EARTH_RADIUS_M = 6371000


class BoundaryType(Enum):
    """Type of anchor watch boundary."""
    CIRCLE = "circle"
    POLYGON = "polygon"


class AnchorAlarmLevel(Enum):
    """Alarm severity levels."""
    NONE = "none"
    WARNING = "warning"      # Approaching boundary
    ALERT = "alert"          # At boundary / possible drag
    EMERGENCY = "emergency"  # Outside boundary / confirmed drag


class AnchorStatus(Enum):
    """Current anchor watch status."""
    INACTIVE = "inactive"
    SETTING = "setting"      # Anchor being set, watching for hold
    WATCHING = "watching"    # Normal anchor watch active
    DRAGGING = "dragging"    # Drag detected
    ALARM = "alarm"          # Boundary violation


@dataclass
class Position:
    """GPS position with timestamp."""
    latitude: float
    longitude: float
    timestamp: float = field(default_factory=time.time)
    accuracy: Optional[float] = None  # meters

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IMUData:
    """Accelerometer/IMU reading for drag detection."""
    accel_x: float
    accel_y: float
    accel_z: float
    timestamp: float = field(default_factory=time.time)
    # Optional gyroscope data
    gyro_x: Optional[float] = None
    gyro_y: Optional[float] = None
    gyro_z: Optional[float] = None


@dataclass
class AnchorWatchConfig:
    """Configuration for anchor watch."""
    # Boundary settings
    anchor_position: Optional[Position] = None
    boundary_type: BoundaryType = BoundaryType.CIRCLE
    radius_meters: float = 50.0  # For circle boundary
    polygon_points: List[Tuple[float, float]] = field(default_factory=list)

    # Alarm thresholds
    warning_distance_meters: float = 10.0  # Distance from boundary to warn
    drag_detection_enabled: bool = True
    drag_threshold_meters: float = 5.0  # Movement in short period
    drag_time_window_seconds: float = 60.0

    # Scope calculation inputs
    depth_meters: float = 0.0
    tide_range_meters: float = 0.0
    freeboard_meters: float = 1.0  # Height of bow roller above water

    # Snubber estimation
    snubber_length_meters: float = 0.0
    chain_weight_kg_per_meter: float = 2.5  # 10mm chain approx

    # Alarm settings
    alarm_sound_enabled: bool = True
    alarm_sound_file: str = "/usr/share/sounds/openhelm/anchor_alarm.wav"
    alarm_repeat_interval_seconds: float = 30.0
    push_notifications_enabled: bool = True

    # MQTT settings
    mqtt_topic_prefix: str = "openhelm/anchor"
    status_publish_interval_seconds: float = 5.0

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['boundary_type'] = self.boundary_type.value
        if self.anchor_position:
            data['anchor_position'] = self.anchor_position.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnchorWatchConfig":
        if 'boundary_type' in data:
            data['boundary_type'] = BoundaryType(data['boundary_type'])
        if 'anchor_position' in data and data['anchor_position']:
            data['anchor_position'] = Position(**data['anchor_position'])
        return cls(**data)


@dataclass
class AnchorWatchState:
    """Current state of anchor watch."""
    status: AnchorStatus = AnchorStatus.INACTIVE
    alarm_level: AnchorAlarmLevel = AnchorAlarmLevel.NONE
    current_position: Optional[Position] = None
    distance_from_anchor: float = 0.0
    distance_to_boundary: float = 0.0
    bearing_to_anchor: float = 0.0
    drift_rate_mps: float = 0.0  # meters per second
    estimated_snubber_load_kg: float = 0.0
    scope_ratio: float = 0.0
    message: str = ""
    last_update: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['status'] = self.status.value
        data['alarm_level'] = self.alarm_level.value
        if self.current_position:
            data['current_position'] = self.current_position.to_dict()
        return data


class AnchorWatch:
    """
    Main anchor watch controller.

    Monitors GPS position against a defined boundary and triggers alarms
    when the vessel drifts too far from the anchor position.
    """

    def __init__(
        self,
        config: Optional[AnchorWatchConfig] = None,
        mqtt_client: Optional[Any] = None,
    ):
        """
        Initialize anchor watch.

        Args:
            config: Anchor watch configuration
            mqtt_client: Optional MQTT client for publishing status
        """
        self.config = config or AnchorWatchConfig()
        self.mqtt_client = mqtt_client

        self._state = AnchorWatchState()
        self._position_history: Deque[Position] = deque(maxlen=1000)
        self._imu_history: Deque[IMUData] = deque(maxlen=100)

        self._running = False
        self._lock = threading.Lock()
        self._alarm_thread: Optional[threading.Thread] = None
        self._status_thread: Optional[threading.Thread] = None

        self._alarm_callbacks: List[Callable[[AnchorAlarmLevel, str], None]] = []
        self._last_alarm_time: float = 0
        self._alarm_playing = False

    @property
    def state(self) -> AnchorWatchState:
        """Get current anchor watch state."""
        with self._lock:
            return self._state

    @property
    def is_active(self) -> bool:
        """Check if anchor watch is actively monitoring."""
        return self._state.status in (AnchorStatus.WATCHING, AnchorStatus.SETTING)

    def register_alarm_callback(
        self,
        callback: Callable[[AnchorAlarmLevel, str], None]
    ) -> None:
        """Register a callback for alarm events."""
        self._alarm_callbacks.append(callback)

    def start(
        self,
        anchor_position: Optional[Position] = None,
        radius_meters: Optional[float] = None,
    ) -> bool:
        """
        Start anchor watch.

        Args:
            anchor_position: Position where anchor was dropped
            radius_meters: Watch radius (optional, uses config if not provided)

        Returns:
            True if started successfully
        """
        if anchor_position:
            self.config.anchor_position = anchor_position

        if radius_meters is not None:
            self.config.radius_meters = radius_meters

        if not self.config.anchor_position:
            logger.error("Cannot start anchor watch without anchor position")
            return False

        with self._lock:
            self._state = AnchorWatchState(
                status=AnchorStatus.SETTING,
                message="Anchor watch starting - monitoring for set"
            )
            self._position_history.clear()
            self._running = True

        # Start status publishing thread
        self._status_thread = threading.Thread(
            target=self._status_publish_loop,
            daemon=True
        )
        self._status_thread.start()

        logger.info(
            f"Anchor watch started at {self.config.anchor_position.latitude:.6f}, "
            f"{self.config.anchor_position.longitude:.6f} with radius {self.config.radius_meters}m"
        )

        self._publish_status()
        return True

    def stop(self) -> None:
        """Stop anchor watch."""
        with self._lock:
            self._running = False
            self._state.status = AnchorStatus.INACTIVE
            self._state.alarm_level = AnchorAlarmLevel.NONE
            self._state.message = "Anchor watch stopped"

        self._stop_alarm_sound()
        self._publish_status()

        logger.info("Anchor watch stopped")

    def confirm_set(self) -> None:
        """Confirm anchor is set and transition to normal watching."""
        with self._lock:
            if self._state.status == AnchorStatus.SETTING:
                self._state.status = AnchorStatus.WATCHING
                self._state.message = "Anchor confirmed set - watching"

        self._publish_status()
        logger.info("Anchor set confirmed")

    def acknowledge_alarm(self) -> None:
        """Acknowledge current alarm (silences sound but keeps watching)."""
        self._stop_alarm_sound()
        with self._lock:
            if self._state.alarm_level != AnchorAlarmLevel.NONE:
                self._state.message = f"Alarm acknowledged - still {self._state.alarm_level.value}"

        logger.info("Alarm acknowledged")

    def update_position(self, position: Position) -> AnchorWatchState:
        """
        Update current position and check boundaries.

        Args:
            position: Current GPS position

        Returns:
            Updated anchor watch state
        """
        if not self._running:
            return self._state

        with self._lock:
            self._position_history.append(position)
            self._state.current_position = position
            self._state.last_update = time.time()

            if self.config.anchor_position:
                # Calculate distance and bearing to anchor
                self._state.distance_from_anchor = self._calculate_distance(
                    self.config.anchor_position,
                    position
                )
                self._state.bearing_to_anchor = self._calculate_bearing(
                    position,
                    self.config.anchor_position
                )

                # Calculate distance to boundary
                if self.config.boundary_type == BoundaryType.CIRCLE:
                    self._state.distance_to_boundary = (
                        self.config.radius_meters - self._state.distance_from_anchor
                    )
                else:
                    self._state.distance_to_boundary = self._distance_to_polygon_boundary(
                        position
                    )

                # Calculate drift rate
                self._state.drift_rate_mps = self._calculate_drift_rate()

                # Calculate scope ratio
                self._state.scope_ratio = self._calculate_scope_ratio()

                # Estimate snubber load
                self._state.estimated_snubber_load_kg = self._estimate_snubber_load()

                # Check alarm conditions
                self._check_alarm_conditions()

        return self._state

    def update_imu(self, imu_data: IMUData) -> None:
        """
        Update IMU data for enhanced drag detection.

        Args:
            imu_data: Accelerometer/gyroscope reading
        """
        with self._lock:
            self._imu_history.append(imu_data)

    def set_depth(self, depth_meters: float) -> None:
        """Update current depth."""
        self.config.depth_meters = depth_meters

    def set_boundary_radius(self, radius_meters: float) -> None:
        """Update watch boundary radius."""
        self.config.radius_meters = radius_meters
        logger.info(f"Boundary radius updated to {radius_meters}m")

    def set_polygon_boundary(self, points: List[Tuple[float, float]]) -> None:
        """
        Set a polygon boundary instead of circle.

        Args:
            points: List of (lat, lon) tuples defining the polygon
        """
        self.config.boundary_type = BoundaryType.POLYGON
        self.config.polygon_points = points
        logger.info(f"Polygon boundary set with {len(points)} points")

    def calculate_recommended_scope(
        self,
        wind_speed_knots: float = 0,
        forecast_wind_knots: float = 0,
    ) -> Dict[str, Any]:
        """
        Calculate recommended scope based on conditions.

        Args:
            wind_speed_knots: Current wind speed
            forecast_wind_knots: Maximum forecast wind

        Returns:
            Scope recommendation with rationale
        """
        depth = self.config.depth_meters
        tide_range = self.config.tide_range_meters
        freeboard = self.config.freeboard_meters

        # Maximum water depth at high tide
        max_depth = depth + tide_range + freeboard

        # Base scope ratios
        if forecast_wind_knots > 30:
            base_scope = 10.0
            condition = "heavy weather"
        elif forecast_wind_knots > 20:
            base_scope = 7.0
            condition = "moderate conditions"
        elif forecast_wind_knots > 10:
            base_scope = 5.0
            condition = "light conditions"
        else:
            base_scope = 4.0
            condition = "calm conditions"

        # Calculate rode length
        rode_length = max_depth * base_scope

        return {
            "scope_ratio": base_scope,
            "rode_length_meters": rode_length,
            "max_depth_meters": max_depth,
            "condition": condition,
            "recommendation": (
                f"Deploy {rode_length:.0f}m of rode for {base_scope}:1 scope "
                f"in {condition}. Based on {depth:.1f}m depth + "
                f"{tide_range:.1f}m tide range + {freeboard:.1f}m freeboard."
            )
        }

    def _calculate_distance(self, pos1: Position, pos2: Position) -> float:
        """Calculate distance between two positions in meters using Haversine."""
        lat1 = math.radians(pos1.latitude)
        lat2 = math.radians(pos2.latitude)
        dlat = math.radians(pos2.latitude - pos1.latitude)
        dlon = math.radians(pos2.longitude - pos1.longitude)

        a = (
            math.sin(dlat / 2) ** 2 +
            math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return EARTH_RADIUS_M * c

    def _calculate_bearing(self, from_pos: Position, to_pos: Position) -> float:
        """Calculate bearing from one position to another in degrees."""
        lat1 = math.radians(from_pos.latitude)
        lat2 = math.radians(to_pos.latitude)
        dlon = math.radians(to_pos.longitude - from_pos.longitude)

        x = math.sin(dlon) * math.cos(lat2)
        y = (
            math.cos(lat1) * math.sin(lat2) -
            math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
        )

        bearing = math.degrees(math.atan2(x, y))
        return (bearing + 360) % 360

    def _distance_to_polygon_boundary(self, position: Position) -> float:
        """Calculate distance from position to polygon boundary."""
        if not self.config.polygon_points:
            return 0.0

        # Simple implementation - distance to nearest edge
        min_distance = float('inf')
        n = len(self.config.polygon_points)

        for i in range(n):
            p1 = Position(
                latitude=self.config.polygon_points[i][0],
                longitude=self.config.polygon_points[i][1]
            )
            p2 = Position(
                latitude=self.config.polygon_points[(i + 1) % n][0],
                longitude=self.config.polygon_points[(i + 1) % n][1]
            )

            # Distance to line segment
            dist = self._point_to_line_distance(position, p1, p2)
            min_distance = min(min_distance, dist)

        # Positive if inside, negative if outside
        if self._point_in_polygon(position):
            return min_distance
        else:
            return -min_distance

    def _point_to_line_distance(
        self,
        point: Position,
        line_start: Position,
        line_end: Position
    ) -> float:
        """Calculate distance from point to line segment."""
        # Simplified calculation
        d1 = self._calculate_distance(point, line_start)
        d2 = self._calculate_distance(point, line_end)
        d3 = self._calculate_distance(line_start, line_end)

        if d3 < 0.001:  # Degenerate line
            return d1

        # Using cross product approximation for short distances
        s = (d1 + d2 + d3) / 2
        area = math.sqrt(max(0, s * (s - d1) * (s - d2) * (s - d3)))
        return (2 * area) / d3

    def _point_in_polygon(self, position: Position) -> bool:
        """Check if position is inside polygon boundary."""
        if not self.config.polygon_points:
            return False

        # Ray casting algorithm
        n = len(self.config.polygon_points)
        inside = False

        x, y = position.longitude, position.latitude

        j = n - 1
        for i in range(n):
            xi, yi = self.config.polygon_points[i][1], self.config.polygon_points[i][0]
            xj, yj = self.config.polygon_points[j][1], self.config.polygon_points[j][0]

            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside

            j = i

        return inside

    def _calculate_drift_rate(self) -> float:
        """Calculate current drift rate in meters per second."""
        if len(self._position_history) < 2:
            return 0.0

        # Use recent positions to calculate drift
        recent = list(self._position_history)[-10:]
        if len(recent) < 2:
            return 0.0

        total_distance = 0.0
        time_span = recent[-1].timestamp - recent[0].timestamp

        if time_span < 1:
            return 0.0

        for i in range(1, len(recent)):
            total_distance += self._calculate_distance(recent[i-1], recent[i])

        return total_distance / time_span

    def _calculate_scope_ratio(self) -> float:
        """Calculate current scope ratio based on position and depth."""
        if self.config.depth_meters <= 0:
            return 0.0

        rode_out = self._state.distance_from_anchor
        total_depth = (
            self.config.depth_meters +
            self.config.tide_range_meters +
            self.config.freeboard_meters
        )

        if total_depth <= 0:
            return 0.0

        return rode_out / total_depth

    def _estimate_snubber_load(self) -> float:
        """Estimate load on snubber based on vessel movement."""
        if self.config.snubber_length_meters <= 0:
            return 0.0

        # Simple estimation based on drift rate and assumed vessel mass
        # This is a rough approximation
        vessel_mass_estimate = 5000  # kg, typical 40ft sailboat
        drift_rate = self._state.drift_rate_mps

        # F = ma approximation (very simplified)
        if drift_rate > 0.1:
            acceleration_estimate = drift_rate / 10  # Very rough
            return vessel_mass_estimate * acceleration_estimate

        return 0.0

    def _check_alarm_conditions(self) -> None:
        """Check for alarm conditions and update state."""
        old_level = self._state.alarm_level

        # Check boundary violation
        if self._state.distance_to_boundary < 0:
            # Outside boundary!
            self._state.status = AnchorStatus.ALARM
            self._state.alarm_level = AnchorAlarmLevel.EMERGENCY
            self._state.message = (
                f"BOUNDARY VIOLATION! {abs(self._state.distance_to_boundary):.1f}m "
                f"outside boundary"
            )
        elif self._state.distance_to_boundary < self.config.warning_distance_meters:
            # Approaching boundary
            self._state.alarm_level = AnchorAlarmLevel.WARNING
            self._state.message = (
                f"Approaching boundary - {self._state.distance_to_boundary:.1f}m "
                f"remaining"
            )
        else:
            self._state.alarm_level = AnchorAlarmLevel.NONE
            self._state.message = "Anchor watch active"

        # Check for drag
        if self.config.drag_detection_enabled and self._detect_drag():
            if self._state.alarm_level.value < AnchorAlarmLevel.ALERT.value:
                self._state.alarm_level = AnchorAlarmLevel.ALERT
            self._state.status = AnchorStatus.DRAGGING
            self._state.message = "DRAG DETECTED! Anchor may be dragging"

        # Handle alarm state changes
        if self._state.alarm_level != old_level:
            self._handle_alarm_change(self._state.alarm_level)

    def _detect_drag(self) -> bool:
        """Detect anchor drag using position history and IMU."""
        if len(self._position_history) < 5:
            return False

        # Check if position has moved significantly in short time window
        now = time.time()
        window_start = now - self.config.drag_time_window_seconds

        recent_positions = [
            p for p in self._position_history
            if p.timestamp >= window_start
        ]

        if len(recent_positions) < 2:
            return False

        # Calculate total drift in window
        total_drift = self._calculate_distance(
            recent_positions[0],
            recent_positions[-1]
        )

        if total_drift > self.config.drag_threshold_meters:
            # Check if movement is consistent (not just GPS noise)
            # by looking at IMU data if available
            if self._imu_history:
                return self._confirm_drag_with_imu()
            return True

        return False

    def _confirm_drag_with_imu(self) -> bool:
        """Use IMU data to confirm drag detection."""
        if len(self._imu_history) < 10:
            return True  # Assume drag if no IMU data

        recent_imu = list(self._imu_history)[-20:]

        # Check for sustained acceleration in one direction
        avg_accel = sum(
            math.sqrt(d.accel_x**2 + d.accel_y**2)
            for d in recent_imu
        ) / len(recent_imu)

        # Threshold for confirming movement (empirical)
        return avg_accel > 0.1  # m/s^2

    def _handle_alarm_change(self, new_level: AnchorAlarmLevel) -> None:
        """Handle alarm level change."""
        logger.warning(f"Anchor alarm level: {new_level.value} - {self._state.message}")

        # Trigger sound alarm
        if new_level != AnchorAlarmLevel.NONE and self.config.alarm_sound_enabled:
            self._play_alarm_sound(new_level)
        elif new_level == AnchorAlarmLevel.NONE:
            self._stop_alarm_sound()

        # Notify callbacks
        for callback in self._alarm_callbacks:
            try:
                callback(new_level, self._state.message)
            except Exception as e:
                logger.error(f"Alarm callback failed: {e}")

        # Publish alarm to MQTT
        self._publish_alarm(new_level)

    def _play_alarm_sound(self, level: AnchorAlarmLevel) -> None:
        """Play alarm sound based on severity."""
        if self._alarm_playing:
            return

        self._alarm_playing = True

        def alarm_loop():
            while self._alarm_playing and self._running:
                try:
                    # Use different sounds for different levels
                    sound_file = self.config.alarm_sound_file

                    # Try multiple audio players
                    for player in ['aplay', 'paplay', 'afplay']:
                        try:
                            subprocess.run(
                                [player, sound_file],
                                timeout=10,
                                capture_output=True
                            )
                            break
                        except (subprocess.SubprocessError, FileNotFoundError):
                            continue

                    # For emergency, no pause
                    if level != AnchorAlarmLevel.EMERGENCY:
                        time.sleep(self.config.alarm_repeat_interval_seconds)
                    else:
                        time.sleep(5)  # Rapid repeat for emergency

                except Exception as e:
                    logger.error(f"Error playing alarm: {e}")
                    time.sleep(5)

        self._alarm_thread = threading.Thread(target=alarm_loop, daemon=True)
        self._alarm_thread.start()

    def _stop_alarm_sound(self) -> None:
        """Stop alarm sound."""
        self._alarm_playing = False

    def _publish_status(self) -> None:
        """Publish current status to MQTT."""
        if not self.mqtt_client:
            return

        try:
            topic = f"{self.config.mqtt_topic_prefix}/status"
            self.mqtt_client.publish(
                topic,
                self._state.to_dict(),
                retain=True
            )
        except Exception as e:
            logger.error(f"Failed to publish anchor status: {e}")

    def _publish_alarm(self, level: AnchorAlarmLevel) -> None:
        """Publish alarm to MQTT."""
        if not self.mqtt_client:
            return

        try:
            topic = f"{self.config.mqtt_topic_prefix}/alarm"
            payload = {
                "level": level.value,
                "message": self._state.message,
                "timestamp": time.time(),
                "state": self._state.to_dict(),
            }
            self.mqtt_client.publish(topic, payload, qos=1)

            # Also publish to general alerts topic
            if level in (AnchorAlarmLevel.ALERT, AnchorAlarmLevel.EMERGENCY):
                alert_topic = "openhelm/alerts/anchor"
                alert_payload = {
                    "type": "anchor_alarm",
                    "severity": level.value,
                    "message": self._state.message,
                    "timestamp": time.time(),
                    "data": {
                        "distance_from_anchor": self._state.distance_from_anchor,
                        "distance_to_boundary": self._state.distance_to_boundary,
                        "drift_rate": self._state.drift_rate_mps,
                    },
                    "acknowledged": False,
                }
                self.mqtt_client.publish(alert_topic, alert_payload, qos=1)

        except Exception as e:
            logger.error(f"Failed to publish anchor alarm: {e}")

    def _status_publish_loop(self) -> None:
        """Background thread to publish status periodically."""
        while self._running:
            self._publish_status()
            time.sleep(self.config.status_publish_interval_seconds)

    def get_position_history(
        self,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent position history."""
        with self._lock:
            positions = list(self._position_history)[-limit:]
            return [p.to_dict() for p in positions]

    def export_config(self) -> Dict[str, Any]:
        """Export current configuration."""
        return self.config.to_dict()

    def import_config(self, config_dict: Dict[str, Any]) -> None:
        """Import configuration from dictionary."""
        self.config = AnchorWatchConfig.from_dict(config_dict)

"""Alert management for AI detections."""

import time
import logging
import json
from dataclasses import dataclass
from typing import List, Optional, Dict, Callable
from enum import Enum

from .tracker import TrackedObject

logger = logging.getLogger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


@dataclass
class Alert:
    """Base alert class."""
    alert_type: str
    severity: AlertSeverity
    message: str
    timestamp: float
    data: dict
    acknowledged: bool = False

    def to_dict(self) -> dict:
        return {
            "type": self.alert_type,
            "severity": self.severity.value,
            "message": self.message,
            "timestamp": self.timestamp,
            "data": self.data,
            "acknowledged": self.acknowledged,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


@dataclass
class CollisionWarning(Alert):
    """Collision warning alert."""
    track_id: int = 0
    distance_estimate: float = 0.0
    closing_speed: float = 0.0
    time_to_collision: Optional[float] = None

    def __post_init__(self):
        self.alert_type = "collision_warning"
        self.data = {
            "track_id": self.track_id,
            "distance_estimate": self.distance_estimate,
            "closing_speed": self.closing_speed,
            "time_to_collision": self.time_to_collision,
        }


@dataclass
class MOBAlert(Alert):
    """Man Overboard alert."""
    track_id: int = 0
    position: tuple = (0.0, 0.0)
    confidence: float = 0.0

    def __post_init__(self):
        self.alert_type = "mob"
        self.severity = AlertSeverity.EMERGENCY
        self.data = {
            "track_id": self.track_id,
            "position": self.position,
            "confidence": self.confidence,
        }


class AlertManager:
    """Manages AI-generated alerts."""

    def __init__(
        self,
        mqtt_client=None,
        alert_topic: str = "openhelm/alerts/ai",
        cooldown_seconds: float = 30.0,
    ):
        """Initialize alert manager.

        Args:
            mqtt_client: Optional MQTT client for publishing alerts
            alert_topic: MQTT topic for alerts
            cooldown_seconds: Minimum time between repeat alerts
        """
        self.mqtt_client = mqtt_client
        self.alert_topic = alert_topic
        self.cooldown_seconds = cooldown_seconds

        self.active_alerts: Dict[str, Alert] = {}
        self._alert_history: List[Alert] = []
        self._last_alert_time: Dict[str, float] = {}
        self._callbacks: List[Callable[[Alert], None]] = []

        # Alert configuration
        self.collision_distance_threshold = 0.15  # Normalized bbox area
        self.collision_velocity_threshold = 0.01  # Normalized velocity
        self.mob_confidence_threshold = 0.8

    def register_callback(self, callback: Callable[[Alert], None]):
        """Register a callback for new alerts."""
        self._callbacks.append(callback)

    def process_tracks(
        self,
        tracks: List[TrackedObject],
        camera_id: str = "unknown"
    ) -> List[Alert]:
        """Process tracked objects for potential alerts.

        Args:
            tracks: List of tracked objects
            camera_id: Camera identifier

        Returns:
            List of new alerts generated
        """
        new_alerts = []
        current_time = time.time()

        for track in tracks:
            # Check for MOB
            if self._check_mob(track, camera_id):
                alert = self._create_mob_alert(track, camera_id)
                if self._should_emit_alert(alert):
                    new_alerts.append(alert)
                    self._emit_alert(alert)

            # Check for collision risk
            if self._check_collision_risk(track):
                alert = self._create_collision_alert(track, camera_id)
                if self._should_emit_alert(alert):
                    new_alerts.append(alert)
                    self._emit_alert(alert)

        return new_alerts

    def _check_mob(self, track: TrackedObject, camera_id: str) -> bool:
        """Check if track might be person in water."""
        if track.class_name != "person":
            return False

        if track.confidence < self.mob_confidence_threshold:
            return False

        # Person detected in lower portion of frame (near water)
        _, _, _, y2 = track.bbox
        if y2 > 0.7:  # Lower 30% of frame
            return True

        return False

    def _check_collision_risk(self, track: TrackedObject) -> bool:
        """Check if tracked object poses collision risk."""
        vessel_classes = ["boat", "sailboat", "motorboat", "ship"]
        if track.class_name not in vessel_classes:
            return False

        # Large object (close) + moving toward us
        area = (track.bbox[2] - track.bbox[0]) * (track.bbox[3] - track.bbox[1])

        if area < self.collision_distance_threshold:
            return False

        # Check if object is getting larger (approaching)
        if len(track.history) < 5:
            return False

        # Calculate area change
        old_bbox = track.history[0][1]
        old_area = (old_bbox[2] - old_bbox[0]) * (old_bbox[3] - old_bbox[1])

        if area > old_area * 1.1:  # 10% growth indicates approach
            return True

        return False

    def _create_mob_alert(
        self,
        track: TrackedObject,
        camera_id: str
    ) -> MOBAlert:
        """Create MOB alert from track."""
        return MOBAlert(
            severity=AlertSeverity.EMERGENCY,
            message=f"PERSON IN WATER detected on {camera_id}!",
            timestamp=time.time(),
            data={},
            track_id=track.track_id,
            position=track.center,
            confidence=track.confidence,
        )

    def _create_collision_alert(
        self,
        track: TrackedObject,
        camera_id: str
    ) -> CollisionWarning:
        """Create collision warning from track."""
        # Estimate distance based on bbox size (very rough)
        area = (track.bbox[2] - track.bbox[0]) * (track.bbox[3] - track.bbox[1])
        distance_estimate = 1.0 / (area + 0.01)  # Arbitrary scale

        # Calculate closing speed
        vx, vy = track.velocity
        closing_speed = (vx**2 + vy**2)**0.5

        # Estimate time to collision
        ttc = None
        if closing_speed > 0.001:
            ttc = distance_estimate / closing_speed

        severity = AlertSeverity.WARNING
        if area > 0.3:  # Very close
            severity = AlertSeverity.CRITICAL

        return CollisionWarning(
            severity=severity,
            message=f"Vessel approaching on {camera_id}",
            timestamp=time.time(),
            data={},
            track_id=track.track_id,
            distance_estimate=distance_estimate,
            closing_speed=closing_speed,
            time_to_collision=ttc,
        )

    def _should_emit_alert(self, alert: Alert) -> bool:
        """Check if alert should be emitted (cooldown check)."""
        key = f"{alert.alert_type}_{alert.data.get('track_id', 'none')}"

        last_time = self._last_alert_time.get(key, 0)
        if time.time() - last_time < self.cooldown_seconds:
            return False

        return True

    def _emit_alert(self, alert: Alert):
        """Emit alert to all channels."""
        key = f"{alert.alert_type}_{alert.data.get('track_id', 'none')}"
        self._last_alert_time[key] = alert.timestamp

        # Store in history
        self._alert_history.append(alert)
        if len(self._alert_history) > 100:
            self._alert_history = self._alert_history[-100:]

        # Add to active alerts
        self.active_alerts[key] = alert

        # Log
        logger.warning(f"ALERT [{alert.severity.value}]: {alert.message}")

        # Publish to MQTT
        if self.mqtt_client:
            try:
                self.mqtt_client.publish(
                    self.alert_topic,
                    alert.to_json(),
                    qos=1,
                    retain=False
                )
            except Exception as e:
                logger.error(f"Failed to publish alert to MQTT: {e}")

        # Call registered callbacks
        for callback in self._callbacks:
            try:
                callback(alert)
            except Exception as e:
                logger.error(f"Alert callback failed: {e}")

    def acknowledge_alert(self, alert_key: str) -> bool:
        """Acknowledge an active alert."""
        if alert_key in self.active_alerts:
            self.active_alerts[alert_key].acknowledged = True
            return True
        return False

    def clear_alert(self, alert_key: str) -> bool:
        """Clear an active alert."""
        if alert_key in self.active_alerts:
            del self.active_alerts[alert_key]
            return True
        return False

    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts."""
        return list(self.active_alerts.values())

    def get_alert_history(self, limit: int = 50) -> List[Alert]:
        """Get recent alert history."""
        return self._alert_history[-limit:]

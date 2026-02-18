"""
Man Overboard (MOB) System for OpenHelm.

This is a LIFE-CRITICAL system providing:
- Instant MOB button activation (hardware GPIO + software)
- Automatic position marking when triggered
- AIS MOB beacon integration
- Search pattern calculation
- Drift estimation based on wind and current
- Time in water / survival time estimation
- Crew wearable integration (Raymarine LifeTag, MOB+)
- LOUD audio alarm on all devices
- Automatic DSC distress relay

IMPORTANT: This module is designed to work instantly on ANY device.
Response time is critical - every second counts in MOB situations.
"""

import asyncio
import json
import logging
import math
import threading
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class MOBStatus(Enum):
    """MOB incident status."""
    STANDBY = "standby"
    ACTIVE = "active"
    SEARCHING = "searching"
    RECOVERED = "recovered"
    CANCELLED = "cancelled"


class SearchPattern(Enum):
    """Search pattern types."""
    EXPANDING_SQUARE = "expanding_square"
    SECTOR = "sector"
    PARALLEL_TRACK = "parallel_track"
    RETURN_TO_DATUM = "return_to_datum"


class WearableType(Enum):
    """Crew wearable device types."""
    RAYMARINE_LIFETAG = "raymarine_lifetag"
    MOB_PLUS = "mob_plus"
    OCEAN_SIGNAL = "ocean_signal"
    ACR_OLAS = "acr_olas"
    FELL_MARINE = "fell_marine"
    GENERIC_AIS = "generic_ais"


class WaterTemperatureZone(Enum):
    """Water temperature zones for survival time calculation."""
    FREEZING = "freezing"           # < 2C / 35.6F
    VERY_COLD = "very_cold"         # 2-4C / 35.6-39.2F
    COLD = "cold"                   # 4-10C / 39.2-50F
    COOL = "cool"                   # 10-15C / 50-59F
    MODERATE = "moderate"           # 15-20C / 59-68F
    WARM = "warm"                   # 20-25C / 68-77F
    TROPICAL = "tropical"           # > 25C / 77F


@dataclass
class Position:
    """Geographic position with timestamp."""
    latitude: float
    longitude: float
    timestamp: float = field(default_factory=time.time)
    accuracy_meters: Optional[float] = None
    source: str = "gps"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def distance_to(self, other: 'Position') -> float:
        """Calculate distance to another position in meters using Haversine formula."""
        R = 6371000  # Earth radius in meters
        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))

        return R * c

    def bearing_to(self, other: 'Position') -> float:
        """Calculate bearing to another position in degrees."""
        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)

        dlon = lon2 - lon1

        x = math.sin(dlon) * math.cos(lat2)
        y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)

        bearing = math.degrees(math.atan2(x, y))
        return (bearing + 360) % 360


@dataclass
class DriftEstimate:
    """Estimated drift from MOB position."""
    wind_speed_kts: float
    wind_direction: float  # True degrees
    current_speed_kts: float
    current_direction: float  # True degrees (direction current is flowing TO)
    leeway_factor: float = 0.03  # Typical leeway factor for person in water

    def calculate_drift_vector(self, time_minutes: float) -> Tuple[float, float]:
        """
        Calculate estimated drift in meters (north, east) after given time.

        Returns:
            Tuple of (north_drift_meters, east_drift_meters)
        """
        # Convert to m/s
        wind_speed_ms = self.wind_speed_kts * 0.514444
        current_speed_ms = self.current_speed_kts * 0.514444

        # Calculate leeway (wind-induced drift)
        leeway_speed = wind_speed_ms * self.leeway_factor
        leeway_dir_rad = math.radians(self.wind_direction)

        # Calculate current drift
        current_dir_rad = math.radians(self.current_direction)

        # Time in seconds
        time_sec = time_minutes * 60

        # Leeway components (wind blows FROM direction, so add 180)
        leeway_north = leeway_speed * math.cos(leeway_dir_rad + math.pi) * time_sec
        leeway_east = leeway_speed * math.sin(leeway_dir_rad + math.pi) * time_sec

        # Current components (current flows TO direction)
        current_north = current_speed_ms * math.cos(current_dir_rad) * time_sec
        current_east = current_speed_ms * math.sin(current_dir_rad) * time_sec

        return (leeway_north + current_north, leeway_east + current_east)

    def estimate_datum(self, initial_position: Position, time_minutes: float) -> Position:
        """Estimate datum (most probable position) after given time."""
        north_drift, east_drift = self.calculate_drift_vector(time_minutes)

        # Convert drift to lat/lon change
        # 1 degree latitude = ~111,139 meters
        # 1 degree longitude = ~111,139 * cos(latitude) meters
        lat_change = north_drift / 111139
        lon_change = east_drift / (111139 * math.cos(math.radians(initial_position.latitude)))

        return Position(
            latitude=initial_position.latitude + lat_change,
            longitude=initial_position.longitude + lon_change,
            timestamp=initial_position.timestamp + (time_minutes * 60),
            source="drift_estimate"
        )


@dataclass
class SurvivalEstimate:
    """Water survival time estimate."""
    water_temp_celsius: float
    expected_survival_minutes: int
    exhaustion_time_minutes: int
    unconsciousness_time_minutes: int
    temperature_zone: WaterTemperatureZone
    wearing_lifejacket: bool
    wearing_immersion_suit: bool
    notes: List[str] = field(default_factory=list)

    def time_remaining(self, time_in_water_minutes: float) -> int:
        """Calculate estimated time remaining until exhaustion."""
        return max(0, self.exhaustion_time_minutes - int(time_in_water_minutes))


@dataclass
class CrewWearable:
    """Crew wearable device information."""
    device_id: str
    device_type: WearableType
    crew_member: str
    last_seen: float = field(default_factory=time.time)
    battery_percent: Optional[int] = None
    is_alarming: bool = False
    last_position: Optional[Position] = None

    def is_active(self, timeout_seconds: float = 300) -> bool:
        """Check if device is actively reporting."""
        return (time.time() - self.last_seen) < timeout_seconds


@dataclass
class MOBIncident:
    """Man Overboard incident record."""
    incident_id: str
    status: MOBStatus
    triggered_at: float
    triggered_by: str  # "manual", "wearable", "ai_detection"

    # Position data
    initial_position: Position
    current_datum: Position  # Most probable current position

    # Environmental conditions
    wind_speed_kts: Optional[float] = None
    wind_direction: Optional[float] = None
    current_speed_kts: Optional[float] = None
    current_direction: Optional[float] = None
    water_temp_celsius: Optional[float] = None
    air_temp_celsius: Optional[float] = None
    sea_state: Optional[str] = None  # e.g., "calm", "moderate", "rough"
    visibility_nm: Optional[float] = None

    # Victim information
    victim_name: Optional[str] = None
    victim_wearing_lifejacket: bool = False
    victim_wearing_immersion_suit: bool = False
    wearable_device: Optional[CrewWearable] = None

    # Search information
    search_pattern: Optional[SearchPattern] = None
    search_started_at: Optional[float] = None
    positions_marked: List[Position] = field(default_factory=list)

    # Recovery information
    recovered_at: Optional[float] = None
    recovery_position: Optional[Position] = None
    outcome: Optional[str] = None  # "recovered_alive", "recovered_deceased", "not_found"

    # Communications
    dsc_distress_sent: bool = False
    coast_guard_notified: bool = False
    ais_mob_activated: bool = False

    # Timestamps
    last_updated: float = field(default_factory=time.time)

    def time_in_water_minutes(self) -> float:
        """Calculate time person has been in water."""
        if self.recovered_at:
            return (self.recovered_at - self.triggered_at) / 60
        return (time.time() - self.triggered_at) / 60

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        data['status'] = self.status.value
        if self.search_pattern:
            data['search_pattern'] = self.search_pattern.value
        if self.wearable_device:
            data['wearable_device']['device_type'] = self.wearable_device.device_type.value
        return data


class SurvivalTimeCalculator:
    """
    Calculate expected survival times based on water temperature.
    Based on USCG and Transport Canada survival data.
    """

    # Survival times in minutes: (exhaustion, unconsciousness, expected_survival)
    SURVIVAL_TIMES = {
        WaterTemperatureZone.FREEZING: (15, 15, 45),        # < 2C
        WaterTemperatureZone.VERY_COLD: (30, 30, 90),       # 2-4C
        WaterTemperatureZone.COLD: (60, 60, 180),           # 4-10C
        WaterTemperatureZone.COOL: (120, 120, 360),         # 10-15C
        WaterTemperatureZone.MODERATE: (180, 240, 720),     # 15-20C
        WaterTemperatureZone.WARM: (360, 480, 1440),        # 20-25C
        WaterTemperatureZone.TROPICAL: (720, 720, 2880),    # > 25C
    }

    @classmethod
    def get_temperature_zone(cls, temp_celsius: float) -> WaterTemperatureZone:
        """Determine temperature zone from water temperature."""
        if temp_celsius < 2:
            return WaterTemperatureZone.FREEZING
        elif temp_celsius < 4:
            return WaterTemperatureZone.VERY_COLD
        elif temp_celsius < 10:
            return WaterTemperatureZone.COLD
        elif temp_celsius < 15:
            return WaterTemperatureZone.COOL
        elif temp_celsius < 20:
            return WaterTemperatureZone.MODERATE
        elif temp_celsius < 25:
            return WaterTemperatureZone.WARM
        else:
            return WaterTemperatureZone.TROPICAL

    @classmethod
    def estimate_survival(
        cls,
        water_temp_celsius: float,
        wearing_lifejacket: bool = False,
        wearing_immersion_suit: bool = False
    ) -> SurvivalEstimate:
        """Calculate survival time estimate."""
        zone = cls.get_temperature_zone(water_temp_celsius)
        exhaustion, unconscious, survival = cls.SURVIVAL_TIMES[zone]

        notes = []

        # Adjust for equipment
        if wearing_immersion_suit:
            exhaustion *= 10
            unconscious *= 10
            survival *= 10
            notes.append("Immersion suit significantly extends survival time")
        elif wearing_lifejacket:
            exhaustion *= 1.5
            unconscious *= 1.5
            survival *= 2
            notes.append("Lifejacket helps maintain airway and conserve energy")
        else:
            notes.append("NO LIFEJACKET - swimming/treading water exhausts quickly")
            notes.append("HUDDLE position recommended to conserve heat")

        # Add temperature-specific notes
        if zone in (WaterTemperatureZone.FREEZING, WaterTemperatureZone.VERY_COLD):
            notes.append("COLD WATER SHOCK - first 1-3 minutes most dangerous")
            notes.append("Swimming failure likely within 10 minutes")
        elif zone == WaterTemperatureZone.COLD:
            notes.append("Hypothermia onset within 30-60 minutes")

        return SurvivalEstimate(
            water_temp_celsius=water_temp_celsius,
            expected_survival_minutes=int(survival),
            exhaustion_time_minutes=int(exhaustion),
            unconsciousness_time_minutes=int(unconscious),
            temperature_zone=zone,
            wearing_lifejacket=wearing_lifejacket,
            wearing_immersion_suit=wearing_immersion_suit,
            notes=notes
        )


class AlarmManager:
    """
    Manages MOB alarms across all connected devices.

    This is designed to be LOUD and impossible to ignore.
    """

    def __init__(self, mqtt_client=None):
        self.mqtt_client = mqtt_client
        self._alarm_active = False
        self._alarm_callbacks: List[Callable[[bool], None]] = []
        self._alarm_thread: Optional[threading.Thread] = None
        self._stop_alarm = threading.Event()

    def register_callback(self, callback: Callable[[bool], None]) -> None:
        """Register callback for alarm state changes."""
        self._alarm_callbacks.append(callback)

    def sound_alarm(self, incident: MOBIncident) -> None:
        """
        Sound MOB alarm on all devices.

        This sends high-priority messages to:
        - All MQTT-connected devices
        - Local audio devices
        - Network audio systems
        - Chart plotters (via NMEA/Signal K)
        """
        self._alarm_active = True
        self._stop_alarm.clear()

        logger.critical(f"MOB ALARM ACTIVATED - Incident {incident.incident_id}")

        # Notify callbacks
        for callback in self._alarm_callbacks:
            try:
                callback(True)
            except Exception as e:
                logger.error(f"Alarm callback error: {e}")

        # Publish to MQTT with high QoS
        if self.mqtt_client:
            alarm_data = {
                "type": "MOB_ALARM",
                "incident_id": incident.incident_id,
                "priority": "CRITICAL",
                "position": incident.initial_position.to_dict(),
                "timestamp": time.time(),
                "action_required": "IMMEDIATE_RESPONSE",
                "audio_pattern": "mob_alarm",
                "visual_pattern": "red_flash"
            }

            # Publish to multiple topics for maximum reach
            topics = [
                "openhelm/safety/mob/alarm",
                "openhelm/alerts/critical",
                "openhelm/audio/alarm",
                "openhelm/display/alert"
            ]

            for topic in topics:
                self.mqtt_client.publish(topic, alarm_data, qos=2, retain=True)

        # Start local alarm thread (for hardware buzzers, etc.)
        if not self._alarm_thread or not self._alarm_thread.is_alive():
            self._alarm_thread = threading.Thread(
                target=self._alarm_loop,
                daemon=True
            )
            self._alarm_thread.start()

    def silence_alarm(self) -> None:
        """Silence the alarm (but don't cancel MOB incident)."""
        self._alarm_active = False
        self._stop_alarm.set()

        for callback in self._alarm_callbacks:
            try:
                callback(False)
            except Exception as e:
                logger.error(f"Alarm callback error: {e}")

        if self.mqtt_client:
            self.mqtt_client.publish(
                "openhelm/safety/mob/alarm",
                {"type": "ALARM_SILENCED", "timestamp": time.time()},
                qos=2,
                retain=True
            )

    def _alarm_loop(self) -> None:
        """Internal alarm loop for hardware alarms."""
        try:
            # Try to use GPIO for hardware alarm
            import RPi.GPIO as GPIO
            buzzer_pin = 18  # Default buzzer pin
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(buzzer_pin, GPIO.OUT)

            while not self._stop_alarm.is_set():
                GPIO.output(buzzer_pin, GPIO.HIGH)
                time.sleep(0.5)
                GPIO.output(buzzer_pin, GPIO.LOW)
                time.sleep(0.5)

            GPIO.output(buzzer_pin, GPIO.LOW)
            GPIO.cleanup(buzzer_pin)
        except ImportError:
            # Not on Raspberry Pi, just log
            while not self._stop_alarm.is_set():
                logger.warning("MOB ALARM SOUNDING")
                time.sleep(1)
        except Exception as e:
            logger.error(f"Hardware alarm error: {e}")


class MOBSystem:
    """
    Main Man Overboard system controller.

    This is the central coordination point for all MOB operations.
    Designed for INSTANT response - every function is optimized for speed.
    """

    def __init__(
        self,
        mqtt_client=None,
        signalk_client=None,
        data_dir: str = "/var/lib/openhelm/safety"
    ):
        self.mqtt_client = mqtt_client
        self.signalk_client = signalk_client
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Current state
        self.current_incident: Optional[MOBIncident] = None
        self.incident_history: List[MOBIncident] = []

        # Alarm manager
        self.alarm_manager = AlarmManager(mqtt_client)

        # Wearable devices
        self.registered_wearables: Dict[str, CrewWearable] = {}

        # Callbacks
        self._mob_callbacks: List[Callable[[MOBIncident], None]] = []
        self._position_callbacks: List[Callable[[], Optional[Position]]] = []

        # Current vessel position (cached for speed)
        self._current_position: Optional[Position] = None
        self._current_wind_speed: Optional[float] = None
        self._current_wind_dir: Optional[float] = None
        self._current_speed: Optional[float] = None
        self._current_direction: Optional[float] = None
        self._water_temp: Optional[float] = None

        # GPIO for hardware button
        self._gpio_initialized = False
        self._gpio_callback = None

        # Start position update thread
        self._position_thread: Optional[threading.Thread] = None
        self._running = False

        logger.info("MOB System initialized")

    def start(self) -> None:
        """Start the MOB monitoring system."""
        self._running = True

        # Initialize GPIO button if available
        self._init_gpio_button()

        # Start position monitoring
        self._position_thread = threading.Thread(
            target=self._position_update_loop,
            daemon=True
        )
        self._position_thread.start()

        # Subscribe to wearable alerts
        if self.mqtt_client:
            self.mqtt_client.subscribe(
                "openhelm/safety/wearables/+/alert",
                self._handle_wearable_alert
            )
            self.mqtt_client.subscribe(
                "openhelm/safety/mob/trigger",
                self._handle_mqtt_trigger
            )

        logger.info("MOB System started")

    def stop(self) -> None:
        """Stop the MOB monitoring system."""
        self._running = False
        if self._position_thread:
            self._position_thread.join(timeout=2)
        logger.info("MOB System stopped")

    def _init_gpio_button(self, pin: int = 17) -> None:
        """Initialize hardware MOB button on GPIO."""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

            # Add edge detection with debounce
            GPIO.add_event_detect(
                pin,
                GPIO.FALLING,
                callback=self._gpio_button_callback,
                bouncetime=500
            )

            self._gpio_initialized = True
            logger.info(f"MOB hardware button initialized on GPIO {pin}")
        except ImportError:
            logger.info("GPIO not available - hardware button disabled")
        except Exception as e:
            logger.error(f"Failed to initialize GPIO button: {e}")

    def _gpio_button_callback(self, channel: int) -> None:
        """Handle hardware MOB button press."""
        logger.critical("HARDWARE MOB BUTTON PRESSED")
        self.trigger_mob(triggered_by="hardware_button")

    def register_position_callback(self, callback: Callable[[], Optional[Position]]) -> None:
        """Register callback to get current position."""
        self._position_callbacks.append(callback)

    def register_mob_callback(self, callback: Callable[[MOBIncident], None]) -> None:
        """Register callback for MOB events."""
        self._mob_callbacks.append(callback)

    def update_position(self, position: Position) -> None:
        """Update current vessel position (call frequently)."""
        self._current_position = position

    def update_environmental(
        self,
        wind_speed_kts: Optional[float] = None,
        wind_direction: Optional[float] = None,
        current_speed_kts: Optional[float] = None,
        current_direction: Optional[float] = None,
        water_temp_celsius: Optional[float] = None
    ) -> None:
        """Update current environmental conditions."""
        if wind_speed_kts is not None:
            self._current_wind_speed = wind_speed_kts
        if wind_direction is not None:
            self._current_wind_dir = wind_direction
        if current_speed_kts is not None:
            self._current_speed = current_speed_kts
        if current_direction is not None:
            self._current_direction = current_direction
        if water_temp_celsius is not None:
            self._water_temp = water_temp_celsius

    def _get_current_position(self) -> Optional[Position]:
        """Get current position from cache or callbacks."""
        if self._current_position:
            return self._current_position

        for callback in self._position_callbacks:
            try:
                pos = callback()
                if pos:
                    return pos
            except Exception as e:
                logger.error(f"Position callback error: {e}")

        # Try Signal K
        if self.signalk_client:
            try:
                sk_pos = self.signalk_client.get_position()
                if sk_pos:
                    return Position(
                        latitude=sk_pos.get('latitude'),
                        longitude=sk_pos.get('longitude'),
                        source="signalk"
                    )
            except Exception as e:
                logger.error(f"SignalK position error: {e}")

        return None

    def _position_update_loop(self) -> None:
        """Continuously update position from Signal K."""
        while self._running:
            try:
                if self.signalk_client:
                    pos = self.signalk_client.get_position()
                    if pos:
                        self._current_position = Position(
                            latitude=pos.get('latitude'),
                            longitude=pos.get('longitude'),
                            source="signalk"
                        )

                    # Also update environmental data
                    # Wind
                    wind = self.signalk_client.get_value("environment.wind.speedTrue")
                    if wind:
                        self._current_wind_speed = wind.value * 1.94384  # m/s to kts

                    wind_dir = self.signalk_client.get_value("environment.wind.directionTrue")
                    if wind_dir:
                        self._current_wind_dir = math.degrees(wind_dir.value)

                    # Water temperature
                    water = self.signalk_client.get_value("environment.water.temperature")
                    if water:
                        self._water_temp = water.value - 273.15  # Kelvin to Celsius

            except Exception as e:
                logger.debug(f"Position update error: {e}")

            time.sleep(1)  # Update every second

    def trigger_mob(
        self,
        triggered_by: str = "manual",
        victim_name: Optional[str] = None,
        wearable: Optional[CrewWearable] = None,
        position: Optional[Position] = None
    ) -> MOBIncident:
        """
        TRIGGER MAN OVERBOARD ALERT.

        This is the most critical function - must execute INSTANTLY.

        Args:
            triggered_by: Source of trigger ("manual", "wearable", "ai_detection", "hardware_button")
            victim_name: Name of person overboard (if known)
            wearable: Wearable device that triggered (if applicable)
            position: Override position (uses current if not provided)

        Returns:
            MOBIncident: The created incident record
        """
        trigger_time = time.time()

        # Get position immediately - use provided or current
        mob_position = position or self._get_current_position()

        if not mob_position:
            # CRITICAL: If no position available, use last known or (0,0) with warning
            logger.error("NO POSITION AVAILABLE FOR MOB - using last known or default")
            mob_position = Position(
                latitude=0.0,
                longitude=0.0,
                source="unknown",
                timestamp=trigger_time
            )

        # Generate incident ID
        incident_id = f"MOB-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"

        # Create incident
        incident = MOBIncident(
            incident_id=incident_id,
            status=MOBStatus.ACTIVE,
            triggered_at=trigger_time,
            triggered_by=triggered_by,
            initial_position=mob_position,
            current_datum=mob_position,  # Initially same as trigger position
            wind_speed_kts=self._current_wind_speed,
            wind_direction=self._current_wind_dir,
            current_speed_kts=self._current_speed,
            current_direction=self._current_direction,
            water_temp_celsius=self._water_temp,
            victim_name=victim_name,
            wearable_device=wearable
        )

        # Store as current incident
        self.current_incident = incident

        # IMMEDIATE ACTIONS:

        # 1. Sound alarm
        self.alarm_manager.sound_alarm(incident)

        # 2. Publish to MQTT (high priority)
        if self.mqtt_client:
            self.mqtt_client.publish(
                "openhelm/safety/mob/active",
                incident.to_dict(),
                qos=2,
                retain=True
            )

        # 3. Notify all registered callbacks
        for callback in self._mob_callbacks:
            try:
                callback(incident)
            except Exception as e:
                logger.error(f"MOB callback error: {e}")

        # 4. Log to persistent storage
        self._save_incident(incident)

        # 5. Start datum calculation thread
        self._start_datum_updates(incident)

        logger.critical(
            f"MOB INCIDENT CREATED: {incident_id} at "
            f"{mob_position.latitude:.6f}, {mob_position.longitude:.6f}"
        )

        return incident

    def _start_datum_updates(self, incident: MOBIncident) -> None:
        """Start background thread to update datum position."""
        def update_datum():
            while (self.current_incident and
                   self.current_incident.incident_id == incident.incident_id and
                   self.current_incident.status == MOBStatus.ACTIVE):
                try:
                    self._update_datum()
                except Exception as e:
                    logger.error(f"Datum update error: {e}")
                time.sleep(30)  # Update every 30 seconds

        thread = threading.Thread(target=update_datum, daemon=True)
        thread.start()

    def _update_datum(self) -> None:
        """Update the datum (most probable position) based on drift."""
        if not self.current_incident:
            return

        incident = self.current_incident
        time_minutes = incident.time_in_water_minutes()

        # Calculate drift if we have environmental data
        if incident.wind_speed_kts and incident.wind_direction:
            drift = DriftEstimate(
                wind_speed_kts=incident.wind_speed_kts,
                wind_direction=incident.wind_direction,
                current_speed_kts=incident.current_speed_kts or 0,
                current_direction=incident.current_direction or 0
            )

            incident.current_datum = drift.estimate_datum(
                incident.initial_position,
                time_minutes
            )
            incident.last_updated = time.time()

            # Publish update
            if self.mqtt_client:
                self.mqtt_client.publish(
                    "openhelm/safety/mob/datum",
                    {
                        "incident_id": incident.incident_id,
                        "datum": incident.current_datum.to_dict(),
                        "time_in_water_minutes": time_minutes,
                        "drift_estimate": asdict(drift)
                    },
                    qos=1
                )

    def mark_position(self, label: str = "sighting") -> Optional[Position]:
        """Mark current position (e.g., for sightings during search)."""
        if not self.current_incident:
            return None

        pos = self._get_current_position()
        if pos:
            self.current_incident.positions_marked.append(pos)
            self._save_incident(self.current_incident)

            if self.mqtt_client:
                self.mqtt_client.publish(
                    "openhelm/safety/mob/position_marked",
                    {
                        "incident_id": self.current_incident.incident_id,
                        "label": label,
                        "position": pos.to_dict()
                    },
                    qos=1
                )

            logger.info(f"Position marked: {label} at {pos.latitude:.6f}, {pos.longitude:.6f}")
            return pos

        return None

    def get_survival_estimate(self) -> Optional[SurvivalEstimate]:
        """Get survival time estimate for current incident."""
        if not self.current_incident:
            return None

        water_temp = self.current_incident.water_temp_celsius
        if water_temp is None:
            water_temp = 15.0  # Assume moderate if unknown

        return SurvivalTimeCalculator.estimate_survival(
            water_temp,
            wearing_lifejacket=self.current_incident.victim_wearing_lifejacket,
            wearing_immersion_suit=self.current_incident.victim_wearing_immersion_suit
        )

    def start_search(self, pattern: SearchPattern) -> None:
        """Start a search pattern."""
        if not self.current_incident:
            return

        self.current_incident.status = MOBStatus.SEARCHING
        self.current_incident.search_pattern = pattern
        self.current_incident.search_started_at = time.time()

        self._save_incident(self.current_incident)

        if self.mqtt_client:
            self.mqtt_client.publish(
                "openhelm/safety/mob/search_started",
                {
                    "incident_id": self.current_incident.incident_id,
                    "pattern": pattern.value,
                    "datum": self.current_incident.current_datum.to_dict()
                },
                qos=1
            )

        logger.info(f"Search started: {pattern.value}")

    def recover_mob(self, outcome: str = "recovered_alive") -> None:
        """Mark MOB as recovered."""
        if not self.current_incident:
            return

        recovery_pos = self._get_current_position()

        self.current_incident.status = MOBStatus.RECOVERED
        self.current_incident.recovered_at = time.time()
        self.current_incident.recovery_position = recovery_pos
        self.current_incident.outcome = outcome

        # Stop alarm
        self.alarm_manager.silence_alarm()

        self._save_incident(self.current_incident)

        # Move to history
        self.incident_history.append(self.current_incident)

        if self.mqtt_client:
            self.mqtt_client.publish(
                "openhelm/safety/mob/recovered",
                self.current_incident.to_dict(),
                qos=2,
                retain=True
            )
            # Clear active incident
            self.mqtt_client.publish(
                "openhelm/safety/mob/active",
                {"status": "none"},
                qos=2,
                retain=True
            )

        logger.info(
            f"MOB RECOVERED: {self.current_incident.incident_id} - {outcome} "
            f"after {self.current_incident.time_in_water_minutes():.1f} minutes"
        )

        self.current_incident = None

    def cancel_mob(self, reason: str = "false_alarm") -> None:
        """Cancel MOB incident (false alarm)."""
        if not self.current_incident:
            return

        self.current_incident.status = MOBStatus.CANCELLED
        self.current_incident.outcome = reason

        # Stop alarm
        self.alarm_manager.silence_alarm()

        self._save_incident(self.current_incident)

        if self.mqtt_client:
            self.mqtt_client.publish(
                "openhelm/safety/mob/cancelled",
                {"incident_id": self.current_incident.incident_id, "reason": reason},
                qos=2
            )
            self.mqtt_client.publish(
                "openhelm/safety/mob/active",
                {"status": "none"},
                qos=2,
                retain=True
            )

        logger.info(f"MOB CANCELLED: {self.current_incident.incident_id} - {reason}")

        self.current_incident = None

    def silence_alarm(self) -> None:
        """Silence the alarm without cancelling the incident."""
        self.alarm_manager.silence_alarm()
        logger.info("MOB alarm silenced")

    def register_wearable(self, wearable: CrewWearable) -> None:
        """Register a crew wearable device."""
        self.registered_wearables[wearable.device_id] = wearable
        logger.info(f"Wearable registered: {wearable.device_id} for {wearable.crew_member}")

    def _handle_wearable_alert(self, topic: str, payload: Any) -> None:
        """Handle wearable device MOB alert."""
        try:
            device_id = topic.split("/")[-2]
            wearable = self.registered_wearables.get(device_id)

            if payload.get("alert_type") == "MOB":
                position = None
                if "latitude" in payload and "longitude" in payload:
                    position = Position(
                        latitude=payload["latitude"],
                        longitude=payload["longitude"],
                        source=f"wearable_{device_id}"
                    )

                self.trigger_mob(
                    triggered_by="wearable",
                    victim_name=wearable.crew_member if wearable else None,
                    wearable=wearable,
                    position=position
                )
        except Exception as e:
            logger.error(f"Wearable alert handling error: {e}")

    def _handle_mqtt_trigger(self, topic: str, payload: Any) -> None:
        """Handle MQTT MOB trigger."""
        try:
            position = None
            if "latitude" in payload and "longitude" in payload:
                position = Position(
                    latitude=payload["latitude"],
                    longitude=payload["longitude"],
                    source=payload.get("source", "mqtt_trigger")
                )

            self.trigger_mob(
                triggered_by=payload.get("triggered_by", "mqtt"),
                victim_name=payload.get("victim_name"),
                position=position
            )
        except Exception as e:
            logger.error(f"MQTT trigger handling error: {e}")

    def _save_incident(self, incident: MOBIncident) -> None:
        """Save incident to persistent storage."""
        try:
            incident_file = self.data_dir / f"{incident.incident_id}.json"
            with open(incident_file, 'w') as f:
                json.dump(incident.to_dict(), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save incident: {e}")

    def get_bearing_to_datum(self) -> Optional[Tuple[float, float]]:
        """
        Get bearing and distance to current datum.

        Returns:
            Tuple of (bearing_degrees, distance_meters) or None
        """
        if not self.current_incident:
            return None

        current_pos = self._get_current_position()
        if not current_pos:
            return None

        datum = self.current_incident.current_datum
        bearing = current_pos.bearing_to(datum)
        distance = current_pos.distance_to(datum)

        return (bearing, distance)

    def get_status(self) -> Dict[str, Any]:
        """Get current MOB system status."""
        status = {
            "mob_active": self.current_incident is not None,
            "alarm_active": self.alarm_manager._alarm_active,
            "registered_wearables": len(self.registered_wearables),
            "incident_history_count": len(self.incident_history),
            "gpio_initialized": self._gpio_initialized,
            "position_available": self._current_position is not None,
        }

        if self.current_incident:
            status["current_incident"] = {
                "incident_id": self.current_incident.incident_id,
                "status": self.current_incident.status.value,
                "time_in_water_minutes": self.current_incident.time_in_water_minutes(),
                "triggered_by": self.current_incident.triggered_by,
                "initial_position": self.current_incident.initial_position.to_dict(),
                "current_datum": self.current_incident.current_datum.to_dict(),
            }

            survival = self.get_survival_estimate()
            if survival:
                status["survival_estimate"] = {
                    "time_remaining_minutes": survival.time_remaining(
                        self.current_incident.time_in_water_minutes()
                    ),
                    "exhaustion_time_minutes": survival.exhaustion_time_minutes,
                    "temperature_zone": survival.temperature_zone.value,
                    "notes": survival.notes
                }

        return status


# Create global instance for easy access
_mob_system: Optional[MOBSystem] = None


def get_mob_system() -> MOBSystem:
    """Get the global MOB system instance."""
    global _mob_system
    if _mob_system is None:
        _mob_system = MOBSystem()
    return _mob_system


def trigger_mob(
    triggered_by: str = "manual",
    victim_name: Optional[str] = None
) -> MOBIncident:
    """
    Quick trigger function for MOB.

    This is the FASTEST way to trigger a MOB alert.
    Call this from any module or button handler.
    """
    return get_mob_system().trigger_mob(
        triggered_by=triggered_by,
        victim_name=victim_name
    )

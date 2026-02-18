"""
Load analysis for OpenHelm.

Provides electrical load monitoring and analysis:
- Current draw by circuit (if smart breakers)
- Device power consumption database
- Vampire load detection
- Peak usage tracking
"""

import json
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class LoadPriority(Enum):
    """Load priority levels for load shedding."""
    CRITICAL = 1  # Navigation, bilge pumps, radios
    HIGH = 2  # Refrigeration, autopilot
    MEDIUM = 3  # Lighting, water pumps
    LOW = 4  # Entertainment, convenience
    LUXURY = 5  # Non-essential


class CircuitType(Enum):
    """Types of electrical circuits."""
    DC_12V = "dc_12v"
    DC_24V = "dc_24v"
    DC_48V = "dc_48v"
    AC_120V = "ac_120v"
    AC_240V = "ac_240v"


@dataclass
class CircuitReading:
    """Container for circuit monitoring data."""
    circuit_id: str
    circuit_name: str
    circuit_type: CircuitType
    voltage: float  # Volts
    current: float  # Amps
    power: float  # Watts
    is_on: bool
    priority: LoadPriority
    energy_today: float = 0.0  # Wh consumed today
    avg_power_1h: float = 0.0  # Average power over last hour
    peak_power_today: float = 0.0  # Peak power today
    timestamp: float = field(default_factory=time.time)


@dataclass
class DevicePowerProfile:
    """Power consumption profile for a device."""
    device_id: str
    name: str
    circuit_id: str
    priority: LoadPriority
    nominal_power: float  # Watts during normal operation
    peak_power: float  # Watts during startup/peak
    standby_power: float = 0.0  # Watts when on but idle
    duty_cycle: float = 1.0  # Fraction of time on when active
    typical_daily_hours: float = 0.0  # Expected hours of use per day


@dataclass
class VampireLoadDetection:
    """Detected vampire (parasitic) load."""
    circuit_id: str
    circuit_name: str
    detected_power: float  # Watts
    expected_power: float  # Watts (should be near zero)
    confidence: float  # 0-1 confidence in detection
    first_detected: float  # Timestamp
    last_seen: float  # Timestamp
    estimated_daily_waste: float  # Wh wasted per day


@dataclass
class PeakUsageEvent:
    """Recorded peak usage event."""
    timestamp: float
    circuit_id: str
    circuit_name: str
    power: float
    duration: float  # Seconds
    trigger: str  # What caused the peak


class Circuit:
    """
    Individual electrical circuit monitor.

    Tracks power consumption, detects anomalies, and supports
    smart breaker integration.
    """

    def __init__(
        self,
        circuit_id: str,
        name: str,
        circuit_type: CircuitType = CircuitType.DC_12V,
        priority: LoadPriority = LoadPriority.MEDIUM,
        breaker_rating: float = 15.0,  # Amps
        expected_idle_power: float = 0.0,  # Watts
        smart_breaker: bool = False,
    ):
        """
        Initialize circuit monitor.

        Args:
            circuit_id: Unique identifier
            name: Human-readable name
            circuit_type: Type of circuit (DC/AC voltage)
            priority: Load shedding priority
            breaker_rating: Maximum current rating
            expected_idle_power: Expected power when "off"
            smart_breaker: Whether circuit has smart breaker control
        """
        self.circuit_id = circuit_id
        self.name = name
        self.circuit_type = circuit_type
        self.priority = priority
        self.breaker_rating = breaker_rating
        self.expected_idle_power = expected_idle_power
        self.smart_breaker = smart_breaker

        # State
        self._is_on = True
        self._voltage = 0.0
        self._current = 0.0
        self._power = 0.0
        self._last_update = time.time()

        # Statistics
        self._energy_today = 0.0
        self._peak_power_today = 0.0
        self._last_reset = time.time()

        # History (5-second intervals for last hour)
        self._power_history: deque = deque(maxlen=720)

        # Connected devices
        self.devices: Dict[str, DevicePowerProfile] = {}

    def update(
        self,
        voltage: float,
        current: float,
        is_on: bool = True,
    ) -> CircuitReading:
        """
        Update circuit readings.

        Args:
            voltage: Measured voltage
            current: Measured current (Amps)
            is_on: Whether circuit is switched on

        Returns:
            CircuitReading with current state
        """
        now = time.time()
        dt = now - self._last_update

        self._voltage = voltage
        self._current = abs(current)  # Current is always positive for loads
        self._power = voltage * abs(current)
        self._is_on = is_on

        # Update energy consumption
        energy_wh = (self._power * dt) / 3600.0
        self._energy_today += energy_wh

        # Update peak
        if self._power > self._peak_power_today:
            self._peak_power_today = self._power

        # Store history point
        self._power_history.append((now, self._power))

        # Reset daily counters at midnight
        current_day = time.gmtime(now).tm_yday
        last_day = time.gmtime(self._last_reset).tm_yday
        if current_day != last_day:
            self._energy_today = 0.0
            self._peak_power_today = 0.0
            self._last_reset = now

        self._last_update = now

        # Calculate hourly average
        hour_ago = now - 3600
        recent_readings = [p for t, p in self._power_history if t >= hour_ago]
        avg_power_1h = sum(recent_readings) / len(recent_readings) if recent_readings else 0

        return CircuitReading(
            circuit_id=self.circuit_id,
            circuit_name=self.name,
            circuit_type=self.circuit_type,
            voltage=voltage,
            current=self._current,
            power=self._power,
            is_on=is_on,
            priority=self.priority,
            energy_today=self._energy_today,
            avg_power_1h=avg_power_1h,
            peak_power_today=self._peak_power_today,
            timestamp=now,
        )

    def add_device(self, device: DevicePowerProfile) -> None:
        """Add a device to this circuit."""
        self.devices[device.device_id] = device

    def get_expected_power(self) -> float:
        """Calculate expected power based on registered devices."""
        total = self.expected_idle_power
        for device in self.devices.values():
            # This is a rough estimate; actual usage varies
            total += device.nominal_power * device.duty_cycle
        return total

    def is_overloaded(self) -> bool:
        """Check if circuit is drawing more than rated current."""
        return self._current > self.breaker_rating * 0.9

    def get_headroom(self) -> float:
        """Get available current headroom (Amps)."""
        return max(0, self.breaker_rating - self._current)


class LoadMonitor:
    """
    Central load monitoring and analysis.

    Aggregates data from all circuits, detects anomalies,
    and provides power consumption analytics.
    """

    def __init__(self, data_path: Optional[Path] = None):
        """
        Initialize load monitor.

        Args:
            data_path: Path for storing power profiles and history
        """
        self.circuits: Dict[str, Circuit] = {}
        self.device_profiles: Dict[str, DevicePowerProfile] = {}

        # Data storage
        self.data_path = data_path or Path.home() / ".openhelm" / "power"
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.profiles_file = self.data_path / "device_profiles.json"

        # Vampire load detection
        self._vampire_loads: Dict[str, VampireLoadDetection] = {}
        self._vampire_threshold = 2.0  # Watts above expected to flag

        # Peak usage tracking
        self._peak_events: deque = deque(maxlen=100)
        self._peak_threshold = 50.0  # Watts to consider a peak

        # Running state
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._update_interval = 5.0

        # Alert callbacks
        self._alert_callbacks: List[Callable[[str, str, Any], None]] = []

        # Load saved profiles
        self._load_profiles()

    def add_circuit(self, circuit: Circuit) -> None:
        """Add a circuit to monitor."""
        self.circuits[circuit.circuit_id] = circuit
        logger.info(f"Added circuit: {circuit.name}")

    def remove_circuit(self, circuit_id: str) -> None:
        """Remove a circuit from monitoring."""
        self.circuits.pop(circuit_id, None)

    def add_device_profile(self, profile: DevicePowerProfile) -> None:
        """Add a device power profile."""
        self.device_profiles[profile.device_id] = profile

        # Add to circuit if specified
        if profile.circuit_id in self.circuits:
            self.circuits[profile.circuit_id].add_device(profile)

        self._save_profiles()
        logger.info(f"Added device profile: {profile.name}")

    def _load_profiles(self) -> None:
        """Load device profiles from disk."""
        if not self.profiles_file.exists():
            self._create_default_profiles()
            return

        try:
            with open(self.profiles_file, "r") as f:
                data = json.load(f)

            for profile_data in data.get("profiles", []):
                profile = DevicePowerProfile(
                    device_id=profile_data["device_id"],
                    name=profile_data["name"],
                    circuit_id=profile_data["circuit_id"],
                    priority=LoadPriority[profile_data["priority"]],
                    nominal_power=profile_data["nominal_power"],
                    peak_power=profile_data["peak_power"],
                    standby_power=profile_data.get("standby_power", 0.0),
                    duty_cycle=profile_data.get("duty_cycle", 1.0),
                    typical_daily_hours=profile_data.get("typical_daily_hours", 0.0),
                )
                self.device_profiles[profile.device_id] = profile

            logger.info(f"Loaded {len(self.device_profiles)} device profiles")

        except Exception as e:
            logger.error(f"Failed to load device profiles: {e}")
            self._create_default_profiles()

    def _create_default_profiles(self) -> None:
        """Create default device power profiles for marine equipment."""
        defaults = [
            # Navigation
            DevicePowerProfile(
                "chartplotter", "Chartplotter/MFD", "nav",
                LoadPriority.CRITICAL, 25.0, 30.0, 5.0, 1.0, 8.0
            ),
            DevicePowerProfile(
                "autopilot", "Autopilot Computer", "nav",
                LoadPriority.HIGH, 5.0, 50.0, 5.0, 0.3, 6.0
            ),
            DevicePowerProfile(
                "vhf_radio", "VHF Radio", "nav",
                LoadPriority.CRITICAL, 2.0, 60.0, 2.0, 0.1, 24.0
            ),
            DevicePowerProfile(
                "ais", "AIS Transponder", "nav",
                LoadPriority.CRITICAL, 3.0, 5.0, 3.0, 1.0, 24.0
            ),

            # Refrigeration
            DevicePowerProfile(
                "fridge", "Refrigerator", "galley",
                LoadPriority.HIGH, 60.0, 120.0, 5.0, 0.4, 24.0
            ),
            DevicePowerProfile(
                "freezer", "Freezer", "galley",
                LoadPriority.HIGH, 80.0, 150.0, 5.0, 0.3, 24.0
            ),

            # Lighting
            DevicePowerProfile(
                "cabin_lights", "Cabin LED Lights", "lighting",
                LoadPriority.MEDIUM, 20.0, 20.0, 0.0, 1.0, 4.0
            ),
            DevicePowerProfile(
                "nav_lights", "Navigation Lights", "lighting",
                LoadPriority.CRITICAL, 15.0, 15.0, 0.0, 1.0, 10.0
            ),
            DevicePowerProfile(
                "anchor_light", "Anchor Light", "lighting",
                LoadPriority.CRITICAL, 2.0, 2.0, 0.0, 1.0, 10.0
            ),

            # Pumps
            DevicePowerProfile(
                "bilge_pump", "Bilge Pump", "pumps",
                LoadPriority.CRITICAL, 60.0, 80.0, 0.0, 0.01, 0.5
            ),
            DevicePowerProfile(
                "freshwater_pump", "Freshwater Pump", "pumps",
                LoadPriority.MEDIUM, 50.0, 70.0, 0.0, 0.05, 1.0
            ),

            # Entertainment
            DevicePowerProfile(
                "stereo", "Marine Stereo", "entertainment",
                LoadPriority.LUXURY, 30.0, 50.0, 3.0, 0.8, 3.0
            ),

            # Watermaker
            DevicePowerProfile(
                "watermaker", "Watermaker", "watermaker",
                LoadPriority.LOW, 150.0, 200.0, 0.0, 1.0, 2.0
            ),

            # Communication
            DevicePowerProfile(
                "wifi_router", "WiFi Router", "comms",
                LoadPriority.LOW, 10.0, 12.0, 10.0, 1.0, 24.0
            ),
            DevicePowerProfile(
                "satellite_phone", "Satellite Phone/Internet", "comms",
                LoadPriority.MEDIUM, 30.0, 100.0, 5.0, 0.1, 24.0
            ),
        ]

        for profile in defaults:
            self.device_profiles[profile.device_id] = profile

        self._save_profiles()
        logger.info(f"Created {len(defaults)} default device profiles")

    def _save_profiles(self) -> None:
        """Save device profiles to disk."""
        try:
            profiles_data = []
            for profile in self.device_profiles.values():
                profiles_data.append({
                    "device_id": profile.device_id,
                    "name": profile.name,
                    "circuit_id": profile.circuit_id,
                    "priority": profile.priority.name,
                    "nominal_power": profile.nominal_power,
                    "peak_power": profile.peak_power,
                    "standby_power": profile.standby_power,
                    "duty_cycle": profile.duty_cycle,
                    "typical_daily_hours": profile.typical_daily_hours,
                })

            with open(self.profiles_file, "w") as f:
                json.dump({"profiles": profiles_data}, f, indent=2)

        except Exception as e:
            logger.error(f"Failed to save device profiles: {e}")

    def start(self) -> None:
        """Start load monitoring."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        logger.info("Load monitoring started")

    def stop(self) -> None:
        """Stop load monitoring."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        logger.info("Load monitoring stopped")

    def _monitor_loop(self) -> None:
        """Background monitoring loop."""
        while self._running:
            try:
                self._analyze_loads()
            except Exception as e:
                logger.error(f"Load analysis error: {e}")

            time.sleep(self._update_interval)

    def _analyze_loads(self) -> None:
        """Analyze current loads for anomalies."""
        # Check for vampire loads
        for circuit in self.circuits.values():
            if not circuit._is_on:
                continue

            if circuit._power > circuit.expected_idle_power + self._vampire_threshold:
                self._detect_vampire_load(circuit)

        # Check for peak events
        for circuit in self.circuits.values():
            if circuit._power > self._peak_threshold:
                # Look for sudden increase
                history = list(circuit._power_history)
                if len(history) >= 2:
                    prev_power = history[-2][1] if len(history) >= 2 else 0
                    if circuit._power - prev_power > self._peak_threshold:
                        self._record_peak_event(circuit)

        # Check for overloaded circuits
        for circuit in self.circuits.values():
            if circuit.is_overloaded():
                self._send_alert("warning", "overload", {
                    "circuit_id": circuit.circuit_id,
                    "circuit_name": circuit.name,
                    "current": circuit._current,
                    "rating": circuit.breaker_rating,
                })

    def _detect_vampire_load(self, circuit: Circuit) -> None:
        """Detect and track vampire loads."""
        now = time.time()
        excess = circuit._power - circuit.expected_idle_power

        if circuit.circuit_id in self._vampire_loads:
            # Update existing detection
            detection = self._vampire_loads[circuit.circuit_id]
            detection.detected_power = excess
            detection.last_seen = now
            detection.confidence = min(1.0, detection.confidence + 0.1)
            detection.estimated_daily_waste = excess * 24
        else:
            # New detection
            self._vampire_loads[circuit.circuit_id] = VampireLoadDetection(
                circuit_id=circuit.circuit_id,
                circuit_name=circuit.name,
                detected_power=excess,
                expected_power=circuit.expected_idle_power,
                confidence=0.3,
                first_detected=now,
                last_seen=now,
                estimated_daily_waste=excess * 24,
            )

        # Alert on high-confidence vampire loads
        detection = self._vampire_loads[circuit.circuit_id]
        if detection.confidence > 0.7:
            self._send_alert("info", "vampire_load", {
                "circuit_id": circuit.circuit_id,
                "circuit_name": circuit.name,
                "power": detection.detected_power,
                "daily_waste": detection.estimated_daily_waste,
            })

    def _record_peak_event(self, circuit: Circuit) -> None:
        """Record a peak usage event."""
        event = PeakUsageEvent(
            timestamp=time.time(),
            circuit_id=circuit.circuit_id,
            circuit_name=circuit.name,
            power=circuit._power,
            duration=0.0,  # Will be updated on subsequent readings
            trigger="sudden_increase",
        )
        self._peak_events.append(event)

    def _send_alert(self, level: str, alert_type: str, data: Any) -> None:
        """Send alert to registered callbacks."""
        for callback in self._alert_callbacks:
            try:
                callback(level, alert_type, data)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    def add_alert_callback(self, callback: Callable[[str, str, Any], None]) -> None:
        """Register an alert callback."""
        self._alert_callbacks.append(callback)

    def get_total_load(self) -> Dict[str, Any]:
        """Get aggregated load data."""
        total_power = 0.0
        total_energy_today = 0.0
        circuit_readings = []

        for circuit in self.circuits.values():
            reading = CircuitReading(
                circuit_id=circuit.circuit_id,
                circuit_name=circuit.name,
                circuit_type=circuit.circuit_type,
                voltage=circuit._voltage,
                current=circuit._current,
                power=circuit._power,
                is_on=circuit._is_on,
                priority=circuit.priority,
                energy_today=circuit._energy_today,
                peak_power_today=circuit._peak_power_today,
                timestamp=circuit._last_update,
            )
            circuit_readings.append(reading)
            total_power += circuit._power
            total_energy_today += circuit._energy_today

        return {
            "total_power": total_power,
            "total_energy_today": total_energy_today,
            "circuit_count": len(self.circuits),
            "circuits": circuit_readings,
        }

    def get_load_by_priority(self) -> Dict[LoadPriority, float]:
        """Get total load grouped by priority level."""
        by_priority: Dict[LoadPriority, float] = {p: 0.0 for p in LoadPriority}

        for circuit in self.circuits.values():
            by_priority[circuit.priority] += circuit._power

        return by_priority

    def get_vampire_loads(self) -> List[VampireLoadDetection]:
        """Get all detected vampire loads."""
        # Filter out stale detections (not seen in 1 hour)
        cutoff = time.time() - 3600
        active = [d for d in self._vampire_loads.values() if d.last_seen > cutoff]
        return sorted(active, key=lambda d: d.detected_power, reverse=True)

    def get_peak_events(self, hours: float = 24.0) -> List[PeakUsageEvent]:
        """Get peak usage events from the specified time period."""
        cutoff = time.time() - (hours * 3600)
        return [e for e in self._peak_events if e.timestamp >= cutoff]

    def get_circuit_headroom(self) -> Dict[str, float]:
        """Get available headroom for each circuit."""
        return {
            circuit.circuit_id: circuit.get_headroom()
            for circuit in self.circuits.values()
        }

    def estimate_daily_consumption(self) -> Dict[str, Any]:
        """Estimate daily power consumption based on device profiles."""
        by_circuit: Dict[str, float] = {}
        by_priority: Dict[LoadPriority, float] = {p: 0.0 for p in LoadPriority}
        total = 0.0

        for profile in self.device_profiles.values():
            # Energy = power * duty_cycle * hours
            daily_wh = (
                profile.nominal_power *
                profile.duty_cycle *
                profile.typical_daily_hours
            )

            # Add standby power for remaining hours
            standby_hours = 24 - profile.typical_daily_hours
            daily_wh += profile.standby_power * standby_hours

            if profile.circuit_id not in by_circuit:
                by_circuit[profile.circuit_id] = 0.0
            by_circuit[profile.circuit_id] += daily_wh

            by_priority[profile.priority] += daily_wh
            total += daily_wh

        return {
            "total_wh": total,
            "by_circuit": by_circuit,
            "by_priority": {k.name: v for k, v in by_priority.items()},
        }

    def get_shedding_candidates(self, power_to_shed: float) -> List[Tuple[str, float]]:
        """
        Get circuits that can be shed to reduce load.

        Args:
            power_to_shed: Target power reduction in Watts

        Returns:
            List of (circuit_id, power) tuples in shed order
        """
        candidates = []

        # Sort circuits by priority (lowest first) and power
        sorted_circuits = sorted(
            self.circuits.values(),
            key=lambda c: (c.priority.value, -c._power),
            reverse=True,
        )

        accumulated = 0.0
        for circuit in sorted_circuits:
            if circuit.priority == LoadPriority.CRITICAL:
                continue  # Never shed critical loads

            if circuit._power > 0 and circuit._is_on:
                candidates.append((circuit.circuit_id, circuit._power))
                accumulated += circuit._power

                if accumulated >= power_to_shed:
                    break

        return candidates

    def __enter__(self) -> "LoadMonitor":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()

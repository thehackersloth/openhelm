"""
Energy monitoring for OpenHelm.

Provides comprehensive battery and charging source monitoring:
- Battery bank monitoring (voltage, current, SOC, temperature)
- Victron integration via VE.Direct or MQTT
- Solar panel output tracking (per panel if MPPT supports)
- Wind generator monitoring
- Shore power detection
- Engine alternator charging
- Historical data logging
"""

import logging
import serial
import threading
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class BatteryChemistry(Enum):
    """Battery chemistry types."""
    LEAD_ACID = "lead_acid"
    AGM = "agm"
    GEL = "gel"
    LIFEPO4 = "lifepo4"
    LITHIUM_ION = "lithium_ion"


class ChargingSourceType(Enum):
    """Types of charging sources."""
    SOLAR = "solar"
    WIND = "wind"
    ALTERNATOR = "alternator"
    SHORE_POWER = "shore_power"
    GENERATOR = "generator"
    HYDRO = "hydro"


class ChargeState(Enum):
    """Battery charge states."""
    BULK = "bulk"
    ABSORPTION = "absorption"
    FLOAT = "float"
    EQUALIZATION = "equalization"
    STORAGE = "storage"
    DISCHARGE = "discharge"
    UNKNOWN = "unknown"


@dataclass
class BatteryReading:
    """Container for battery monitoring data."""
    bank_id: str
    bank_name: str
    voltage: float  # Volts
    current: float  # Amps (positive = charging, negative = discharging)
    soc: float  # State of charge (0-100%)
    temperature: Optional[float] = None  # Celsius
    power: float = 0.0  # Watts
    consumed_ah: float = 0.0  # Amp-hours consumed since full
    remaining_ah: float = 0.0  # Amp-hours remaining
    time_to_empty: Optional[float] = None  # Hours until empty at current rate
    time_to_full: Optional[float] = None  # Hours until full at current rate
    charge_state: ChargeState = ChargeState.UNKNOWN
    cell_voltages: Optional[List[float]] = None  # For lithium BMS
    timestamp: float = field(default_factory=time.time)


@dataclass
class ChargingReading:
    """Container for charging source data."""
    source_id: str
    source_name: str
    source_type: ChargingSourceType
    voltage: float  # Output voltage
    current: float  # Output current (Amps)
    power: float  # Output power (Watts)
    energy_today: float = 0.0  # Wh produced today
    energy_total: float = 0.0  # Wh lifetime total
    is_active: bool = True
    efficiency: Optional[float] = None  # Conversion efficiency %
    input_voltage: Optional[float] = None  # PV/Wind input voltage
    input_current: Optional[float] = None  # Input current
    input_power: Optional[float] = None  # Input power
    max_power_today: float = 0.0  # Peak power today
    temperature: Optional[float] = None  # Controller temperature
    timestamp: float = field(default_factory=time.time)


@dataclass
class HistoricalDataPoint:
    """Single historical data point."""
    timestamp: float
    voltage: float
    current: float
    power: float
    soc: Optional[float] = None
    temperature: Optional[float] = None


class BatteryBank:
    """
    Battery bank monitoring.

    Tracks voltage, current, SOC, temperature for a battery bank.
    Supports multiple chemistries with appropriate voltage thresholds.
    """

    # Voltage thresholds by chemistry (12V nominal, scale for 24V/48V)
    VOLTAGE_THRESHOLDS = {
        BatteryChemistry.LEAD_ACID: {
            "full": 12.7, "nominal": 12.2, "low": 12.0, "critical": 11.5, "empty": 10.5
        },
        BatteryChemistry.AGM: {
            "full": 12.8, "nominal": 12.4, "low": 12.0, "critical": 11.5, "empty": 10.5
        },
        BatteryChemistry.GEL: {
            "full": 12.85, "nominal": 12.4, "low": 12.0, "critical": 11.5, "empty": 10.5
        },
        BatteryChemistry.LIFEPO4: {
            "full": 13.6, "nominal": 13.2, "low": 12.8, "critical": 12.0, "empty": 10.0
        },
        BatteryChemistry.LITHIUM_ION: {
            "full": 12.6, "nominal": 12.0, "low": 11.4, "critical": 10.8, "empty": 9.0
        },
    }

    def __init__(
        self,
        bank_id: str,
        name: str,
        capacity_ah: float,
        chemistry: BatteryChemistry = BatteryChemistry.LIFEPO4,
        nominal_voltage: float = 12.0,
        cell_count: Optional[int] = None,
        peukert_exponent: float = 1.0,  # For lead-acid, typically 1.1-1.3
    ):
        """
        Initialize battery bank.

        Args:
            bank_id: Unique identifier
            name: Human-readable name
            capacity_ah: Total capacity in Amp-hours
            chemistry: Battery chemistry type
            nominal_voltage: Nominal system voltage (12, 24, 48)
            cell_count: Number of cells (for lithium BMS)
            peukert_exponent: Peukert exponent for capacity adjustment
        """
        self.bank_id = bank_id
        self.name = name
        self.capacity_ah = capacity_ah
        self.chemistry = chemistry
        self.nominal_voltage = nominal_voltage
        self.cell_count = cell_count
        self.peukert_exponent = peukert_exponent

        # Scaling factor for voltage thresholds
        self._voltage_scale = nominal_voltage / 12.0

        # State tracking
        self._soc = 100.0
        self._consumed_ah = 0.0
        self._last_current = 0.0
        self._last_voltage = nominal_voltage
        self._last_update = time.time()
        self._charge_state = ChargeState.UNKNOWN
        self._temperature: Optional[float] = None
        self._cell_voltages: Optional[List[float]] = None

        # Historical data (last 24 hours, 1-minute resolution)
        self._history: deque = deque(maxlen=1440)
        self._history_interval = 60.0  # Seconds between history points
        self._last_history_time = 0.0

        # Callbacks for alerts
        self._alert_callbacks: List[Callable[[str, str, Any], None]] = []

        logger.info(f"Initialized battery bank '{name}' ({capacity_ah}Ah {chemistry.value})")

    def get_voltage_threshold(self, level: str) -> float:
        """Get voltage threshold for a level, scaled for nominal voltage."""
        base = self.VOLTAGE_THRESHOLDS.get(self.chemistry, {}).get(level, 12.0)
        return base * self._voltage_scale

    def update(
        self,
        voltage: float,
        current: float,
        soc: Optional[float] = None,
        temperature: Optional[float] = None,
        cell_voltages: Optional[List[float]] = None,
    ) -> BatteryReading:
        """
        Update battery state with new measurements.

        Args:
            voltage: Battery voltage
            current: Battery current (+ charging, - discharging)
            soc: State of charge if available from BMS
            temperature: Battery temperature
            cell_voltages: Individual cell voltages if available

        Returns:
            BatteryReading with current state
        """
        now = time.time()
        dt = now - self._last_update

        # Update state
        self._last_voltage = voltage
        self._last_current = current
        self._temperature = temperature
        self._cell_voltages = cell_voltages

        # Calculate SOC if not provided by BMS
        if soc is not None:
            self._soc = soc
        else:
            # Coulomb counting
            ah_delta = (current * dt) / 3600.0  # Convert to Ah
            self._consumed_ah -= ah_delta  # Negative current = discharge
            self._consumed_ah = max(0, min(self.capacity_ah, self._consumed_ah))
            self._soc = ((self.capacity_ah - self._consumed_ah) / self.capacity_ah) * 100.0

        # Determine charge state
        self._update_charge_state(voltage, current)

        # Calculate time to empty/full
        time_to_empty = None
        time_to_full = None

        if current < -0.1:  # Discharging
            remaining_ah = (self._soc / 100.0) * self.capacity_ah
            time_to_empty = remaining_ah / abs(current)
        elif current > 0.1:  # Charging
            remaining_ah = ((100 - self._soc) / 100.0) * self.capacity_ah
            time_to_full = remaining_ah / current

        # Calculate power
        power = voltage * current

        # Store historical data
        if now - self._last_history_time >= self._history_interval:
            self._history.append(HistoricalDataPoint(
                timestamp=now,
                voltage=voltage,
                current=current,
                power=power,
                soc=self._soc,
                temperature=temperature,
            ))
            self._last_history_time = now

        # Check for alerts
        self._check_alerts(voltage, current, temperature)

        self._last_update = now

        return BatteryReading(
            bank_id=self.bank_id,
            bank_name=self.name,
            voltage=voltage,
            current=current,
            soc=self._soc,
            temperature=temperature,
            power=power,
            consumed_ah=self._consumed_ah,
            remaining_ah=(self._soc / 100.0) * self.capacity_ah,
            time_to_empty=time_to_empty,
            time_to_full=time_to_full,
            charge_state=self._charge_state,
            cell_voltages=cell_voltages,
            timestamp=now,
        )

    def _update_charge_state(self, voltage: float, current: float) -> None:
        """Determine current charge state."""
        full_v = self.get_voltage_threshold("full")

        if current > 0.5:  # Charging
            if voltage < full_v * 0.9:
                self._charge_state = ChargeState.BULK
            elif voltage < full_v:
                self._charge_state = ChargeState.ABSORPTION
            else:
                self._charge_state = ChargeState.FLOAT
        elif current < -0.5:  # Discharging
            self._charge_state = ChargeState.DISCHARGE
        else:
            if self._soc > 95:
                self._charge_state = ChargeState.FLOAT
            else:
                self._charge_state = ChargeState.STORAGE

    def _check_alerts(
        self,
        voltage: float,
        current: float,
        temperature: Optional[float],
    ) -> None:
        """Check for alert conditions."""
        critical_v = self.get_voltage_threshold("critical")
        low_v = self.get_voltage_threshold("low")

        if voltage < critical_v:
            self._send_alert("critical", "voltage", voltage)
        elif voltage < low_v:
            self._send_alert("warning", "voltage", voltage)

        if self._soc < 10:
            self._send_alert("critical", "soc", self._soc)
        elif self._soc < 20:
            self._send_alert("warning", "soc", self._soc)

        if temperature is not None:
            if temperature > 60:
                self._send_alert("critical", "temperature", temperature)
            elif temperature > 45:
                self._send_alert("warning", "temperature", temperature)

    def _send_alert(self, level: str, alert_type: str, value: Any) -> None:
        """Send alert to registered callbacks."""
        for callback in self._alert_callbacks:
            try:
                callback(level, alert_type, value)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    def add_alert_callback(self, callback: Callable[[str, str, Any], None]) -> None:
        """Register an alert callback."""
        self._alert_callbacks.append(callback)

    def get_history(self, hours: float = 24.0) -> List[HistoricalDataPoint]:
        """Get historical data for the specified time period."""
        cutoff = time.time() - (hours * 3600)
        return [p for p in self._history if p.timestamp >= cutoff]

    def reset_soc(self, soc: float = 100.0) -> None:
        """Reset SOC to a known value (e.g., after full charge)."""
        self._soc = soc
        self._consumed_ah = ((100 - soc) / 100.0) * self.capacity_ah
        logger.info(f"Battery '{self.name}' SOC reset to {soc}%")


class ChargingSource(ABC):
    """Abstract base class for charging sources."""

    def __init__(
        self,
        source_id: str,
        name: str,
        source_type: ChargingSourceType,
        max_power: float = 0.0,
    ):
        """
        Initialize charging source.

        Args:
            source_id: Unique identifier
            name: Human-readable name
            source_type: Type of charging source
            max_power: Maximum rated power output
        """
        self.source_id = source_id
        self.name = name
        self.source_type = source_type
        self.max_power = max_power

        # State tracking
        self._is_active = False
        self._last_reading: Optional[ChargingReading] = None
        self._energy_today = 0.0
        self._energy_total = 0.0
        self._max_power_today = 0.0
        self._last_reset = time.time()

        # History (hourly averages for last 30 days)
        self._hourly_history: deque = deque(maxlen=720)

    @abstractmethod
    def read(self) -> Optional[ChargingReading]:
        """Read current charging source state."""
        pass

    def update_statistics(self, reading: ChargingReading) -> None:
        """Update energy statistics from a reading."""
        if self._last_reading:
            # Calculate energy produced since last reading
            dt = reading.timestamp - self._last_reading.timestamp
            avg_power = (reading.power + self._last_reading.power) / 2
            energy_wh = (avg_power * dt) / 3600.0
            self._energy_today += energy_wh
            self._energy_total += energy_wh

        if reading.power > self._max_power_today:
            self._max_power_today = reading.power

        # Reset daily counters at midnight
        current_day = time.gmtime(reading.timestamp).tm_yday
        last_day = time.gmtime(self._last_reset).tm_yday
        if current_day != last_day:
            self._energy_today = 0.0
            self._max_power_today = 0.0
            self._last_reset = reading.timestamp

        self._last_reading = reading


class VictronDevice(ABC):
    """
    Base class for Victron devices via VE.Direct protocol.

    VE.Direct is a simple serial protocol used by Victron products.
    """

    # VE.Direct field labels
    FIELD_LABELS = {
        "V": "voltage",
        "I": "current",
        "P": "power",
        "SOC": "soc",
        "TTG": "time_to_go",
        "VPV": "pv_voltage",
        "PPV": "pv_power",
        "CS": "charge_state",
        "ERR": "error",
        "H19": "yield_total",
        "H20": "yield_today",
        "H21": "max_power_today",
        "H22": "yield_yesterday",
        "H23": "max_power_yesterday",
        "HSDS": "day_sequence",
    }

    # Charge state codes
    CHARGE_STATES = {
        0: ChargeState.UNKNOWN,
        2: ChargeState.UNKNOWN,  # Fault
        3: ChargeState.BULK,
        4: ChargeState.ABSORPTION,
        5: ChargeState.FLOAT,
        6: ChargeState.STORAGE,
        7: ChargeState.EQUALIZATION,
    }

    def __init__(
        self,
        port: str,
        device_id: str,
        name: str,
        baud_rate: int = 19200,
    ):
        """
        Initialize VE.Direct connection.

        Args:
            port: Serial port (e.g., /dev/ttyUSB0)
            device_id: Unique identifier
            name: Human-readable name
            baud_rate: Serial baud rate (19200 for VE.Direct)
        """
        self.port = port
        self.device_id = device_id
        self.name = name
        self.baud_rate = baud_rate

        self._serial: Optional[serial.Serial] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._data: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._last_update = 0.0

    def connect(self) -> bool:
        """Open serial connection."""
        try:
            self._serial = serial.Serial(
                port=self.port,
                baudrate=self.baud_rate,
                timeout=1.0,
            )
            logger.info(f"Connected to Victron device on {self.port}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to {self.port}: {e}")
            return False

    def disconnect(self) -> None:
        """Close serial connection."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._serial:
            self._serial.close()
            self._serial = None

    def start_reading(self) -> None:
        """Start background reading thread."""
        if self._running:
            return

        if not self._serial and not self.connect():
            return

        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def stop_reading(self) -> None:
        """Stop background reading thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _read_loop(self) -> None:
        """Background thread to read VE.Direct data."""
        buffer = ""

        while self._running and self._serial:
            try:
                if self._serial.in_waiting:
                    char = self._serial.read().decode("ascii", errors="ignore")

                    if char == "\n":
                        # Parse line
                        line = buffer.strip()
                        if "\t" in line:
                            parts = line.split("\t", 1)
                            if len(parts) == 2:
                                key, value = parts
                                with self._lock:
                                    self._data[key] = value
                                    self._last_update = time.time()
                        buffer = ""
                    elif char == "\r":
                        pass  # Ignore carriage return
                    else:
                        buffer += char
                else:
                    time.sleep(0.01)

            except Exception as e:
                logger.error(f"VE.Direct read error: {e}")
                time.sleep(1.0)

    def get_raw_data(self) -> Dict[str, str]:
        """Get all raw VE.Direct data."""
        with self._lock:
            return self._data.copy()

    def get_value(self, key: str, default: Any = None) -> Any:
        """Get a specific value from VE.Direct data."""
        with self._lock:
            return self._data.get(key, default)

    def get_float(self, key: str, scale: float = 1.0) -> Optional[float]:
        """Get a float value, optionally scaled."""
        value = self.get_value(key)
        if value is not None:
            try:
                return float(value) * scale
            except ValueError:
                pass
        return None


class VictronMPPT(VictronDevice, ChargingSource):
    """
    Victron MPPT Solar Charge Controller via VE.Direct.

    Reads solar panel output and controller state.
    """

    def __init__(
        self,
        port: str,
        device_id: str,
        name: str,
        max_power: float = 0.0,
        panel_count: int = 1,
    ):
        """
        Initialize Victron MPPT.

        Args:
            port: Serial port
            device_id: Unique identifier
            name: Human-readable name
            max_power: Maximum rated power
            panel_count: Number of solar panels
        """
        VictronDevice.__init__(self, port, device_id, name)
        ChargingSource.__init__(
            self, device_id, name,
            ChargingSourceType.SOLAR, max_power
        )
        self.panel_count = panel_count

    def read(self) -> Optional[ChargingReading]:
        """Read current MPPT state."""
        if time.time() - self._last_update > 5.0:
            # Data too old
            return None

        voltage = self.get_float("V", 0.001)  # mV to V
        current = self.get_float("I", 0.001)  # mA to A
        pv_voltage = self.get_float("VPV", 0.001)  # mV to V
        pv_power = self.get_float("PPV")  # Already in W

        if voltage is None:
            return None

        # Get daily yields
        yield_today = self.get_float("H20", 0.01)  # 0.01 kWh to Wh
        yield_total = self.get_float("H19", 0.01)  # 0.01 kWh to Wh
        max_power_today = self.get_float("H21")

        # Get charge state
        cs_code = self.get_value("CS")
        charge_state = ChargeState.UNKNOWN
        if cs_code:
            try:
                charge_state = self.CHARGE_STATES.get(int(cs_code), ChargeState.UNKNOWN)
            except ValueError:
                pass

        # Calculate power if not provided
        if pv_power is None and current is not None:
            pv_power = voltage * current if current > 0 else 0

        reading = ChargingReading(
            source_id=self.source_id,
            source_name=self.name,
            source_type=self.source_type,
            voltage=voltage,
            current=current or 0.0,
            power=pv_power or 0.0,
            energy_today=yield_today or self._energy_today,
            energy_total=yield_total or self._energy_total,
            is_active=(current or 0) > 0.1,
            input_voltage=pv_voltage,
            input_power=pv_power,
            max_power_today=max_power_today or self._max_power_today,
            timestamp=time.time(),
        )

        self.update_statistics(reading)
        return reading


class VictronBMV(VictronDevice):
    """
    Victron BMV Battery Monitor via VE.Direct.

    Reads battery bank state including SOC, voltage, current.
    """

    def __init__(
        self,
        port: str,
        device_id: str,
        name: str,
        battery_bank: Optional[BatteryBank] = None,
    ):
        """
        Initialize Victron BMV.

        Args:
            port: Serial port
            device_id: Unique identifier
            name: Human-readable name
            battery_bank: Associated battery bank for updates
        """
        super().__init__(port, device_id, name)
        self.battery_bank = battery_bank

    def read(self) -> Optional[BatteryReading]:
        """Read current battery state."""
        if time.time() - self._last_update > 5.0:
            return None

        voltage = self.get_float("V", 0.001)  # mV to V
        current = self.get_float("I", 0.001)  # mA to A
        soc = self.get_float("SOC", 0.1)  # 0.1% steps
        power = self.get_float("P")  # Already in W
        consumed_ah = self.get_float("CE", 0.001)  # mAh to Ah
        ttg = self.get_value("TTG")  # Time to go in minutes

        if voltage is None:
            return None

        time_to_empty = None
        if ttg and ttg != "---":
            try:
                time_to_empty = int(ttg) / 60.0  # Minutes to hours
            except ValueError:
                pass

        # Update battery bank if configured
        if self.battery_bank:
            return self.battery_bank.update(
                voltage=voltage,
                current=current or 0.0,
                soc=soc,
            )

        # Return reading without bank
        return BatteryReading(
            bank_id=self.device_id,
            bank_name=self.name,
            voltage=voltage,
            current=current or 0.0,
            soc=soc or 0.0,
            power=power or (voltage * (current or 0)),
            consumed_ah=consumed_ah or 0.0,
            time_to_empty=time_to_empty,
            timestamp=time.time(),
        )


class AlternatorMonitor(ChargingSource):
    """
    Engine alternator charging monitor.

    Uses a shunt-based current sensor to track alternator output.
    """

    def __init__(
        self,
        source_id: str,
        name: str,
        max_power: float,
        engine_running_callback: Optional[Callable[[], bool]] = None,
    ):
        """
        Initialize alternator monitor.

        Args:
            source_id: Unique identifier
            name: Human-readable name
            max_power: Maximum alternator power
            engine_running_callback: Function to check if engine is running
        """
        super().__init__(source_id, name, ChargingSourceType.ALTERNATOR, max_power)
        self._engine_running_callback = engine_running_callback
        self._voltage = 0.0
        self._current = 0.0

    def update(self, voltage: float, current: float) -> ChargingReading:
        """
        Update alternator readings.

        Args:
            voltage: Output voltage
            current: Output current
        """
        self._voltage = voltage
        self._current = current
        self._is_active = current > 0.5

        reading = ChargingReading(
            source_id=self.source_id,
            source_name=self.name,
            source_type=self.source_type,
            voltage=voltage,
            current=current,
            power=voltage * current,
            energy_today=self._energy_today,
            energy_total=self._energy_total,
            is_active=self._is_active,
            max_power_today=self._max_power_today,
            timestamp=time.time(),
        )

        self.update_statistics(reading)
        return reading

    def read(self) -> Optional[ChargingReading]:
        """Read current alternator state."""
        return self._last_reading


class ShorePowerMonitor(ChargingSource):
    """
    Shore power connection monitor.

    Tracks when connected to shore power and charging current.
    """

    def __init__(
        self,
        source_id: str,
        name: str,
        max_power: float = 3000.0,  # Typical 30A @ 120V
        detection_gpio: Optional[int] = None,
    ):
        """
        Initialize shore power monitor.

        Args:
            source_id: Unique identifier
            name: Human-readable name
            max_power: Maximum shore power capacity
            detection_gpio: GPIO pin for shore power detection
        """
        super().__init__(source_id, name, ChargingSourceType.SHORE_POWER, max_power)
        self.detection_gpio = detection_gpio
        self._connected = False
        self._voltage = 0.0
        self._current = 0.0

    def update(
        self,
        connected: bool,
        voltage: float = 0.0,
        current: float = 0.0,
    ) -> ChargingReading:
        """Update shore power state."""
        self._connected = connected
        self._voltage = voltage
        self._current = current
        self._is_active = connected and current > 0.1

        reading = ChargingReading(
            source_id=self.source_id,
            source_name=self.name,
            source_type=self.source_type,
            voltage=voltage,
            current=current,
            power=voltage * current if connected else 0,
            energy_today=self._energy_today,
            energy_total=self._energy_total,
            is_active=self._is_active,
            max_power_today=self._max_power_today,
            timestamp=time.time(),
        )

        self.update_statistics(reading)
        return reading

    def read(self) -> Optional[ChargingReading]:
        """Read current shore power state."""
        return self._last_reading

    def is_connected(self) -> bool:
        """Check if connected to shore power."""
        return self._connected


class WindGeneratorMonitor(ChargingSource):
    """
    Wind generator monitor.

    Tracks wind generator output with wind speed correlation.
    """

    def __init__(
        self,
        source_id: str,
        name: str,
        max_power: float,
        cut_in_speed: float = 3.0,  # m/s
        rated_speed: float = 12.0,  # m/s
    ):
        """
        Initialize wind generator monitor.

        Args:
            source_id: Unique identifier
            name: Human-readable name
            max_power: Maximum rated power
            cut_in_speed: Minimum wind speed for generation
            rated_speed: Wind speed at rated power
        """
        super().__init__(source_id, name, ChargingSourceType.WIND, max_power)
        self.cut_in_speed = cut_in_speed
        self.rated_speed = rated_speed
        self._wind_speed = 0.0
        self._voltage = 0.0
        self._current = 0.0

    def update(
        self,
        voltage: float,
        current: float,
        wind_speed: Optional[float] = None,
    ) -> ChargingReading:
        """Update wind generator readings."""
        self._voltage = voltage
        self._current = current
        self._wind_speed = wind_speed or 0.0
        self._is_active = current > 0.1

        reading = ChargingReading(
            source_id=self.source_id,
            source_name=self.name,
            source_type=self.source_type,
            voltage=voltage,
            current=current,
            power=voltage * current,
            energy_today=self._energy_today,
            energy_total=self._energy_total,
            is_active=self._is_active,
            max_power_today=self._max_power_today,
            timestamp=time.time(),
        )

        self.update_statistics(reading)
        return reading

    def read(self) -> Optional[ChargingReading]:
        """Read current wind generator state."""
        return self._last_reading


class EnergyMonitor:
    """
    Central energy monitoring coordinator.

    Aggregates data from all battery banks and charging sources.
    Provides unified view of vessel energy state.
    """

    def __init__(self, node_id: str = "energy-monitor"):
        """Initialize energy monitor."""
        self.node_id = node_id

        self.battery_banks: Dict[str, BatteryBank] = {}
        self.charging_sources: Dict[str, ChargingSource] = {}
        self.victron_devices: Dict[str, VictronDevice] = {}

        self._mqtt_client = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._update_interval = 1.0

        # Data storage path
        self.data_path = Path.home() / ".openhelm" / "energy"
        self.data_path.mkdir(parents=True, exist_ok=True)

    def add_battery_bank(self, bank: BatteryBank) -> None:
        """Add a battery bank to monitor."""
        self.battery_banks[bank.bank_id] = bank
        logger.info(f"Added battery bank: {bank.name}")

    def add_charging_source(self, source: ChargingSource) -> None:
        """Add a charging source to monitor."""
        self.charging_sources[source.source_id] = source
        logger.info(f"Added charging source: {source.name}")

    def add_victron_device(self, device: VictronDevice) -> None:
        """Add a Victron device."""
        self.victron_devices[device.device_id] = device

        # Also add as charging source if applicable
        if isinstance(device, ChargingSource):
            self.add_charging_source(device)

        logger.info(f"Added Victron device: {device.name}")

    def start(self) -> None:
        """Start energy monitoring."""
        if self._running:
            return

        self._running = True

        # Start Victron devices
        for device in self.victron_devices.values():
            device.start_reading()

        # Start update thread
        self._thread = threading.Thread(target=self._update_loop, daemon=True)
        self._thread.start()

        logger.info("Energy monitoring started")

    def stop(self) -> None:
        """Stop energy monitoring."""
        self._running = False

        # Stop Victron devices
        for device in self.victron_devices.values():
            device.stop_reading()

        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

        logger.info("Energy monitoring stopped")

    def _update_loop(self) -> None:
        """Background update loop."""
        while self._running:
            try:
                self._update_readings()
            except Exception as e:
                logger.error(f"Energy update error: {e}")

            time.sleep(self._update_interval)

    def _update_readings(self) -> None:
        """Update all readings."""
        # Read from Victron devices
        for device in self.victron_devices.values():
            if isinstance(device, VictronBMV):
                reading = device.read()
                if reading and self._mqtt_client:
                    self._publish_battery_reading(reading)
            elif isinstance(device, VictronMPPT):
                reading = device.read()
                if reading and self._mqtt_client:
                    self._publish_charging_reading(reading)

    def _publish_battery_reading(self, reading: BatteryReading) -> None:
        """Publish battery reading via MQTT."""
        if not self._mqtt_client:
            return

        topic = f"openhelm/energy/battery/{reading.bank_id}"
        payload = {
            "bank_id": reading.bank_id,
            "name": reading.bank_name,
            "voltage": reading.voltage,
            "current": reading.current,
            "soc": reading.soc,
            "power": reading.power,
            "temperature": reading.temperature,
            "charge_state": reading.charge_state.value,
            "time_to_empty": reading.time_to_empty,
            "time_to_full": reading.time_to_full,
            "timestamp": reading.timestamp,
        }
        self._mqtt_client.publish(topic, payload)

    def _publish_charging_reading(self, reading: ChargingReading) -> None:
        """Publish charging reading via MQTT."""
        if not self._mqtt_client:
            return

        topic = f"openhelm/energy/charging/{reading.source_id}"
        payload = {
            "source_id": reading.source_id,
            "name": reading.source_name,
            "type": reading.source_type.value,
            "voltage": reading.voltage,
            "current": reading.current,
            "power": reading.power,
            "energy_today": reading.energy_today,
            "is_active": reading.is_active,
            "input_voltage": reading.input_voltage,
            "input_power": reading.input_power,
            "timestamp": reading.timestamp,
        }
        self._mqtt_client.publish(topic, payload)

    def get_total_battery_state(self) -> Dict[str, Any]:
        """Get aggregated battery state across all banks."""
        total_capacity = 0.0
        total_remaining = 0.0
        total_power = 0.0
        weighted_soc = 0.0

        readings = []

        for bank in self.battery_banks.values():
            if bank._last_reading:
                reading = BatteryReading(
                    bank_id=bank.bank_id,
                    bank_name=bank.name,
                    voltage=bank._last_voltage,
                    current=bank._last_current,
                    soc=bank._soc,
                    temperature=bank._temperature,
                    power=bank._last_voltage * bank._last_current,
                    consumed_ah=bank._consumed_ah,
                    remaining_ah=(bank._soc / 100.0) * bank.capacity_ah,
                    charge_state=bank._charge_state,
                    timestamp=bank._last_update,
                )
                readings.append(reading)

                total_capacity += bank.capacity_ah
                remaining = (bank._soc / 100.0) * bank.capacity_ah
                total_remaining += remaining
                total_power += reading.power

        if total_capacity > 0:
            weighted_soc = (total_remaining / total_capacity) * 100

        return {
            "total_capacity_ah": total_capacity,
            "total_remaining_ah": total_remaining,
            "total_soc": weighted_soc,
            "total_power": total_power,
            "banks": readings,
        }

    def get_total_charging_state(self) -> Dict[str, Any]:
        """Get aggregated charging state across all sources."""
        total_power = 0.0
        total_energy_today = 0.0
        active_sources = []

        readings = []

        for source in self.charging_sources.values():
            reading = source.read()
            if reading:
                readings.append(reading)
                total_power += reading.power
                total_energy_today += reading.energy_today

                if reading.is_active:
                    active_sources.append(reading.source_type.value)

        return {
            "total_power": total_power,
            "total_energy_today": total_energy_today,
            "active_sources": active_sources,
            "sources": readings,
        }

    def set_mqtt_client(self, mqtt_client) -> None:
        """Set MQTT client for publishing data."""
        self._mqtt_client = mqtt_client

    def __enter__(self) -> "EnergyMonitor":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()

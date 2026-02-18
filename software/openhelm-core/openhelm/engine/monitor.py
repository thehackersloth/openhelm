"""
Engine Monitor - Main monitoring class

Reads engine data from the Engine Monitor HAT via I2C
and provides unified engine status regardless of engine type.
"""

import asyncio
import logging
from enum import IntFlag, Enum
from dataclasses import dataclass, field
from typing import Optional, Callable, Dict, List
from datetime import datetime, timedelta

try:
    import smbus2 as smbus
except ImportError:
    smbus = None

logger = logging.getLogger(__name__)


class EngineAlarm(IntFlag):
    """Engine alarm conditions"""
    NONE = 0
    COOLANT_WARN = 0x01      # Coolant temp warning
    COOLANT_HIGH = 0x02      # Coolant temp critical
    OIL_PRESS_WARN = 0x04    # Oil pressure warning
    OIL_PRESS_LOW = 0x08     # Oil pressure critical
    OVERSPEED = 0x10         # RPM too high
    EXHAUST_HIGH = 0x20      # Exhaust temp high
    NO_CHARGE = 0x40         # Alternator not charging
    LOW_FUEL = 0x80          # Fuel level low


class EngineState(Enum):
    """Engine running state"""
    STOPPED = 0
    STARTING = 1
    RUNNING = 2
    STOPPING = 3
    ALARM = 4


@dataclass
class EngineData:
    """Complete engine status snapshot"""
    state: EngineState
    rpm: float
    coolant_temp: float          # Celsius
    oil_temp: float              # Celsius
    oil_pressure: float          # PSI
    exhaust_temp: float          # Celsius
    fuel_level: float            # Percent (0-100)
    alternator_voltage: float    # Volts
    alternator_current: float    # Amps
    engine_hours: float          # Total hours
    alarms: EngineAlarm
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def is_running(self) -> bool:
        return self.state == EngineState.RUNNING

    @property
    def has_alarms(self) -> bool:
        return self.alarms != EngineAlarm.NONE

    @property
    def coolant_temp_f(self) -> float:
        return self.coolant_temp * 9/5 + 32

    @property
    def oil_pressure_bar(self) -> float:
        return self.oil_pressure * 0.0689476

    def to_dict(self) -> dict:
        return {
            "state": self.state.name,
            "rpm": self.rpm,
            "coolant_temp_c": self.coolant_temp,
            "coolant_temp_f": self.coolant_temp_f,
            "oil_temp_c": self.oil_temp,
            "oil_pressure_psi": self.oil_pressure,
            "oil_pressure_bar": self.oil_pressure_bar,
            "exhaust_temp_c": self.exhaust_temp,
            "fuel_level_pct": self.fuel_level,
            "alternator_voltage": self.alternator_voltage,
            "alternator_current": self.alternator_current,
            "engine_hours": self.engine_hours,
            "alarms": int(self.alarms),
            "alarm_names": [a.name for a in EngineAlarm if a in self.alarms and a != EngineAlarm.NONE],
            "timestamp": self.timestamp.isoformat()
        }


class EngineMonitor:
    """
    Universal engine monitoring system.

    Reads data from the Engine Monitor HAT and provides
    unified engine status with alarm monitoring.

    Supports:
    - NMEA 2000 modern engines (via CAN)
    - Legacy analog senders (Lehman, VDO, etc.)
    - Custom calibrated sensors (OM616, etc.)

    Usage:
        from openhelm.engine import EngineMonitor, BUILTIN_PROFILES

        monitor = EngineMonitor()
        monitor.set_profile(BUILTIN_PROFILES['lehman'])
        await monitor.connect()

        # Get current data
        data = await monitor.read()
        print(f"RPM: {data.rpm}, Coolant: {data.coolant_temp}C")

        # Set alarm callback
        monitor.on_alarm(lambda alarm, data: print(f"ALARM: {alarm}"))
    """

    # I2C registers (match firmware)
    REG_STATUS = 0x00
    REG_RPM_L = 0x01
    REG_RPM_H = 0x02
    REG_COOLANT_L = 0x03
    REG_COOLANT_H = 0x04
    REG_OIL_TEMP_L = 0x05
    REG_OIL_TEMP_H = 0x06
    REG_OIL_PRESS_L = 0x07
    REG_OIL_PRESS_H = 0x08
    REG_EXHAUST_L = 0x09
    REG_EXHAUST_H = 0x0A
    REG_FUEL_L = 0x0B
    REG_FUEL_H = 0x0C
    REG_ALT_VOLTS = 0x0D
    REG_ALT_AMPS = 0x0E
    REG_HOURS_0 = 0x0F
    REG_HOURS_1 = 0x10
    REG_HOURS_2 = 0x11
    REG_HOURS_3 = 0x12
    REG_ALARMS = 0x13
    REG_PROFILE = 0x14

    def __init__(
        self,
        i2c_bus: int = 1,
        i2c_addr: int = 0x50,
        update_rate_hz: float = 2.0
    ):
        self.i2c_bus = i2c_bus
        self.i2c_addr = i2c_addr
        self.update_rate = update_rate_hz

        self._bus: Optional[smbus.SMBus] = None
        self._profile = None
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # Latest data
        self._data: Optional[EngineData] = None

        # Callbacks
        self._alarm_callbacks: List[Callable[[EngineAlarm, EngineData], None]] = []
        self._data_callbacks: List[Callable[[EngineData], None]] = []

        # Alarm state tracking
        self._active_alarms = EngineAlarm.NONE
        self._alarm_acknowledged = EngineAlarm.NONE

        # Running state detection
        self._rpm_threshold = 100  # RPM to consider engine running
        self._last_state = EngineState.STOPPED

    def set_profile(self, profile):
        """Set engine profile for calibration"""
        self._profile = profile
        logger.info(f"Engine profile set: {profile.name}")

    async def connect(self) -> bool:
        """Connect to Engine Monitor HAT"""
        if smbus is None:
            logger.error("smbus2 not installed - pip install smbus2")
            return False

        try:
            self._bus = smbus.SMBus(self.i2c_bus)

            # Try to read status register
            status = self._bus.read_byte_data(self.i2c_addr, self.REG_STATUS)
            logger.info(f"Connected to Engine Monitor HAT, status: {status:#04x}")

            return True

        except Exception as e:
            logger.error(f"Failed to connect to Engine Monitor: {e}")
            return False

    def disconnect(self):
        """Disconnect from HAT"""
        if self._bus:
            self._bus.close()
            self._bus = None

    async def start_monitoring(self):
        """Start continuous monitoring"""
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("Engine monitoring started")

    async def stop_monitoring(self):
        """Stop monitoring"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Engine monitoring stopped")

    def on_alarm(self, callback: Callable[[EngineAlarm, EngineData], None]):
        """Register alarm callback"""
        self._alarm_callbacks.append(callback)

    def on_data(self, callback: Callable[[EngineData], None]):
        """Register data update callback"""
        self._data_callbacks.append(callback)

    def acknowledge_alarm(self, alarm: EngineAlarm = None):
        """Acknowledge alarm (silence until condition clears and returns)"""
        if alarm is None:
            self._alarm_acknowledged = self._active_alarms
        else:
            self._alarm_acknowledged |= alarm

    async def read(self) -> Optional[EngineData]:
        """Read current engine data"""
        if not self._bus:
            return None

        try:
            # Read all data registers in one block
            data = self._bus.read_i2c_block_data(self.i2c_addr, self.REG_STATUS, 20)

            # Parse data
            rpm = (data[2] << 8 | data[1])
            coolant_raw = (data[4] << 8 | data[3])
            oil_temp_raw = (data[6] << 8 | data[5])
            oil_press_raw = (data[8] << 8 | data[7])
            exhaust_raw = (data[10] << 8 | data[9])
            fuel_raw = (data[12] << 8 | data[11])
            alt_volts_raw = data[13]
            alt_amps_raw = data[14]
            hours_raw = (data[18] << 24 | data[17] << 16 | data[16] << 8 | data[15])
            alarms = EngineAlarm(data[19])

            # Convert raw values using profile calibration
            if self._profile:
                coolant_temp = self._profile.convert_temperature(coolant_raw, 'coolant')
                oil_temp = self._profile.convert_temperature(oil_temp_raw, 'oil')
                oil_pressure = self._profile.convert_pressure(oil_press_raw)
                fuel_level = self._profile.convert_fuel_level(fuel_raw)
            else:
                # Default linear scaling
                coolant_temp = coolant_raw * 0.1 - 40  # 0.1C/bit, -40C offset
                oil_temp = oil_temp_raw * 0.1 - 40
                oil_pressure = oil_press_raw * 0.1    # 0.1 PSI/bit
                fuel_level = fuel_raw * 100 / 1024    # 10-bit ADC

            # Exhaust temp from thermocouple (MAX31855)
            exhaust_temp = exhaust_raw * 0.25  # 0.25C resolution

            # Alternator
            alt_volts = alt_volts_raw * 0.1   # 0.1V/bit
            alt_amps = alt_amps_raw * 0.5     # 0.5A/bit

            # Engine hours (0.1 hour resolution)
            engine_hours = hours_raw / 10.0

            # Determine state
            if rpm > self._rpm_threshold:
                state = EngineState.RUNNING
            elif rpm > 20:
                state = EngineState.STARTING
            elif alarms != EngineAlarm.NONE:
                state = EngineState.ALARM
            else:
                state = EngineState.STOPPED

            self._data = EngineData(
                state=state,
                rpm=rpm,
                coolant_temp=coolant_temp,
                oil_temp=oil_temp,
                oil_pressure=oil_pressure,
                exhaust_temp=exhaust_temp,
                fuel_level=fuel_level,
                alternator_voltage=alt_volts,
                alternator_current=alt_amps,
                engine_hours=engine_hours,
                alarms=alarms
            )

            return self._data

        except Exception as e:
            logger.error(f"Failed to read engine data: {e}")
            return None

    async def _monitor_loop(self):
        """Continuous monitoring loop"""
        interval = 1.0 / self.update_rate

        while self._running:
            try:
                data = await self.read()

                if data:
                    # Check for new alarms
                    new_alarms = data.alarms & ~self._active_alarms & ~self._alarm_acknowledged

                    if new_alarms:
                        for callback in self._alarm_callbacks:
                            try:
                                callback(new_alarms, data)
                            except Exception as e:
                                logger.error(f"Alarm callback error: {e}")

                    # Clear acknowledged alarms when condition clears
                    cleared = self._alarm_acknowledged & ~data.alarms
                    self._alarm_acknowledged &= ~cleared

                    self._active_alarms = data.alarms

                    # Notify data callbacks
                    for callback in self._data_callbacks:
                        try:
                            callback(data)
                        except Exception as e:
                            logger.error(f"Data callback error: {e}")

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")
                await asyncio.sleep(interval)

    def get_latest(self) -> Optional[EngineData]:
        """Get latest engine data without new read"""
        return self._data

    def is_running(self) -> bool:
        """Check if engine is running"""
        if self._data:
            return self._data.is_running
        return False

    def get_runtime(self) -> Optional[timedelta]:
        """Get current runtime session (since last start)"""
        # This would track start time and calculate runtime
        # Placeholder - would need persistent tracking
        return None

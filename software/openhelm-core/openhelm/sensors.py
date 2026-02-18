"""
Sensor reading helpers for OpenHelm.

Provides classes for reading various sensors:
- I2C sensor base class
- 1-Wire temperature sensors
- ADC reading
"""

import logging
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Try to import smbus2 for I2C support
try:
    import smbus2
    HAS_SMBUS = True
except ImportError:
    HAS_SMBUS = False
    logger.warning("smbus2 not available - I2C sensors will not work")


@dataclass
class SensorReading:
    """Container for a sensor reading."""
    sensor_id: str
    sensor_type: str
    value: float
    unit: str
    timestamp: float
    raw_value: Optional[Any] = None
    metadata: Optional[Dict[str, Any]] = None


class BaseSensor(ABC):
    """Abstract base class for all sensors."""

    def __init__(self, sensor_id: str, sensor_type: str):
        """
        Initialize sensor.

        Args:
            sensor_id: Unique identifier for this sensor
            sensor_type: Type of sensor (temperature, humidity, etc.)
        """
        self.sensor_id = sensor_id
        self.sensor_type = sensor_type
        self._last_reading: Optional[SensorReading] = None

    @abstractmethod
    def read(self) -> Optional[SensorReading]:
        """
        Read current sensor value.

        Returns:
            SensorReading object or None on error
        """
        pass

    @property
    def last_reading(self) -> Optional[SensorReading]:
        """Get the last reading from this sensor."""
        return self._last_reading

    def read_value(self) -> Optional[float]:
        """
        Read only the value.

        Returns:
            Sensor value or None on error
        """
        reading = self.read()
        return reading.value if reading else None


class I2CSensor(BaseSensor):
    """
    Base class for I2C sensors.

    Provides common I2C operations for derived sensor classes.
    """

    def __init__(
        self,
        sensor_id: str,
        sensor_type: str,
        address: int,
        bus: int = 1,
    ):
        """
        Initialize I2C sensor.

        Args:
            sensor_id: Unique identifier
            sensor_type: Type of sensor
            address: I2C address (e.g., 0x40)
            bus: I2C bus number (usually 1 on Raspberry Pi)
        """
        super().__init__(sensor_id, sensor_type)
        self.address = address
        self.bus_num = bus
        self._bus: Optional["smbus2.SMBus"] = None

    def open(self) -> bool:
        """
        Open I2C bus.

        Returns:
            True if successful
        """
        if not HAS_SMBUS:
            logger.error("smbus2 not available")
            return False

        try:
            self._bus = smbus2.SMBus(self.bus_num)
            return True
        except Exception as e:
            logger.error(f"Failed to open I2C bus {self.bus_num}: {e}")
            return False

    def close(self) -> None:
        """Close I2C bus."""
        if self._bus:
            self._bus.close()
            self._bus = None

    def read_byte(self, register: int) -> Optional[int]:
        """Read a single byte from a register."""
        if not self._bus:
            if not self.open():
                return None
        try:
            return self._bus.read_byte_data(self.address, register)
        except Exception as e:
            logger.error(f"I2C read error: {e}")
            return None

    def read_word(self, register: int, little_endian: bool = False) -> Optional[int]:
        """Read a 16-bit word from a register."""
        if not self._bus:
            if not self.open():
                return None
        try:
            if little_endian:
                return self._bus.read_word_data(self.address, register)
            else:
                # Big endian - swap bytes
                raw = self._bus.read_word_data(self.address, register)
                return ((raw & 0xFF) << 8) | ((raw >> 8) & 0xFF)
        except Exception as e:
            logger.error(f"I2C read error: {e}")
            return None

    def read_block(self, register: int, length: int) -> Optional[List[int]]:
        """Read a block of bytes from a register."""
        if not self._bus:
            if not self.open():
                return None
        try:
            return self._bus.read_i2c_block_data(self.address, register, length)
        except Exception as e:
            logger.error(f"I2C read error: {e}")
            return None

    def write_byte(self, register: int, value: int) -> bool:
        """Write a single byte to a register."""
        if not self._bus:
            if not self.open():
                return False
        try:
            self._bus.write_byte_data(self.address, register, value)
            return True
        except Exception as e:
            logger.error(f"I2C write error: {e}")
            return False

    def write_word(self, register: int, value: int, little_endian: bool = False) -> bool:
        """Write a 16-bit word to a register."""
        if not self._bus:
            if not self.open():
                return False
        try:
            if not little_endian:
                # Swap for big endian
                value = ((value & 0xFF) << 8) | ((value >> 8) & 0xFF)
            self._bus.write_word_data(self.address, register, value)
            return True
        except Exception as e:
            logger.error(f"I2C write error: {e}")
            return False

    def read(self) -> Optional[SensorReading]:
        """Default read implementation - should be overridden."""
        raise NotImplementedError("Subclasses must implement read()")

    def __enter__(self) -> "I2CSensor":
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()


class OneWireTemperature(BaseSensor):
    """
    1-Wire temperature sensor reader (DS18B20, etc.).

    Reads from /sys/bus/w1/devices/<sensor_id>/temperature or w1_slave.
    """

    W1_PATH = Path("/sys/bus/w1/devices")

    def __init__(
        self,
        sensor_id: str,
        base_path: Optional[str] = None,
    ):
        """
        Initialize 1-Wire temperature sensor.

        Args:
            sensor_id: 1-Wire sensor ID (e.g., "28-0000123456")
            base_path: Override default 1-Wire path
        """
        super().__init__(sensor_id, "temperature")
        self.base_path = Path(base_path) if base_path else self.W1_PATH

    @classmethod
    def discover(
        cls,
        base_path: Optional[str] = None,
    ) -> List["OneWireTemperature"]:
        """
        Discover all 1-Wire temperature sensors.

        Args:
            base_path: Override default 1-Wire path

        Returns:
            List of OneWireTemperature instances
        """
        path = Path(base_path) if base_path else cls.W1_PATH
        sensors = []

        if not path.exists():
            logger.warning(f"1-Wire path does not exist: {path}")
            return sensors

        for device_dir in path.iterdir():
            if device_dir.name.startswith("28-"):  # DS18B20 family code
                sensors.append(cls(device_dir.name, str(path)))
                logger.info(f"Discovered 1-Wire sensor: {device_dir.name}")

        return sensors

    def read(self) -> Optional[SensorReading]:
        """
        Read temperature from sensor.

        Returns:
            SensorReading with temperature in Celsius, or None on error
        """
        sensor_path = self.base_path / self.sensor_id

        # Try reading from 'temperature' file first (newer kernels)
        temp_file = sensor_path / "temperature"
        if temp_file.exists():
            try:
                with open(temp_file, "r") as f:
                    raw_value = int(f.read().strip())
                    temperature = raw_value / 1000.0
                    self._last_reading = SensorReading(
                        sensor_id=self.sensor_id,
                        sensor_type=self.sensor_type,
                        value=temperature,
                        unit="C",
                        timestamp=time.time(),
                        raw_value=raw_value,
                    )
                    return self._last_reading
            except Exception as e:
                logger.error(f"Failed to read temperature file: {e}")

        # Fall back to w1_slave file
        slave_file = sensor_path / "w1_slave"
        if slave_file.exists():
            try:
                with open(slave_file, "r") as f:
                    lines = f.readlines()

                if len(lines) >= 2:
                    # Check CRC
                    if "YES" not in lines[0]:
                        logger.warning(f"CRC error for sensor {self.sensor_id}")
                        return None

                    # Extract temperature
                    pos = lines[1].find("t=")
                    if pos != -1:
                        raw_value = int(lines[1][pos + 2:])
                        temperature = raw_value / 1000.0
                        self._last_reading = SensorReading(
                            sensor_id=self.sensor_id,
                            sensor_type=self.sensor_type,
                            value=temperature,
                            unit="C",
                            timestamp=time.time(),
                            raw_value=raw_value,
                        )
                        return self._last_reading
            except Exception as e:
                logger.error(f"Failed to read w1_slave file: {e}")

        return None

    def read_fahrenheit(self) -> Optional[float]:
        """
        Read temperature in Fahrenheit.

        Returns:
            Temperature in Fahrenheit or None on error
        """
        reading = self.read()
        if reading:
            return (reading.value * 9.0 / 5.0) + 32.0
        return None


class ADCReader(BaseSensor):
    """
    Generic ADC reader for analog sensors.

    Supports reading from:
    - sysfs IIO interface
    - MCP3008/MCP3208 via SPI (requires spidev)
    - ADS1115 via I2C
    """

    def __init__(
        self,
        sensor_id: str,
        channel: int,
        sensor_type: str = "voltage",
        vref: float = 3.3,
        resolution: int = 12,
        scale: float = 1.0,
        offset: float = 0.0,
        unit: str = "V",
    ):
        """
        Initialize ADC reader.

        Args:
            sensor_id: Unique identifier
            channel: ADC channel number
            sensor_type: Type of sensor being read
            vref: Reference voltage
            resolution: ADC resolution in bits
            scale: Scaling factor for raw value
            offset: Offset to add after scaling
            unit: Unit of measurement
        """
        super().__init__(sensor_id, sensor_type)
        self.channel = channel
        self.vref = vref
        self.resolution = resolution
        self.max_value = (1 << resolution) - 1
        self.scale = scale
        self.offset = offset
        self.unit = unit

        # IIO path
        self.iio_path: Optional[Path] = None
        self._find_iio_device()

    def _find_iio_device(self) -> None:
        """Find IIO device path."""
        iio_base = Path("/sys/bus/iio/devices")
        if not iio_base.exists():
            return

        for device in iio_base.iterdir():
            channel_file = device / f"in_voltage{self.channel}_raw"
            if channel_file.exists():
                self.iio_path = device
                logger.info(f"Found IIO device: {device}")
                return

    def read(self) -> Optional[SensorReading]:
        """
        Read ADC value.

        Returns:
            SensorReading or None on error
        """
        raw_value = self.read_raw()
        if raw_value is None:
            return None

        # Convert to voltage
        voltage = (raw_value / self.max_value) * self.vref

        # Apply scale and offset
        value = (voltage * self.scale) + self.offset

        self._last_reading = SensorReading(
            sensor_id=self.sensor_id,
            sensor_type=self.sensor_type,
            value=value,
            unit=self.unit,
            timestamp=time.time(),
            raw_value=raw_value,
            metadata={
                "channel": self.channel,
                "voltage": voltage,
            },
        )
        return self._last_reading

    def read_raw(self) -> Optional[int]:
        """
        Read raw ADC value.

        Returns:
            Raw ADC value or None on error
        """
        if self.iio_path:
            return self._read_iio()
        return None

    def _read_iio(self) -> Optional[int]:
        """Read from IIO interface."""
        if not self.iio_path:
            return None

        raw_file = self.iio_path / f"in_voltage{self.channel}_raw"
        try:
            with open(raw_file, "r") as f:
                return int(f.read().strip())
        except Exception as e:
            logger.error(f"Failed to read IIO: {e}")
            return None

    def read_voltage(self) -> Optional[float]:
        """
        Read voltage directly.

        Returns:
            Voltage or None on error
        """
        raw = self.read_raw()
        if raw is not None:
            return (raw / self.max_value) * self.vref
        return None


class SensorManager:
    """Manager for multiple sensors."""

    def __init__(self):
        """Initialize sensor manager."""
        self.sensors: Dict[str, BaseSensor] = {}

    def add_sensor(self, sensor: BaseSensor) -> None:
        """Add a sensor to the manager."""
        self.sensors[sensor.sensor_id] = sensor

    def remove_sensor(self, sensor_id: str) -> None:
        """Remove a sensor from the manager."""
        self.sensors.pop(sensor_id, None)

    def read_all(self) -> Dict[str, SensorReading]:
        """
        Read all sensors.

        Returns:
            Dict mapping sensor_id to SensorReading
        """
        readings = {}
        for sensor_id, sensor in self.sensors.items():
            reading = sensor.read()
            if reading:
                readings[sensor_id] = reading
        return readings

    def read_sensor(self, sensor_id: str) -> Optional[SensorReading]:
        """
        Read a specific sensor.

        Args:
            sensor_id: Sensor identifier

        Returns:
            SensorReading or None
        """
        sensor = self.sensors.get(sensor_id)
        if sensor:
            return sensor.read()
        return None

    def discover_1wire(self) -> List[OneWireTemperature]:
        """
        Discover and add 1-Wire temperature sensors.

        Returns:
            List of discovered sensors
        """
        sensors = OneWireTemperature.discover()
        for sensor in sensors:
            self.add_sensor(sensor)
        return sensors

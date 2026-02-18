"""
Power HAT interface for OpenHelm.

Provides:
- INA3221 power monitor reading
- Load switch control
- Shutdown handler
"""

import logging
import os
import signal
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from openhelm.sensors import I2CSensor, SensorReading
from openhelm.config import PowerConfig

logger = logging.getLogger(__name__)

# Try to import GPIO libraries
try:
    import RPi.GPIO as GPIO
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False
    logger.debug("RPi.GPIO not available - GPIO features disabled")


# INA3221 Register definitions
INA3221_CONFIG = 0x00
INA3221_SHUNT_VOLTAGE_CH1 = 0x01
INA3221_BUS_VOLTAGE_CH1 = 0x02
INA3221_SHUNT_VOLTAGE_CH2 = 0x03
INA3221_BUS_VOLTAGE_CH2 = 0x04
INA3221_SHUNT_VOLTAGE_CH3 = 0x05
INA3221_BUS_VOLTAGE_CH3 = 0x06
INA3221_MANUFACTURER_ID = 0xFE
INA3221_DIE_ID = 0xFF

# INA3221 Configuration bits
INA3221_CONFIG_ENABLE_CH1 = 0x4000
INA3221_CONFIG_ENABLE_CH2 = 0x2000
INA3221_CONFIG_ENABLE_CH3 = 0x1000
INA3221_CONFIG_AVG_1 = 0x0000
INA3221_CONFIG_AVG_4 = 0x0200
INA3221_CONFIG_AVG_16 = 0x0400
INA3221_CONFIG_AVG_64 = 0x0600
INA3221_CONFIG_MODE_CONTINUOUS = 0x0007

# Conversion factors
INA3221_SHUNT_LSB = 0.00004  # 40uV per bit
INA3221_BUS_LSB = 0.008  # 8mV per bit


@dataclass
class PowerReading:
    """Container for power monitoring data."""
    channel: int
    channel_name: str
    voltage: float  # Volts
    current: float  # Amps
    power: float  # Watts
    shunt_voltage: float  # Volts
    timestamp: float


@dataclass
class ChannelConfig:
    """Configuration for a power monitoring channel."""
    name: str
    shunt_resistance: float = 0.1  # Ohms
    enabled: bool = True
    max_current: float = 3.0  # Amps


class PowerMonitor(I2CSensor):
    """
    INA3221 triple-channel power monitor.

    Reads voltage, current, and power from up to 3 channels.
    """

    DEFAULT_ADDRESS = 0x40

    def __init__(
        self,
        config: Optional[PowerConfig] = None,
        address: int = DEFAULT_ADDRESS,
        bus: int = 1,
        channels: Optional[Dict[int, ChannelConfig]] = None,
    ):
        """
        Initialize power monitor.

        Args:
            config: PowerConfig object
            address: I2C address (default 0x40)
            bus: I2C bus number
            channels: Channel configuration dictionary
        """
        if config:
            address = config.ina3221_address

        super().__init__(
            sensor_id="ina3221",
            sensor_type="power",
            address=address,
            bus=bus,
        )

        # Default channel configuration
        self.channels: Dict[int, ChannelConfig] = channels or {
            1: ChannelConfig(name="main_battery", shunt_resistance=0.1),
            2: ChannelConfig(name="house_battery", shunt_resistance=0.1),
            3: ChannelConfig(name="solar", shunt_resistance=0.1),
        }

        self._config_register = (
            INA3221_CONFIG_ENABLE_CH1 |
            INA3221_CONFIG_ENABLE_CH2 |
            INA3221_CONFIG_ENABLE_CH3 |
            INA3221_CONFIG_AVG_4 |
            INA3221_CONFIG_MODE_CONTINUOUS
        )

    def initialize(self) -> bool:
        """
        Initialize the INA3221.

        Returns:
            True if successful
        """
        if not self.open():
            return False

        # Verify manufacturer ID
        mfg_id = self.read_word(INA3221_MANUFACTURER_ID)
        if mfg_id != 0x5449:  # "TI"
            logger.warning(f"Unexpected manufacturer ID: {mfg_id:#06x}")

        # Write configuration
        if not self.write_word(INA3221_CONFIG, self._config_register):
            logger.error("Failed to configure INA3221")
            return False

        logger.info(f"Initialized INA3221 at address {self.address:#04x}")
        return True

    def read_channel(self, channel: int) -> Optional[PowerReading]:
        """
        Read power data from a specific channel.

        Args:
            channel: Channel number (1, 2, or 3)

        Returns:
            PowerReading or None on error
        """
        if channel not in (1, 2, 3):
            logger.error(f"Invalid channel: {channel}")
            return None

        channel_config = self.channels.get(channel)
        if not channel_config or not channel_config.enabled:
            return None

        # Calculate register addresses
        shunt_reg = INA3221_SHUNT_VOLTAGE_CH1 + (channel - 1) * 2
        bus_reg = INA3221_BUS_VOLTAGE_CH1 + (channel - 1) * 2

        # Read shunt voltage
        shunt_raw = self.read_word(shunt_reg)
        if shunt_raw is None:
            return None

        # Read bus voltage
        bus_raw = self.read_word(bus_reg)
        if bus_raw is None:
            return None

        # Convert to signed values (2's complement)
        if shunt_raw > 32767:
            shunt_raw -= 65536
        if bus_raw > 32767:
            bus_raw -= 65536

        # Calculate values
        # Shunt voltage register is shifted right by 3 bits
        shunt_voltage = (shunt_raw >> 3) * INA3221_SHUNT_LSB
        # Bus voltage register is shifted right by 3 bits
        bus_voltage = (bus_raw >> 3) * INA3221_BUS_LSB

        # Calculate current from shunt voltage and resistance
        current = shunt_voltage / channel_config.shunt_resistance

        # Calculate power
        power = bus_voltage * current

        return PowerReading(
            channel=channel,
            channel_name=channel_config.name,
            voltage=bus_voltage,
            current=current,
            power=power,
            shunt_voltage=shunt_voltage,
            timestamp=time.time(),
        )

    def read_all_channels(self) -> Dict[int, PowerReading]:
        """
        Read all channels.

        Returns:
            Dict mapping channel number to PowerReading
        """
        readings = {}
        for channel in (1, 2, 3):
            reading = self.read_channel(channel)
            if reading:
                readings[channel] = reading
        return readings

    def read(self) -> Optional[SensorReading]:
        """
        Read primary channel (channel 1) as a SensorReading.

        Returns:
            SensorReading or None on error
        """
        reading = self.read_channel(1)
        if reading:
            self._last_reading = SensorReading(
                sensor_id=self.sensor_id,
                sensor_type=self.sensor_type,
                value=reading.voltage,
                unit="V",
                timestamp=reading.timestamp,
                metadata={
                    "current": reading.current,
                    "power": reading.power,
                    "channel": reading.channel_name,
                },
            )
            return self._last_reading
        return None

    def get_battery_voltage(self, channel: int = 1) -> Optional[float]:
        """
        Get battery voltage for a channel.

        Args:
            channel: Channel number

        Returns:
            Voltage or None on error
        """
        reading = self.read_channel(channel)
        return reading.voltage if reading else None

    def get_current(self, channel: int = 1) -> Optional[float]:
        """
        Get current for a channel.

        Args:
            channel: Channel number

        Returns:
            Current in Amps or None on error
        """
        reading = self.read_channel(channel)
        return reading.current if reading else None


class LoadSwitch:
    """
    GPIO-based load switch control.

    Controls power to external devices via GPIO pins.
    """

    def __init__(
        self,
        config: Optional[PowerConfig] = None,
        switches: Optional[Dict[str, int]] = None,
        active_low: bool = False,
    ):
        """
        Initialize load switch controller.

        Args:
            config: PowerConfig object
            switches: Dict mapping switch names to GPIO pins
            active_low: If True, LOW enables the switch
        """
        if config and config.load_switch_pins:
            self.switches = config.load_switch_pins.copy()
        else:
            self.switches = switches.copy() if switches else {}

        self.active_low = active_low
        self._state: Dict[str, bool] = {name: False for name in self.switches}
        self._initialized = False

    def initialize(self) -> bool:
        """
        Initialize GPIO pins.

        Returns:
            True if successful
        """
        if not HAS_GPIO:
            logger.error("RPi.GPIO not available")
            return False

        if self._initialized:
            return True

        try:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)

            for name, pin in self.switches.items():
                GPIO.setup(pin, GPIO.OUT)
                # Start with all switches off
                GPIO.output(pin, GPIO.HIGH if self.active_low else GPIO.LOW)
                self._state[name] = False

            self._initialized = True
            logger.info(f"Initialized {len(self.switches)} load switches")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize GPIO: {e}")
            return False

    def set_switch(self, name: str, state: bool) -> bool:
        """
        Set switch state.

        Args:
            name: Switch name
            state: True to enable, False to disable

        Returns:
            True if successful
        """
        if not self._initialized:
            if not self.initialize():
                return False

        if name not in self.switches:
            logger.error(f"Unknown switch: {name}")
            return False

        try:
            pin = self.switches[name]
            if self.active_low:
                GPIO.output(pin, GPIO.LOW if state else GPIO.HIGH)
            else:
                GPIO.output(pin, GPIO.HIGH if state else GPIO.LOW)

            self._state[name] = state
            logger.info(f"Switch '{name}' set to {'ON' if state else 'OFF'}")
            return True

        except Exception as e:
            logger.error(f"Failed to set switch {name}: {e}")
            return False

    def enable(self, name: str) -> bool:
        """Enable a switch."""
        return self.set_switch(name, True)

    def disable(self, name: str) -> bool:
        """Disable a switch."""
        return self.set_switch(name, False)

    def toggle(self, name: str) -> bool:
        """Toggle a switch."""
        current_state = self._state.get(name, False)
        return self.set_switch(name, not current_state)

    def get_state(self, name: str) -> Optional[bool]:
        """Get switch state."""
        return self._state.get(name)

    def get_all_states(self) -> Dict[str, bool]:
        """Get all switch states."""
        return self._state.copy()

    def enable_all(self) -> None:
        """Enable all switches."""
        for name in self.switches:
            self.enable(name)

    def disable_all(self) -> None:
        """Disable all switches."""
        for name in self.switches:
            self.disable(name)

    def cleanup(self) -> None:
        """Clean up GPIO resources."""
        if HAS_GPIO and self._initialized:
            self.disable_all()
            GPIO.cleanup(list(self.switches.values()))
            self._initialized = False


ShutdownCallback = Callable[[], None]


class ShutdownHandler:
    """
    Handles graceful shutdown on low voltage or button press.

    Monitors power levels and triggers shutdown when needed.
    """

    def __init__(
        self,
        config: Optional[PowerConfig] = None,
        shutdown_gpio: Optional[int] = None,
        low_voltage_threshold: float = 11.5,
        critical_voltage_threshold: float = 11.0,
        power_monitor: Optional[PowerMonitor] = None,
        power_channel: int = 1,
    ):
        """
        Initialize shutdown handler.

        Args:
            config: PowerConfig object
            shutdown_gpio: GPIO pin for shutdown button (optional)
            low_voltage_threshold: Voltage to trigger warning
            critical_voltage_threshold: Voltage to trigger shutdown
            power_monitor: PowerMonitor instance for voltage monitoring
            power_channel: Channel to monitor
        """
        if config:
            self.shutdown_gpio = config.shutdown_gpio
            self.low_voltage_threshold = config.low_voltage_threshold
            self.critical_voltage_threshold = config.critical_voltage_threshold
        else:
            self.shutdown_gpio = shutdown_gpio
            self.low_voltage_threshold = low_voltage_threshold
            self.critical_voltage_threshold = critical_voltage_threshold

        self.power_monitor = power_monitor
        self.power_channel = power_channel

        self._callbacks: List[ShutdownCallback] = []
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._shutdown_triggered = False

    def add_callback(self, callback: ShutdownCallback) -> None:
        """Add a shutdown callback."""
        self._callbacks.append(callback)

    def remove_callback(self, callback: ShutdownCallback) -> None:
        """Remove a shutdown callback."""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def start(self) -> None:
        """Start monitoring for shutdown conditions."""
        if self._running:
            return

        self._running = True

        # Set up GPIO interrupt for shutdown button
        if self.shutdown_gpio and HAS_GPIO:
            try:
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(self.shutdown_gpio, GPIO.IN, pull_up_down=GPIO.PUD_UP)
                GPIO.add_event_detect(
                    self.shutdown_gpio,
                    GPIO.FALLING,
                    callback=self._on_button_press,
                    bouncetime=200,
                )
                logger.info(f"Shutdown button enabled on GPIO {self.shutdown_gpio}")
            except Exception as e:
                logger.error(f"Failed to set up shutdown GPIO: {e}")

        # Start voltage monitoring thread
        if self.power_monitor:
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                daemon=True,
            )
            self._monitor_thread.start()

        # Handle SIGTERM
        signal.signal(signal.SIGTERM, self._on_sigterm)

        logger.info("Shutdown handler started")

    def stop(self) -> None:
        """Stop monitoring."""
        self._running = False

        if self.shutdown_gpio and HAS_GPIO:
            try:
                GPIO.remove_event_detect(self.shutdown_gpio)
            except Exception:
                pass

        if self._monitor_thread:
            self._monitor_thread.join(timeout=5.0)
            self._monitor_thread = None

    def _on_button_press(self, channel: int) -> None:
        """Handle shutdown button press."""
        logger.warning("Shutdown button pressed")
        self._trigger_shutdown("button_press")

    def _on_sigterm(self, signum: int, frame: Any) -> None:
        """Handle SIGTERM signal."""
        logger.warning("SIGTERM received")
        self._trigger_shutdown("sigterm")

    def _monitor_loop(self) -> None:
        """Monitor voltage levels."""
        low_voltage_count = 0
        critical_voltage_count = 0

        while self._running:
            if self.power_monitor:
                reading = self.power_monitor.read_channel(self.power_channel)
                if reading:
                    voltage = reading.voltage

                    if voltage < self.critical_voltage_threshold:
                        critical_voltage_count += 1
                        if critical_voltage_count >= 3:  # 3 consecutive readings
                            logger.critical(f"Critical voltage: {voltage:.2f}V")
                            self._trigger_shutdown("critical_voltage")
                    elif voltage < self.low_voltage_threshold:
                        low_voltage_count += 1
                        critical_voltage_count = 0
                        if low_voltage_count == 1:
                            logger.warning(f"Low voltage warning: {voltage:.2f}V")
                    else:
                        low_voltage_count = 0
                        critical_voltage_count = 0

            time.sleep(1.0)

    def _trigger_shutdown(self, reason: str) -> None:
        """Trigger shutdown process."""
        if self._shutdown_triggered:
            return

        self._shutdown_triggered = True
        logger.warning(f"Initiating shutdown: {reason}")

        # Call callbacks
        for callback in self._callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in shutdown callback: {e}")

        # Initiate system shutdown
        self._system_shutdown()

    def _system_shutdown(self) -> None:
        """Perform system shutdown."""
        logger.warning("Initiating system shutdown...")

        try:
            os.system("sudo shutdown -h now")
        except Exception as e:
            logger.error(f"Failed to initiate shutdown: {e}")

    def __enter__(self) -> "ShutdownHandler":
        """Context manager entry."""
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop()

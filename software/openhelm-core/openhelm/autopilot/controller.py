"""
OpenHelm Autopilot Controller

Controls the PyPilot Controller HAT via I2C.
Supports linear actuators and hydraulic pumps.
"""

import asyncio
import logging
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Callable
import struct

try:
    import smbus2 as smbus
except ImportError:
    smbus = None

logger = logging.getLogger(__name__)


class MotorType(Enum):
    """Motor drive type"""
    LINEAR = 0      # Linear actuator with PWM H-bridge
    HYDRAULIC = 1   # Hydraulic pump with relay control


class AutopilotMode(Enum):
    """Autopilot operating mode"""
    STANDBY = 0     # Disengaged
    COMPASS = 1     # Hold compass heading
    WIND = 2        # Hold apparent wind angle
    ROUTE = 3       # Follow route waypoints
    TRACK = 4       # Track to waypoint


class AutopilotState(Enum):
    """Controller hardware state flags"""
    ESTOP = 0x01
    OVERCURRENT = 0x02
    WATCHDOG = 0x04
    CLUTCH = 0x08
    MOVING = 0x10
    PORT_LIMIT = 0x20
    STBD_LIMIT = 0x40


@dataclass
class AutopilotStatus:
    """Current autopilot status"""
    mode: AutopilotMode
    motor_type: MotorType
    heading: float              # Current heading (degrees)
    heading_command: float      # Commanded heading
    rudder_position: float      # -1.0 (port) to +1.0 (stbd)
    motor_command: float        # -1.0 to +1.0
    motor_current: float        # Amps
    clutch_engaged: bool
    hardware_flags: int

    @property
    def estop_active(self) -> bool:
        return bool(self.hardware_flags & AutopilotState.ESTOP.value)

    @property
    def overcurrent(self) -> bool:
        return bool(self.hardware_flags & AutopilotState.OVERCURRENT.value)

    @property
    def is_moving(self) -> bool:
        return bool(self.hardware_flags & AutopilotState.MOVING.value)


class AutopilotController:
    """
    High-level autopilot controller.

    Integrates with PyPilot and the OpenHelm PyPilot Controller HAT.

    Usage:
        ap = AutopilotController()
        await ap.connect()

        # Engage on current heading
        await ap.engage(AutopilotMode.COMPASS)

        # Adjust heading
        await ap.adjust_heading(10)  # 10 degrees to starboard

        # Disengage
        await ap.disengage()
    """

    # I2C registers (match firmware)
    REG_COMMAND = 0x00
    REG_FLAGS = 0x01
    REG_RUDDER_L = 0x02
    REG_RUDDER_H = 0x03
    REG_CURRENT = 0x04
    REG_CLUTCH = 0x05
    REG_CONFIG = 0x06

    def __init__(
        self,
        i2c_bus: int = 1,
        i2c_addr: int = 0x48,
        motor_type: MotorType = MotorType.LINEAR,
        max_rudder_angle: float = 35.0,
        command_rate_hz: float = 10.0
    ):
        self.i2c_bus = i2c_bus
        self.i2c_addr = i2c_addr
        self.motor_type = motor_type
        self.max_rudder_angle = max_rudder_angle
        self.command_rate = command_rate_hz

        self._bus: Optional[smbus.SMBus] = None
        self._mode = AutopilotMode.STANDBY
        self._heading_command = 0.0
        self._current_heading = 0.0
        self._wind_angle_command = 0.0
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # PID gains
        self.kp = 1.0
        self.ki = 0.1
        self.kd = 0.5
        self._integral = 0.0
        self._last_error = 0.0

        # Callbacks
        self._heading_callback: Optional[Callable[[], float]] = None
        self._wind_callback: Optional[Callable[[], float]] = None
        self._status_callback: Optional[Callable[[AutopilotStatus], None]] = None

    async def connect(self) -> bool:
        """Connect to the PyPilot Controller HAT"""
        if smbus is None:
            logger.error("smbus2 not installed")
            return False

        try:
            self._bus = smbus.SMBus(self.i2c_bus)

            # Configure motor type
            config = 0x01 if self.motor_type == MotorType.HYDRAULIC else 0x00
            self._bus.write_byte_data(self.i2c_addr, self.REG_CONFIG, config)

            # Read back flags to verify communication
            flags = self._bus.read_byte_data(self.i2c_addr, self.REG_FLAGS)
            logger.info(f"Connected to PyPilot Controller, flags: {flags:#04x}")

            return True

        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            return False

    def disconnect(self):
        """Disconnect from controller"""
        if self._bus:
            self._send_command(0)  # Stop motor
            self._bus.close()
            self._bus = None

    def set_heading_source(self, callback: Callable[[], float]):
        """Set callback to get current heading"""
        self._heading_callback = callback

    def set_wind_source(self, callback: Callable[[], float]):
        """Set callback to get apparent wind angle"""
        self._wind_callback = callback

    def set_status_callback(self, callback: Callable[[AutopilotStatus], None]):
        """Set callback for status updates"""
        self._status_callback = callback

    async def engage(self, mode: AutopilotMode = AutopilotMode.COMPASS):
        """Engage autopilot in specified mode"""
        if mode == AutopilotMode.STANDBY:
            await self.disengage()
            return

        # Get current heading as initial command
        if self._heading_callback:
            self._current_heading = self._heading_callback()
        self._heading_command = self._current_heading

        # For wind mode, get current wind angle
        if mode == AutopilotMode.WIND and self._wind_callback:
            self._wind_angle_command = self._wind_callback()

        # Engage clutch (for hydraulic systems)
        if self.motor_type == MotorType.HYDRAULIC:
            await self._engage_clutch(True)

        self._mode = mode
        self._integral = 0.0
        self._last_error = 0.0

        # Start control loop
        self._running = True
        self._task = asyncio.create_task(self._control_loop())

        logger.info(f"Autopilot engaged: {mode.name}, heading: {self._heading_command:.1f}")

    async def disengage(self):
        """Disengage autopilot"""
        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        # Stop motor
        self._send_command(0)

        # Disengage clutch
        if self.motor_type == MotorType.HYDRAULIC:
            await self._engage_clutch(False)

        self._mode = AutopilotMode.STANDBY
        logger.info("Autopilot disengaged")

    async def adjust_heading(self, degrees: float):
        """Adjust commanded heading by degrees (positive = starboard)"""
        self._heading_command = (self._heading_command + degrees) % 360
        logger.info(f"Heading adjusted to: {self._heading_command:.1f}")

    async def set_heading(self, heading: float):
        """Set specific heading command"""
        self._heading_command = heading % 360
        logger.info(f"Heading set to: {self._heading_command:.1f}")

    async def adjust_wind_angle(self, degrees: float):
        """Adjust wind angle command (for wind mode)"""
        self._wind_angle_command += degrees
        logger.info(f"Wind angle adjusted to: {self._wind_angle_command:.1f}")

    async def tack(self, to_port: bool = True):
        """Execute a tack maneuver"""
        # Mirror wind angle
        self._wind_angle_command = -self._wind_angle_command
        logger.info(f"Tacking {'to port' if to_port else 'to starboard'}")

    def set_gains(self, kp: float, ki: float, kd: float):
        """Set PID gains"""
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self._integral = 0.0  # Reset integral on gain change

    def get_status(self) -> AutopilotStatus:
        """Get current autopilot status"""
        rudder_pos = self._read_rudder_position()
        flags = self._read_flags()
        current = self._read_current()

        return AutopilotStatus(
            mode=self._mode,
            motor_type=self.motor_type,
            heading=self._current_heading,
            heading_command=self._heading_command,
            rudder_position=rudder_pos,
            motor_command=0.0,  # TODO: track
            motor_current=current,
            clutch_engaged=bool(flags & AutopilotState.CLUTCH.value),
            hardware_flags=flags
        )

    # Private methods

    async def _control_loop(self):
        """Main control loop"""
        interval = 1.0 / self.command_rate

        while self._running:
            try:
                # Get current heading
                if self._heading_callback:
                    self._current_heading = self._heading_callback()

                # Calculate error based on mode
                if self._mode == AutopilotMode.COMPASS:
                    error = self._heading_error(self._heading_command, self._current_heading)

                elif self._mode == AutopilotMode.WIND:
                    if self._wind_callback:
                        current_wind = self._wind_callback()
                        error = self._wind_angle_command - current_wind
                    else:
                        error = 0

                elif self._mode == AutopilotMode.TRACK:
                    # Cross-track error would be computed by route module
                    error = 0  # TODO: implement

                else:
                    error = 0

                # PID calculation
                command = self._calculate_pid(error)

                # Apply deadband
                if abs(command) < 0.02:
                    command = 0

                # Send to controller
                self._send_command(command)

                # Update status callback
                if self._status_callback:
                    status = self.get_status()
                    self._status_callback(status)

                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Control loop error: {e}")
                await asyncio.sleep(interval)

    def _heading_error(self, target: float, current: float) -> float:
        """Calculate heading error with proper wraparound"""
        error = target - current

        # Normalize to -180 to +180
        while error > 180:
            error -= 360
        while error < -180:
            error += 360

        return error

    def _calculate_pid(self, error: float) -> float:
        """PID controller with anti-windup"""
        # Proportional
        p_term = self.kp * error

        # Integral with anti-windup
        self._integral += error
        max_integral = 50.0 / self.ki if self.ki > 0 else 50.0
        self._integral = max(min(self._integral, max_integral), -max_integral)
        i_term = self.ki * self._integral

        # Derivative
        d_term = self.kd * (error - self._last_error)
        self._last_error = error

        # Sum and limit
        output = p_term + i_term + d_term
        output = max(min(output / self.max_rudder_angle, 1.0), -1.0)

        return output

    def _send_command(self, command: float):
        """Send motor command to controller"""
        if not self._bus:
            return

        # Scale to int8 (-127 to +127)
        cmd_byte = int(max(min(command * 127, 127), -127))

        # Convert to unsigned for I2C
        if cmd_byte < 0:
            cmd_byte = 256 + cmd_byte

        try:
            self._bus.write_byte_data(self.i2c_addr, self.REG_COMMAND, cmd_byte)
        except Exception as e:
            logger.error(f"Failed to send command: {e}")

    def _read_rudder_position(self) -> float:
        """Read rudder position from controller"""
        if not self._bus:
            return 0.0

        try:
            low = self._bus.read_byte_data(self.i2c_addr, self.REG_RUDDER_L)
            high = self._bus.read_byte_data(self.i2c_addr, self.REG_RUDDER_H)
            raw = (high << 8) | low

            # Convert 10-bit ADC to -1.0 to +1.0
            return (raw - 512) / 512.0

        except Exception as e:
            logger.error(f"Failed to read rudder: {e}")
            return 0.0

    def _read_flags(self) -> int:
        """Read status flags from controller"""
        if not self._bus:
            return 0

        try:
            return self._bus.read_byte_data(self.i2c_addr, self.REG_FLAGS)
        except Exception as e:
            logger.error(f"Failed to read flags: {e}")
            return 0

    def _read_current(self) -> float:
        """Read motor current"""
        if not self._bus:
            return 0.0

        try:
            raw = self._bus.read_byte_data(self.i2c_addr, self.REG_CURRENT)
            # Scale: 0-255 maps to 0-50A
            return raw * 50.0 / 255.0
        except Exception as e:
            logger.error(f"Failed to read current: {e}")
            return 0.0

    async def _engage_clutch(self, engage: bool):
        """Control clutch for hydraulic systems"""
        if not self._bus:
            return

        try:
            self._bus.write_byte_data(self.i2c_addr, self.REG_CLUTCH, 1 if engage else 0)
            await asyncio.sleep(0.5)  # Wait for clutch to engage
        except Exception as e:
            logger.error(f"Failed to control clutch: {e}")

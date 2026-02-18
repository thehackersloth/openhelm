# OpenHelm PyPilot Controller HAT

## Overview

Open-source autopilot motor controller supporting both linear actuators and hydraulic pumps. Designed for integration with PyPilot and the OpenHelm autopilot system.

**Cost:** ~$75 for components

**Features:**
- 20A continuous, 30A peak motor drive
- Linear actuator (PWM H-bridge) or hydraulic pump (relay) modes
- Rudder position feedback (high-resolution ADC)
- Clutch control for hydraulic systems
- Hardware watchdog and E-stop
- I2C interface to Raspberry Pi

---

## Motor Drive Modes

### Linear Actuator Mode

For electric linear actuators (Jefa, Lecomble & Schmitt, Navpilot, etc.)

- Full H-bridge PWM control
- Variable speed proportional to heading error
- Current limiting prevents overload
- Soft start/stop for smooth operation

Suitable actuators:
- Jefa linear drives
- Lecomble & Schmitt Type A
- Raymarine Type 1/2/3
- Lewmar (with appropriate sizing)

### Hydraulic Pump Mode

For hydraulic steering systems with reversing pumps.

- Relay-controlled pump direction
- On/off operation (no PWM)
- Clutch solenoid control
- Compatible with most hydraulic autopilot pumps

Suitable pumps:
- Raymarine hydraulic
- Simrad/Navico hydraulic
- Most reversing hydraulic pumps

---

## Hardware Architecture

```
                    ┌─────────────────────────────────────────┐
                    │        PyPilot Controller HAT           │
                    ├─────────────────────────────────────────┤
                    │                                         │
 Rudder Position    │  ┌─────────┐      ┌─────────────────┐  │
    Sensor ─────────│──│ ADS1115 │──────│  ATmega328P     │  │
                    │  │ 16-bit  │      │  Controller     │  │
                    │  │ ADC     │      │                 │  │
                    │  └─────────┘      │  - PID loop     │  │
                    │                    │  - Watchdog     │  │
                    │  ┌─────────┐      │  - I2C slave    │  │
                    │  │ INA219  │──────│                 │  │
                    │  │ Current │      └────────┬────────┘  │
                    │  │ Monitor │               │           │
                    │  └─────────┘               │           │
                    │                             │           │
                    │  ┌─────────────────────────┴────┐      │
                    │  │       H-Bridge / Relays       │      │
                    │  ├──────────────┬───────────────┤      │
                    │  │ BTS7960B     │  3x G5LE      │      │
                    │  │ (Linear)     │  (Hydraulic)  │      │
                    │  └──────┬───────┴───────┬───────┘      │
                    │         │               │              │
                    └─────────┼───────────────┼──────────────┘
                              ▼               ▼
                         PP45 Anderson   Hydraulic Pump
                         Connectors      + Clutch
```

---

## Connections

### Motor Output (Linear Mode)

| Pin | Function | Wire Color |
|-----|----------|------------|
| 1 | Motor + | Red |
| 2 | Motor - | Black |

Use Anderson PP45 connectors for reliable connection.
Wire gauge: 10 AWG minimum for runs over 3m.

### Motor Output (Hydraulic Mode)

| Pin | Function |
|-----|----------|
| 1 | Pump + (12V) |
| 2 | Pump - (GND) |
| 3 | Direction A (Port) |
| 4 | Direction B (Stbd) |
| 5 | Clutch + |
| 6 | Clutch - |

### Rudder Feedback

Standard 3-wire potentiometer:
| Pin | Function | Wire |
|-----|----------|------|
| 1 | +5V | Red |
| 2 | Wiper | Green |
| 3 | GND | Black |

Compatible sensors:
- KUS/WEMA 0-190Ω
- VDO/Continental
- Any linear pot 500Ω - 10KΩ

### Power Input

| Terminal | Function |
|----------|----------|
| + | 12V (10-32V input range) |
| - | Ground |

Fuse: 30A ATO inline fuse required

---

## Configuration

### Mode Selection (JP1)

| Position | Mode |
|----------|------|
| 1-2 | Linear actuator (default) |
| 2-3 | Hydraulic pump |

### Clutch Enable (JP2)

| Position | Function |
|----------|----------|
| Open | Clutch disabled |
| Closed | Clutch control enabled |

---

## I2C Interface

Address: `0x48`

### Register Map

| Addr | Name | R/W | Description |
|------|------|-----|-------------|
| 0x00 | COMMAND | R/W | Motor command (-127 to +127) |
| 0x01 | FLAGS | R | Status flags |
| 0x02 | RUDDER_L | R | Rudder position low byte |
| 0x03 | RUDDER_H | R | Rudder position high byte |
| 0x04 | CURRENT | R | Motor current (0-255) |
| 0x05 | CLUTCH | R/W | Clutch control (0/1) |
| 0x06 | CONFIG | R/W | Configuration |

### Status Flags (0x01)

| Bit | Name | Description |
|-----|------|-------------|
| 0 | ESTOP | E-stop active |
| 1 | OVERCURRENT | Over-current condition |
| 2 | WATCHDOG | Command timeout |
| 3 | CLUTCH | Clutch engaged |
| 4 | MOVING | Motor active |
| 5 | PORT_LIMIT | Port limit reached |
| 6 | STBD_LIMIT | Starboard limit reached |

---

## PyPilot Integration

### Configuration

Add to pypilot configuration:

```python
# /home/pi/.pypilot/pypilot.conf
[autopilot]
motor.type = openhelm
motor.addr = 0x48
motor.min_speed = 0.1
motor.max_speed = 1.0

[rudder]
source = openhelm
range = 35  # degrees
```

### Python Driver

```python
import smbus

class OpenHelmMotor:
    def __init__(self, bus=1, addr=0x48):
        self.bus = smbus.SMBus(bus)
        self.addr = addr

    def command(self, value):
        """Send motor command (-1.0 to +1.0)"""
        cmd = int(max(-127, min(127, value * 127)))
        if cmd < 0:
            cmd = 256 + cmd  # Two's complement
        self.bus.write_byte_data(self.addr, 0x00, cmd)

    def clutch(self, engage):
        """Control clutch"""
        self.bus.write_byte_data(self.addr, 0x05, 1 if engage else 0)

    def rudder_position(self):
        """Read rudder position (-1.0 to +1.0)"""
        low = self.bus.read_byte_data(self.addr, 0x02)
        high = self.bus.read_byte_data(self.addr, 0x03)
        raw = (high << 8) | low
        return (raw - 512) / 512.0

    def flags(self):
        """Read status flags"""
        return self.bus.read_byte_data(self.addr, 0x01)

    @property
    def estop_active(self):
        return bool(self.flags() & 0x01)

    @property
    def overcurrent(self):
        return bool(self.flags() & 0x02)
```

---

## Safety Features

### Hardware Watchdog

- NE555 timer requires 100ms heartbeat
- If MCU hangs, watchdog resets motor driver
- Motor stops within 200ms of MCU failure

### Command Watchdog

- Commands must be received every 500ms
- If no command received, motor stops
- WATCHDOG flag set in status register

### E-Stop

- Hardware interrupt on falling edge
- Immediately disables all outputs
- Requires power cycle to clear (safety)
- Use panel-mount mushroom button

### Over-Current Protection

- INA219 monitors motor current
- Shuts down at ~25A (configurable)
- Sets OVERCURRENT flag
- Auto-recovers when current drops

### Rudder Limits

- Can be configured for port/stbd limits
- Optional limit switch inputs
- Prevents rudder hard-over damage

---

## Installation

### Wiring

```
Raspberry Pi 5
     │
     │ GPIO Header
     ▼
┌─────────────────┐
│ PyPilot HAT     │
│                 │
│  Motor ────────────► Linear Actuator or
│  Output            Hydraulic Pump
│                 │
│  Rudder ◄──────────── Position Sensor
│  Input             │
│                 │
│  E-Stop ◄──────────── Panel Button
│                 │
│  +12V ◄────────────── Ship Power
│  GND              │  (fused 30A)
└─────────────────┘
```

### Calibration

1. **Rudder Center**
   ```bash
   # Read raw value at center
   i2cget -y 1 0x48 0x02
   i2cget -y 1 0x48 0x03
   # Should read ~512 (0x0200)
   ```

2. **Rudder Limits**
   - Turn to full port, note value
   - Turn to full stbd, note value
   - Configure in pypilot

3. **Motor Direction**
   - Command +0.5, verify starboard movement
   - If reversed, swap motor wires

4. **Current Limit**
   - Monitor current at stall
   - Adjust if tripping prematurely

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Input Voltage | 10-32V DC |
| Motor Current | 20A continuous, 30A peak |
| PWM Frequency | 31.25 kHz |
| Rudder ADC | 16-bit, 860 SPS |
| Current Sense | ±0.5A resolution |
| I2C Speed | 100 kHz (standard mode) |
| Operating Temp | -20°C to +55°C |
| Dimensions | 65 x 56 x 25 mm |

---

## Troubleshooting

### Motor Not Running

1. Check E-stop not triggered
2. Verify 12V power and fuse
3. Check I2C communication: `i2cdetect -y 1`
4. Read flags register for error codes
5. Verify mode jumper matches motor type

### Rudder Position Wrong

1. Check pot wiring (+5V, GND, wiper)
2. Verify pot type matches configuration
3. Check for loose connections
4. Clean pot contacts if erratic

### Over-Current Tripping

1. Check for mechanical binding
2. Verify wiring (no shorts)
3. Reduce PID gains
4. Check motor for damage

### Watchdog Timeout

1. Verify pypilot is running
2. Check I2C wiring
3. Verify address (0x48)
4. Reduce I2C clock if noisy environment

---

## Parts Sources

See `bom/pypilot-controller-bom.csv` for complete BOM.

Key components:
- BTS7960B module: Amazon/AliExpress (~$12)
- ATmega328P: DigiKey ATMEGA328P-AU-ND
- INA219: DigiKey 296-23770-1-ND
- ADS1115: DigiKey 296-24934-1-ND
- Omron relays: DigiKey Z2351-ND

---

## License

Hardware: CERN Open Hardware License v2 (CERN-OHL-S-2.0)
Firmware: MIT License

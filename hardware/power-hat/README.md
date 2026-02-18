# OpenHelm Power HAT

Marine-grade power supply and management HAT for Raspberry Pi.

## Features

- **Wide Input Range**: 10-30V DC (12V and 24V boat systems)
- **Output**: 5V @ 3A regulated (sufficient for Pi 5 + peripherals)
- **Safe Shutdown**: Supercapacitor holdup for graceful shutdown
- **Power Monitoring**: 3-channel current/voltage monitor (INA3221)
- **Load Switches**: 4x protected 5V outputs for peripherals
- **Ignition Sense**: Detect engine on/off state
- **Protection**: Reverse polarity, overcurrent, overvoltage

## Specifications

| Parameter | Value |
|-----------|-------|
| Input Voltage | 10-30V DC |
| Output Voltage | 5.0V ±2% |
| Output Current | 3A continuous, 4A peak |
| Efficiency | >90% at full load |
| Holdup Time | ~30 seconds (10F supercap) |
| Shutdown Signal | GPIO pin to Pi |
| Load Switch Rating | 500mA each, current limited |
| Dimensions | 65 x 56 mm |

## Block Diagram

```
          ┌─────────────────────────────────────────────────────┐
          │                   POWER HAT                         │
          │                                                     │
BOAT 12V ─┼─►[Reverse]─►[Fuse]─►[Buck 5V]─┬─►[Pi 5V]           │
  or 24V  │  Polarity   5A     LM25576   │                     │
          │  Protect                      │                     │
          │                               ├─►[Supercap]─►[ATtiny]
          │                               │    10F      Shutdown│
          │                               │                     │
          │                               ├─►[Load SW 1]─►OUT1  │
          │                               ├─►[Load SW 2]─►OUT2  │
          │                               ├─►[Load SW 3]─►OUT3  │
          │                               └─►[Load SW 4]─►OUT4  │
          │                                                     │
          │  [INA3221]──I2C──►Pi (power monitoring)            │
          │  [Ignition]──GPIO──►Pi                              │
          └─────────────────────────────────────────────────────┘
```

## Pinout

### 40-Pin Header (Primary Connections)

| Pin | Function |
|-----|----------|
| 2, 4 | 5V Output to Pi |
| 3 | I2C SDA (INA3221) |
| 5 | I2C SCL (INA3221) |
| 6, 9, 14, 20, 25 | GND |
| 29 | Shutdown Signal (ATtiny → Pi) |
| 31 | Ignition Sense Input |
| 32-35 | Load Switch Enable (optional GPIO control) |

### External Connectors

- **J1**: 2-pin screw terminal (Power Input, 10-30V)
- **J2**: 40-pin stacking header (to Pi)
- **J3-J6**: JST-XH 2-pin (Load Switch Outputs, 5V)
- **J7**: 2-pin (Ignition Sense Input)

## Safe Shutdown Operation

1. ATtiny85 monitors input voltage
2. When voltage drops below 11V (adjustable threshold):
   - Pulls shutdown GPIO low
   - Pi receives signal via systemd-shutdown
   - Pi initiates graceful shutdown
3. Supercapacitor maintains power during shutdown (~30 sec)
4. ATtiny cuts power after Pi signals shutdown complete (or timeout)

### Configure Shutdown Service

```bash
# Install shutdown monitor
sudo cp openhelm-shutdown.service /etc/systemd/system/
sudo systemctl enable openhelm-shutdown
```

## Power Monitoring

Read via I2C at address 0x40:

```python
from openhelm.power import PowerMonitor

pm = PowerMonitor()
print(f"Input: {pm.input_voltage}V, {pm.input_current}A")
print(f"5V Rail: {pm.output_voltage}V, {pm.output_current}A")
print(f"Total Power: {pm.power_watts}W")
```

## Load Switches

Control peripheral power:

```python
from openhelm.power import LoadSwitch

# Turn on load switch 1 (e.g., for GPS)
LoadSwitch(1).enable()

# Turn off load switch 2
LoadSwitch(2).disable()

# Check current draw
print(f"Load 1 current: {LoadSwitch(1).current}mA")
```

## Assembly Notes

**IMPORTANT**: Test power section with bench supply before connecting to Pi!

1. Solder power components (buck converter, caps) first
2. Test output voltage (should be 5.0V ±0.1V)
3. Program ATtiny85 with shutdown firmware
4. Solder remaining components
5. Test shutdown sequence with bench supply

## ATtiny85 Firmware

Flash using Arduino ISP or similar:

```bash
cd firmware/
make
make flash
```

See `firmware/README.md` for programming details.

## Files

- `kicad/` - KiCad project files
- `gerbers/` - Manufacturing files
- `bom/` - Bill of materials
- `firmware/` - ATtiny85 shutdown controller code
- `assembly/` - Assembly drawings

## License

CERN Open Hardware License v2 - Strongly Reciprocal (CERN-OHL-S-2.0)

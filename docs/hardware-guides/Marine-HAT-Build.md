# OpenHelm Marine HAT Build Guide

The Marine HAT provides essential navigation interfaces for the OpenHelm system, including GPS positioning, inertial measurement, NMEA 2000/CAN bus connectivity, RS-422 serial communication, and precision timekeeping.

## Component Overview

### GPS Module: u-blox MAX-M10S
- **Function**: Multi-constellation GNSS receiver (GPS, GLONASS, Galileo, BeiDou)
- **Interface**: UART (9600-921600 baud), I2C (0x42)
- **Accuracy**: 2.5m CEP horizontal
- **Package**: LCC-16 (surface mount, requires reflow or hot air)
- **Power**: 3.3V, ~25mA active
- **Notes**: Requires external antenna via U.FL connector; include SAW filter and LNA on RF path

### IMU: Bosch BNO085
- **Function**: 9-axis absolute orientation sensor with sensor fusion
- **Interface**: I2C (0x4A/0x4B), SPI
- **Features**: On-chip sensor fusion, rotation vector, game rotation vector, calibrated accelerometer/gyro/magnetometer
- **Package**: LGA-28 (5.2 x 3.8mm, 0.5mm pitch)
- **Power**: 3.3V, ~12mA typical
- **Notes**: Critical for heading reference; requires careful placement away from magnetic interference

### CAN Interface: MCP2515 + ISO1050
- **MCP2515**: CAN controller with SPI interface
  - Package: SOIC-18 or DIP-18
  - Clock: 8MHz or 16MHz crystal required
  - Interface: SPI (up to 10MHz)
- **ISO1050**: Isolated CAN transceiver
  - Package: SOIC-8
  - Isolation: 5kV reinforced
  - Power: Requires isolated 5V supply for bus side
- **Function**: NMEA 2000 / CAN 2.0B connectivity
- **Notes**: Isolation prevents ground loops in marine installations

### RS-422 Interface: MAX3088
- **Function**: RS-422/RS-485 transceiver for NMEA 0183 devices
- **Package**: SOIC-8
- **Features**: Half-duplex, up to 10Mbps, ESD protected
- **Power**: 3.3V, ~1mA
- **Notes**: Wire as full-duplex RS-422 for NMEA 0183 compatibility

### Real-Time Clock: DS3231
- **Function**: Temperature-compensated RTC for accurate timekeeping
- **Interface**: I2C (0x68)
- **Accuracy**: +/-2ppm (0-40C)
- **Package**: SOIC-16
- **Power**: 3.3V + CR2032 backup battery
- **Notes**: Essential for GPS cold start and log timestamps

---

## Schematic Block Diagram

```
                                    +----------------+
                                    |   Raspberry    |
                                    |      Pi        |
                                    |   40-Pin HDR   |
                                    +-------+--------+
                                            |
            +-------------------------------+-------------------------------+
            |               |               |               |               |
        +---+---+       +---+---+       +---+---+       +---+---+       +---+---+
        |  SPI  |       |  I2C  |       | UART  |       |  GPIO |       |  PWR  |
        +---+---+       +---+---+       +---+---+       +---+---+       +---+---+
            |               |               |               |               |
    +-------+-------+   +---+---+       +---+---+       +---+---+       +---+---+
    |               |   |       |       |       |       |       |       |       |
+---+---+       +---+---+   +---+---+   +---+---+   +---+---+   +---+---+   +---+---+
|MCP2515|       |DS3231 |   |BNO085 |   |MAX-M10|   |MAX3088|   | LEDs  |   | 3.3V  |
|  CAN  |       |  RTC  |   |  IMU  |   |  GPS  |   |RS-422 |   |Status |   |  LDO  |
+---+---+       +-------+   +-------+   +---+---+   +---+---+   +-------+   +-------+
    |                                       |           |
+---+---+                               +---+---+   +---+---+
|ISO1050|                               |U.FL   |   |Term   |
| XCVR  |                               |Antenna|   |Block  |
+---+---+                               +-------+   +-------+
    |
+---+---+
| CAN   |
|  Bus  |
+-------+


Detailed Signal Routing:
========================

Pi SPI0 -----> MCP2515 (CS0)
              |
              +---> ISO1050 ---> CAN-H/CAN-L (NMEA 2000)

Pi I2C1 -----> DS3231 (RTC, addr 0x68)
          |
          +---> BNO085 (IMU, addr 0x4A)
          |
          +---> MAX-M10S (GPS alt, addr 0x42)

Pi UART0 ----> MAX-M10S (GPS primary, TX/RX)

Pi UART2 ----> MAX3088 ----> RS-422 Terminal Block
               (DE/RE tied for full-duplex)

GPIO Assignments:
=================
GPIO4   - GPS PPS (1 pulse per second, rising edge)
GPIO17  - CAN INT (MCP2515 interrupt, active low)
GPIO27  - IMU INT (BNO085 interrupt, active low)
GPIO22  - IMU RST (BNO085 reset, active low)
GPIO23  - Status LED 1 (Green - GPS fix)
GPIO24  - Status LED 2 (Yellow - CAN activity)
GPIO25  - Status LED 3 (Red - Error)

Power Distribution:
===================
5V (Pi) -----> 3.3V LDO (AMS1117-3.3 or similar)
          |        |
          |        +---> All 3.3V components
          |
          +---> Isolated DC-DC (for CAN bus side)
                   |
                   +---> ISO1050 VCC2 (5V isolated)
```

---

## Bill of Materials (Key Components)

| Ref | Component | Package | Qty | Notes |
|-----|-----------|---------|-----|-------|
| U1 | MAX-M10S | LCC-16 | 1 | GPS module |
| U2 | BNO085 | LGA-28 | 1 | 9-axis IMU |
| U3 | MCP2515 | SOIC-18 | 1 | CAN controller |
| U4 | ISO1050 | SOIC-8 | 1 | Isolated CAN xcvr |
| U5 | MAX3088 | SOIC-8 | 1 | RS-422 xcvr |
| U6 | DS3231 | SOIC-16 | 1 | RTC |
| U7 | AMS1117-3.3 | SOT-223 | 1 | 3.3V LDO |
| U8 | B0505S-1W | SIP-4 | 1 | Isolated DC-DC for CAN |
| Y1 | 8MHz Crystal | HC49 | 1 | For MCP2515 |
| J1 | U.FL Connector | SMD | 1 | GPS antenna |
| J2 | 2x20 Header | THT | 1 | Pi GPIO |
| J3 | Terminal Block 4P | THT | 1 | CAN bus |
| J4 | Terminal Block 4P | THT | 1 | RS-422 |
| BT1 | CR2032 Holder | THT | 1 | RTC backup |

---

## Assembly Order

Follow this sequence for best results:

### Phase 1: Power Section (SMD)
1. **3.3V LDO (U7)** - Start with power; allows testing before proceeding
   - SOT-223 is easy to hand-solder
   - Add input/output capacitors (10uF + 100nF each)
2. **Isolated DC-DC (U8)** - For CAN bus power
   - Follow datasheet for input/output filtering

### Phase 2: Digital ICs (SMD)
3. **DS3231 RTC (U6)** - Large SOIC-16, good warm-up for finer pitch
4. **MCP2515 CAN Controller (U3)** - SOIC-18
   - Install 8MHz crystal and load capacitors nearby
5. **MAX3088 RS-422 (U5)** - SOIC-8
6. **ISO1050 CAN Transceiver (U4)** - SOIC-8

### Phase 3: Fine-Pitch Components (SMD)
7. **BNO085 IMU (U2)** - 0.5mm pitch LGA
   - This is the most challenging component
   - Use solder paste and hot air or reflow
   - Verify orientation carefully (dot = pin 1)
8. **MAX-M10S GPS (U1)** - LCC package
   - Requires hot air or reflow
   - Add SAW filter and matching network per datasheet

### Phase 4: Through-Hole Components
9. **40-pin GPIO header (J2)** - Ensure perpendicular alignment
10. **Terminal blocks (J3, J4)** - CAN and RS-422
11. **CR2032 battery holder (BT1)**
12. **Status LEDs and resistors**

### Phase 5: Connectors and Final
13. **U.FL antenna connector (J1)**
14. **Any remaining passives**
15. **Visual inspection before power-up**

---

## Soldering Tips by Component Type

### SOIC Packages (MCP2515, DS3231, MAX3088, ISO1050)

1. **Preparation**
   - Apply flux to pads
   - Tin ONE corner pad with small amount of solder

2. **Alignment**
   - Place component, align all pins with pads
   - Reflow the tinned corner while holding component with tweezers
   - Verify alignment under magnification

3. **Soldering**
   - Apply flux to all pins
   - Use drag soldering: load iron tip with solder, drag across pins
   - Work one side at a time
   - Temperature: 320-350C for leaded, 350-380C for lead-free

4. **Inspection**
   - Check for bridges under magnification
   - Remove bridges with flux + clean iron tip or solder wick

### LGA Package (BNO085)

**Method A: Hot Air (Recommended)**
1. Apply solder paste to pads using stencil or syringe
2. Place component with tweezers, verify pin 1 orientation
3. Hot air at 250-280C (lead-free), circular motion
4. Watch for solder reflow (component will "settle" into place)
5. Allow to cool naturally

**Method B: Reflow Oven**
1. Apply solder paste via stencil
2. Place component
3. Run appropriate reflow profile
4. Inspect after cooling

**Common Issues:**
- Component rotation: Very hard to fix; may need to remove and reclean
- Insufficient solder: No connection on some pins; reflow with more paste
- Tombstoning: Uneven heating; use slower preheat

### LCC Package (MAX-M10S GPS)

1. This is similar to LGA - castellated connections on bottom and sides
2. Apply solder paste, place component, reflow with hot air
3. After reflow, you can touch up visible castellation connections with soldering iron
4. **Critical**: Do not overheat - GPS modules are sensitive

### Through-Hole Components

1. **GPIO Header**
   - Use a breadboard or Pi to ensure perfect alignment
   - Solder one corner pin, check alignment, then complete

2. **Terminal Blocks**
   - Ensure flush against PCB before soldering
   - Use enough solder for mechanical strength (high-current connections)

3. **Battery Holder**
   - Quick work - don't overheat plastic

### Crystal (8MHz for MCP2515)

- Solder quickly to avoid thermal shock
- Verify orientation if polarized
- Keep load capacitors close (typically 15-22pF)

---

## Testing Procedure

### Stage 1: Power Verification (Before ICs if Possible)

If you assembled power section first:

```bash
# Expected voltages
# - 3.3V rail: 3.30V +/- 0.05V
# - Isolated 5V (CAN): 5.0V +/- 0.1V
```

1. Apply 5V to the 5V pin (or via Pi)
2. Measure 3.3V LDO output
3. Measure isolated DC-DC output
4. Check current draw with no ICs: Should be < 5mA

### Stage 2: I2C Device Detection

```bash
# Install i2c-tools
sudo apt install i2c-tools

# Scan I2C bus
sudo i2cdetect -y 1

# Expected addresses:
#   0x42 - MAX-M10S (GPS)
#   0x4A - BNO085 (IMU)
#   0x68 - DS3231 (RTC)
```

**If devices missing:**
- Check solder joints under magnification
- Verify 3.3V power at each IC
- Check pull-up resistors on SDA/SCL (typically 4.7k)

### Stage 3: RTC Verification

```bash
# Read RTC
sudo hwclock -r

# Set RTC from system time
sudo hwclock -w

# Check if time persists after power cycle
```

### Stage 4: GPS Testing

```bash
# Check for GPS serial data
sudo cat /dev/serial0

# Or use gpsd
sudo apt install gpsd gpsd-clients
sudo gpsd /dev/serial0 -F /var/run/gpsd.sock
gpsmon

# Verify PPS signal (requires pps-tools)
sudo apt install pps-tools
sudo ppstest /dev/pps0
```

**GPS Fix Indicators:**
- Cold start: 30-60 seconds with clear sky view
- Warm start: 5-10 seconds
- Hot start: 1-2 seconds

### Stage 5: IMU Testing

```bash
# Using Python with adafruit-circuitpython-bno08x
pip3 install adafruit-circuitpython-bno08x

python3 << 'EOF'
import board
import busio
from adafruit_bno08x.i2c import BNO08X_I2C
from adafruit_bno08x import BNO_REPORT_ROTATION_VECTOR

i2c = busio.I2C(board.SCL, board.SDA)
bno = BNO08X_I2C(i2c)
bno.enable_feature(BNO_REPORT_ROTATION_VECTOR)

while True:
    quat = bno.quaternion
    print(f"Quaternion: {quat}")
EOF
```

### Stage 6: CAN Bus Testing

```bash
# Load kernel modules
sudo modprobe mcp251x
sudo modprobe can-dev

# Configure CAN interface (250kbps for NMEA 2000)
sudo ip link set can0 type can bitrate 250000
sudo ip link set up can0

# Monitor CAN traffic
candump can0

# Send test frame (loopback test if no other device)
cansend can0 123#DEADBEEF
```

### Stage 7: RS-422 Testing

```bash
# Configure UART for RS-422
# Connect TX+ to RX+ and TX- to RX- for loopback test

# Test with minicom
minicom -D /dev/ttyAMA1 -b 4800

# Or Python
python3 << 'EOF'
import serial
ser = serial.Serial('/dev/ttyAMA1', 4800, timeout=1)
ser.write(b'$GPTEST*00\r\n')
print(ser.readline())
EOF
```

### Stage 8: Full Integration Test

```bash
# Run OpenHelm diagnostics
openhelm-diag --full

# Check all sensors reporting
openhelm-status
```

---

## Troubleshooting

### Power Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No 3.3V output | LDO not soldered properly | Reflow LDO joints |
| 3.3V low (< 3.2V) | Overloaded or shorted | Check for shorts; measure current |
| Isolated 5V missing | DC-DC not working | Check input voltage, DC-DC orientation |
| High current draw (> 200mA) | Short circuit | Inspect for solder bridges |

### I2C Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No devices detected | Missing pull-ups | Add 4.7k pull-ups to SDA/SCL |
| Intermittent detection | Bad solder joint | Reflow I2C pins |
| Address conflict | Wrong address selected | Check address pins/jumpers |
| Bus hangs | Device holding SDA low | Power cycle; check for shorts |

### GPS Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No serial data | UART not configured | Check /boot/config.txt UART settings |
| No fix after 5 min | Antenna issue | Check U.FL connection; try outdoor |
| PPS not working | GPIO not configured | Check device tree overlay |
| Intermittent data | RF interference | Check antenna placement, shielding |

### IMU Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Not detected on I2C | Poor LGA solder | Reflow with hot air |
| Erratic readings | Magnetic interference | Move away from power components |
| Calibration fails | IMU needs motion | Perform figure-8 motions |
| Reset required often | Power instability | Add more decoupling capacitors |

### CAN Bus Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No interrupts | INT line not connected | Check GPIO17 connection to MCP2515 INT |
| No bus activity | Termination missing | Add 120 ohm at each end of bus |
| Error frames only | Wrong bitrate | Verify 250kbps for NMEA 2000 |
| Isolation failure | DC-DC not working | Check isolated power supply |

### RS-422 Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No data received | TX/RX swapped | Check wiring; swap if needed |
| Garbage data | Wrong baud rate | Try 4800 (NMEA 0183 standard) |
| Short range only | Termination issues | Add 120 ohm termination at receiver |
| Ground loop noise | No isolation | Consider adding RS-422 isolator |

### RTC Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Time not keeping | Battery dead/missing | Replace CR2032 |
| Time drifts badly | Crystal issue | Check crystal connections |
| hwclock fails | Driver not loaded | Load rtc-ds3231 module |

---

## Final Checklist

Before considering the build complete:

- [ ] All voltages verified (3.3V, 5V isolated)
- [ ] All I2C devices responding
- [ ] GPS acquiring fix with good sky view
- [ ] GPS PPS signal verified
- [ ] IMU returning valid orientation data
- [ ] CAN bus transmit/receive working
- [ ] RS-422 loopback test passed
- [ ] RTC keeping time through power cycle
- [ ] Status LEDs functioning
- [ ] No excessive heat from any component
- [ ] Current draw within spec (< 150mA typical)

---

## Appendix: Config.txt Settings

Add to `/boot/config.txt`:

```ini
# Enable I2C
dtparam=i2c_arm=on

# Enable SPI for CAN
dtparam=spi=on

# Enable UART for GPS
enable_uart=1
dtoverlay=disable-bt

# MCP2515 CAN controller
dtoverlay=mcp2515-can0,oscillator=8000000,interrupt=17

# DS3231 RTC
dtoverlay=i2c-rtc,ds3231

# GPS PPS
dtoverlay=pps-gpio,gpiopin=4

# Additional UART for RS-422
dtoverlay=uart2
```

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2024-01 | Initial release |

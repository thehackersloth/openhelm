# Navigation Node

The Navigation Node is the core of the OpenHelm system. It runs OpenCPN chart plotter with the opencpn-web-control plugin, Signal K marine data server, and PyPilot autopilot software. All marine sensor data flows through this node before distribution to the cluster.

## Table of Contents

- [Overview](#overview)
- [Hardware Requirements](#hardware-requirements)
- [Software Stack](#software-stack)
- [NMEA 0183 Connection Guide](#nmea-0183-connection-guide)
- [NMEA 2000 Setup](#nmea-2000-setup)
- [Signal K Configuration](#signal-k-configuration)
- [PyPilot Integration](#pypilot-integration)
- [Troubleshooting](#troubleshooting)
- [Performance Tuning](#performance-tuning)

---

## Overview

### What It Does

The Navigation Node serves as the primary navigation computer for your vessel:

| Function | Software | Purpose |
|----------|----------|---------|
| Chart Plotting | OpenCPN | Vector/raster chart display, route planning, waypoint management |
| Remote Access | opencpn-web-control | REST/WebSocket API for dashboard and mobile access |
| Data Hub | Signal K | Translates NMEA to JSON, provides unified marine data API |
| Autopilot | PyPilot | Heading hold, route following, compass calibration |
| Sensor Input | NMEA 0183/2000 | GPS, AIS, depth, wind, compass, autopilot feedback |

### Data Flow

```
[GPS Antenna] ──► [Marine HAT GPS] ──► [gpsd] ──► [Signal K]
                                                      │
[NMEA 0183 Sensors] ──► [Marine HAT RS-422] ──────────┤
                                                      │
[NMEA 2000 Bus] ──► [Marine HAT CAN] ──► [CANboat] ──┤
                                                      ▼
                                              [Signal K Server]
                                                      │
                    ┌─────────────────────────────────┼─────────────────────────────────┐
                    ▼                                 ▼                                 ▼
               [OpenCPN]                         [PyPilot]                    [MQTT → Dashboard]
                    │
                    ▼
          [opencpn-web-control]
                    │
                    ▼
          [Web Browser / Mobile]
```

### Service Ports

| Service | Port | Protocol |
|---------|------|----------|
| OpenCPN Web Control | 8080 | HTTP/WebSocket |
| Signal K | 3000 | HTTP/WebSocket |
| Signal K Admin UI | 3000 | HTTP |
| PyPilot | 23322 | TCP |
| PyPilot Web | 8000 | HTTP |
| gpsd | 2947 | TCP |

---

## Hardware Requirements

### Required Components

| Component | Specification | Notes |
|-----------|---------------|-------|
| Raspberry Pi 5 | 8GB RAM | 4GB works but limits chart caching |
| OpenHelm Marine HAT | v0.1+ | GPS, CAN, RS-422, IMU, RTC |
| OpenHelm Power HAT | v0.1+ | 10-30V DC input, safe shutdown |
| GPS Antenna | Active, SMA | 3-5V bias, 28dB gain typical |
| MicroSD Card | 32GB+ Class A2 | Recommend Samsung PRO Endurance |
| Enclosure | IP65+ | See enclosure designs |

### Marine HAT Capabilities

The Marine HAT provides all sensor interfaces:

- **GPS**: u-blox MAX-M10S, 10Hz update, multi-GNSS (GPS/GLONASS/Galileo/BeiDou)
- **NMEA 0183**: 4x isolated RS-422 ports (2 in, 2 out)
- **NMEA 2000**: Isolated CAN bus with MCP2515 controller
- **IMU**: BNO085 9-DOF for PyPilot heading
- **RTC**: DS3231 battery-backed real-time clock

### Wiring Overview

```
                    ┌─────────────────────────────────┐
                    │         MARINE HAT              │
  GPS Antenna ──────┤ SMA                             │
                    │                                 │
  NMEA 0183 #1 ─────┤ J3: +A -B GND +A -B (Talker 1)  │
  NMEA 0183 #2 ─────┤ J4: +A -B GND +A -B (Talker 2)  │
  NMEA 0183 #3 ─────┤ J5: +A -B GND +A -B (Listener)  │
  NMEA 0183 #4 ─────┤ J6: +A -B GND +A -B (Listener)  │
                    │                                 │
  NMEA 2000 ────────┤ J7: DeviceNet Micro             │
                    │     H  L  GND  +12V  Shield     │
                    └─────────────────────────────────┘
```

### Power Requirements

| State | Current @ 5V | Notes |
|-------|--------------|-------|
| Idle | ~800mA | OpenCPN running, screen off |
| Active | ~1.2A | Chart rendering, GPS active |
| Peak | ~2.0A | Heavy route calculation |

The Power HAT provides 3A continuous from 10-30V DC boat power.

---

## Software Stack

### Pre-installed Services

The Navigation Node image includes:

```
opencpn                 # Chart plotter
opencpn-web-control     # REST/WebSocket plugin
signalk-server          # Marine data server
pypilot                 # Autopilot software
gpsd                    # GPS daemon
canboat                 # NMEA 2000 tools
mosquitto-clients       # MQTT publishing
avahi-daemon            # mDNS discovery
```

### Service Management

```bash
# Check all OpenHelm services
sudo systemctl status opencpn signalk pypilot gpsd

# View service logs
journalctl -u signalk -f
journalctl -u opencpn -f
journalctl -u pypilot -f

# Restart a service
sudo systemctl restart signalk

# Enable/disable service at boot
sudo systemctl enable pypilot
sudo systemctl disable pypilot
```

### OpenCPN Configuration

OpenCPN runs headless with virtual framebuffer:

```bash
# OpenCPN data directory
/home/helm/.opencpn/

# Chart directories
/home/helm/charts/           # Local charts
/mnt/storage/charts/         # NAS-mounted charts (when available)

# Plugin directory
/usr/lib/opencpn/

# Config file
/home/helm/.opencpn/opencpn.conf
```

Key configuration entries in `opencpn.conf`:

```ini
[Settings]
# Enable web control plugin
EnableWebControl=1

# Chart rendering
OpenGL=1
SmoothPanZoom=1

# NMEA connections configured in [Connections] section
```

### opencpn-web-control Plugin

The plugin exposes OpenCPN functionality via REST API:

```bash
# Get current position
curl http://navigation.local:8080/api/v1/position

# Get active route
curl http://navigation.local:8080/api/v1/route/active

# Set autopilot heading
curl -X POST http://navigation.local:8080/api/v1/autopilot/heading \
  -H "Content-Type: application/json" \
  -d '{"heading": 270}'

# WebSocket for real-time data
wscat -c ws://navigation.local:8080/ws
```

---

## NMEA 0183 Connection Guide

### RS-422 Basics

NMEA 0183 uses RS-422 differential signaling:

| Wire | Signal | Description |
|------|--------|-------------|
| +A | Data+ | Positive data line (sometimes labeled A, TX+, or D+) |
| -B | Data- | Negative data line (sometimes labeled B, TX-, or D-) |
| GND | Ground | Signal ground (connect to boat ground) |

**Important**: RS-422 is differential. Connect +A to +A and -B to -B. Swapping them inverts the signal (no data).

### Marine HAT NMEA Ports

| Port | Terminal | Direction | Default Use |
|------|----------|-----------|-------------|
| J3 | Talker 1 | Input/Output | GPS/AIS input |
| J4 | Talker 2 | Input/Output | Depth/Wind input |
| J5 | Listener 1 | Input only | Spare input |
| J6 | Listener 2 | Input only | Autopilot output |

### Wiring Common Devices

**GPS (Input)**
```
GPS Device          Marine HAT J3
  TX+  ─────────►   +A (In)
  TX-  ─────────►   -B (In)
  GND  ─────────►   GND
```

**AIS Receiver (Input)**
```
AIS Device          Marine HAT J3 or J4
  TX+  ─────────►   +A (In)
  TX-  ─────────►   -B (In)
  GND  ─────────►   GND
```

**Autopilot (Output from OpenHelm)**
```
Marine HAT J6       Autopilot
  +A (Out)  ───────►  RX+
  -B (Out)  ───────►  RX-
  GND       ───────►  GND
```

**Depth/Wind Instrument (Input)**
```
Instrument          Marine HAT J4
  TX+  ─────────►   +A (In)
  TX-  ─────────►   -B (In)
  GND  ─────────►   GND
```

### Baud Rates

| Device Type | Standard Baud | Notes |
|-------------|---------------|-------|
| GPS | 4800 or 38400 | Modern GPS often 38400 |
| AIS | 38400 | Always 38400 |
| Depth/Wind | 4800 | Traditional NMEA |
| Autopilot | 4800 | Some support 38400 |

### Serial Port Configuration

The Marine HAT NMEA ports appear as:

```
/dev/ttyAMA2    # J3 - Talker 1
/dev/ttyAMA3    # J4 - Talker 2
/dev/ttyAMA4    # J5 - Listener 1
/dev/ttyAMA5    # J6 - Listener 2
```

Configure in `/etc/default/gpsd` for GPS:

```bash
# GPS on Marine HAT
DEVICES="/dev/ttyAMA2"
GPSD_OPTIONS="-n"
BAUDRATE="38400"
```

Or use `stty` for manual configuration:

```bash
# Set baud rate on port
sudo stty -F /dev/ttyAMA3 4800 raw -echo

# Test input (Ctrl+C to stop)
cat /dev/ttyAMA3
```

### Common NMEA 0183 Sentences

| Sentence | Source | Data |
|----------|--------|------|
| $GPGGA | GPS | Position, fix quality, satellites |
| $GPRMC | GPS | Position, speed, course, date/time |
| $GPVTG | GPS | Track and ground speed |
| $SDDBT | Depth | Depth below transducer |
| $SDDPT | Depth | Depth with offset |
| $WIMWV | Wind | Wind speed and angle |
| $HCHDG | Compass | Heading with deviation/variation |
| $AIVDM | AIS | AIS vessel reports |
| $AIVDO | AIS | Own vessel AIS data |

### Troubleshooting NMEA 0183

```bash
# Check if data is arriving
cat /dev/ttyAMA3

# Check with specific baud rate
stty -F /dev/ttyAMA3 4800 && cat /dev/ttyAMA3

# Decode NMEA sentences
gpspipe -r

# Check Signal K is receiving
curl http://localhost:3000/signalk/v1/api/vessels/self
```

**No data received?**
1. Check wiring polarity (+A to +A, -B to -B)
2. Verify baud rate matches source device
3. Confirm device is transmitting (LED activity)
4. Check ground connection

---

## NMEA 2000 Setup

### CAN Bus Basics

NMEA 2000 runs on CAN bus at 250 kbps. The Marine HAT uses:
- MCP2515 CAN controller (SPI)
- ISO1050 isolated transceiver

### Physical Connection

Connect to the NMEA 2000 backbone via DeviceNet Micro connector (J7):

| Pin | Signal | Wire Color |
|-----|--------|------------|
| 1 | CAN_H | White |
| 2 | CAN_L | Blue |
| 3 | GND | Black |
| 4 | +12V | Red |
| 5 | Shield | Bare/Drain |

**Note**: The Marine HAT provides isolation. The +12V pin is for reference only; the HAT is powered from the Pi.

### CAN Interface Setup

The Marine HAT CAN interface is configured on boot:

```bash
# Check CAN interface
ip link show can0

# Manual setup if needed
sudo ip link set can0 type can bitrate 250000
sudo ip link set can0 up

# View raw CAN frames
candump can0
```

### CANboat Tools

CANboat converts NMEA 2000 to readable formats:

```bash
# Decode PGNs to JSON
actisense-serial -r /dev/can0 | analyzer -json

# Common tool pipeline
candump can0 | candump2analyzer | analyzer -json

# Send to Signal K
candump can0 | candump2analyzer | analyzer -json | \
  mosquitto_pub -t 'signalk/delta' -l
```

### NMEA 2000 PGN Reference

| PGN | Name | Data |
|-----|------|------|
| 126992 | System Time | Date/time from GPS |
| 127250 | Vessel Heading | Magnetic/true heading |
| 127251 | Rate of Turn | Degrees per second |
| 128259 | Speed (Water) | Speed through water |
| 128267 | Water Depth | Depth below transducer |
| 129025 | Position Rapid | Latitude/longitude (fast) |
| 129026 | COG/SOG Rapid | Course and speed over ground |
| 129029 | GNSS Position | Full position data |
| 129033 | Local Time Offset | UTC offset |
| 129283 | Cross Track Error | Navigation XTE |
| 129284 | Navigation Data | Waypoint, bearing, range |
| 130306 | Wind Data | Apparent/true wind |
| 130312 | Temperature | Water, air, etc. |

### Signal K CAN Connection

Configure in Signal K admin UI (`http://navigation.local:3000`):

1. Go to **Server** → **Connections**
2. Click **Add** → **NMEA 2000**
3. Select source: **CANboat (canboatjs)**
4. Set interface: `can0`
5. Click **Apply**

Or edit `~/.signalk/settings.json`:

```json
{
  "pipedProviders": [
    {
      "id": "nmea2000",
      "pipeElements": [
        {
          "type": "providers/canbus",
          "options": {
            "canDevice": "can0"
          }
        }
      ]
    }
  ]
}
```

---

## Signal K Configuration

### Overview

Signal K is the central data hub. All sensors feed into Signal K, which distributes data to:
- OpenCPN (via plugin or TCP)
- PyPilot (via plugin)
- Dashboard (via MQTT)
- InfluxDB (via plugin)

### Configuration Files

```
~/.signalk/
├── settings.json       # Main configuration
├── security.json       # Users and permissions
├── plugin-config-data/ # Plugin settings
└── node_modules/       # Installed plugins
```

### Web Admin Interface

Access at `http://navigation.local:3000`:

1. **Dashboard**: Real-time data display
2. **Server** → **Connections**: Add data sources
3. **Server** → **Plugin Config**: Configure plugins
4. **Security**: Manage users and access

### Adding Data Connections

#### GPS via gpsd

```json
{
  "pipedProviders": [
    {
      "id": "gpsd",
      "pipeElements": [
        {
          "type": "providers/gpsd",
          "options": {
            "hostname": "localhost",
            "port": 2947
          }
        }
      ]
    }
  ]
}
```

#### NMEA 0183 Serial

```json
{
  "pipedProviders": [
    {
      "id": "nmea0183-depth",
      "pipeElements": [
        {
          "type": "providers/serialport",
          "options": {
            "device": "/dev/ttyAMA3",
            "baudrate": 4800
          }
        },
        {
          "type": "providers/nmea0183-signalk"
        }
      ]
    }
  ]
}
```

### Essential Plugins

Install via admin UI or npm:

```bash
# MQTT integration (for dashboard)
npm install @signalk/signalk-to-mqtt

# InfluxDB logging
npm install signalk-to-influxdb

# Autopilot API
npm install @signalk/autopilot-signalk

# Anchor alarm
npm install signalk-anchoralarm-plugin
```

### MQTT Output

Configure `signalk-to-mqtt` plugin:

```json
{
  "mqtt": {
    "host": "network.local",
    "port": 1883,
    "prefix": "signalk"
  },
  "paths": [
    "navigation.position",
    "navigation.speedOverGround",
    "navigation.courseOverGroundTrue",
    "environment.depth.belowTransducer",
    "environment.wind.speedApparent",
    "environment.wind.angleApparent"
  ]
}
```

### REST API Examples

```bash
# Get all vessel data
curl http://navigation.local:3000/signalk/v1/api/vessels/self

# Get specific path
curl http://navigation.local:3000/signalk/v1/api/vessels/self/navigation/position

# Subscribe to updates (WebSocket)
wscat -c ws://navigation.local:3000/signalk/v1/stream?subscribe=all
```

---

## PyPilot Integration

### Overview

PyPilot provides autopilot functionality using the Marine HAT IMU (BNO085) for heading. It can:
- Hold a compass heading
- Follow a route from OpenCPN
- Maintain wind angle (with wind sensor)

### Architecture

```
[BNO085 IMU] ──► [pypilot] ──► [Motor Controller]
                    │
                    ▼
            [Signal K] ──► [OpenCPN]
```

### Configuration

PyPilot config location:

```
~/.pypilot/
├── pypilot.conf        # Main settings
├── compass.conf        # Compass calibration
└── servo.conf          # Motor settings
```

Key settings in `pypilot.conf`:

```python
# IMU configuration
imu.type = 'BNO085'
imu.bus = 1
imu.address = 0x4A

# Autopilot mode
ap.mode = 'compass'  # or 'gps', 'wind', 'true wind'

# Gains (tune for your boat)
ap.pilot.P = 0.7
ap.pilot.I = 0.02
ap.pilot.D = 0.15
```

### Web Interface

Access PyPilot web UI at `http://navigation.local:8000`:

- Engage/disengage autopilot
- Set heading
- Adjust gains
- Calibrate compass
- View system status

### Command Line Control

```bash
# Check PyPilot status
pypilot_client --get ap.enabled

# Enable autopilot
pypilot_client --set ap.enabled true

# Set heading
pypilot_client --set ap.heading_command 270

# Change mode
pypilot_client --set ap.mode compass

# Disengage
pypilot_client --set ap.enabled false
```

### Compass Calibration

Run calibration wizard:

```bash
pypilot_calibration
```

Or via web UI:
1. Go to `http://navigation.local:8000`
2. Click **Calibration**
3. Follow on-screen instructions (rotate boat in all axes)

### Signal K Integration

Install the PyPilot Signal K plugin:

```bash
cd ~/.signalk
npm install signalk-autopilot
```

Configure via Signal K admin UI:
1. Go to **Plugin Config** → **Autopilot**
2. Select **Provider**: PyPilot
3. Set **PyPilot Host**: `localhost`
4. Set **PyPilot Port**: `23322`

### OpenCPN Integration

OpenCPN sends route waypoints to PyPilot via Signal K:

1. In OpenCPN, enable **Autopilot** output in connections
2. Activate a route in OpenCPN
3. PyPilot receives bearing to next waypoint
4. Set PyPilot mode to `gps` for route following

### Motor Controller Wiring

PyPilot outputs to a motor controller. Example with DC motor:

```
PyPilot GPIO 18 (PWM) ──► Motor Controller PWM In
PyPilot GPIO 23 (Dir) ──► Motor Controller Direction
Pi GND                ──► Motor Controller GND
```

Configure in `servo.conf`:

```python
servo.type = 'pwm'
servo.gpio_pwm = 18
servo.gpio_dir = 23
servo.max_current = 7.0
```

---

## Troubleshooting

### Service Won't Start

```bash
# Check service status
sudo systemctl status signalk

# View detailed logs
journalctl -u signalk -n 50

# Check for port conflicts
sudo ss -tlnp | grep 3000
```

### No GPS Fix

```bash
# Check GPS daemon
sudo systemctl status gpsd

# Check raw GPS data
cat /dev/ttyAMA0  # Internal GPS

# Query GPS status
gpspipe -w -n 5

# Check antenna connection
cgps -s
```

**Common causes:**
- Antenna not connected or damaged
- Antenna needs clear sky view
- GPS module needs cold start (wait 5-10 minutes)

### NMEA Data Not Appearing

```bash
# Check raw serial data
cat /dev/ttyAMA3

# Check baud rate
stty -F /dev/ttyAMA3

# Check Signal K inputs
curl http://localhost:3000/signalk/v1/api/vessels/self
```

**Common causes:**
- Wrong baud rate
- Swapped +A/-B wires
- Device not transmitting
- Wrong serial port

### CAN Bus Issues

```bash
# Check interface status
ip link show can0

# Check for CAN errors
ip -details -statistics link show can0

# Reset CAN interface
sudo ip link set can0 down
sudo ip link set can0 type can bitrate 250000
sudo ip link set can0 up
```

**Common causes:**
- Missing termination resistor (120 ohm)
- Wrong baud rate (must be 250000)
- Wiring issues (check H/L)
- Bus overload

### PyPilot Not Responding

```bash
# Check service
sudo systemctl status pypilot

# Check IMU detected
i2cdetect -y 1  # Should show 0x4A

# Test IMU directly
pypilot_imu
```

**Common causes:**
- IMU not detected (check I2C connection)
- Calibration needed
- Service crashed (check logs)

### High CPU Usage

```bash
# Check what's using CPU
top -c

# OpenCPN chart rendering too heavy
# Reduce chart detail in settings

# Signal K plugins
# Disable unused plugins
```

### Memory Issues

```bash
# Check memory
free -h

# OpenCPN can use significant memory for charts
# Limit chart cache in opencpn.conf:
[Settings]
ChartCacheLimit=256
```

---

## Performance Tuning

### General Optimization

```bash
# Reduce logging verbosity
sudo journalctl --vacuum-size=100M

# Disable unnecessary services
sudo systemctl disable bluetooth
sudo systemctl disable cups

# Set CPU governor to performance (optional, more power)
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
```

### OpenCPN Optimization

Edit `/home/helm/.opencpn/opencpn.conf`:

```ini
[Settings]
# Enable OpenGL rendering (faster)
OpenGL=1
DisableOpenGL=0

# Reduce chart cache if memory limited
ChartCacheLimit=256

# Optimize for headless operation
ShowChartbar=0
ShowDepthUnits=0

# Reduce AIS targets displayed
AISShowTracks=0
AIS_CPA_Alert=1
AIS_CPA_Alert_Audio=0
```

### Signal K Tuning

Reduce update rates for stable data:

```json
{
  "settings": {
    "pruneContextsMinutes": 60,
    "interfaces": {
      "ws": {
        "maxSendRate": 5
      }
    }
  }
}
```

### Network Optimization

```bash
# Disable IPv6 if not needed
echo 'net.ipv6.conf.all.disable_ipv6 = 1' | sudo tee -a /etc/sysctl.conf

# Optimize for low latency
echo 'net.core.netdev_max_backlog = 1000' | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

### SD Card Longevity

```bash
# Reduce writes with tmpfs
# Add to /etc/fstab:
tmpfs /var/log tmpfs defaults,noatime,nosuid,mode=0755,size=100m 0 0
tmpfs /tmp tmpfs defaults,noatime,nosuid,mode=1777,size=200m 0 0

# Disable swap
sudo dphys-swapfile swapoff
sudo systemctl disable dphys-swapfile
```

### Real-Time Priority

For time-sensitive services:

```bash
# Add to /etc/systemd/system/pypilot.service.d/priority.conf
[Service]
CPUSchedulingPolicy=fifo
CPUSchedulingPriority=80
```

### Monitoring Performance

```bash
# System overview
htop

# Disk I/O
iotop -a

# Network
iftop

# Temperature (throttling check)
vcgencmd measure_temp

# Throttling status
vcgencmd get_throttled
# 0x0 = no throttling, good
```

---

## Quick Reference

### Service Commands

```bash
sudo systemctl start|stop|restart|status opencpn
sudo systemctl start|stop|restart|status signalk
sudo systemctl start|stop|restart|status pypilot
sudo systemctl start|stop|restart|status gpsd
```

### Log Files

```bash
journalctl -u opencpn -f
journalctl -u signalk -f
journalctl -u pypilot -f
journalctl -u gpsd -f
```

### Default URLs

| Service | URL |
|---------|-----|
| OpenCPN Web Control | http://navigation.local:8080 |
| Signal K | http://navigation.local:3000 |
| PyPilot | http://navigation.local:8000 |

### Key Paths

| Purpose | Path |
|---------|------|
| OpenCPN config | `/home/helm/.opencpn/` |
| Signal K config | `/home/helm/.signalk/` |
| PyPilot config | `/home/helm/.pypilot/` |
| Charts | `/home/helm/charts/` |
| Logs | `journalctl -u <service>` |

---

## See Also

- [Architecture Overview](../Architecture-Overview.md)
- [Bill of Materials](../BOM.md)
- [Signal K Integration](../SignalK-Integration.md)
- [PyPilot Setup](../PyPilot-Setup.md)
- [NMEA 2000 Integration](../Advanced-NMEA2000.md)

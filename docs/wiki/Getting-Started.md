# Getting Started with OpenHelm

Welcome to OpenHelm! This guide will walk you through setting up your first marine computing cluster. Whether you are building a new navigation system or upgrading an existing boat, OpenHelm provides a modular, open-source solution that grows with your needs.

## What is OpenHelm?

OpenHelm is a 4-node marine computing cluster built on Raspberry Pi 5. It replaces expensive proprietary marine electronics with open-source software running on affordable hardware.

```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│  Navigation │  │   Network   │  │   Storage   │  │     AI      │
│    Node     │  │    Node     │  │    Node     │  │    Node     │
├─────────────┤  ├─────────────┤  ├─────────────┤  ├─────────────┤
│ • OpenCPN   │  │ • WiFi AP   │  │ • Charts    │  │ • Object    │
│ • Signal K  │  │ • Dashboard │  │ • Logs      │  │   detection │
│ • PyPilot   │  │ • MQTT      │  │ • Backups   │  │ • Cameras   │
│ • NMEA I/O  │  │ • Routing   │  │ • Database  │  │ • Alerts    │
└─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘
```

**Key Features:**
- **Chart plotting** with OpenCPN and web-based control
- **Autopilot** integration via PyPilot
- **Universal connectivity** - NMEA 0183, NMEA 2000, GPS, AIS
- **AI-powered safety** - object detection, collision warnings
- **Local-first** - works without internet, syncs when connected
- **Web dashboard** - monitor and control from any device

## What You Will Need

### Required Hardware

| Item | Quantity | Notes |
|------|----------|-------|
| Raspberry Pi 5 | 4 | 2x 8GB (Nav, AI) + 2x 4GB (Network, Storage) |
| MicroSD Cards | 4 | 32GB minimum, A2 rated recommended |
| OpenHelm HATs | As needed | Marine HAT, Power HAT (see alternatives below) |
| Power Supply | 1 | 12-24V DC marine power |
| Network Cables | 3-4 | Cat5e or better |
| GPS Antenna | 1 | Active antenna with SMA connector |

### Commercial HAT Alternatives

If you prefer not to build OpenHelm HATs, these commercial options work well:

| HAT | Use Case | Features | Price |
|-----|----------|----------|-------|
| **PiCAN-M** | NMEA 2000 | CAN bus, isolated, marine-focused | ~$60 |
| **MacArthur HAT** | Full marine | CAN, RS422, GPS, IMU | ~$150 |
| **Sailor HAT** | Power + NMEA | Power management, NMEA 0183 | ~$80 |

See [Hardware Requirements](Hardware-Requirements.md) for detailed specifications.

### Software Requirements

- A computer with internet access (for downloading images)
- [Raspberry Pi Imager](https://www.raspberrypi.com/software/) (free)
- A web browser (Chrome, Firefox, Safari)

## Quick Start Path

### Step 1: Download Images

Download the pre-built images for each node type:

| Node | Image | Download |
|------|-------|----------|
| Navigation | `openhelm-nav-node.img.xz` | [Latest Release](https://github.com/openhelm/images/releases) |
| Network | `openhelm-net-node.img.xz` | [Latest Release](https://github.com/openhelm/images/releases) |
| Storage | `openhelm-nas-node.img.xz` | [Latest Release](https://github.com/openhelm/images/releases) |
| AI | `openhelm-ai-node.img.xz` | [Latest Release](https://github.com/openhelm/images/releases) |

Each image is approximately 2-4GB compressed.

### Step 2: Flash with Raspberry Pi Imager

1. Insert your microSD card into your computer
2. Open Raspberry Pi Imager
3. Click **Choose OS** > **Use custom** > Select the downloaded image
4. Click **Choose Storage** > Select your SD card
5. Click **Write** and wait for completion
6. Repeat for each node

**Tip:** Label your SD cards (Nav, Net, NAS, AI) to avoid confusion.

### Step 3: Boot and Configure

1. Insert the SD cards into their respective Raspberry Pis
2. Connect the Pis via Ethernet (or configure WiFi)
3. Connect power to all nodes
4. Wait 2-3 minutes for first boot to complete

The Network Node creates a WiFi access point automatically:
- **SSID:** `OpenHelm`
- **Password:** `sailsafe` (change this during setup!)

## First Boot Setup Wizard

When you first connect to the OpenHelm dashboard, a setup wizard guides you through initial configuration.

### What the Wizard Configures

1. **Network Settings**
   - WiFi access point name and password
   - Optional: marina WiFi or Starlink connection
   - Static IP assignments for nodes

2. **Vessel Information**
   - Boat name and type
   - MMSI number (for AIS)
   - Length, beam, draft dimensions

3. **Hardware Detection**
   - Automatic discovery of connected HATs
   - GPS, compass, depth sensor detection
   - NMEA device scanning

4. **Service Selection**
   - Enable/disable features per node
   - Chart sources and regions
   - Autopilot configuration

5. **User Accounts**
   - Admin password (change the default!)
   - Optional: crew accounts with limited access

## Connecting to the Dashboard

### Via WiFi

1. Connect your phone/tablet/laptop to the `OpenHelm` WiFi
2. Open a browser and go to: `http://dashboard.local` or `http://10.10.10.1`

### Via Ethernet

If connected to the same network:
1. Open a browser
2. Go to: `http://dashboard.local`

### Dashboard Overview

```
┌────────────────────────────────────────────────────────────┐
│  OpenHelm Dashboard                           [Settings]   │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │   Nav    │  │   Net    │  │   NAS    │  │    AI    │   │
│  │    OK    │  │    OK    │  │    OK    │  │    OK    │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
│                                                            │
│  Position: 47.6062°N, 122.3321°W                          │
│  Speed: 6.2 kts  Course: 287°M  Depth: 42.3 ft            │
│                                                            │
│  [Chart]  [Instruments]  [Autopilot]  [Cameras]  [Logs]   │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

The dashboard provides:
- **Node status** - green/yellow/red health indicators
- **Live data** - position, speed, heading, depth
- **Quick access** - to charts, instruments, settings
- **Alerts** - AIS targets, anchor watch, system warnings

## Adding Your First Sensor: GPS Example

Let us connect a GPS receiver to demonstrate the OpenHelm workflow.

### Hardware Setup

1. **Connect GPS to Navigation Node**
   - If using OpenHelm Marine HAT: Connect GPS antenna to SMA port
   - If using USB GPS: Plug into any USB port
   - If using RS-422 GPS: Connect to NMEA 0183 port on HAT

2. **Power on the Navigation Node**

### Software Configuration

1. Open the dashboard: `http://dashboard.local`
2. Navigate to **Settings** > **Sensors**
3. Click **Add Sensor**
4. Select **GPS** from the list
5. Choose the connection type:
   - `Internal (Marine HAT)` - Built-in MAX-M10S
   - `USB (/dev/ttyUSB0)` - USB GPS receiver
   - `Serial (/dev/ttyAMA0)` - GPIO serial
6. Click **Detect** to verify connection
7. Click **Save**

### Verify GPS is Working

1. Go to **Instruments** panel
2. Look for Position display showing coordinates
3. Check **Signal K** > **Data Browser** for:
   - `navigation.position.latitude`
   - `navigation.position.longitude`
   - `navigation.speedOverGround`
   - `navigation.courseOverGroundTrue`

**Tip:** GPS needs a clear view of the sky. First fix may take 30-60 seconds.

## Viewing Data in Signal K

Signal K is the marine data standard that OpenHelm uses internally. All sensor data flows through Signal K, making it available to all applications.

### Access Signal K Server

1. Open: `http://navigation.local:3000` or via dashboard
2. Default login: `admin` / `openhelm` (change this!)

### Data Browser

The Data Browser shows all available data paths:

```
navigation/
  ├── position/
  │   ├── latitude: 47.6062
  │   └── longitude: -122.3321
  ├── speedOverGround: 3.19 m/s
  ├── courseOverGroundTrue: 5.01 rad
  └── headingMagnetic: 4.98 rad
environment/
  ├── depth/
  │   └── belowTransducer: 12.9 m
  └── wind/
      ├── speedApparent: 8.2 m/s
      └── angleApparent: 0.52 rad
```

### Useful Signal K Endpoints

| Endpoint | Description |
|----------|-------------|
| `/signalk/v1/api/` | Full data tree |
| `/signalk/v1/stream` | WebSocket live stream |
| `/signalk/v1/api/vessels/self/navigation/position` | Current position |

### Plugins

Signal K plugins extend functionality:

- **signalk-autopilot** - PyPilot integration
- **signalk-anchoralarm** - Anchor watch
- **signalk-derived-data** - Calculated values (VMG, etc.)
- **signalk-to-influxdb** - Log to database

Install plugins via **Appstore** in Signal K admin interface.

## Next Steps

Congratulations! You have a working OpenHelm system. Here is where to go next:

### Learn More

- [Architecture Overview](Architecture-Overview.md) - How the system works
- [Node Types](Node-Types.md) - Deep dive into each node
- [Data Flow](Data-Flow.md) - How data moves through the system

### Add More Sensors

- [NMEA 2000 Integration](Advanced-NMEA2000.md) - Connect N2K devices
- [Custom Sensors](Advanced-Custom-Sensors.md) - Add non-standard sensors
- [Radar Integration](Advanced-Radar.md) - Connect radar displays

### Configure Applications

- [OpenCPN Web Control](OpenCPN-Web-Control.md) - Chart plotter setup
- [PyPilot Setup](PyPilot-Setup.md) - Autopilot configuration
- [Dashboard Config](Dashboard-Config.md) - Customize your dashboard

### Build Hardware

- [Marine HAT Build Guide](../hardware-guides/Marine-HAT-Build.md)
- [Power HAT Build Guide](../hardware-guides/Power-HAT-Build.md)
- [Bill of Materials](BOM.md)

### Get Help

- [GitHub Discussions](https://github.com/openhelm/openhelm-core/discussions) - Ask questions
- [Issue Tracker](https://github.com/openhelm/openhelm-core/issues) - Report bugs
- [Discord](https://discord.gg/openhelm) - Chat with the community

---

**Happy sailing!**

OpenHelm is open source. Contribute at [github.com/openhelm](https://github.com/openhelm).

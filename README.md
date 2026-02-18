<p align="center">
  <img src="docs/screenshots/00-dashboard-hero.png" alt="OpenHelm Dashboard" width="100%">
</p>

<h1 align="center">OpenHelm</h1>

<p align="center">
  <strong>Open-Source Marine Computing Cluster for Sailboats</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="LICENSE-HARDWARE"><img src="https://img.shields.io/badge/Hardware-CERN--OHL--S-green.svg" alt="Hardware: CERN-OHL-S"></a>
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#screenshots">Screenshots</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#installation">Installation</a> •
  <a href="#hardware">Hardware</a> •
  <a href="#contributing">Contributing</a>
</p>

---

**OpenHelm** is a complete, self-hosted marine computing platform designed for cruising sailboats. Built on a distributed cluster of Raspberry Pi nodes, it provides navigation, safety, communications, and vessel management—all without relying on cloud services or cellular connectivity.

One SD card per node. Complete boat control. Web-based everything.

## Why OpenHelm?

- **Offshore Ready**: Works completely offline with no cloud dependencies
- **Open Source**: Full control over your vessel's computing infrastructure
- **Distributed**: Multiple nodes provide redundancy and dedicated processing
- **Modern Stack**: Beautiful, responsive UI built with SvelteKit
- **Signal K Native**: Integrates with the open marine data standard
- **Cost Effective**: Built on Raspberry Pi hardware

## Features

### Navigation & Charts
- **Interactive Charts** with OpenStreetMap/OpenSeaMap tiles (offline capable)
- **GPS Position** tracking with course and speed displays
- **AIS Targets** with CPA/TCPA collision warnings
- **Track Recording** with voyage history
- **Celestial Navigation** tools for offshore passages
- **Weather/GRIB** data visualization and routing
- **OpenCPN** chart plotter with web remote control
- **PyPilot** open source autopilot integration

### Safety Systems
- **Man Overboard (MOB)** quick-action alerts
- **Anchor Watch** with customizable alarms
- **AIS Integration** with proximity warnings
- **Voyage Data Recorder** (VDR) with IMO-compliant data logging
- **Collision Warning** with Hailo-8L accelerated object detection
- **Emergency Contacts** and procedures

### Communications
- **VHF Radio** interface with DSC support
- **Satellite Communications** status monitoring
- **HF/SSB Radio** integration
- **MMSI Management** and DSC messaging

### Vessel Management
- **Maintenance Scheduling** with 80+ auto-generated items
  - Engine-specific templates (Yanmar, Lehman, Volvo, Perkins, etc.)
  - Hour-based and calendar-based scheduling
  - Status tracking (OK, Due Soon, Overdue)
- **Ship's Log** with automatic entries
- **Inventory Tracking** for spare parts and provisions
- **Tank Levels** (fuel, water, holding)
- **Power Monitoring** (batteries, solar, alternator)

### AI & Safety (AI Node)
- Hailo-8L accelerated object detection
- Crew overboard detection
- Voice control (offline, no cloud)
- Night vision camera support

### Infrastructure
- Automatic service discovery (mDNS)
- MQTT message bus
- Time-series database for logging
- Video recording and archival
- Remote access ready

## Screenshots

### Dashboard
Real-time overview of position, speed, heading, depth, wind, and system status.

<p align="center">
  <img src="docs/screenshots/00-dashboard-hero.png" alt="Dashboard" width="90%">
</p>

### AIS Targets
Track nearby vessels with CPA warnings and detailed vessel information.

<p align="center">
  <img src="docs/screenshots/02-ais-targets.png" alt="AIS Targets" width="90%">
</p>

### Voyage Data Recorder
IMO-compliant data recording with multiple channels and session history.

<p align="center">
  <img src="docs/screenshots/04-vdr.png" alt="VDR" width="90%">
</p>

### VHF Radio
Full radio interface with quick channel selection and DSC messaging.

<p align="center">
  <img src="docs/screenshots/05-radio.png" alt="VHF Radio" width="90%">
</p>

### Maintenance Schedule
Auto-generated maintenance tracking with engine-specific templates.

<p align="center">
  <img src="docs/screenshots/03-maintenance.png" alt="Maintenance" width="90%">
</p>

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        OpenHelm Cluster                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐        │
│   │  Nav Node   │    │  Net Node   │    │  NAS Node   │        │
│   │  (RPi 5)    │    │  (RPi 4)    │    │  (RPi 4)    │        │
│   │             │    │             │    │             │        │
│   │ • Signal K  │    │ • Router    │    │ • Storage   │        │
│   │ • GPS/AIS   │    │ • WiFi AP   │    │ • Media     │        │
│   │ • Dashboard │    │ • MQTT Bus  │    │ • Backups   │        │
│   │ • Charts    │    │ • VPN       │    │ • VDR Data  │        │
│   └──────┬──────┘    └──────┬──────┘    └──────┬──────┘        │
│          │                  │                   │               │
│          └──────────────────┼───────────────────┘               │
│                             │                                    │
│                    ┌────────┴────────┐                          │
│                    │   MQTT + k3s    │                          │
│                    │   Message Bus   │                          │
│                    └────────┬────────┘                          │
│                             │                                    │
│   ┌─────────────┐    ┌──────┴──────┐                            │
│   │  AI Node    │    │   Sensors   │                            │
│   │  (RPi 5)    │    │             │                            │
│   │             │    │ • NMEA 2000 │                            │
│   │ • Hailo-8L  │    │ • Seatalk   │                            │
│   │ • Vision    │    │ • I2C       │                            │
│   │ • Voice     │    │ • 1-Wire    │                            │
│   └─────────────┘    └─────────────┘                            │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Technology Stack

| Component | Technology |
|-----------|------------|
| **Dashboard** | SvelteKit 2.5, TypeScript |
| **Backend** | Python 3.12, FastAPI |
| **Data Protocol** | Signal K |
| **Message Bus** | MQTT (Mosquitto) |
| **Container Orchestration** | k3s (Kubernetes) |
| **Database** | SQLite, InfluxDB |
| **Maps** | Leaflet, OpenStreetMap |
| **Testing** | Playwright, pytest |
| **AI Acceleration** | Hailo-8L |

## Installation

### Prerequisites

- Raspberry Pi 4/5 (4GB+ RAM recommended)
- 32GB+ microSD card
- Network connectivity between nodes

### Quick Start

**Option 1: Pre-built Images**

1. **Download images** from [Releases](https://github.com/thehackersloth/openhelm/releases)
2. **Flash** each image to an SD card (one per node type)
3. **Boot** all Pis on your boat network
4. **Access** dashboard at `http://network.local`

**Option 2: Manual Installation**

```bash
# Clone the repository
git clone https://github.com/thehackersloth/openhelm.git
cd openhelm

# Dashboard setup
cd software/openhelm-dashboard
npm install
npm run build

# Core services setup
cd ../openhelm-core
pip install -e .
python -m openhelm.server
```

### Dashboard Development

```bash
cd software/openhelm-dashboard
npm install
npm run dev
```

### Running Tests

```bash
# Dashboard E2E tests
cd software/openhelm-dashboard
npx playwright install
npx playwright test

# Core unit tests
cd software/openhelm-core
pytest
```

## Hardware

### Recommended Node Specifications

| Node | Hardware | Purpose |
|------|----------|---------|
| **Nav Node** | RPi 5, 8GB | Primary navigation, Signal K server |
| **Net Node** | RPi 4, 4GB | Network services, MQTT broker |
| **NAS Node** | RPi 4, 4GB + USB SSD | Data storage, media server |
| **AI Node** | RPi 5, 8GB + Hailo-8L | Local AI processing, analysis |

### Custom OpenHelm HATs

| HAT | Function | Est. Cost |
|-----|----------|-----------|
| Marine HAT | GPS, IMU, NMEA 0183/2000, RTC | ~$100 |
| Power HAT | 12/24V input, safe shutdown, monitoring | ~$50 |
| Sensor Hub | I2C, 1-Wire, analog inputs, relays | ~$30 |

### Or Use Commercial Alternatives

- [PiCAN-M](https://copperhilltech.com/pican-m-nmea-0183-nmea-2000-hat-for-raspberry-pi/) - NMEA 0183 + 2000
- [MacArthur HAT](https://openmarine.net/macarthur-hat) - Full marine integration
- [Sailor HAT](https://docs.hatlabs.fi/sh-rpi/) - Power management + CAN

### Sensor Integration

- **GPS**: USB or serial GPS receivers (gpsd)
- **AIS**: dAISy USB receivers, Vesper, etc.
- **NMEA 2000**: USB gateways (Actisense, Yacht Devices)
- **Seatalk**: USB adapters for legacy instruments
- **Environmental**: I2C/1-Wire sensors (temp, humidity, barometer)

### Complete System Cost

| Configuration | Est. Cost |
|---------------|-----------|
| 4-Node Cluster (DIY HATs) | ~$1,100 |
| 4-Node Cluster (Commercial HATs) | ~$1,400 |
| With sensors and installation | ~$1,600 |

## Directory Structure

```
openhelm/
├── hardware/               # KiCad designs for custom HATs
│   ├── marine-hat/
│   ├── power-hat/
│   └── sensor-hub/
├── software/
│   ├── openhelm-dashboard/ # SvelteKit web dashboard
│   │   ├── src/
│   │   │   ├── routes/     # Page routes
│   │   │   ├── lib/        # Components & stores
│   │   │   └── app.css     # Global styles
│   │   └── tests/          # Playwright E2E tests
│   │
│   ├── openhelm-core/      # Python backend services
│   │   ├── openhelm/
│   │   │   ├── maintenance/# Maintenance scheduler
│   │   │   ├── signalk/    # Signal K client
│   │   │   └── mqtt/       # MQTT integration
│   │   └── tests/          # pytest unit tests
│   │
│   └── opencpn-web-control/# C++ OpenCPN plugin
├── images/                 # Pi image build scripts
│   ├── nav-node/
│   ├── net-node/
│   ├── nas-node/
│   └── ai-node/
├── docs/                   # Documentation
│   ├── wiki/
│   ├── screenshots/
│   └── hardware-guides/
└── tools/                  # Utilities
    └── ansible/
```

## Maintenance Templates

OpenHelm includes **80+ pre-configured maintenance items** covering:

- **Engine**: Oil changes, filters, impeller, coolant, belts, zincs
- **Rigging**: Standing rigging, running rigging, mast hardware
- **Safety**: Liferaft service, EPIRB battery, flare expiration, fire extinguishers
- **Electrical**: Battery service, connections, solar panels, alternator
- **Plumbing**: Seacocks, hoses, pumps, water systems
- **Hull & Deck**: Bottom paint, zincs, through-hulls, deck hardware
- **Electronics**: Radar, chartplotter, VHF, AIS
- **Anchor**: Chain, windlass, rode inspection
- **Steering**: Cables, hydraulics, autopilot

Templates can be customized for specific engines (Yanmar 3GM/4JH, Ford Lehman 120/135, Volvo Penta D1/D2, Westerbeke, Perkins, etc.).

## Contributing

We welcome contributions! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Areas

- **Hardware**: PCB design, testing, documentation
- **Software**: Plugin development, dashboard features
- **Images**: Build scripts, package selection
- **Docs**: Tutorials, translations, videos

### Development Setup

```bash
# Install dashboard dependencies
cd software/openhelm-dashboard
npm install

# Install Python dependencies
cd ../openhelm-core
pip install -e ".[dev]"

# Run linting
npm run lint
ruff check .
```

## Community

- [GitHub Discussions](https://github.com/thehackersloth/openhelm/discussions)
- [OpenMarine Forum](https://forum.openmarine.net/)
- IRC: #openhelm on Libera.Chat

## License

- **Software**: MIT License
- **Hardware**: CERN Open Hardware License v2 - Strongly Reciprocal (CERN-OHL-S-2.0)
- **Documentation**: CC BY-SA 4.0

## Acknowledgments

OpenHelm builds on the work of many open source projects:

- [OpenCPN](https://opencpn.org/) - Chart plotter
- [Signal K](https://signalk.org/) - Marine data standard
- [PyPilot](https://pypilot.org/) - Autopilot
- [OpenPlotter](https://openmarine.net/openplotter) - Inspiration and components
- [BBN OS](https://bareboat-necessities.github.io/) - Testing and ideas
- [Leaflet](https://leafletjs.com/) - Interactive maps
- [SvelteKit](https://kit.svelte.dev/) - Web framework

---

<p align="center">
  <strong>Built for sailors, by sailors.</strong>
  <br>
  <sub>Fair winds and following seas! ⛵</sub>
</p>

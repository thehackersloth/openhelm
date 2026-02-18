# OpenHelm Hardware Index

## Overview

Complete open-source marine computing hardware for world-cruising sailboats. All designs use commonly available components with DigiKey part numbers for field repairability.

**Total System Cost:** ~$1,200 (complete, excluding external equipment)

---

## Quick Reference

| Module | Cost | Purpose | Status |
|--------|------|---------|--------|
| **Core Cluster** | | | |
| [Marine HAT](#marine-hat) | ~$85 | NMEA, GPS, AIS interface | ✅ Complete |
| [Power HAT](#power-hat) | ~$45 | Power management, watchdog | ✅ Complete |
| [Storage HAT](#storage-hat) | ~$55 | NVMe storage, SATA | ✅ Complete |
| [AI Carrier](#ai-carrier) | ~$65 | Hailo-8 AI accelerator | ✅ Complete |
| **Communications** | | | |
| [VHF Transceiver](#vhf-transceiver) | ~$185 | DIY backup VHF with DSC | ✅ Complete |
| [Radio Interface](#radio-interface) | ~$55 | Commercial radio control | ✅ Complete |
| [Satcom Interface](#satcom-interface) | ~$45 | Iridium/inReach gateway | ✅ Complete |
| [Weather Receiver](#weather-receiver) | ~$95 | NOAA/Navtex/WeatherFax | ✅ Complete |
| **Sensors** | | | |
| [Radar Interface](#radar-interface) | ~$75 | Furuno/Garmin radar | ✅ Complete |
| [Sonar Interface](#sonar-interface) | ~$95 | CHIRP depth/fishfinder | ✅ Complete |
| [Wind Sensor](#wind-sensor) | ~$65 | Ultrasonic masthead | ✅ Complete |
| [AIS Transponder](#ais-transponder) | ~$85 | AIS receive + Class B TX | ✅ Complete |
| **Control** | | | |
| [PyPilot Controller](#pypilot-controller) | ~$75 | Autopilot drive | ✅ Complete |
| [Engine Monitor](#engine-monitor) | ~$65 | Engine data, NMEA 2000 | ✅ Complete |
| **Adapters** | | | |
| [Radar Breakout](#radar-breakout) | ~$45 | Legacy radar connectors | ✅ Complete |
| [Transducer Breakout](#transducer-breakout) | ~$35 | All transducer types | ✅ Complete |
| **Enclosures** | | | |
| [Cluster Box](#cluster-box) | ~$50 | IP65 4-node housing | ✅ Complete |
| [Helm Display](#helm-display) | ~$30 | Waterproof 7" mount | ✅ Complete |
| [Engine Panel](#engine-panel) | ~$25 | Engine gauge display | ✅ Complete |

---

## Core Cluster Modules

### Marine HAT

**Cost:** ~$85 | **Location:** `hardware/marine-hat/`

Primary navigation interface for Raspberry Pi.

| Feature | Component |
|---------|-----------|
| GPS | u-blox MAX-M10S (multi-GNSS) |
| NMEA 0183 | 2× isolated RS-422 ports |
| NMEA 2000 | CAN bus interface |
| AIS | Serial input from receiver |
| I2C | Compass, sensors |

**Files:**
- `bom/marine-hat-bom.csv`
- `firmware/` (ESP32 code)
- `kicad/` (PCB design)

---

### Power HAT

**Cost:** ~$45 | **Location:** `hardware/power-hat/`

Power management with graceful shutdown.

| Feature | Component |
|---------|-----------|
| Input | 12-48V DC (marine range) |
| Output | 5V 5A per Pi |
| Watchdog | ATtiny85, 30-second timeout |
| Shutdown | GPIO-triggered, safe |
| Monitoring | INA219 current/voltage |

**Files:**
- `bom/power-hat-bom.csv`
- `firmware/watchdog.c`
- `firmware/shutdown_controller.c`

---

### Storage HAT

**Cost:** ~$55 | **Location:** `hardware/storage-hat/`

High-speed storage for charts, media, logs.

| Feature | Component |
|---------|-----------|
| NVMe | PCIe to M.2 adapter |
| SATA | ASM1061 controller |
| USB | Hub for external drives |
| Power | Molex for 2.5" drives |

**Files:**
- `bom/storage-hat-bom.csv`

---

### AI Carrier

**Cost:** ~$65 | **Location:** `hardware/ai-carrier/`

AI acceleration for computer vision.

| Feature | Component |
|---------|-----------|
| Accelerator | Hailo-8 M.2 module |
| Interface | PCIe Gen3 x1 |
| Cameras | 2× CSI inputs |
| Cooling | Active fan header |

**Files:**
- `bom/ai-carrier-bom.csv`

---

## Communications Modules

### VHF Transceiver

**Cost:** ~$185 | **Location:** `hardware/vhf-transceiver/`

Complete DIY marine VHF radio (backup).

| Feature | Component |
|---------|-----------|
| Frequency | 156-162 MHz marine band |
| Power | 25W / 1W selectable |
| DSC | Class D (ITU-R M.493) |
| Channels | All international + USA |
| Transceiver | ADF7021 + MRF9120 PA |

**Files:**
- `bom/vhf-transceiver-bom.csv`
- `firmware/vhf_radio.h`
- `firmware/dsc.c`
- `docs/VHF-TRANSCEIVER.md`

---

### Radio Interface

**Cost:** ~$55 | **Location:** `hardware/radio-interface/`

Interface to commercial VHF/SSB radios.

| Feature | Component |
|---------|-----------|
| CI-V | Icom radio control |
| CAT | Yaesu/Kenwood control |
| Audio | TX/RX for digital modes |
| DSC | Parse incoming DSC |

**Files:**
- `bom/radio-interface-bom.csv`
- `firmware/radio_interface.py`
- `docs/RADIO-INTERFACE.md`

---

### Satcom Interface

**Cost:** ~$45 | **Location:** `hardware/satcom-interface/`

Satellite communication gateway.

| Device | Interface |
|--------|-----------|
| Iridium GO! | WiFi + USB |
| Garmin inReach | USB serial |
| IsatPhone | USB |
| Iridium 9602 | RS-232 SBD |

**Files:**
- `bom/satcom-interface-bom.csv`
- `docs/SATCOM-INTERFACE.md`

---

### Weather Receiver

**Cost:** ~$95 | **Location:** `hardware/weather-receiver/`

Multi-mode weather reception.

| Mode | Frequency | Range |
|------|-----------|-------|
| NOAA WX | 162 MHz | ~50nm |
| Navtex | 518 kHz | ~300nm |
| WeatherFax | 2-22 MHz | Global |
| GOES | 1.7 GHz | Hemisphere |

**Files:**
- `bom/weather-receiver-bom.csv`
- `docs/WEATHER-RECEIVER.md`

---

## Sensor Modules

### Radar Interface

**Cost:** ~$75 | **Location:** `hardware/radar-interface/`

Interface for existing radar scanners.

| Radar Type | Connection |
|------------|------------|
| Furuno DRS | Ethernet |
| Garmin xHD | Ethernet |
| Analog video | ADV7180 digitizer |

**Files:**
- `bom/radar-interface-bom.csv`
- `firmware/radar_decoder.py`
- `docs/RADAR-INTERFACE.md`

---

### Sonar Interface

**Cost:** ~$95 | **Location:** `hardware/sonar-interface/`

CHIRP sonar with fishfinder.

| Feature | Component |
|---------|-----------|
| Frequencies | 50/200 kHz, CHIRP |
| TX Power | 600W peak |
| ADC | AD9226 12-bit 40MSPS |
| DSP | ICE40UP5K FPGA |

**Files:**
- `bom/sonar-interface-bom.csv`
- `firmware/sonar_interface.c`
- `docs/SONAR-INTERFACE.md`

---

### Wind Sensor

**Cost:** ~$65 | **Location:** `hardware/wind-sensor/`

Ultrasonic masthead wind instrument.

| Feature | Spec |
|---------|------|
| Range | 0.5-60 m/s |
| Accuracy | ±0.3 m/s, ±2° |
| Update | 10 Hz |
| Output | NMEA MWV/VWR |

**Files:**
- `bom/wind-sensor-bom.csv`
- `firmware/wind_sensor.c`
- `docs/WIND-SENSOR.md`

---

### AIS Transponder

**Cost:** ~$85 | **Location:** `hardware/ais-transponder/`

AIS receiver with optional Class B transmit.

| Feature | Component |
|---------|-----------|
| Receive | RTL-SDR 161.975/162.025 MHz |
| Transmit | Optional Class B |
| Decode | Software GMSK |
| Output | AIVDM/AIVDO |

**Files:**
- `bom/ais-transponder-bom.csv`
- `firmware/ais_decoder.c`
- `docs/AIS-TRANSPONDER.md`

---

## Control Modules

### PyPilot Controller

**Cost:** ~$75 | **Location:** `hardware/pypilot-controller/`

Autopilot drive interface.

| Feature | Component |
|---------|-----------|
| Linear actuator | H-bridge 10A PWM |
| Hydraulic | Relay control |
| Feedback | Rudder position ADC |
| Interface | I2C to PyPilot |

**Files:**
- `bom/pypilot-controller-bom.csv`
- `firmware/pypilot_controller.ino`
- `docs/PYPILOT-CONTROLLER.md`

---

### Engine Monitor

**Cost:** ~$65 | **Location:** `hardware/engine-monitor/`

Universal engine instrumentation.

| Feature | Component |
|---------|-----------|
| Inputs | Temp, pressure, RPM |
| Profiles | Lehman, OM616, Volvo, Yanmar |
| Output | NMEA 2000, NMEA 0183 |
| Alarms | Configurable thresholds |

**Files:**
- `bom/engine-monitor-bom.csv`
- `firmware/engine_monitor.c`
- `docs/ENGINE-PROFILES.md`

---

## Adapters

### Radar Breakout

**Cost:** ~$45 | **Location:** `hardware/adapters/radar-breakout/`

Connect legacy radar scanners.

| Manufacturer | Connectors |
|--------------|------------|
| Furuno | 7/10/15-pin |
| Garmin | 6/10/12-pin |
| Raymarine | 8/10-pin |
| Navico | 5/7/9-pin |

**Files:**
- `bom/radar-breakout-bom.csv`
- `docs/RADAR-BREAKOUT.md`

---

### Transducer Breakout

**Cost:** ~$35 | **Location:** `hardware/adapters/transducer-breakout/`

Connect existing transducers.

| Manufacturer | Connectors |
|--------------|------------|
| Airmar | 7/8/9/10-pin Blue |
| Garmin | 4/8/12-pin |
| Lowrance | 7/9-pin |
| Humminbird | 7/10/14-pin |

**Files:**
- `bom/transducer-breakout-bom.csv`
- `docs/TRANSDUCER-BREAKOUT.md`

---

## Enclosures

### Cluster Box

**Location:** `hardware/enclosures/cluster-box/`

IP65 enclosure for 4-node Pi cluster.

- Dimensions: 300 × 200 × 120 mm
- Material: ASA (UV resistant)
- Mounting: DIN rail or bulkhead

**Files:**
- `cluster-box.scad` (OpenSCAD)

---

### Helm Display

**Location:** `hardware/enclosures/helm-display/`

Waterproof 7" touchscreen mount.

- RAM ball adapter
- Sunlight readable position
- Cable gland entry

**Files:**
- `helm-display.scad` (OpenSCAD)

---

### Engine Panel

**Location:** `hardware/enclosures/engine-panel/`

Panel-mount engine gauges.

- Fits standard gauge cutouts
- Backlit for night use

**Files:**
- `engine-panel.scad` (OpenSCAD)

---

## System Documentation

| Document | Location |
|----------|----------|
| Communications Overview | `hardware/docs/COMMUNICATIONS-SYSTEM.md` |
| Sensor System | `hardware/docs/SENSOR-SYSTEM.md` |
| Cluster Assembly | `hardware/docs/CLUSTER-ASSEMBLY.md` |
| Spares Kit | `hardware/docs/SPARES-KIT.md` |
| Compatibility Guide | `hardware/adapters/docs/COMPATIBILITY.md` |

---

## Directory Structure

```
hardware/
├── INDEX.md                    # This file
├── README.md                   # Quick start
├── MASTER-BOM.csv             # Consolidated parts list
│
├── marine-hat/                 # Core navigation
├── power-hat/                  # Power management
├── storage-hat/                # NVMe/SATA storage
├── ai-carrier/                 # AI accelerator
│
├── vhf-transceiver/           # DIY VHF radio
├── radio-interface/           # Commercial radio
├── satcom-interface/          # Satellite comms
├── weather-receiver/          # Weather reception
│
├── radar-interface/           # Radar integration
├── sonar-interface/           # Depth/fishfinder
├── wind-sensor/               # Ultrasonic wind
├── ais-transponder/           # AIS receive/transmit
│
├── pypilot-controller/        # Autopilot drive
├── engine-monitor/            # Engine instrumentation
│
├── adapters/                  # Breakout boards
│   ├── radar-breakout/
│   └── transducer-breakout/
│
├── enclosures/                # 3D printable housings
│   ├── cluster-box/
│   ├── helm-display/
│   └── engine-panel/
│
└── docs/                      # System documentation
    ├── COMMUNICATIONS-SYSTEM.md
    ├── SENSOR-SYSTEM.md
    ├── CLUSTER-ASSEMBLY.md
    └── SPARES-KIT.md
```

---

## License

All hardware designs are released under **CERN-OHL-S-2.0** (Open Hardware License).

---

*"Build it yourself. Fix it yourself. Sail anywhere."*

# OpenHelm Hardware Compatibility Guide

## Overview

OpenHelm interfaces with existing marine electronics. This guide shows what's compatible and what adapters you need.

**Philosophy:** Reuse your existing hardware. We replace the expensive display/processor, not the sensors.

---

## Quick Compatibility Matrix

### Radar Scanners

| Brand | Model | Connector | Adapter | Power | Status |
|-------|-------|-----------|---------|-------|--------|
| **Furuno** | 1623/1715/1833/1835 | 10-pin | Video breakout | 24V | ✅ Full |
| Furuno | DRS2D/4D (analog) | 15-pin | Video breakout | 24V | ✅ Full |
| Furuno | DRS4D-NXT/6A-NXT | Ethernet | Direct connect | 24V | ✅ Full |
| Furuno | DRS12A/25A | Ethernet | Direct connect | 24V | ✅ Full |
| **Garmin** | GMR 18/24 | 12-pin | Ethernet breakout | 12V | ✅ Full |
| Garmin | GMR 18/24 xHD | 10-pin | Ethernet breakout | 12V | ✅ Full |
| Garmin | Fantom 18/24/54 | 6-pin + RJ45 | Power only | 12V | ✅ Full |
| Garmin | Fantom 124/254 | 6-pin + RJ45 | Power only | 12V | ✅ Full |
| **Raymarine** | Pathfinder/RL70 | 8-pin | Video breakout | 12V | ✅ Full |
| Raymarine | Quantum | Raynet | Direct connect | 12V | ✅ Full |
| Raymarine | Quantum 2 | Raynet | Direct connect | 12V | ✅ Full |
| Raymarine | Magnum | Raynet | Direct connect | 12V | ✅ Full |
| **Simrad** | BR24 | 7-pin | Ethernet breakout | 12V | ✅ Full |
| Simrad | 3G/4G | 7-pin | Ethernet breakout | 12V | ✅ Full |
| Simrad | Halo 20/20+/24 | 9-pin | Ethernet breakout | 24V | ✅ Full |
| Simrad | Halo 3/4/6 | 9-pin | Ethernet breakout | 24V | ✅ Full |
| **Lowrance** | All Broadband | 7-pin | Ethernet breakout | 12V | ✅ Full |
| **B&G** | Halo | 9-pin | Ethernet breakout | 24V | ✅ Full |
| **JRC** | JMA-1030 series | 10-pin | Video breakout | 24V | ✅ Full |
| **Koden** | MD-3420/3620 | 12-pin | Video breakout | 24V | ✅ Full |

---

### Transducers (Sonar/Fishfinder)

| Brand | Model | Connector | Adapter | Functions |
|-------|-------|-----------|---------|-----------|
| **Airmar** | B60 | 7-pin Blue | Direct | Depth/Temp |
| Airmar | P66 | 7-pin Blue | Direct | Depth/Temp/Speed |
| Airmar | P79 | 7-pin Blue | Direct | In-hull depth |
| Airmar | B164/B175 | 8-pin Blue | 8→10 adapter | Dual-freq CHIRP |
| Airmar | B265/TM265 | 9-pin Blue | 9→10 adapter | Wide CHIRP |
| Airmar | Mix-n-Match | 10-pin | Direct | Multi-element |
| **Garmin** | GT20/GT21/GT22 | 4-pin | 4→10 adapter | Basic depth |
| Garmin | GT51/GT52/GT54 | 8-pin | 8→10 adapter | ClearVu/SideVu |
| Garmin | GT56/GT41 | 12-pin | 12→10 adapter | UHD |
| **Lowrance** | HST-WSBL | 7-pin Blue | Direct | Depth/Temp |
| Lowrance | TotalScan | 9-pin | 9→10 adapter | StructureScan |
| **Simrad** | All Blue | 7-pin Blue | Direct | Depth/Temp |
| Simrad | ForwardScan | 9-pin | 9→10 adapter | Forward looking |
| **Humminbird** | Standard | 7-pin | 7→10 adapter | Depth/Temp/Speed |
| Humminbird | MEGA DI/SI | 10-pin | 10→10 adapter | Down/Side Imaging |
| **Raymarine** | ST60 | 7-pin | 7→10 adapter | Depth/Temp/Speed |
| Raymarine | RV-100/200 | 9-pin | 9→10 adapter | RealVision |
| **Furuno** | 525 series | 7-pin Blue | Direct | Compatible |
| Furuno | FCV CHIRP | 10-pin | 10→10 adapter | High power |

---

### GPS/Chartplotters (Position Input)

OpenHelm has its own GPS module, but can accept position from existing equipment:

| Protocol | Connection | Notes |
|----------|------------|-------|
| NMEA 0183 | RS-232/422 | $GPGGA, $GPRMC |
| NMEA 2000 | CAN bus | Via gateway |
| Signal K | Network | Direct integration |

---

### Autopilots

| Brand | Model | Integration | Notes |
|-------|-------|-------------|-------|
| **PyPilot** | All | Native | Full integration |
| **Raymarine** | SPX-5/10 | NMEA 0183 | Heading commands |
| Raymarine | EV-100/200 | SeaTalk/NMEA | Via gateway |
| **Simrad** | AP24/28/44 | NMEA 2000 | Via gateway |
| **B&G** | H5000 | NMEA 2000 | Via gateway |
| **Garmin** | Reactor 40 | NMEA 2000 | Via gateway |
| **DIY** | OpenHelm controller | Native | PyPilot HAT |

---

### VHF Radios (DSC Input)

| Brand | Model | Connection | DSC Output |
|-------|-------|------------|------------|
| **Icom** | All DSC | NMEA 0183 | $CDDSC |
| **Standard Horizon** | All DSC | NMEA 0183 | $CDDSC |
| **Raymarine** | Ray series | NMEA 0183 | $CDDSC |
| **Simrad** | RS series | NMEA 2000 | Via gateway |
| **DIY** | OpenHelm VHF | Direct | Full integration |

---

### AIS

| Brand | Model | Connection | Notes |
|-------|-------|------------|-------|
| **Vesper** | Cortex, XB series | WiFi/NMEA | Full AIS data |
| **Digital Yacht** | All models | USB/NMEA | $AIVDM/$AIVDO |
| **em-trak** | All models | NMEA 0183 | $AIVDM/$AIVDO |
| **Simrad** | NAIS series | NMEA 2000 | Via gateway |
| **DIY** | OpenHelm AIS | RTL-SDR | Receive only |

---

### Wind Instruments

| Brand | Model | Connection | Notes |
|-------|-------|------------|-------|
| **B&G** | WS310/320 | NMEA 2000 | Via gateway |
| **Raymarine** | i60/i70 Wind | SeaTalk | Via SeaTalk adapter |
| **Simrad** | IS42 | NMEA 2000 | Via gateway |
| **Garmin** | gWind | NMEA 2000 | Via gateway |
| **NASA** | Marine | NMEA 0183 | $IIMWV |
| **DIY** | OpenHelm Wind | RS-485 | Native integration |

---

### Displays

OpenHelm replaces proprietary displays, but can output to:

| Protocol | Notes |
|----------|-------|
| HDMI | 7" touchscreen, helm display |
| Web | Any browser on local network |
| Signal K | Standard protocol |
| NMEA 0183 | Legacy instruments |
| NMEA 2000 | Modern bus (via gateway) |

---

## Power Requirements Summary

### 12V Systems (Most Common)

| Device | Current |
|--------|---------|
| Garmin radar | 2-3A |
| Navico BR24/3G/4G | 1.5-2A |
| Raymarine Quantum | 1.5A |
| Most transducers | < 0.5A |

### 24V Systems (Heavy Equipment)

| Device | Current | 12V→24V Boost? |
|--------|---------|----------------|
| Furuno scanners | 2-4A | Yes |
| Navico Halo | 2A | Yes |
| JRC scanners | 2.5A | Yes |
| Koden scanners | 2A | Yes |

**The breakout adapters include 12V to 24V boost converters for 24V equipment on 12V boats.**

---

## What You Need

### Scenario 1: Modern Ethernet Radar

```
Your Garmin xHD scanner ──► Ethernet cable ──► Pi directly
                                               (no HAT needed)

Power: 12V from boat ──► Garmin power cable ──► Scanner
```

Cost: **$0** (just software)

---

### Scenario 2: Older Analog Video Radar

```
Your Furuno 1835 scanner ──► Radar Breakout ──► Radar HAT ──► Pi
                             (10-pin to BNC)

Power: 24V from boat (or boost from 12V)
```

Cost: **~$120** (breakout + HAT)

---

### Scenario 3: Existing Transducer

```
Your Airmar B60 ──► Direct to Sonar HAT ──► Pi
(7-pin Blue)       (10-pin matches)

Your Garmin GT52 ──► Transducer Breakout ──► Sonar HAT ──► Pi
(8-pin Garmin)      (8-pin to 10-pin)
```

Cost: **$35** (breakout only) or **$130** (breakout + HAT)

---

### Scenario 4: Full System

```
Existing radar scanner ──► Radar Breakout ──► Pi
Existing transducer ───────► Sonar HAT ─────► Pi
New ultrasonic wind ───────► RS-485 ────────► Pi
New GPS (Marine HAT) ──────► GPIO ──────────► Pi
PyPilot controller ────────► I2C ───────────► Pi
```

Cost: **~$500** total for complete system

---

## Directory Structure

```
openhelm/hardware/adapters/
├── radar-breakout/
│   ├── bom/radar-breakout-bom.csv
│   └── docs/RADAR-BREAKOUT.md
│
├── transducer-breakout/
│   ├── bom/transducer-breakout-bom.csv
│   └── docs/TRANSDUCER-BREAKOUT.md
│
└── docs/
    └── COMPATIBILITY.md (this file)
```

---

## Getting Connectors

| Source | Best For |
|--------|----------|
| **OEM Dealers** | New genuine connectors |
| **West Marine** | Airmar, some Garmin |
| **eBay** | Salvage from dead units |
| **Amazon** | Generic replacements |
| **AliExpress** | Bulk/cheap (quality varies) |
| **Mouser/DigiKey** | Generic circular connectors |

**Pro tip:** Buy dead fish finders on eBay for ~$20-50. Harvest the transducer and cables.

---

## License

**CERN-OHL-S-2.0**

---

*"If it floats and has a connector, we can probably interface with it."*

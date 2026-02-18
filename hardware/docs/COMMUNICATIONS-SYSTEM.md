# OpenHelm Communications System

## Overview

Complete offshore communications capability for world-cruising sailboats. Covers everything from coastal VHF to trans-oceanic satellite, plus weather reception for passage planning.

**Total System Cost:** ~$430 (excluding commercial radios and satellite devices)

| Component | Cost | Purpose |
|-----------|------|---------|
| Marine HAT (w/GPS) | ~$85 | GPS, NMEA, AIS interface |
| DIY VHF Transceiver | ~$185 | Backup VHF with DSC |
| Radio Interface HAT | ~$55 | Commercial radio control |
| Weather Receiver | ~$95 | NOAA, Navtex, WeatherFax |
| Satcom Interface | ~$45 | Iridium, inReach gateway |

---

## Communications Range Diagram

```
                    ┌─────────────────────────────────────────────────────────────┐
                    │                    COMMUNICATION RANGES                      │
                    └─────────────────────────────────────────────────────────────┘

    SHORE   ◄───────────────────────────────────────────────────────────────► OCEAN

    │ 0 nm │   25 nm   │   50 nm   │  200 nm  │  500 nm  │ 1000 nm │ ANYWHERE │
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                                                        │ VHF (25W)
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                                            │ NOAA WX Radio
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                        │ Navtex (518 kHz)
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ HF WeatherFax
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ Iridium/inReach
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ GOES Satellite
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓                                                                    │ Cellular
    │      │           │           │          │          │         │          │
    │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ Starlink (coverage varies)
```

---

## System Architecture

```
                              ┌──────────────────────────────────────────────────────────┐
                              │                    ANTENNA FARM                           │
                              ├──────────────────────────────────────────────────────────┤
                              │                                                           │
        VHF Antenna ──────────┼─┬─► DIY VHF Transceiver (backup)                         │
        (masthead)            │ └─► Commercial VHF (primary)                              │
                              │                                                           │
        GPS Antenna ──────────┼───► Marine HAT GPS Module                                 │
        (deck)                │                                                           │
                              │                                                           │
        Navtex Loop ──────────┼───► Weather Receiver HAT                                  │
        (stern rail)          │                                                           │
                              │                                                           │
        HF Wire ──────────────┼─┬─► Weather Receiver (WeatherFax)                         │
        (backstay)            │ └─► SSB Radio (optional)                                  │
                              │                                                           │
        Iridium GO! ──────────┼───► Satcom Interface HAT                                  │
        (cockpit mount)       │                                                           │
                              │                                                           │
        Starlink ─────────────┼───► Network Node (via Ethernet)                           │
        (arch mount)          │                                                           │
                              └──────────────────────────────────────────────────────────┘
                                                        │
                                                        │
                              ┌─────────────────────────▼─────────────────────────────────┐
                              │                   OPENHELM CLUSTER                         │
                              ├───────────────────────────────────────────────────────────┤
                              │                                                            │
                              │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
                              │  │  Navigation │  │   Network   │  │     AI      │        │
                              │  │    Node     │  │    Node     │  │    Node     │        │
                              │  │             │  │             │  │             │        │
                              │  │ - GPS       │  │ - Starlink  │  │ - Weather   │        │
                              │  │ - VHF DSC   │  │ - WiFi      │  │   routing   │        │
                              │  │ - AIS       │  │ - Iridium   │  │ - NLP for   │        │
                              │  │ - Navtex    │  │   gateway   │  │   Navtex    │        │
                              │  │             │  │             │  │             │        │
                              │  └─────────────┘  └─────────────┘  └─────────────┘        │
                              │                                                            │
                              │                   ┌─────────────┐                         │
                              │                   │   Storage   │                         │
                              │                   │    Node     │                         │
                              │                   │             │                         │
                              │                   │ - Msg logs  │                         │
                              │                   │ - Weather   │                         │
                              │                   │   archive   │                         │
                              │                   └─────────────┘                         │
                              │                                                            │
                              └────────────────────────────────────────────────────────────┘
```

---

## Component Details

### 1. GPS Module (Marine HAT)

**Location:** `hardware/marine-hat/`

Multi-constellation GPS with NMEA output:
- u-blox MAX-M10S receiver
- GPS + GLONASS + Galileo + BeiDou
- 1.5m accuracy (typical)
- Provides position for DSC, AIS, autopilot

**NMEA Output:**
```
$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,47.0,M,,*47
$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A
```

---

### 2. DIY VHF Transceiver

**Location:** `hardware/vhf-transceiver/`

Complete backup marine VHF radio:
- 25W / 1W transmit
- DSC Class D (ITU-R M.493)
- All international + USA channels
- Dual watch (Ch 16 + working)
- NMEA GPS integration

**Key Features:**
- ADF7021 narrow-band transceiver IC
- MRF9120 25W RF power FET
- STM32G474 controller
- WM8731 audio codec

**Why Build Your Own:**
- Primary radio fails mid-ocean
- Every part has DigiKey PN
- Field repairable
- Tight OpenHelm integration

**Note:** This is a BACKUP radio. Primary should be type-approved commercial unit.

---

### 3. Radio Interface HAT

**Location:** `hardware/radio-interface/`

Interface to commercial radios:
- **VHF:** DSC data output, channel control
- **SSB/HAM:** CI-V control (Icom), CAT (Yaesu/Kenwood)
- **Audio:** TX/RX for digital modes (WINLINK, JS8CALL)

**Connections:**
```
VHF Radio ──► NMEA In (DSC sentences)
SSB Radio ──► CI-V/CAT (frequency, mode)
           ──► Audio (WINLINK, WeatherFax)
```

---

### 4. Weather Receiver HAT

**Location:** `hardware/weather-receiver/`

Multi-mode weather reception:

| Mode | Frequency | Range | Data |
|------|-----------|-------|------|
| NOAA WX | 162 MHz | ~50nm | Voice forecasts, SAME alerts |
| Navtex | 518 kHz | ~300nm | Text bulletins, warnings |
| WeatherFax | 2-22 MHz | Global | Synoptic charts |
| GOES | 1.7 GHz | Hemisphere | Direct satellite imagery |

**Software Stack:**
- `rtl_fm` + `multimon-ng` for NOAA SAME
- `navtex-decoder` for text bulletins
- `fldigi` for HF radiofax
- `goesrecv` for GOES satellite

---

### 5. Satellite Communication Interface

**Location:** `hardware/satcom-interface/`

Gateway for satellite devices:

| Device | Interface | Features |
|--------|-----------|----------|
| Iridium GO! | WiFi + USB | Email, voice, data |
| Iridium GO! 2 | WiFi | Better UI, faster |
| Garmin inReach | USB | Texting, tracking |
| IsatPhone 2 | USB | Voice calls, SMS |
| Iridium 9602 | RS232 | Direct SBD modem |

**Features:**
- Email compression/queue
- Automatic position tracking
- Weather GRIB requests
- SOS with position
- Pre-made crew messages

---

## Offshore Communication Strategy

### Coastal Sailing (0-25nm)

**Primary:** VHF + Cellular

| Need | Method |
|------|--------|
| Weather | NOAA WX Radio, apps |
| Emergency | VHF Ch 16, DSC, phone |
| Tracking | Cellular apps |
| Email | Cellular data |

**Setup:**
```
OpenHelm Dashboard:
├── VHF monitor (Ch 16 + working)
├── NOAA WX alerts enabled
├── Cellular internet active
└── GPS position broadcasting
```

---

### Coastal Offshore (25-200nm)

**Primary:** VHF + Navtex

| Need | Method |
|------|--------|
| Weather | Navtex, NOAA WX (near shore) |
| Emergency | VHF DSC, Coast Guard |
| Tracking | inReach (if no cell) |
| Email | Cellular (marginal) |

**Setup:**
```
OpenHelm Dashboard:
├── VHF DSC watch on Ch 70
├── Navtex receiver active
├── Starlink (if equipped)
├── inReach tracking every 30 min
└── Position reports via Navtex area
```

---

### Offshore Passage (200+ nm)

**Primary:** HF + Satellite

| Need | Method |
|------|--------|
| Weather | HF WeatherFax, Iridium GRIB |
| Emergency | Iridium SOS, EPIRB |
| Tracking | inReach every 4 hours |
| Email | Iridium compressed |

**Setup:**
```
OpenHelm Dashboard:
├── HF WeatherFax schedule active
├── Navtex (if in range)
├── Iridium GO! connected
├── Auto position reports (4hr)
├── Weather GRIB requests scheduled
└── Email queue for send windows
```

---

### Ocean Crossing

**Primary:** Satellite only

| Need | Method |
|------|--------|
| Weather | Iridium GRIB, HF Fax |
| Emergency | Iridium SOS + EPIRB |
| Tracking | inReach continuous |
| Email | Iridium compressed |

**Setup:**
```
OpenHelm Dashboard:
├── Satellite-only mode
├── GRIB download every 12hr
├── Position tracking every 30min
├── Emergency contacts configured
├── Email compression maximum
└── Battery-conscious scheduling
```

---

## Weather Data Flow

```
                              ┌─────────────────────────────────────────┐
                              │           WEATHER SOURCES                │
                              └─────────────────────────────────────────┘
                                              │
          ┌───────────────────┬───────────────┼───────────────┬───────────────────┐
          │                   │               │               │                   │
          ▼                   ▼               ▼               ▼                   ▼
    ┌───────────┐      ┌───────────┐   ┌───────────┐   ┌───────────┐      ┌───────────┐
    │ NOAA WX   │      │  Navtex   │   │ HF Fax    │   │ GRIB via  │      │   GOES    │
    │ (voice)   │      │  (text)   │   │ (charts)  │   │ Iridium   │      │ (images)  │
    └─────┬─────┘      └─────┬─────┘   └─────┬─────┘   └─────┬─────┘      └─────┬─────┘
          │                  │               │               │                   │
          │ Speech-to-Text   │ Parse         │ Decode        │ Parse            │ Process
          ▼                  ▼               ▼               ▼                   ▼
    ┌─────────────────────────────────────────────────────────────────────────────────┐
    │                        OPENHELM WEATHER PROCESSOR                                │
    ├─────────────────────────────────────────────────────────────────────────────────┤
    │                                                                                  │
    │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐            │
    │  │   Alerts    │  │  Forecast   │  │   Charts    │  │    GRIB     │            │
    │  │   Parser    │  │   Parser    │  │  Processor  │  │   Parser    │            │
    │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘            │
    │         │                │                │                │                    │
    │         └────────────────┴────────────────┴────────────────┘                    │
    │                                   │                                              │
    │                          ┌────────▼────────┐                                    │
    │                          │   PostgreSQL    │                                    │
    │                          │   Time-series   │                                    │
    │                          └────────┬────────┘                                    │
    │                                   │                                              │
    └───────────────────────────────────┼──────────────────────────────────────────────┘
                                        │
              ┌─────────────────────────┼─────────────────────────┐
              │                         │                         │
              ▼                         ▼                         ▼
        ┌───────────┐            ┌───────────┐            ┌───────────┐
        │ Dashboard │            │  Route    │            │   Alert   │
        │  Display  │            │ Planning  │            │  System   │
        └───────────┘            └───────────┘            └───────────┘
```

---

## Emergency Communications

### Priority Order

1. **EPIRB** - 406 MHz distress beacon (SAR receives globally)
2. **DSC Distress** - Ch 70 digital alert with position
3. **VHF Ch 16** - Voice distress (MAYDAY)
4. **Iridium SOS** - Satellite emergency
5. **inReach SOS** - Garmin GEOS monitoring

### MAYDAY Protocol

```
1. Verify actual emergency
2. If equipped with DSC:
   - Press DISTRESS button (hold 5 sec)
   - Radio switches to Ch 70, sends DSC
   - Auto-switch to Ch 16 for voice

3. Voice MAYDAY on Ch 16:
   "MAYDAY MAYDAY MAYDAY
    THIS IS [vessel name] [vessel name] [vessel name]
    MAYDAY [vessel name]
    MY POSITION IS [lat/lon]
    I AM [nature of distress]
    I REQUIRE [assistance needed]
    [number] PERSONS ON BOARD
    OVER"

4. Activate EPIRB
5. Activate Iridium/inReach SOS
```

### OpenHelm Emergency Features

```python
# Auto-triggered on emergency
@on_sos_button
async def handle_emergency():
    # 1. Get current position
    position = await gps.get_position()

    # 2. Send DSC distress via DIY VHF
    await vhf.send_dsc_distress(
        nature=DISTRESS_UNDESIGNATED,
        position=position
    )

    # 3. Send Iridium alert
    await satcom.send_emergency(
        message=f"DISTRESS - {vessel_name}",
        position=position,
        contacts=emergency_contacts
    )

    # 4. Activate inReach SOS
    await inreach.trigger_sos()

    # 5. Log everything
    await db.log_emergency(position, datetime.utcnow())
```

---

## Signal K Integration

All communications data flows through Signal K:

```json
{
  "vessels": {
    "self": {
      "communication": {
        "vhf": {
          "channel": 16,
          "squelch": true,
          "dsc": {
            "mmsi": "123456789",
            "lastCall": "2024-01-15T12:00:00Z"
          }
        },
        "satellite": {
          "provider": "iridium",
          "signal": 4,
          "messagesQueued": 2,
          "lastReport": "2024-01-15T14:30:00Z"
        },
        "weather": {
          "navtex": {
            "lastMessage": "2024-01-15T11:00:00Z",
            "station": "NMF",
            "type": "B"
          },
          "noaa": {
            "alert": "SMALL_CRAFT_ADVISORY",
            "area": "ANZ335"
          }
        }
      },
      "navigation": {
        "position": {
          "latitude": 42.5,
          "longitude": -70.2
        }
      }
    }
  }
}
```

---

## Antenna Installation

### VHF Antenna

**Location:** Masthead (highest point)
**Type:** 3dB gain fiberglass whip
**Cable:** RG-8X or LMR-240

```
Masthead ──► Coax (keep short!) ──► Lightning arrestor ──► VHF Radio(s)
```

### GPS Antenna

**Location:** Deck level, clear sky view
**Type:** Active patch antenna
**Cable:** RG-174 (short runs only)

### Navtex Antenna

**Location:** Stern rail or backstay insulator
**Type:** Active loop or whip
**Frequency:** 518 kHz (very different from VHF!)

### HF Antenna

**Location:** Insulated backstay or dedicated wire
**Type:** 23ft whip or tuned wire
**Tuner:** Required for multi-band

### Satellite

| Device | Mounting |
|--------|----------|
| Iridium GO! | Cockpit, sky view |
| inReach | Cockpit rail, sky view |
| Starlink | Arch or radar pole |
| GOES dish | Stabilized mount |

---

## Monthly Costs (Typical)

| Service | Cost | Notes |
|---------|------|-------|
| VHF | Free | No subscription |
| Navtex | Free | No subscription |
| HF WeatherFax | Free | No subscription |
| inReach Safety | $15/mo | Basic tracking + SOS |
| inReach Recreation | $35/mo | More messages |
| Iridium GO! | $100+/mo | Full email/voice |
| Starlink Maritime | $250-5000/mo | Coverage varies |

**Budget offshore:** inReach ($15-35/mo) + free services
**Full capability:** Iridium GO! + Starlink when available

---

## Bill of Materials Summary

| HAT | Components | Cost |
|-----|------------|------|
| Marine HAT (w/GPS) | MAX-M10S, ESP32, ADC | ~$85 |
| VHF Transceiver | ADF7021, MRF9120, STM32 | ~$185 |
| Radio Interface | ESP32, audio codec, USB | ~$55 |
| Weather Receiver | RTL-SDR, upconverter, ADC | ~$95 |
| Satcom Interface | ESP32, USB hub, RS232 | ~$45 |
| **Total** | | **~$465** |

Plus external devices:
- RTL-SDR dongles: ~$25-30 each
- Navtex antenna: ~$30-50 (or DIY)
- Commercial VHF: $150-400
- Iridium GO!: $800-1200
- inReach: $300-400

---

## Directory Structure

```
openhelm/hardware/
├── marine-hat/
│   ├── bom/marine-hat-bom.csv          # GPS + NMEA
│   ├── docs/MARINE-HAT.md
│   └── firmware/
│
├── vhf-transceiver/
│   ├── bom/vhf-transceiver-bom.csv     # DIY backup radio
│   ├── docs/VHF-TRANSCEIVER.md
│   └── firmware/
│       ├── vhf_radio.h
│       └── dsc.c
│
├── radio-interface/
│   ├── bom/radio-interface-bom.csv     # Commercial radio control
│   ├── docs/RADIO-INTERFACE.md
│   └── firmware/radio_interface.py
│
├── weather-receiver/
│   ├── bom/weather-receiver-bom.csv    # NOAA/Navtex/Fax
│   └── docs/WEATHER-RECEIVER.md
│
├── satcom-interface/
│   ├── bom/satcom-interface-bom.csv    # Iridium/inReach
│   └── docs/SATCOM-INTERFACE.md
│
└── docs/
    └── COMMUNICATIONS-SYSTEM.md         # This file
```

---

## License

**CERN-OHL-S-2.0** (Open Hardware License)

---

*"The radio you can fix at sea is worth more than the fancy one you can't."*

# OpenHelm Satellite Communication Interface HAT

## Overview

Unified interface for satellite communication devices, providing email/SMS gateway, position tracking, and emergency communication capabilities.

**Cost:** ~$45 (plus your satellite device)

## Supported Devices

| Device | Interface | Monthly Cost | Notes |
|--------|-----------|--------------|-------|
| Iridium GO! | WiFi + USB | ~$100+ | Full email/voice, expensive |
| Iridium GO! 2 | WiFi | ~$80+ | Newer, better UI |
| Garmin inReach | USB | ~$15-50 | Simple texting, great tracking |
| IsatPhone 2 | USB | ~$50+ | Voice calls, basic SMS |
| Iridium 9603/9602 | Serial | SBD rates | Direct modem integration |

## Features

- **Email Gateway** - Compress/queue emails for satellite
- **SMS Integration** - Send/receive SMS via satellite
- **Position Tracking** - Automatic check-ins
- **Weather GRIB** - Request GRIB files via Iridium
- **SOS Alert** - Emergency beacon with position
- **Crew Messaging** - Pre-made messages for family

---

## Why Satellite Communication?

When you're offshore:
- **No cellular coverage** beyond ~30 miles
- **No WiFi** (obviously)
- **Emergency contact** - SAR, family, medical advice
- **Weather updates** - GRIB files, forecasts
- **Position tracking** - Peace of mind for family

## Costs Comparison

| Method | Monthly | Per Message | Notes |
|--------|---------|-------------|-------|
| Iridium GO! | $100+ | Included | Full internet, slow/expensive |
| inReach | $15-50 | Included | Simple, reliable |
| Iridium SBD | Pay-per-use | $0.05-0.15 | Direct modem, very efficient |
| Starlink | ~$150 | Unlimited | When available |

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │          Satcom Interface HAT           │
                    ├─────────────────────────────────────────┤
                    │                                         │
                    │  ┌─────────┐                            │
Iridium GO! ────────│──│ USB Hub │──┐                        │
                    │  └─────────┘  │                        │
                    │               │   ┌───────────────┐    │
Garmin inReach ─────│─► CP2102N ────┼──►│   ESP32-S3    │    │
                    │               │   │               │    │
                    │               │   │  - Message    │    │
IsatPhone 2 ────────│─► USB Power ──┘   │    queue      │    │
                    │                    │  - Compress   │    │
                    │                    │  - Gateway    │    │
                    │               ┌───►│  - Tracking   │    │
Iridium 9602 ───────│──► MAX3232 ──┘    │               │    │
(Direct modem)      │                    └───────┬───────┘    │
                    │                            │            │
                    │                   GPIO to Raspberry Pi  │
                    └────────────────────────────┼────────────┘
                                                 │
                                    ┌────────────┴────────────┐
                                    │     OpenHelm System      │
                                    │                          │
                                    │  - Position reporter     │
                                    │  - Email client          │
                                    │  - Weather GRIB requests │
                                    │  - Emergency alerts      │
                                    └──────────────────────────┘
```

---

## Iridium GO! Integration

### WiFi Connection

The ESP32 connects to the Iridium GO!'s WiFi hotspot:

```python
# Connect to Iridium GO!
ssid = "Iridium_xxxxxx"
password = "your_password"

# API endpoint
iridium_api = "http://192.168.0.1:8080"
```

### Email Queue

Emails are compressed and queued for efficient transmission:

```python
from satcom import IridiumGO

iridium = IridiumGO()
await iridium.connect()

# Queue email (auto-compressed)
await iridium.queue_email(
    to="shore@example.com",
    subject="Position Report",
    body="All well. Position: 42°30'N 70°12'W"
)

# Send when signal available
await iridium.send_queued()
```

### GRIB Weather

Request GRIB files via SailDocs:

```python
# Request GRIB via Iridium
await iridium.send_email(
    to="query@saildocs.com",
    subject="",
    body="send GFS:42N,38N,72W,68W|0.5,0.5|0,6,12,24,48|PRMSL,WIND"
)

# GRIB file arrives as attachment
# Automatically parsed and displayed
```

---

## Garmin inReach Integration

### USB Serial Connection

```python
from satcom import InReach

inreach = InReach("/dev/ttyUSB0")
await inreach.connect()

# Send preset message
await inreach.send_preset(1)  # "All is well"

# Send custom message
await inreach.send_message(
    to="+15551234567",
    message="Anchored safely. Beautiful sunset!"
)

# Start tracking
await inreach.start_tracking(interval_minutes=30)
```

### Preset Messages

Configure up to 3 presets:
1. "All is well, making good progress"
2. "Minor issue, not urgent"
3. "Weather delay, will update"

---

## Direct Iridium Modem (9602/9603)

For advanced users - direct modem integration:

### SBD (Short Burst Data)

```python
from satcom import Iridium9602

modem = Iridium9602("/dev/ttyUSB0")
await modem.connect()

# Check signal
signal = await modem.check_signal()
print(f"Signal: {signal}/5")

# Send SBD message (up to 340 bytes)
await modem.send_sbd(b"Position: 42.5,-70.2\nAll well\n")

# Check for incoming messages
messages = await modem.check_mailbox()
```

### Position Reporting

Automatic position reports via SBD:

```python
# Configure position reporting
modem.set_position_interval(hours=4)
modem.set_emergency_contact("+15551234567")

# Start reporting
await modem.start_position_reports()
```

---

## Emergency Features

### SOS Button

Physical SOS button on the HAT:
1. Press and hold for 5 seconds
2. Confirmation LED flashes
3. Press again to confirm
4. Sends distress with position to:
   - GEOS/MRCC (via inReach)
   - Emergency contacts
   - OpenHelm shore server (if configured)

**Do not press unless actual emergency!**

### Emergency Message Content

```
DISTRESS - OpenHelm
Vessel: [vessel_name]
MMSI: [mmsi]
Position: 42°30.5'N 070°12.3'W
Time: 2024-01-15T14:30:00Z
Nature: [selected from menu]
Persons: [crew_count]
```

---

## Position Tracking

### Automatic Check-ins

Configure automatic position reports:

| Interval | Battery Impact | Use Case |
|----------|----------------|----------|
| 5 min | High | Race tracking |
| 30 min | Medium | Active passage |
| 4 hours | Low | Long passage |
| 12 hours | Very low | At anchor |

### Family Tracking Page

Position reports go to:
- OpenHelm cloud (optional)
- Your own server
- Email to family
- PredictWind/SailDocs

---

## Weather via Satellite

### GRIB Requests

```
# Via SailDocs (free)
send GFS:42N,38N,72W,68W|0.5,0.5|0,6,12,24,48|PRMSL,WIND,WAVES

# Via PredictWind (subscription)
Use their Iridium gateway

# Via LuckGrib (subscription)
Direct GRIB via Iridium
```

### Text Forecasts

```
# Offshore forecast via SailDocs
send forecast:offshore_waters
```

---

## Data Compression

All messages are compressed to minimize satellite costs:

| Original | Compressed | Savings |
|----------|------------|---------|
| 1000 bytes | ~300 bytes | 70% |
| GRIB request | ~50 bytes | - |
| Position report | ~30 bytes | - |

### Email Compression

```python
# Automatic compression
email = EmailMessage(
    to="family@example.com",
    subject="Day 5",
    body="Long passage update with details..."
)

# Compressed automatically
# Images stripped or compressed
# Signature removed
# Plain text only
```

---

## Integration with OpenHelm

### Signal K

```json
{
  "communication.satellite.signal": 4,
  "communication.satellite.provider": "iridium",
  "communication.satellite.lastReport": "2024-01-15T14:30:00Z",
  "communication.satellite.messagesQueued": 2
}
```

### Dashboard

The satcom widget shows:
- Signal strength
- Messages queued
- Last position report
- Device status

### Automation

```python
# Auto-report on anchor alarm
@on_anchor_alarm
async def send_anchor_alert():
    await satcom.send_emergency(
        "ANCHOR DRAGGING",
        include_position=True
    )

# Auto-report weather threshold
@on_wind_over(35)
async def send_weather_alert():
    await satcom.send_message(
        "Wind over 35kts, all secure"
    )
```

---

## Specifications

| Parameter | Value |
|-----------|-------|
| USB Ports | 2x USB-A |
| Serial | RS232 (DB9) |
| WiFi | 2.4 GHz (ESP32) |
| Power | 5V @ 500mA |
| Dimensions | 65 x 56 mm |

---

## Parts

See `bom/satcom-interface-bom.csv` for complete list.

Main components:
- ESP32-S3 - WiFi/BT for Iridium GO
- USB2514B - USB hub for devices
- CP2102N - USB-UART for inReach
- MAX3232 - RS232 for Iridium modem

---

## License

**CERN-OHL-S-2.0**

---

*"When you're 1000 miles from anywhere, satellite is your lifeline."*

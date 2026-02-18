# OpenHelm Weather Receiver HAT

## Overview

Multi-mode weather data receiver for offshore sailing. Receives and decodes:
- **NOAA Weather Radio** (162 MHz voice)
- **Navtex** (518/490 kHz text bulletins)
- **HF Radiofax** (3-22 MHz weather charts)
- **GOES HRIT** (optional, 1.7 GHz satellite imagery)

**Cost:** ~$95 (plus RTL-SDR dongles ~$25 each)

## Why Weather Reception Matters Offshore

When you're 500 miles from land:
- **No internet** for weather apps
- **Iridium/Starlink** has limited bandwidth and is expensive
- **SSB weather nets** require scheduled times
- **Navtex** provides automatic text bulletins
- **Radiofax** gives detailed synoptic charts

## Supported Services

### NOAA Weather Radio (VHF)

| Frequency | Channel |
|-----------|---------|
| 162.400 | WX1 |
| 162.425 | WX2 |
| 162.450 | WX3 |
| 162.475 | WX4 |
| 162.500 | WX5 |
| 162.525 | WX6 |
| 162.550 | WX7 |

Features:
- SAME (Specific Area Message Encoding) alert decoding
- Automatic recording of alerts
- Text-to-speech output

### Navtex

| Frequency | Language |
|-----------|----------|
| 518 kHz | English (International) |
| 490 kHz | Local language |
| 4209.5 kHz | HF Navtex (tropical) |

Message types:
- **A** - Navigational warnings
- **B** - Meteorological warnings
- **C** - Ice reports
- **D** - SAR information
- **E** - Weather forecasts
- **F** - Pilot messages
- **G** - DECCA messages
- **H** - LORAN messages
- **J** - SATNAV messages
- **K** - Other navigational
- **L** - Additional navigational
- **V-Y** - Special services
- **Z** - No messages

### HF Radiofax

| Station | Location | Frequencies |
|---------|----------|-------------|
| NMF | Boston | 4235, 6340.5, 9110, 12750 kHz |
| NMC | San Francisco | 4346, 8682, 12786, 17151.2 kHz |
| NMG | New Orleans | 4317.9, 8503.9, 12789.9 kHz |
| Northwood | UK | 2618.5, 4610, 8040, 11086.5 kHz |
| Halifax | Canada | 4271, 6496.4, 10536, 13510 kHz |

Chart types:
- Surface analysis
- 500mb analysis
- 24/48/96 hour forecasts
- Sea state
- Ice charts
- Satellite imagery

### GOES Satellite (Optional)

With additional dish antenna and LNB:
- GOES-16 (East) / GOES-17 (West)
- Full-disk imagery every 10 minutes
- Mesoscale sectors every minute
- Fire detection
- Volcanic ash tracking

---

## Hardware Setup

### Antennas Required

| Service | Antenna |
|---------|---------|
| NOAA WX | Any VHF antenna (share with VHF radio) |
| Navtex | Active loop or whip (518 kHz) |
| HF Fax | HF wire antenna (longwire, dipole, or whip) |
| GOES | 1m dish with L-band LNB |

### Connection Diagram

```
                     ┌──────────────────────────────────────┐
                     │        Weather Receiver HAT          │
                     ├──────────────────────────────────────┤
VHF Antenna ─────────┤ J5 (SMA) ─► RTL-SDR #1 ─► USB Hub   │
                     │                                      │
Navtex Antenna ──────┤ J6 (BNC) ─► 518kHz Tuner ─► RTL-SDR │
                     │                                      │
HF Antenna ──────────┤ J4 (SMA) ─► Upconverter ─► RTL-SDR  │
                     │                                      │
GOES LNB ────────────┤ J1 (SMA) ─► LNA ─► RTL-SDR #2       │
                     │                                      │
                     │              ESP32-S3                │
                     │                │                     │
                     │           GPIO Header                │
                     └────────────────┼─────────────────────┘
                                      │
                              ┌───────┴───────┐
                              │ Raspberry Pi  │
                              └───────────────┘
```

---

## Software Stack

### NOAA Weather Radio
```bash
# Receive and decode SAME alerts
rtl_fm -f 162.55M -M fm -s 24k | \
  multimon-ng -a SAME -t raw -
```

### Navtex Decoding
```bash
# Receive 518 kHz Navtex
rtl_fm -f 518k -M am -s 24k | \
  navtex-decoder
```

### HF Radiofax
```bash
# Receive radiofax (example: NMF 6340.5 kHz)
rtl_fm -f 106340500 -M usb -s 11025 | \
  fldigi --arq-server-port 7322
```

### GOES HRIT
```bash
# Decode GOES satellite
goesrecv -c /etc/goesrecv.conf | \
  goeslrit
```

---

## OpenHelm Integration

Weather data is automatically:
1. Decoded and parsed
2. Stored in PostgreSQL database
3. Displayed on dashboard
4. Used for route planning

### NMEA Output

Weather alerts output as:
```
$OHWX,NOAA,ALERT,SEVERE_THUNDERSTORM,35.1234,-118.5678*XX
$OHNVT,518,NMF,B,GALE_WARNING,OFFSHORE_WATERS*XX
```

### Signal K

```json
{
  "weather.navtex.lastMessage": {
    "station": "NMF",
    "type": "B",
    "subject": "Gale Warning",
    "area": "Georges Bank",
    "timestamp": "2024-01-15T12:00:00Z"
  }
}
```

---

## Offshore Weather Strategy

### Near Coast (0-50 nm)
- **NOAA Weather Radio** - Real-time voice
- **Internet/Starlink** - Apps and GRIB

### Coastal (50-200 nm)
- **Navtex** - Automated text bulletins
- **VHF Weather** - Channel 16/22 for Coast Guard
- **Starlink** (if available)

### Offshore (200+ nm)
- **HF Radiofax** - Synoptic charts
- **SSB Voice** - Weather nets (Caribbean, Pacific)
- **Navtex** (if in range)
- **Iridium** (expensive, limited)

### Ocean Passages
- **HF Radiofax** - Primary weather source
- **GOES Satellite** (with dish) - Direct imagery
- **Iridium GRIB** - Compressed files via sat phone

---

## Parts List

| Component | Source | Price |
|-----------|--------|-------|
| RTL-SDR Blog V3 | Amazon | $28 |
| RTL-SDR Blog V3 (second) | Amazon | $28 |
| Mini-Circuits SLP-30+ | Mini-Circuits | $8.50 |
| Navtex loop antenna | Build or buy | $30-50 |

See `bom/weather-receiver-bom.csv` for PCB components.

---

## DIY Navtex Antenna

Simple active loop for 518 kHz:

```
Materials:
- 1m x 1m wooden frame
- 10 turns of 22 AWG wire
- J310 JFET or 2N5109 preamp
- 9V battery or USB power

Construction:
1. Wind 10 turns on frame (1m diameter)
2. Add preamp at feedpoint
3. Tune with variable capacitor
4. Connect to receiver via coax
```

---

## Alerts and Notifications

The weather receiver can trigger alerts for:
- Gale warnings
- Storm warnings
- Hurricane/tropical storm warnings
- Ice warnings
- SAR operations in area

Alerts are:
- Logged to database
- Displayed on dashboard
- Sent via MQTT to other devices
- Audible alarm (optional)

---

## Specifications

| Parameter | Value |
|-----------|-------|
| VHF Range | 88-108 MHz, 136-174 MHz |
| Navtex | 490-520 kHz |
| HF Range | 500 kHz - 30 MHz (with upconverter) |
| GOES | 1.694 GHz (with external LNB) |
| Power | 5V @ 1A (from Pi) |
| Dimensions | 65 x 56 mm (HAT form factor) |

---

## License

**CERN-OHL-S-2.0**

---

*"The weather is what happens while you're busy making passage plans."*

# OpenHelm Radar Interface HAT

## Overview

Universal radar interface supporting both modern Ethernet radars and legacy analog video radars. Provides ARPA target tracking, collision avoidance, and integration with OpenHelm navigation.

**Cost:** ~$75 (analog video capture) or $0 (Ethernet radars - software only)

## Supported Radars

### Ethernet Radars (Software Only)

| Manufacturer | Models | Protocol | Notes |
|--------------|--------|----------|-------|
| Furuno | DRS2D, DRS4D, DRS6A, DRS12A, DRS25A | NavNet | Ethernet multicast |
| Garmin | GMR 18/24 xHD, GMR Fantom | Garmin | Ethernet proprietary |
| Raymarine | Quantum, Magnum | RayNet | Ethernet |
| Simrad | Halo, Broadband | SimNet/Ethernet | Via Ethernet |
| Navico | BR24, 3G, 4G | Navico | Ethernet broadcast |

These connect directly to the Pi's Ethernet - no HAT needed!

### Analog Video Radars (HAT Required)

| Manufacturer | Models | Video Type |
|--------------|--------|------------|
| Furuno | 1623, 1715, 1835 | Composite video |
| Raytheon | R20, R40, R80 | Composite video |
| JRC | JMA-series | Composite video |
| Koden | MD-series | Composite video |
| Any | With video output | Composite video |

---

## Why Interface Your Existing Radar?

1. **Use your existing scanner** - No need to buy new radar
2. **Modern display** - Chart plotter overlay on OpenHelm
3. **ARPA tracking** - Target acquisition and collision avoidance
4. **AIS correlation** - Match radar targets to AIS vessels
5. **Recording** - Store radar history for playback
6. **AI processing** - Future: automatic target classification

---

## Architecture

### Ethernet Radars

```
                    ┌─────────────────────────────────────────┐
                    │            ETHERNET RADAR                │
                    │         (Furuno/Garmin/etc)              │
                    └─────────────────┬───────────────────────┘
                                      │ Ethernet
                                      │
                    ┌─────────────────▼───────────────────────┐
                    │          Radar Interface HAT             │
                    │                                          │
                    │  ┌──────────────────────────────────┐   │
                    │  │    KSZ8795 Ethernet Switch       │   │
                    │  │                                   │   │
                    │  │  Port 1: Radar scanner            │   │
                    │  │  Port 2: Radar display (if any)   │   │
                    │  │  Port 3: Pi Network Node          │   │
                    │  │  Port 4: Available                │   │
                    │  │  Port 5: Uplink to ship network   │   │
                    │  │                                   │   │
                    │  └──────────────────────────────────┘   │
                    │                                          │
                    └─────────────────┬───────────────────────┘
                                      │
                    ┌─────────────────▼───────────────────────┐
                    │           OpenHelm Network Node          │
                    │                                          │
                    │  - Radar protocol decoder                │
                    │  - ARPA target tracking                  │
                    │  - Collision avoidance (CPA/TCPA)        │
                    │  - Chart overlay generation              │
                    │                                          │
                    └──────────────────────────────────────────┘
```

### Analog Video Radars

```
                    ┌─────────────────────────────────────────┐
                    │          ANALOG RADAR SCANNER            │
                    │                                          │
                    │  Video Out ──────┬────► Display (keep)   │
                    │  Trigger Out ────┤                       │
                    │  Heading Out ────┤                       │
                    └──────────────────┼───────────────────────┘
                                       │
                    ┌──────────────────▼───────────────────────┐
                    │          Radar Interface HAT              │
                    │                                           │
                    │  ┌─────────────┐    ┌─────────────────┐  │
                    │  │  ADV7180    │    │   ICE40UP5K     │  │
                    │  │ Video ADC   │───►│     FPGA        │  │
                    │  │             │    │                 │  │
                    │  └─────────────┘    │ - Polar to      │  │
                    │                      │   Cartesian     │  │
                    │  ┌─────────────┐    │ - Sweep detect  │  │
                    │  │  Trigger    │───►│ - Ring buffer   │  │
                    │  │  Condition  │    │                 │  │
                    │  └─────────────┘    └────────┬────────┘  │
                    │                              │           │
                    │                     ┌────────▼────────┐  │
                    │                     │     ESP32-S3    │  │
                    │                     │                 │  │
                    │                     │ - Target detect │  │
                    │                     │ - ARPA tracking │  │
                    │                     │ - NMEA output   │  │
                    │                     └────────┬────────┘  │
                    │                              │           │
                    └──────────────────────────────┼───────────┘
                                                   │ GPIO/SPI
                    ┌──────────────────────────────▼───────────┐
                    │              Raspberry Pi                 │
                    │                                           │
                    │  - Full radar image display               │
                    │  - Chart overlay                          │
                    │  - History recording                      │
                    │                                           │
                    └───────────────────────────────────────────┘
```

---

## Ethernet Radar Protocols

### Furuno NavNet

```python
# Furuno DRS radar multicast
FURUNO_RADAR_MULTICAST = "239.255.0.1"
FURUNO_RADAR_PORT = 6879

# Packet structure (simplified)
# Each spoke: 512 samples, 12-bit intensity
# Full rotation: 2048 spokes (0.176° resolution)
```

### Garmin xHD

```python
# Garmin radar broadcast
GARMIN_RADAR_BROADCAST = "255.255.255.255"
GARMIN_RADAR_PORT = 6878

# Uses proprietary encoding
# Reverse-engineered by OpenCPN community
```

### Navico (Simrad/Lowrance/B&G)

```python
# Navico BR24/3G/4G/Halo
NAVICO_RADAR_MULTICAST = "236.6.7.8"
NAVICO_RADAR_PORT = 6678

# Well-documented by radar_pi project
# Supports range rings, gain, sea clutter
```

---

## ARPA Target Tracking

### Target Acquisition

```python
from radar import RadarProcessor, ARPATracker

radar = RadarProcessor()
arpa = ARPATracker(max_targets=20)

async def process_radar():
    async for sweep in radar.sweeps():
        # Detect targets in sweep
        targets = radar.detect_targets(sweep)

        # Update ARPA tracker
        for target in targets:
            arpa.update(target)

        # Get tracked targets with vectors
        tracked = arpa.get_tracked()

        for t in tracked:
            print(f"Target {t.id}: "
                  f"Range {t.range:.1f}nm, "
                  f"Bearing {t.bearing:.0f}°, "
                  f"CPA {t.cpa:.2f}nm, "
                  f"TCPA {t.tcpa:.0f}min")
```

### Collision Avoidance

```python
# Configure CPA/TCPA alarms
arpa.set_cpa_alarm(0.5)      # Alarm if CPA < 0.5nm
arpa.set_tcpa_alarm(10)       # Alarm if TCPA < 10 min
arpa.set_guard_zone(
    start_range=0.5,
    end_range=3.0,
    start_bearing=315,
    end_bearing=45
)

@arpa.on_alarm
async def collision_warning(target):
    await alert.sound_alarm("COLLISION_WARNING")
    await vhf.alert_channel_16()
    await display.highlight_target(target)
```

---

## AIS Correlation

Match radar targets to AIS vessels:

```python
from radar import RadarProcessor
from ais import AISReceiver

radar = RadarProcessor()
ais = AISReceiver()

async def correlate_targets():
    radar_targets = await radar.get_targets()
    ais_targets = await ais.get_vessels()

    for rt in radar_targets:
        # Find matching AIS target
        match = find_closest_ais(rt, ais_targets)

        if match and match.distance < 0.1:  # Within 0.1nm
            rt.ais_data = match
            rt.mmsi = match.mmsi
            rt.vessel_name = match.name
            rt.destination = match.destination
```

---

## Radar Display Modes

### PPI (Plan Position Indicator)

Standard circular radar display:
- North-up or head-up orientation
- Range rings at configurable intervals
- Own ship at center

### Chart Overlay

Radar on navigation chart:
- Semi-transparent radar layer
- Chart underneath for context
- AIS targets correlated

### True Motion

Radar moves, targets stationary:
- Better for collision avoidance
- Shows true target vectors
- Own ship trails visible

---

## NMEA Output

Radar targets output as NMEA:

```
$RATTM,01,2.5,045.0,T,12.5,180.0,T,5.2,10.3,N,VESSEL1,T,R*XX
       │   │    │   │   │     │  │  │    │  │    │    │ │
       │   │    │   │   │     │  │  │    │  │    │    │ └─ Reference
       │   │    │   │   │     │  │  │    │  │    │    └─── Target status
       │   │    │   │   │     │  │  │    │  │    └──────── Target name
       │   │    │   │   │     │  │  │    │  └───────────── Acquisition
       │   │    │   │   │     │  │  │    └─────────────── TCPA (min)
       │   │    │   │   │     │  │  └──────────────────── CPA (nm)
       │   │    │   │   │     │  └─────────────────────── Speed ref
       │   │    │   │   │     └────────────────────────── True course
       │   │    │   │   └──────────────────────────────── Target speed (kn)
       │   │    │   └──────────────────────────────────── Bearing ref
       │   │    └──────────────────────────────────────── True bearing
       │   └───────────────────────────────────────────── Range (nm)
       └───────────────────────────────────────────────── Target number
```

---

## Signal K Integration

```json
{
  "vessels": {
    "self": {
      "navigation": {
        "radar": {
          "state": "transmitting",
          "range": 6,
          "gain": 0.7,
          "seaClutter": 0.3,
          "rainClutter": 0.2,
          "targets": [
            {
              "id": "T01",
              "range": 2.5,
              "bearing": 45,
              "course": 180,
              "speed": 12.5,
              "cpa": 0.52,
              "tcpa": 620,
              "aisCorrelated": true,
              "mmsi": "123456789"
            }
          ]
        }
      }
    }
  }
}
```

---

## Installation

### Ethernet Radar

1. Connect radar scanner power
2. Connect radar Ethernet to Radar Interface HAT Port 1
3. Connect HAT Port 3 to OpenHelm Network Node
4. Configure radar IP (usually DHCP or 172.16.x.x)
5. Start radar decoder service

### Analog Video Radar

1. Connect radar scanner power
2. Split video output (T-connector to keep existing display)
3. Connect video to HAT BNC input
4. Connect trigger/heading pulse to HAT
5. Calibrate heading alignment
6. Configure range/gain settings

---

## Furuno DRS Setup

```bash
# Furuno radar service
cat > /etc/systemd/system/furuno-radar.service << 'EOF'
[Unit]
Description=Furuno Radar Decoder
After=network.target

[Service]
ExecStart=/opt/openhelm/bin/furuno-radar-decoder
Restart=always
User=openhelm

[Install]
WantedBy=multi-user.target
EOF

systemctl enable furuno-radar
systemctl start furuno-radar
```

---

## Garmin xHD Setup

```bash
# Garmin radar service
cat > /etc/systemd/system/garmin-radar.service << 'EOF'
[Unit]
Description=Garmin Radar Decoder
After=network.target

[Service]
ExecStart=/opt/openhelm/bin/garmin-radar-decoder
Restart=always
User=openhelm

[Install]
WantedBy=multi-user.target
EOF

systemctl enable garmin-radar
systemctl start garmin-radar
```

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Video Input | Composite, 1Vpp, 75Ω |
| Video Resolution | 10-bit, 28.6 MHz sample |
| Radar Resolution | 2048 spokes × 512 samples |
| Ethernet | 2× 10/100 Mbps |
| ARPA Targets | Up to 100 tracked |
| Power | 5V @ 500mA |
| Dimensions | 65 × 56 mm |

---

## Parts

See `bom/radar-interface-bom.csv` for complete list.

Main components:
- ADV7180 - Video decoder (analog radars)
- ICE40UP5K - FPGA for sweep processing
- KSZ8795 - 5-port Ethernet switch
- ESP32-S3 - Main controller

---

## License

**CERN-OHL-S-2.0**

---

*"A radar that talks to your chart plotter is worth two that don't."*

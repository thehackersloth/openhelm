# OpenHelm Sonar/Depth Sounder HAT

## Overview

Complete CHIRP sonar with depth sounding, fishfinder, and bottom characterization. Interfaces with standard marine transducers (Airmar, Garmin, Furuno).

**Cost:** ~$95 (plus transducer $50-300)

## Features

- **CHIRP sonar** - Superior depth resolution
- **Dual frequency** - 50 kHz (deep) + 200 kHz (detail)
- **Fishfinder** - Fish arch detection and sizing
- **Bottom type** - Hard/soft bottom discrimination
- **Shallow alarm** - Configurable depth alerts
- **NMEA output** - Standard DBT/DPT sentences
- **Signal K** - Real-time depth data

---

## Supported Transducers

### Thru-hull

| Model | Frequency | Depth | Notes |
|-------|-----------|-------|-------|
| Airmar B60 | 50/200 kHz | 600ft | Bronze, 20° |
| Airmar B164 | 50/200 kHz | 1000ft | Bronze, 1kW |
| Airmar B265 | CHIRP | 1500ft | Bronze, broadband |
| Garmin GT52HW | CHIRP | 900ft | Plastic, ClearVu |

### Transom Mount

| Model | Frequency | Depth | Notes |
|-------|-----------|-------|-------|
| Airmar P66 | 50/200 kHz | 600ft | Plastic, kick-up |
| Airmar TM165HW | CHIRP | 600ft | Plastic, high-wide |
| Garmin GT20 | 77/200 kHz | 400ft | Plastic, basic |

### In-hull (Shoot-through)

| Model | Frequency | Depth | Notes |
|-------|-----------|-------|-------|
| Airmar P79 | 200 kHz | 400ft | In-hull, solid glass |
| Airmar M285 | CHIRP | 600ft | In-hull, CHIRP |

---

## How CHIRP Works

### Traditional Sonar

```
TX: ████████████████████████████████████  (single frequency pulse)
    |<---- 1ms pulse @ 200 kHz ---->|

Resolution limited by pulse length
```

### CHIRP Sonar

```
TX: ░░░▒▒▒▓▓▓████████████▓▓▓▒▒▒░░░  (frequency sweep)
    |<------ 1ms sweep 180-220 kHz ------>|

Matched filter compresses to narrow spike
→ Better resolution with same power
```

**Advantages:**
- 5-10x better depth resolution
- Better fish separation
- Less noise
- Works in deeper water

---

## Architecture

```
                    ┌─────────────────────────────────────────────┐
                    │            SONAR HAT                         │
                    ├─────────────────────────────────────────────┤
                    │                                              │
Transducer ─────────┤ J1/J2 ──► RX Protection ──► LNA ──► BPF    │
(50/200 kHz)        │              │                      │       │
                    │              │                      ▼       │
                    │              │           ┌──────────────┐   │
                    │              │           │  AD9226 ADC  │   │
                    │              │           │  12-bit      │   │
                    │              │           │  40 MSPS     │   │
                    │              │           └──────┬───────┘   │
                    │              │                  │           │
                    │              │           ┌──────▼───────┐   │
                    │              │           │  ICE40UP5K   │   │
                    │              │           │    FPGA      │   │
                    │              │           │              │   │
                    │              │           │ - Matched    │   │
                    │              │           │   filter     │   │
                    │              │           │ - FFT        │   │
                    │              │           │ - Detection  │   │
                    │              │           └──────┬───────┘   │
                    │              │                  │           │
                    │              │           ┌──────▼───────┐   │
                    │              │           │  STM32G474   │   │
                    │              ▼           │              │   │
                    │         ┌────────┐      │ - CHIRP gen  │   │
                    │         │ TX     │◄─────│ - Depth calc │   │
                    │         │ Driver │      │ - Fish find  │   │
                    │         │ 200Vpp │      │ - NMEA out   │   │
                    │         └────────┘      └──────┬───────┘   │
                    │                                │           │
                    └────────────────────────────────┼───────────┘
                                                     │
                                          GPIO to Raspberry Pi
```

---

## Depth Calculation

### Time of Flight

```
Depth = (Speed of Sound × Time) / 2

Speed of Sound in Seawater:
  c = 1449 + 4.6T - 0.055T² + 0.0003T³ + 1.39(S-35) + 0.017D

Where:
  T = Temperature (°C)
  S = Salinity (ppt)
  D = Depth (m)

Typical: 1500 m/s (seawater) or 1480 m/s (fresh)
```

### Keel Offset

Configure transducer location:
```python
# Transducer mounted 0.5m below waterline
sonar.set_transducer_offset(-0.5)

# Keel depth below transducer
sonar.set_keel_offset(1.2)

# Display shows depth below keel
depth_below_keel = depth_below_transducer - 1.2
```

---

## CHIRP Generation

### Frequency Sweep

```python
def generate_chirp(f_start, f_end, duration, sample_rate):
    """Generate linear frequency sweep"""
    t = np.linspace(0, duration, int(sample_rate * duration))
    k = (f_end - f_start) / duration  # Chirp rate
    phase = 2 * np.pi * (f_start * t + 0.5 * k * t**2)
    return np.sin(phase)

# 50 kHz CHIRP (42-58 kHz sweep)
chirp_50 = generate_chirp(42000, 58000, 0.001, 1000000)

# 200 kHz CHIRP (180-220 kHz sweep)
chirp_200 = generate_chirp(180000, 220000, 0.0005, 1000000)
```

### Matched Filter

```python
def matched_filter(received, chirp):
    """Correlate received signal with transmitted chirp"""
    # Time-reversed, complex conjugate
    matched = np.conj(chirp[::-1])

    # Correlate
    output = np.correlate(received, matched, mode='same')

    return np.abs(output)
```

---

## Fishfinder

### Fish Detection

Fish appear as arches due to transducer cone:

```
                    Transducer
                        │
                       ╱│╲
                      ╱ │ ╲
                     ╱  │  ╲
                    ╱   │   ╲
          ─────────●────│────●─────────  ← Fish path
                   A    B    C

A: Fish enters beam (deeper apparent depth)
B: Fish directly below (shallowest)
C: Fish exits beam (deeper again)

Display: ︵ (arch shape)
```

### Fish Sizing

```python
def estimate_fish_size(echo_strength, depth, frequency):
    """Estimate fish size from target strength"""
    # Target strength (dB)
    ts = echo_strength - 2 * transmission_loss(depth)

    # Approximate length from TS (empirical)
    # TS ≈ 20 log(L) - 68 for most fish
    length_cm = 10 ** ((ts + 68) / 20)

    return length_cm
```

---

## Bottom Classification

### Hard vs Soft Bottom

| Bottom Type | First Echo | Second Echo | Color |
|-------------|------------|-------------|-------|
| Hard (rock) | Strong | Strong (multiple) | Orange/Red |
| Sand | Medium | Weak | Yellow |
| Mud/Silt | Weak | Very weak | Green |
| Vegetation | Fuzzy | None | Blue |

### Detection Algorithm

```python
def classify_bottom(primary_echo, secondary_echo):
    """Classify bottom type from echo characteristics"""
    ratio = secondary_echo / primary_echo if primary_echo > 0 else 0

    if ratio > 0.7:
        return "ROCK"
    elif ratio > 0.4:
        return "SAND"
    elif ratio > 0.2:
        return "MUD"
    else:
        return "SOFT"
```

---

## NMEA Output

### Depth Below Transducer (DBT)

```
$SDDBT,35.2,f,10.7,M,5.8,F*XX
       │    │  │   │  │  │
       │    │  │   │  │  └── Fathoms
       │    │  │   │  └───── F = fathoms
       │    │  │   └──────── Meters
       │    │  └───────────── M = meters
       │    └─────────────────  f = feet
       └───────────────────── Depth in feet
```

### Depth Below Keel (DPT)

```
$SDDPT,10.7,0.5,-0.8*XX
       │    │    │
       │    │    └── Max range (negative = no max)
       │    └─────── Transducer offset (positive = below waterline)
       └──────────── Depth relative to transducer
```

### Water Temperature (MTW)

```
$SDMTW,18.5,C*XX
       │    │
       │    └── C = Celsius
       └─────── Temperature
```

---

## Signal K Integration

```json
{
  "vessels": {
    "self": {
      "environment": {
        "depth": {
          "belowTransducer": {
            "value": 10.7,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "belowKeel": {
            "value": 9.5,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "belowSurface": {
            "value": 11.2,
            "timestamp": "2024-01-15T12:00:00Z"
          }
        },
        "water": {
          "temperature": {
            "value": 291.65,
            "timestamp": "2024-01-15T12:00:00Z"
          }
        }
      },
      "navigation": {
        "depth": {
          "alarm": {
            "shallow": 3.0,
            "deep": 100.0
          },
          "bottomType": "SAND"
        }
      }
    }
  }
}
```

---

## Alarms

### Shallow Water Alarm

```python
# Configure shallow alarm
sonar.set_shallow_alarm(3.0)  # meters below keel

@sonar.on_shallow
async def shallow_alarm(depth):
    await alert.sound_alarm("SHALLOW_WATER")
    await display.flash_depth()
    print(f"WARNING: Depth {depth:.1f}m")
```

### Anchor Alarm Integration

```python
# Combine with anchor watch
@anchor.on_alarm
async def anchor_dragging():
    # Check depth trend
    if sonar.depth_trend() == "decreasing":
        await alert.sound_alarm("ANCHOR_DRAG_SHALLOW")
```

---

## Autopilot Integration

For self-steering with depth awareness:

```python
from autopilot import AutopilotController
from sonar import SonarInterface

autopilot = AutopilotController()
sonar = SonarInterface()

@sonar.on_shallow
async def depth_warning(depth):
    """Disengage autopilot if too shallow"""
    if autopilot.is_engaged():
        if depth < 5.0:  # Less than 5m under keel
            await autopilot.disengage()
            await alert.sound_alarm("AUTOPILOT_DEPTH_ABORT")
            print("Autopilot disengaged: shallow water")

# Or for route planning
async def check_route_depth(route):
    """Verify route doesn't cross shallow areas"""
    for waypoint in route.waypoints:
        chart_depth = await chart.get_depth(waypoint.lat, waypoint.lon)
        if chart_depth < vessel.draft + 2.0:
            return False, f"Shallow at {waypoint.name}"
    return True, "Route OK"
```

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Frequencies | 50 kHz, 200 kHz, CHIRP |
| TX Power | 600W peak |
| Depth Range | 1-600m (transducer dependent) |
| Resolution | 0.1m (CHIRP) |
| Update Rate | 10 Hz |
| ADC | 12-bit, 40 MSPS |
| Power | 12V @ 3A (during TX) |
| Dimensions | 65 × 56 mm |

---

## Transducer Installation

### Thru-hull

1. Choose location aft of keel, forward of prop
2. Avoid areas with turbulent flow
3. Fair housing to minimize drag
4. Use appropriate fairing block for hull angle

### Transom Mount

1. Mount low (always submerged)
2. Offset from centerline (avoid prop wash)
3. Angle bracket for planning hulls
4. Keep cable run short

### In-hull (Shoot-through)

1. Works on solid fiberglass only
2. Bond with mineral oil or glycol
3. Check for delamination first
4. 10-15% signal loss through hull

---

## Parts

See `bom/sonar-interface-bom.csv` for complete list.

Main components:
- AD8331 - Variable gain amplifier
- AD9226 - 12-bit ADC @ 40 MSPS
- ICE40UP5K - FPGA for DSP
- STM32G474 - Main controller
- DRV8870 - TX driver
- PE-65612NL - TX transformer

---

## License

**CERN-OHL-S-2.0**

---

*"You can't hit what you can't see."*

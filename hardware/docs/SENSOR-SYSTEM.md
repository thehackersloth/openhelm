# OpenHelm Sensor System

## Overview

Complete environmental awareness for autonomous sailing. Integrates radar, sonar, wind, and navigation sensors into a unified perception system.

**Goal: Self-steering boat that can see underwater and by radar**

**Total System Cost:** ~$295 (excluding external transducers and radar scanners)

| Component | Cost | Purpose |
|-----------|------|---------|
| Radar Interface | ~$75 | Collision avoidance, navigation |
| Sonar Interface | ~$95 | Depth, fishfinder, bottom type |
| Wind Sensor | ~$65 | Apparent/true wind for steering |
| Marine HAT (GPS) | ~$85 | Position, heading, speed |

---

## Self-Steering Architecture

```
                        ┌─────────────────────────────────────────────────────────┐
                        │               ENVIRONMENTAL PERCEPTION                   │
                        └─────────────────────────────────────────────────────────┘
                                                 │
         ┌───────────────────────────────────────┼───────────────────────────────────┐
         │                                       │                                    │
         ▼                                       ▼                                    ▼
   ┌───────────────┐                     ┌───────────────┐                    ┌───────────────┐
   │    RADAR      │                     │    SONAR      │                    │    WIND       │
   │               │                     │               │                    │               │
   │ - Targets     │                     │ - Depth       │                    │ - AWA/AWS     │
   │ - ARPA track  │                     │ - Bottom      │                    │ - TWA/TWS     │
   │ - CPA/TCPA    │                     │ - Fish        │                    │ - Temp/Humid  │
   │               │                     │               │                    │               │
   └───────┬───────┘                     └───────┬───────┘                    └───────┬───────┘
           │                                     │                                    │
           │              ┌──────────────────────┼──────────────────────┐             │
           │              │                      │                      │             │
           │              ▼                      ▼                      ▼             │
           │      ┌─────────────┐        ┌─────────────┐        ┌─────────────┐      │
           │      │    GPS      │        │   COMPASS   │        │    IMU      │      │
           │      │             │        │             │        │             │      │
           │      │ - Position  │        │ - Heading   │        │ - Roll      │      │
           │      │ - SOG/COG   │        │ - Deviation │        │ - Pitch     │      │
           │      │ - Time      │        │             │        │ - Yaw rate  │      │
           │      └──────┬──────┘        └──────┬──────┘        └──────┬──────┘      │
           │             │                      │                      │             │
           └─────────────┴──────────────────────┴──────────────────────┴─────────────┘
                                                │
                        ┌───────────────────────▼───────────────────────┐
                        │                  FUSION                        │
                        │                                                │
                        │  - True wind calculation                       │
                        │  - Collision risk assessment                   │
                        │  - Depth safety zone                          │
                        │  - Position confidence                        │
                        │                                                │
                        └───────────────────────┬───────────────────────┘
                                                │
                        ┌───────────────────────▼───────────────────────┐
                        │              DECISION MAKING                   │
                        │                                                │
                        │  - Route following                             │
                        │  - Collision avoidance                         │
                        │  - Depth avoidance                            │
                        │  - Wind optimization                           │
                        │                                                │
                        └───────────────────────┬───────────────────────┘
                                                │
                        ┌───────────────────────▼───────────────────────┐
                        │               AUTOPILOT                        │
                        │                                                │
                        │  Modes:                                        │
                        │  - Compass: Hold heading                       │
                        │  - Wind: Hold apparent wind angle              │
                        │  - Route: Follow waypoints                     │
                        │  - Avoid: Collision avoidance maneuvers        │
                        │                                                │
                        └───────────────────────┬───────────────────────┘
                                                │
                        ┌───────────────────────▼───────────────────────┐
                        │              RUDDER ACTUATOR                   │
                        │                                                │
                        │  - Linear actuator (wheel steering)            │
                        │  - Hydraulic pump (heavy displacement)         │
                        │                                                │
                        └───────────────────────────────────────────────┘
```

---

## Sensor Data Flow

### NMEA Sentences

| Sensor | Sentence | Data |
|--------|----------|------|
| GPS | $GPGGA | Position, fix quality |
| GPS | $GPRMC | Position, SOG, COG |
| Wind | $IIMWV | Apparent wind angle/speed |
| Wind | $IIVWR | Relative wind with L/R |
| Depth | $SDDBT | Depth below transducer |
| Depth | $SDDPT | Depth with offset |
| Radar | $RATTM | Tracked target data |
| Compass | $HCHDG | Heading (magnetic) |
| Compass | $HCHDT | Heading (true) |

### Signal K Paths

```json
{
  "navigation": {
    "position": {"latitude": 42.5, "longitude": -70.2},
    "courseOverGroundTrue": 2.356,
    "speedOverGround": 3.6,
    "headingTrue": 2.443
  },
  "environment": {
    "wind": {
      "angleApparent": 0.785,
      "speedApparent": 6.4,
      "angleTrueWater": 0.942,
      "speedTrue": 5.8
    },
    "depth": {
      "belowKeel": 8.5,
      "belowTransducer": 10.0
    }
  },
  "radar": {
    "targets": [...]
  }
}
```

---

## Autopilot Modes

### 1. Compass Mode

Hold a magnetic or true heading:

```python
autopilot.engage(mode=COMPASS)
autopilot.set_heading(270)  # West

# PID controller steers to maintain heading
# Uses: Compass, IMU (for rate damping)
```

### 2. Wind Mode

Hold apparent wind angle for optimal sailing:

```python
autopilot.engage(mode=WIND)
autopilot.set_wind_angle(45)  # Close-hauled starboard

# Adjusts heading to maintain AWA
# Uses: Wind sensor, Compass, Speed
```

### 3. Route Mode

Follow a series of waypoints:

```python
autopilot.engage(mode=ROUTE)
autopilot.load_route(waypoints)

# Calculates XTE, steers to reduce cross-track error
# Uses: GPS, Compass, optional Wind (for VMG optimization)
```

### 4. Collision Avoidance Mode

Automatic evasion when CPA alarm triggers:

```python
@radar.on_collision_warning
async def avoid_collision(target):
    # Calculate avoidance maneuver
    if target.cpa < 0.5:  # nm
        # Hard avoidance
        if target.bearing > 180:
            await autopilot.turn_starboard(30)
        else:
            await autopilot.turn_port(30)
    else:
        # Gentle avoidance
        await autopilot.alter_course_to_avoid(target)
```

---

## Collision Avoidance System

### Detection Layers

```
                                ┌───────────────────────────────────────┐
                                │         COLLISION AVOIDANCE           │
                                └───────────────────────────────────────┘

    Layer 1: RADAR ARPA                    Layer 2: AIS
    ━━━━━━━━━━━━━━━━━━                    ━━━━━━━━━━━━━
    - All targets detected                 - Ships with transponders
    - CPA/TCPA calculated                  - Name, destination, size
    - Correlation with AIS                 - Predicted track

    Layer 3: WATCHKEEPING                  Layer 4: EMERGENCY
    ━━━━━━━━━━━━━━━━━━━━                  ━━━━━━━━━━━━━━━━━
    - Sound alarm for crew                 - Automatic evasion
    - Display on chart                     - Sound alarm
    - VHF warning (optional)               - Log event
```

### CPA/TCPA Alarms

| Condition | Action |
|-----------|--------|
| CPA < 2nm, TCPA < 30min | Advisory: display target |
| CPA < 1nm, TCPA < 20min | Warning: alarm, highlight |
| CPA < 0.5nm, TCPA < 10min | Danger: auto-avoid if enabled |
| CPA < 0.25nm, TCPA < 5min | Emergency: hard maneuver |

### Guard Zones

```python
# Forward sector guard zone
radar.set_guard_zone(
    start_range=0.5,    # nm
    end_range=3.0,      # nm
    start_bearing=315,  # degrees
    end_bearing=45      # degrees
)

@radar.on_guard_zone_entry
async def guard_alarm(target):
    await alert.sound("GUARD_ZONE")
    await display.highlight(target)
```

---

## Depth Safety System

### Depth Zones

```
Water Level ─────────────────────────────────────────────────────────
                │
    Safe Zone   │   Depth > draft + 5m
                │   ✓ Normal operation
                │
Caution Zone    │   Depth > draft + 2m
                │   ⚠ Reduce speed, alert
                │
Warning Zone    │   Depth > draft + 1m
                │   ⚠ Shallow alarm, crew alert
                │
Danger Zone     │   Depth < draft + 1m
                │   ❌ Disengage autopilot, stop
                │
Bottom ──────────────────────────────────────────────────────────────
```

### Depth Integration with Autopilot

```python
@sonar.on_shallow_alarm
async def shallow_water_action(depth):
    """Respond to shallow water"""

    if depth < vessel.draft + 1.0:
        # Critical - disengage autopilot
        await autopilot.disengage()
        await alert.sound("SHALLOW_CRITICAL")
        await engine.reduce_throttle()

    elif depth < vessel.draft + 2.0:
        # Warning - slow down
        await alert.sound("SHALLOW_WARNING")
        await autopilot.reduce_speed(0.5)

    elif depth < vessel.draft + 5.0:
        # Caution - advisory
        await display.show_depth_warning()
```

### Predictive Depth

Use chart data + sonar trend:

```python
async def predict_depth(position, heading, speed):
    """Predict depth ahead of vessel"""

    # Chart depth at future position
    future_pos = calculate_future_position(position, heading, speed, minutes=5)
    chart_depth = await chart.get_depth(future_pos)

    # Current depth trend
    depth_trend = sonar.get_depth_trend()  # m/nm

    # Predicted sonar depth
    predicted = current_depth + depth_trend * (speed * 5/60)

    # Use minimum of chart and predicted
    return min(chart_depth, predicted)
```

---

## True Wind Calculation

### From Apparent Wind

```python
def calculate_true_wind(aws, awa, bsp, heading):
    """
    Calculate true wind from apparent wind and boat motion

    Args:
        aws: Apparent wind speed (knots)
        awa: Apparent wind angle (degrees, 0=bow, positive=starboard)
        bsp: Boat speed (knots)
        heading: Boat heading (true, degrees)

    Returns:
        tws: True wind speed (knots)
        twd: True wind direction (true, degrees)
    """
    import math

    # Convert to radians
    awa_rad = math.radians(awa)

    # Decompose apparent wind to boat coordinates
    # Positive x = starboard, positive y = forward
    aw_x = aws * math.sin(awa_rad)
    aw_y = aws * math.cos(awa_rad)

    # Subtract boat velocity (forward component)
    tw_x = aw_x
    tw_y = aw_y - bsp

    # True wind speed and angle
    tws = math.sqrt(tw_x**2 + tw_y**2)
    twa = math.degrees(math.atan2(tw_x, tw_y))

    # True wind direction
    twd = heading + twa
    if twd < 0:
        twd += 360
    if twd >= 360:
        twd -= 360

    return tws, twd
```

### Wind Averaging

```python
# Short average for steering response
wind_short = WindAverage(seconds=5)

# Long average for strategy
wind_long = WindAverage(seconds=60)

# Use short for apparent, long for true
await autopilot.set_wind_source(
    apparent=wind_short,
    true=wind_long
)
```

---

## Sensor Fusion

### Position Confidence

Combine GPS, radar, and depth for position confidence:

```python
def calculate_position_confidence():
    """
    Rate position confidence (0-1) based on sensor agreement
    """
    confidence = 1.0

    # GPS quality
    if gps.hdop > 2.0:
        confidence *= 0.8
    if gps.fix_type < 3:  # No 3D fix
        confidence *= 0.5

    # Radar correlation
    if radar.has_landmarks():
        radar_pos = radar.estimate_position()
        error = distance(gps.position, radar_pos)
        if error < 0.1:  # nm
            confidence *= 1.1  # Boost
        elif error > 0.5:
            confidence *= 0.7  # Reduce

    # Depth correlation with chart
    chart_depth = chart.get_depth(gps.position)
    sonar_depth = sonar.get_depth()
    depth_error = abs(chart_depth - sonar_depth)
    if depth_error < 2.0:  # meters
        confidence *= 1.0
    elif depth_error > 10.0:
        confidence *= 0.6  # Significant mismatch

    return min(confidence, 1.0)
```

### Heading Sources

Priority-based heading selection:

```python
HEADING_SOURCES = [
    ("GPS COG", 0.8, lambda: gps.cog if gps.sog > 2.0 else None),
    ("Compass", 0.9, lambda: compass.heading),
    ("Rate Gyro Integrated", 0.7, lambda: imu.integrated_heading),
]

def get_best_heading():
    """Return best available heading with confidence"""
    for name, base_conf, getter in HEADING_SOURCES:
        heading = getter()
        if heading is not None:
            return heading, base_conf * sensor_health[name]
    return None, 0.0
```

---

## Alert System

### Priority Levels

| Level | Sound | Visual | Examples |
|-------|-------|--------|----------|
| Critical | Continuous | Red flash | Collision imminent, grounding |
| Warning | Repeated | Yellow flash | Shallow water, CPA alarm |
| Advisory | Single | Yellow steady | Guard zone, waypoint approach |
| Info | None | Green | New AIS target, depth change |

### Alert Integration

```python
class AlertManager:
    async def trigger(self, level, source, message):
        """Trigger alert across all systems"""

        # Sound alarm
        if level >= WARNING:
            await audio.play_alarm(level)

        # Visual indication
        await display.show_alert(level, source, message)

        # Log
        await db.log_alert(level, source, message)

        # Crew notification
        if level >= CRITICAL:
            await notify.send_all_crew(message)

        # Autopilot action
        if level == CRITICAL:
            await autopilot.disengage()
```

---

## System Integration

### Hardware Stack

```
┌────────────────────────────────────────────────────────────────────┐
│                          MASTHEAD                                   │
│  ┌─────────────┐                                                   │
│  │ Wind Sensor │  ──► RS-485 ──────────────────────────────────┐   │
│  └─────────────┘                                               │   │
└────────────────────────────────────────────────────────────────│───┘
                                                                 │
┌────────────────────────────────────────────────────────────────│───┐
│                           HELM                                 │   │
│                                                                │   │
│  ┌─────────────┐     ┌─────────────┐     ┌─────────────┐      │   │
│  │ Navigation  │     │   Network   │     │   Storage   │      │   │
│  │    Node     │     │    Node     │     │    Node     │      │   │
│  │             │     │             │     │             │      │   │
│  │ Marine HAT  │     │ Radar IF    │     │             │      │   │
│  │  + GPS      │     │             │     │             │      │   │
│  │  + AIS      │     │             │     │             │      │   │
│  └─────────────┘     └─────────────┘     └─────────────┘      │   │
│         │                   │                                  │   │
│         └──────────┬────────┘                                  │   │
│                    │                                           │   │
│           K3s Cluster Network ◄────────────────────────────────┘   │
│                    │                                               │
│         ┌──────────┴──────────┐                                   │
│         │                     │                                    │
│  ┌──────▼──────┐       ┌──────▼──────┐                            │
│  │ Autopilot   │       │   Display   │                            │
│  │ Controller  │       │             │                            │
│  └─────────────┘       └─────────────┘                            │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────┐
│                        ENGINE ROOM                                  │
│                                                                     │
│  ┌─────────────┐                                                   │
│  │ Sonar HAT   │  ──► Transducer (hull)                           │
│  └─────────────┘                                                   │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────┐
│                       RADAR PEDESTAL                                │
│                                                                     │
│  ┌─────────────┐                                                   │
│  │ Furuno DRS  │  ──► Ethernet ──► Radar Interface HAT            │
│  │ or Garmin   │                                                   │
│  └─────────────┘                                                   │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

### Software Stack

```
┌─────────────────────────────────────────────────────────────────────┐
│                           APPLICATION                                │
├─────────────────────────────────────────────────────────────────────┤
│   Dashboard   │   Autopilot   │   Weather   │   Route Planning     │
├───────────────┴───────────────┴─────────────┴───────────────────────┤
│                          SIGNAL K SERVER                             │
├─────────────────────────────────────────────────────────────────────┤
│   GPS Plugin  │ Wind Plugin │ Depth Plugin │ Radar Plugin │ AIS    │
├───────────────┴─────────────┴──────────────┴──────────────┴─────────┤
│                          DEVICE DRIVERS                              │
├─────────────────────────────────────────────────────────────────────┤
│   NMEA Parser  │  I2C/SPI  │  RS-485  │  Ethernet  │  USB          │
├─────────────────────────────────────────────────────────────────────┤
│                            LINUX                                     │
├─────────────────────────────────────────────────────────────────────┤
│                       RASPBERRY PI (K3s)                             │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Parts Summary

| Component | Main ICs | Est. Cost |
|-----------|----------|-----------|
| Radar Interface | ADV7180, ICE40UP5K, KSZ8795 | $75 |
| Sonar Interface | AD9226, AD8331, ICE40UP5K | $95 |
| Wind Sensor | STM32G071, MA40S4S, BMI088 | $65 |
| Marine HAT | ESP32-S3, MAX-M10S | $85 |
| **Total** | | **$320** |

Plus external components:
- Radar scanner (Furuno/Garmin): existing equipment
- Depth transducer (Airmar): $50-300
- GPS antenna: included in Marine HAT

---

## Directory Structure

```
openhelm/hardware/
├── radar-interface/
│   ├── bom/radar-interface-bom.csv
│   ├── docs/RADAR-INTERFACE.md
│   └── firmware/radar_decoder.py
│
├── sonar-interface/
│   ├── bom/sonar-interface-bom.csv
│   ├── docs/SONAR-INTERFACE.md
│   └── firmware/sonar_interface.c
│
├── wind-sensor/
│   ├── bom/wind-sensor-bom.csv
│   ├── docs/WIND-SENSOR.md
│   └── firmware/wind_sensor.c
│
├── marine-hat/
│   ├── bom/marine-hat-bom.csv
│   ├── docs/MARINE-HAT.md
│   └── firmware/
│
└── docs/
    └── SENSOR-SYSTEM.md  (this file)
```

---

## License

**CERN-OHL-S-2.0**

---

*"A boat that sees, hears, and feels its environment is one step closer to sailing itself."*

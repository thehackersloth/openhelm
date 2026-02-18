# OpenHelm Ultrasonic Wind Sensor

## Overview

Masthead-mount ultrasonic wind sensor with no moving parts. Measures apparent wind angle and speed using time-of-flight measurement. Includes compass and tilt compensation for accurate true wind calculation.

**Cost:** ~$65

## Why Ultrasonic?

| Feature | Cup/Vane | Ultrasonic |
|---------|----------|------------|
| Moving parts | Yes | **No** |
| Response time | 1-2 sec | **100ms** |
| Light wind accuracy | Poor | **Excellent** |
| Maintenance | Bearings wear | **None** |
| Bird damage | Common | **Rare** |
| Lifespan | 2-5 years | **10+ years** |
| Cost | $200-800 | **$65 DIY** |

---

## How It Works

### Time-of-Flight Measurement

```
            North
              │
              ▼
         ╭────●────╮
        ╱           ╲
       ●             ●  ◄─ 4 ultrasonic transducers
        ╲           ╱
         ╰────●────╯
              │
            South

Wind affects sound travel time:
- Downwind: faster (shorter time)
- Upwind: slower (longer time)
```

### Measurement Principle

```
Speed of sound in air: c = 343 m/s (at 20°C)

With wind velocity w in direction of measurement:
  t_downwind = d / (c + w)
  t_upwind   = d / (c - w)

Wind speed:
  w = (d/2) × (1/t_down - 1/t_up)

Wind angle:
  Measure N-S and E-W components
  angle = atan2(w_ew, w_ns)
```

### Temperature Compensation

Speed of sound varies with temperature:
```
c = 331.3 × sqrt(1 + T/273.15)

At 20°C: c = 343 m/s
At 0°C:  c = 331 m/s
At 40°C: c = 355 m/s
```

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │        MASTHEAD WIND SENSOR              │
                    ├─────────────────────────────────────────┤
                    │                                          │
                    │          ┌───────────────┐              │
                    │          │   Transducer  │              │
                    │          │     Array     │              │
                    │          │   (4 × 40kHz) │              │
                    │          └───────┬───────┘              │
                    │                  │                      │
                    │    ┌─────────────┼─────────────┐        │
                    │    │             │             │        │
                    │    ▼             ▼             ▼        │
                    │  ┌─────┐     ┌─────┐      ┌─────┐      │
                    │  │ LNA │     │ LNA │      │ LNA │ ×4   │
                    │  └──┬──┘     └──┬──┘      └──┬──┘      │
                    │     │           │            │          │
                    │     └───────────┼────────────┘          │
                    │                 │                       │
                    │          ┌──────▼──────┐               │
                    │          │  STM32G071  │               │
                    │          │             │               │
                    │          │ - TX burst  │               │
                    │          │ - Timer cap │               │
                    │          │ - ToF calc  │               │
                    │          │ - NMEA out  │               │
                    │          └──────┬──────┘               │
                    │                 │                       │
                    │   ┌─────────────┼─────────────┐        │
                    │   │             │             │        │
                    │   ▼             ▼             ▼        │
                    │ ┌─────┐    ┌─────────┐   ┌───────┐    │
                    │ │SHT40│    │ BMM150  │   │ RS485 │    │
                    │ │Temp │    │ Compass │   │ Out   │    │
                    │ └─────┘    └─────────┘   └───┬───┘    │
                    │                              │        │
                    └──────────────────────────────┼────────┘
                                                   │
                                          Masthead Cable
                                                   │
                    ┌──────────────────────────────▼────────┐
                    │              OpenHelm                  │
                    │                                        │
                    │  - True wind calculation               │
                    │  - Autopilot wind steering             │
                    │  - Wind history/trends                 │
                    │                                        │
                    └────────────────────────────────────────┘
```

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Wind Speed Range | 0.5 - 60 m/s (1-120 kn) |
| Speed Accuracy | ±0.3 m/s (±0.6 kn) |
| Angle Range | 0 - 360° |
| Angle Accuracy | ±2° |
| Update Rate | 10 Hz |
| Response Time | 100 ms |
| Operating Temp | -20°C to +60°C |
| Power | 12V @ 50mA |
| Weight | ~150g |
| Dimensions | 80mm diameter × 50mm height |

---

## Apparent vs True Wind

### Apparent Wind

What the sensor measures directly:
- Wind relative to moving boat
- Changes with boat speed and heading

### True Wind

Actual wind over water:
- Must be calculated from apparent wind
- Requires boat speed and heading

```
True Wind = Apparent Wind - Boat Motion

Vector calculation:
  TWS = sqrt(AWS² + BSP² - 2×AWS×BSP×cos(AWA))
  TWA = acos((AWS×cos(AWA) - BSP) / TWS)

Where:
  TWS = True Wind Speed
  AWS = Apparent Wind Speed
  AWA = Apparent Wind Angle
  BSP = Boat Speed
  TWA = True Wind Angle
```

---

## NMEA Output

### MWV - Wind Speed and Angle

```
$IIMWV,045.0,R,12.5,N,A*XX
       │     │  │   │ │
       │     │  │   │ └── Status (A=valid)
       │     │  │   └──── Speed units (N=knots)
       │     │  └──────── Wind speed
       │     └─────────── Reference (R=relative, T=true)
       └───────────────── Wind angle
```

### MWD - True Wind Direction and Speed

```
$IIMWD,315.0,T,320.0,M,12.5,N,6.4,M*XX
       │     │  │    │  │   │  │  │
       │     │  │    │  │   │  │  └── m/s
       │     │  │    │  │   │  └───── Speed in m/s
       │     │  │    │  │   └──────── Knots
       │     │  │    │  └──────────── Speed in knots
       │     │  │    └─────────────── Magnetic
       │     │  └──────────────────── Magnetic direction
       │     └─────────────────────── True
       └───────────────────────────── True direction
```

### VWR - Relative Wind Speed and Angle

```
$IIVWR,045.0,R,12.5,N,6.4,M,23.1,K*XX
       │     │  │   │  │  │  │   │
       │     │  │   │  │  │  │   └── km/h
       │     │  │   │  │  │  └────── Speed in km/h
       │     │  │   │  │  └──────── m/s
       │     │  │   │  └──────────── Speed in m/s
       │     │  │   └─────────────── Knots
       │     │  └──────────────────── Speed in knots
       │     └─────────────────────── L/R of bow
       └───────────────────────────── Angle from bow
```

---

## Signal K Integration

```json
{
  "vessels": {
    "self": {
      "environment": {
        "wind": {
          "speedApparent": {
            "value": 6.4,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "angleApparent": {
            "value": 0.785,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "speedTrue": {
            "value": 5.8,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "angleTrueWater": {
            "value": 0.942,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "directionTrue": {
            "value": 5.497,
            "timestamp": "2024-01-15T12:00:00Z"
          }
        },
        "outside": {
          "temperature": {
            "value": 293.15,
            "timestamp": "2024-01-15T12:00:00Z"
          },
          "humidity": {
            "value": 0.65,
            "timestamp": "2024-01-15T12:00:00Z"
          }
        }
      }
    }
  }
}
```

---

## Autopilot Wind Steering

For self-steering to a wind angle:

```python
from autopilot import AutopilotController
from wind import WindSensor

autopilot = AutopilotController()
wind = WindSensor()

async def steer_to_wind(target_awa: float):
    """
    Steer to maintain apparent wind angle

    Args:
        target_awa: Target apparent wind angle (degrees, positive = starboard)
    """
    await autopilot.engage(mode=AutopilotMode.WIND)
    await autopilot.set_wind_angle(target_awa)

    while autopilot.is_engaged():
        current_awa = await wind.get_apparent_angle()
        error = current_awa - target_awa

        # Autopilot handles the steering correction
        await asyncio.sleep(0.1)

# Example: Close-hauled on starboard tack
await steer_to_wind(45.0)

# Example: Running with wind on port quarter
await steer_to_wind(-135.0)
```

---

## Tilt Compensation

Boat heeling affects wind measurement:

```
                    │ Mast vertical
                    │
           ╲        │        ╱
            ╲       │       ╱
             ╲      │      ╱
              ╲     │     ╱
               ╲ θ  │    ╱
                ╲   │   ╱
                 ╲  │  ╱
                  ╲ │ ╱
                   ╲│╱
────────────────────┼──────────────────
                    │ Heeled 20°

Correction:
  True_angle = atan2(sin(measured) × cos(heel),
                     cos(measured))
```

The BMI088 IMU measures pitch and roll for compensation.

---

## Calibration

### Offset Calibration

Compensate for mechanical mounting offset:

```python
# Rotate boat 360° in calm conditions
# Average the wind direction readings
# This is the offset

wind.set_heading_offset(-3.5)  # 3.5° counterclockwise
```

### Speed Calibration

Compare with known reference:

```python
# Use GPS SOG in zero wind, or
# Compare with another calibrated instrument

wind.set_speed_factor(1.02)  # +2% correction
```

### Compass Calibration

Swing the boat through 360°:

```python
await wind.calibrate_compass()
# Slowly rotate boat through complete circle
# System calculates hard/soft iron corrections
```

---

## Installation

### Mounting Location

- **Masthead** - Best airflow, least turbulence
- **Away from sails** - At least 1m above top of mast
- **Clear of rigging** - 360° unobstructed view
- **Oriented north** - Arrow or mark points forward

### Cable Run

- Use shielded twisted pair
- Max cable length: 50m with RS-485
- Route away from power cables
- Seal all connections

### Wiring

| Pin | Function | Color |
|-----|----------|-------|
| 1 | +12V | Red |
| 2 | GND | Black |
| 3 | RS-485 A (+) | Green |
| 4 | RS-485 B (-) | White |

---

## Comparison with Commercial Units

| Feature | OpenHelm | B&G WS310 | Raymarine |
|---------|----------|-----------|-----------|
| Type | Ultrasonic | Ultrasonic | Cup/Vane |
| Price | $65 | $600 | $450 |
| Moving parts | No | No | Yes |
| Update rate | 10 Hz | 4 Hz | 1 Hz |
| NMEA 2000 | No* | Yes | Yes |
| Compass | Yes | No | No |
| Temp/Humidity | Yes | No | No |
| Repairable | Yes | No | No |

*NMEA 2000 output available via OpenHelm gateway

---

## Parts

See `bom/wind-sensor-bom.csv` for complete list.

Main components:
- MA40S4S × 4 - Ultrasonic transducers
- STM32G071 - Main controller
- SHT40 - Temperature/humidity
- BMM150 - Compass
- BMI088 - IMU for tilt
- MAX485 - RS-485 driver

---

## Housing

3D print from ASA or PETG (UV resistant):

```
                    ╭───────────────────────╮
                   ╱                         ╲
                  ╱  ○           ○           ╲
                 │      Transducers (4)       │
                 │  ○                     ○   │
                  ╲                           ╱
                   ╲                         ╱
                    ├───────────────────────┤
                    │      Electronics      │
                    │                       │
                    ╰───────┬───────────────╯
                            │ M12 Cable
```

STL files in `enclosure/` directory.

---

## License

**CERN-OHL-S-2.0**

---

*"Know the wind, know your course."*

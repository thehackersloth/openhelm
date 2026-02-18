# OpenHelm Universal Transducer Breakout Adapter

## Overview

Breakout adapters to connect existing depth/fishfinder transducers to OpenHelm Sonar HAT. Supports all major manufacturers' connectors.

**Your existing transducer + our adapter + OpenHelm = Full sonar/fishfinder capability**

**Cost:** ~$35 per adapter type

---

## Supported Transducers

| Manufacturer | Connector | Functions |
|--------------|-----------|-----------|
| Airmar | 7/8/9/10-pin Blue | Depth, temp, speed, CHIRP |
| Garmin | 4/8/12-pin | Depth, ClearVu, SideVu |
| Lowrance/Simrad | 7/9-pin | Depth, StructureScan |
| Humminbird | 7/10/14-pin | Depth, MEGA imaging |
| Raymarine | 7/9-pin | Depth, RealVision |
| Furuno | 6/10-pin | Depth, CHIRP |

---

## Airmar Pinouts

Airmar makes transducers for most brands (Garmin, Furuno, Raymarine, etc.). The "Blue" connectors are industry standard.

### Airmar 7-pin Blue (B60, P66, P79, B45, P319, most common)

```
       ┌───────────┐
       │  AIRMAR   │
       │  7-PIN    │
       │   BLUE    │
       │           │
       │  1  2  3  │
       │  4  5  6  │
       │     7     │
       └───────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | Transducer + | Red | Sonar HAT TX/RX + |
| 2 | Transducer - | Black | Sonar HAT TX/RX - |
| 3 | Temperature + | Green | Temp ADC input |
| 4 | Temperature - | White | Temp GND |
| 5 | Speed + | Blue | Speed pulse input |
| 6 | Speed - | Yellow | Speed GND |
| 7 | Shield | Bare/Drain | Chassis GND |

**Common transducers using 7-pin:**
- Airmar B60, P66, P79, P319
- Garmin GT21 (via adapter)
- Furuno 525 series
- Raymarine A80022

---

### Airmar 8-pin Blue (B164, B265, high power CHIRP)

```
       ┌───────────┐
       │  AIRMAR   │
       │  8-PIN    │
       │   BLUE    │
       │           │
       │  1  2  3  4│
       │  5  6  7  8│
       └───────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | Low Freq + (50kHz) | Red | Sonar HAT CH1 + |
| 2 | Low Freq - | Black | Sonar HAT CH1 - |
| 3 | High Freq + (200kHz) | Orange | Sonar HAT CH2 + |
| 4 | High Freq - | Brown | Sonar HAT CH2 - |
| 5 | Temperature + | Green | Temp ADC |
| 6 | Temperature - | White | Temp GND |
| 7 | Speed + | Blue | Speed pulse |
| 8 | Speed -/Shield | Yellow/Drain | Speed GND/Chassis |

**Common transducers:**
- Airmar B164, B175, B265 (1kW CHIRP)
- Furuno B265LH
- Simrad B265LH

---

### Airmar 9-pin Blue (TM265LH, TM185HW, Wide CHIRP)

```
       ┌─────────────┐
       │   AIRMAR    │
       │   9-PIN     │
       │    BLUE     │
       │             │
       │  1  2  3  4 │
       │  5  6  7  8 │
       │      9      │
       └─────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Low Freq + | Sonar HAT CH1 + |
| 2 | Low Freq - | Sonar HAT CH1 - |
| 3 | High Freq + | Sonar HAT CH2 + |
| 4 | High Freq - | Sonar HAT CH2 - |
| 5 | Wide Freq + | Sonar HAT CH3 + |
| 6 | Wide Freq - | Sonar HAT CH3 - |
| 7 | Temperature + | Temp ADC |
| 8 | Temperature - | Temp GND |
| 9 | Shield | Chassis GND |

---

### Airmar 10-pin (Mix-n-Match, B175M)

```
       ┌───────────────┐
       │    AIRMAR     │
       │    10-PIN     │
       │               │
       │  1  2  3  4  5│
       │  6  7  8  9 10│
       └───────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Element 1 + (50kHz) | Sonar HAT CH1 + |
| 2 | Element 1 - | Sonar HAT CH1 - |
| 3 | Element 2 + (200kHz) | Sonar HAT CH2 + |
| 4 | Element 2 - | Sonar HAT CH2 - |
| 5 | Element 3 + (CHIRP) | Sonar HAT CH3 + |
| 6 | Element 3 - | Sonar HAT CH3 - |
| 7 | Temperature + | Temp ADC |
| 8 | Temperature - | Temp GND |
| 9 | Speed | Speed pulse |
| 10 | Shield/GND | Chassis |

---

## Garmin Pinouts

### Garmin 4-pin (GT20, GT22, GT23, basic transducers)

```
       ┌─────────┐
       │ GARMIN  │
       │  4-PIN  │
       │         │
       │  1   2  │
       │  3   4  │
       └─────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | Transducer + | Brown | Sonar HAT TX/RX + |
| 2 | Transducer - | Blue | Sonar HAT TX/RX - |
| 3 | Temperature | Green | Temp ADC |
| 4 | Ground | Black | GND |

---

### Garmin 8-pin (GT51, GT52, GT54 ClearVu/SideVu)

```
       ┌───────────┐
       │  GARMIN   │
       │  8-PIN    │
       │           │
       │  1  2  3  4│
       │  5  6  7  8│
       └───────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | Traditional + | Brown | Sonar HAT CH1 + |
| 2 | Traditional - | Orange | Sonar HAT CH1 - |
| 3 | ClearVu + | Red | Sonar HAT CH2 + |
| 4 | ClearVu - | Pink | Sonar HAT CH2 - |
| 5 | SideVu + | Yellow | Sonar HAT CH3 + |
| 6 | SideVu - | Green | Sonar HAT CH3 - |
| 7 | Temperature | Gray | Temp ADC |
| 8 | Ground | Black | GND |

---

### Garmin 12-pin (GT56, GT41, UHD transducers)

```
       ┌─────────────────┐
       │    GARMIN       │
       │    12-PIN       │
       │                 │
       │  1  2  3  4  5  6│
       │  7  8  9 10 11 12│
       └─────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Traditional + | Sonar HAT CH1 + |
| 2 | Traditional - | Sonar HAT CH1 - |
| 3 | ClearVu + | Sonar HAT CH2 + |
| 4 | ClearVu - | Sonar HAT CH2 - |
| 5 | SideVu Left + | Sonar HAT CH3 + |
| 6 | SideVu Left - | Sonar HAT CH3 - |
| 7 | SideVu Right + | Sonar HAT CH4 + |
| 8 | SideVu Right - | Sonar HAT CH4 - |
| 9 | CHIRP + | Sonar HAT CH5 + |
| 10 | CHIRP - | Sonar HAT CH5 - |
| 11 | Temperature | Temp ADC |
| 12 | Ground/Shield | GND |

---

## Lowrance/Simrad/B&G Pinouts

### Lowrance 7-pin Blue (same as Airmar)

Uses standard Airmar 7-pin Blue pinout (see above).

Common cross-compatible transducers:
- Lowrance HST-WSBL
- Simrad 44-032-1
- B&G ForwardScan

---

### Lowrance/Simrad 9-pin (StructureScan, TotalScan)

```
       ┌─────────────┐
       │ LOWRANCE    │
       │   9-PIN     │
       │             │
       │  1  2  3  4 │
       │  5  6  7  8 │
       │      9      │
       └─────────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | DownScan + | Red | Sonar HAT CH1 + |
| 2 | DownScan - | Black | Sonar HAT CH1 - |
| 3 | SideScan Left + | Orange | Sonar HAT CH2 + |
| 4 | SideScan Left - | Brown | Sonar HAT CH2 - |
| 5 | SideScan Right + | Yellow | Sonar HAT CH3 + |
| 6 | SideScan Right - | Green | Sonar HAT CH3 - |
| 7 | Temperature | Blue | Temp ADC |
| 8 | Ground | White | GND |
| 9 | Shield | Drain | Chassis |

---

## Humminbird Pinouts

### Humminbird 7-pin (standard)

```
       ┌───────────┐
       │HUMMINBIRD │
       │  7-PIN    │
       │           │
       │  1  2  3  │
       │  4  5  6  │
       │     7     │
       └───────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Transducer + | Sonar HAT TX/RX + |
| 2 | Transducer - | Sonar HAT TX/RX - |
| 3 | Temperature + | Temp ADC |
| 4 | Temperature - | Temp GND |
| 5 | Speed + | Speed pulse |
| 6 | Speed - | Speed GND |
| 7 | Shield | Chassis |

---

### Humminbird 10-pin (MEGA Down/Side Imaging)

```
       ┌─────────────────┐
       │   HUMMINBIRD    │
       │     10-PIN      │
       │                 │
       │  1  2  3  4  5  │
       │  6  7  8  9  10 │
       └─────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | 2D Sonar + | Sonar HAT CH1 + |
| 2 | 2D Sonar - | Sonar HAT CH1 - |
| 3 | Down Imaging + | Sonar HAT CH2 + |
| 4 | Down Imaging - | Sonar HAT CH2 - |
| 5 | Side Imaging L + | Sonar HAT CH3 + |
| 6 | Side Imaging L - | Sonar HAT CH3 - |
| 7 | Side Imaging R + | Sonar HAT CH4 + |
| 8 | Side Imaging R - | Sonar HAT CH4 - |
| 9 | Temperature | Temp ADC |
| 10 | Ground/Shield | GND |

---

## Raymarine Pinouts

### Raymarine 7-pin (ST60, i70, older)

```
       ┌───────────┐
       │ RAYMARINE │
       │  7-PIN    │
       │           │
       │  1  2  3  │
       │  4  5  6  │
       │     7     │
       └───────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | Transducer + | Red | Sonar HAT TX/RX + |
| 2 | Transducer - | Black | Sonar HAT TX/RX - |
| 3 | Temperature + | Green | Temp ADC |
| 4 | Temperature - | White | Temp GND |
| 5 | Speed + | Blue | Speed pulse |
| 6 | Speed - | Yellow | Speed GND |
| 7 | Shield | Bare | Chassis |

---

### Raymarine 9-pin (RealVision 3D, RV-100)

```
       ┌─────────────┐
       │  RAYMARINE  │
       │   9-PIN     │
       │             │
       │  1  2  3  4 │
       │  5  6  7  8 │
       │      9      │
       └─────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | 2D Sonar + | Sonar HAT CH1 + |
| 2 | 2D Sonar - | Sonar HAT CH1 - |
| 3 | DownVision + | Sonar HAT CH2 + |
| 4 | DownVision - | Sonar HAT CH2 - |
| 5 | SideVision Left + | Sonar HAT CH3 + |
| 6 | SideVision Left - | Sonar HAT CH3 - |
| 7 | SideVision Right + | Sonar HAT CH4 + |
| 8 | SideVision Right - | Sonar HAT CH4 - |
| 9 | Ground/Shield | GND |

---

## Furuno Pinouts

### Furuno 6-pin (LS4100, LS6100, older)

```
       ┌─────────┐
       │ FURUNO  │
       │  6-PIN  │
       │         │
       │  1  2  3│
       │  4  5  6│
       └─────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Transducer + | Sonar HAT TX/RX + |
| 2 | Transducer - | Sonar HAT TX/RX - |
| 3 | Temperature | Temp ADC |
| 4 | Ground | GND |
| 5 | Reserved | NC |
| 6 | Shield | Chassis |

---

### Furuno 10-pin (FCV-1900, CHIRP fishfinders)

```
       ┌─────────────────┐
       │     FURUNO      │
       │     10-PIN      │
       │                 │
       │  1  2  3  4  5  │
       │  6  7  8  9  10 │
       └─────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | Low Freq + (28-60kHz) | Sonar HAT CH1 + |
| 2 | Low Freq - | Sonar HAT CH1 - |
| 3 | High Freq + (130-210kHz) | Sonar HAT CH2 + |
| 4 | High Freq - | Sonar HAT CH2 - |
| 5 | Temperature + | Temp ADC |
| 6 | Temperature - | Temp GND |
| 7 | Speed + | Speed pulse |
| 8 | Speed - | Speed GND |
| 9 | Reserved | NC |
| 10 | Shield | Chassis |

---

## Temperature Sensor

Most transducers include a 10K NTC thermistor for water temperature.

### Circuit

```
        +3.3V
          │
          R (10K bias)
          │
          ├───────► To ADC (temp reading)
          │
       Thermistor (in transducer)
          │
         GND
```

### Steinhart-Hart Equation

```python
# Convert ADC reading to temperature
def adc_to_temperature(adc_value, vref=3.3, r_bias=10000):
    # Calculate thermistor resistance
    voltage = adc_value * vref / 4096
    r_therm = r_bias * voltage / (vref - voltage)

    # Steinhart-Hart coefficients (typical 10K NTC)
    A = 0.001129148
    B = 0.000234125
    C = 0.0000000876741

    # Calculate temperature
    ln_r = math.log(r_therm)
    t_kelvin = 1 / (A + B * ln_r + C * ln_r**3)
    t_celsius = t_kelvin - 273.15

    return t_celsius
```

---

## Speed Sensor (Paddlewheel)

Some transducers include paddlewheel speed sensors.

### Circuit

```
        +3.3V
          │
          R (10K pull-up)
          │
          ├───────► To MCU input (pulse counting)
          │
       Paddlewheel (open collector output)
          │
         GND
```

### Calibration

```python
# Speed calculation
def paddlewheel_to_speed(pulses_per_second, calibration_factor=1.0):
    # Typical: ~5.5 pulses per knot
    knots = pulses_per_second / 5.5 * calibration_factor
    return knots
```

---

## Wiring Diagram

```
                    ┌─────────────────────────────────────────────┐
                    │       TRANSDUCER BREAKOUT ADAPTER            │
                    │                                              │
  Transducer        │    ┌───────────────────────────────────┐    │
  Multi-pin ────────┼───►│  Transducer +/- ──► Protection ───┼────┼──► To Sonar HAT
  Connector         │    │                     (diodes)       │    │    TX/RX terminals
  (Airmar/Garmin/   │    │                                    │    │
   etc.)            │    │  Temperature ──► Bias ──► Buffer ──┼────┼──► Temp ADC
                    │    │                                    │    │
                    │    │  Speed ──► Schmitt trigger ────────┼────┼──► Speed pulse
                    │    │                                    │    │
                    │    │  Shield ──► Chassis GND            │    │
                    │    │                                    │    │
                    │    └───────────────────────────────────┘    │
                    │                                              │
                    │    Power: 3.3V/5V from Sonar HAT             │
                    │                                              │
                    └──────────────────────────────────────────────┘
                                          │
                                          │ Short cables
                                          ▼
                    ┌──────────────────────────────────────────────┐
                    │            SONAR INTERFACE HAT                │
                    │                                               │
                    │   J1 (10-pin): Transducer +/- (multi-channel) │
                    │   ADC: Temperature input                      │
                    │   GPIO: Speed pulse input                     │
                    │                                               │
                    └───────────────────────────────────────────────┘
```

---

## Cross-Compatibility

Many transducers work across brands:

| Transducer | Works With |
|------------|------------|
| Airmar B60 | Garmin, Furuno, Raymarine, Simrad |
| Airmar P66 | All brands (standard mounting) |
| Airmar B265 | Furuno, Simrad, B&G |
| Garmin GT51 | Garmin only (proprietary) |
| Humminbird MEGA | Humminbird only (proprietary) |

**OpenHelm works with ALL of them** via the appropriate breakout adapter.

---

## Connector Sources

| Connector | Source | Notes |
|-----------|--------|-------|
| Airmar Blue | Airmar direct, West Marine | Most common |
| Garmin | Garmin, Amazon | Proprietary |
| Lowrance | Navico dealers | Often Airmar compatible |
| Humminbird | Johnson Outdoors | Proprietary |
| Raymarine | Raymarine dealers | Some Airmar compatible |
| Furuno | Furuno dealers | Some Airmar compatible |

Many connectors available on eBay from dead fish finders.

---

## Assembly Notes

1. **Keep cables short** - transducer signals are sensitive to noise
2. **Use shielded cable** for temperature/speed if extending
3. **Match impedance** - transducer elements are typically 50-100Ω
4. **Protection diodes** - back EMF from TX can damage inputs
5. **Waterproof enclosure** - mount adapter in dry location

---

## License

**CERN-OHL-S-2.0**

---

*"Your transducer doesn't care what display it talks to."*

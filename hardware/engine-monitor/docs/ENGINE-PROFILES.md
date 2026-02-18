# Engine Monitor - Supported Engine Profiles

## Overview

The OpenHelm Engine Monitor supports multiple engine types through configurable profiles. Each profile contains calibration data for the specific sensors used on that engine.

## Supported Engines

### 1. Ford Lehman (120/135 HP)

Classic marine diesel, very common in sailboats and trawlers from the 1970s-1990s.

**Sensors:**
| Parameter | Sender Type | Resistance Range | Notes |
|-----------|-------------|------------------|-------|
| RPM | W-terminal | 3 pulses/rev | From alternator |
| Oil Pressure | VDO 323-801-001-022 | 10-180Ω | 0-80 PSI |
| Coolant Temp | VDO NTC | 10K @ 25°C | Standard curve |
| Oil Temp | VDO NTC | 10K @ 25°C | Optional |
| Fuel Level | Standard | 240-33Ω | E-F (check polarity) |

**Alarm Thresholds:**
- Coolant Warning: 85°C / Alarm: 95°C
- Oil Pressure Warning: 25 PSI / Alarm: 15 PSI (when running)
- Max RPM: 2500

**Wiring (Deutsch DT06-6S connector):**
```
Pin 1: Oil Pressure sender (gray wire)
Pin 2: Coolant Temp sender (blue wire)
Pin 3: W-terminal RPM (green wire)
Pin 4: Sensor ground (black wire)
Pin 5: Fuel level sender (pink wire)
Pin 6: Optional oil temp (orange wire)
```

---

### 2. Mercedes OM616/OM617 Diesel

Common swap engine for sailboats. 2.4L (OM616) or 3.0L (OM617) inline diesel.

**Sensors:**
| Parameter | Sender Type | Resistance Range | Notes |
|-----------|-------------|------------------|-------|
| RPM | Alternator W | 2 pulses/rev | Most alternators |
| Oil Pressure | Mercedes OEM | 8-180Ω | 0-100 PSI |
| Coolant Temp | Mercedes NTC | ~10K @ 25°C | Slightly different curve |
| Exhaust Temp | K-type thermocouple | N/A | Add to manifold |

**Alarm Thresholds:**
- Coolant Warning: 90°C / Alarm: 100°C
- Oil Pressure Warning: 20 PSI / Alarm: 10 PSI
- Max RPM: 4200 (red line - don't exceed!)
- Exhaust Warning: 400°C / Alarm: 500°C

**OM616 Swap Notes:**
1. **Exhaust thermocouple is critical** - these engines are often overpropped
2. Original sender locations usually work
3. Need adapter fitting for Mercedes oil pressure sender (M10x1)
4. W-terminal wire may need adding if alternator doesn't have it
5. Run a heavier ground strap - Mercedes engines are particular about grounds

**Wiring:**
```
Pin 1: Oil Pressure sender (use Mercedes adapter)
Pin 2: Coolant Temp sender (standard W3 or G5 sensor)
Pin 3: Alternator W-terminal (add if missing)
Pin 4: Sensor ground (HEAVY gauge to engine block)
Pin 5: Fuel level (use boat's original sender)
Pin 6: Exhaust thermocouple (K-type, 3mm diameter)
```

**Recommended Exhaust Thermocouple Installation:**
- Drill and tap 1/8" NPT hole in exhaust elbow
- Use stainless 1/8" NPT compression fitting
- Insert thermocouple 1" into exhaust flow
- Seal with high-temp RTV

---

### 3. NMEA 2000 Modern Engines

Modern engines with J1939/NMEA 2000 ECU connectivity.

**Supported PGNs:**
| PGN | Name | Data |
|-----|------|------|
| 127488 | Engine Parameters, Rapid Update | RPM, boost pressure |
| 127489 | Engine Parameters, Dynamic | Oil pressure, temps, fuel rate |
| 127493 | Transmission Parameters | Gear, oil pressure |
| 127497 | Trip Parameters, Engine | Fuel, hours |
| 127505 | Fluid Level | Tank levels |

**Connection:**
- Standard NMEA 2000 M12 connector
- No analog sensors needed - all data from CAN bus
- Set profile jumper to "N2K" position

**Compatible Engine Brands:**
- Volvo Penta (D1, D2, D3 series)
- Yanmar (4JH, 6LY series with gateway)
- Cummins/Mercury Diesel
- Cat/John Deere marine
- Beta Marine (with gateway)

---

### 4. Custom Profile

For other engines, create a custom calibration profile.

**Required Data:**
1. **RPM calibration:**
   - Pulses per revolution (measure with scope or count alternator poles/2)

2. **Temperature senders:**
   - Measure resistance at several known temperatures
   - Calculate Steinhart-Hart coefficients or use lookup table
   - Common: 10K @ 25°C NTC

3. **Pressure senders:**
   - Measure resistance at zero and full scale
   - Most are linear resistance

4. **Fuel sender:**
   - Measure resistance at empty and full
   - Note direction (some are reversed)

**Creating Custom Profile:**

```c
const engine_profile_t profile_custom = {
    .name = "Custom Engine",
    .cylinders = 4,
    .strokes = 4,
    .pulses_per_rev = 2.0,

    // Use Steinhart-Hart calculator with your measurements
    // https://www.thinksrs.com/downloads/programs/Therm%20Calc/NTCCalibrator/NTCcalculator.htm
    .coolant_a = 0.001129148,
    .coolant_b = 0.000234125,
    .coolant_c = 0.0000000876741,

    // Pressure: measure at 0 PSI and max PSI
    .oil_press_r1 = 10.0, .oil_press_p1 = 0.0,   // 10Ω = 0 PSI
    .oil_press_r2 = 180.0, .oil_press_p2 = 80.0, // 180Ω = 80 PSI

    // Set appropriate alarm thresholds
    .coolant_warn = 90.0, .coolant_alarm = 100.0,
    .oil_press_warn = 20.0, .oil_press_alarm = 10.0,
    .rpm_max = 3600.0,
    .exhaust_warn = 400.0, .exhaust_alarm = 500.0
};
```

---

## Sensor Reference

### NTC Thermistor Resistance Table (10K @ 25°C)

| Temp (°C) | Resistance (Ω) |
|-----------|----------------|
| 0 | 32,650 |
| 20 | 12,490 |
| 25 | 10,000 |
| 40 | 5,827 |
| 60 | 2,488 |
| 80 | 1,176 |
| 100 | 596 |
| 120 | 323 |

### VDO Oil Pressure Sender (10-180Ω)

| Pressure (PSI) | Resistance (Ω) |
|----------------|----------------|
| 0 | 10 |
| 20 | 52 |
| 40 | 95 |
| 60 | 137 |
| 80 | 180 |

### Standard Fuel Sender (240-33Ω)

| Level | Resistance (Ω) |
|-------|----------------|
| Empty | 240 |
| 1/4 | 188 |
| 1/2 | 103 |
| 3/4 | 53 |
| Full | 33 |

---

## Troubleshooting

### RPM Not Reading
1. Check W-terminal connection to alternator
2. Verify pulses_per_rev setting matches your alternator
3. Try grounding the RPM input briefly - should read very high RPM

### Temperature Reads Wrong
1. Verify sender ground connection
2. Check reference resistor value (2.49K)
3. Measure sender resistance with multimeter, compare to table

### Oil Pressure Always Zero or Max
1. Check sender wiring (many are single wire to ground)
2. Verify sender type matches profile
3. Dead sender reads open circuit (very high)

### No NMEA 2000 Data
1. Check backbone power (12V on pins 1 and 2)
2. Verify termination resistors present
3. Check CAN termination jumper setting
4. Use NMEA 2000 diagnostic tool to verify network

---

## DigiKey Part Numbers for Replacement Senders

| Part | Description | DigiKey PN | Price |
|------|-------------|------------|-------|
| VDO 323-801-001-022 | Coolant temp 10K NTC | N/A - VDO Direct | $35 |
| VDO 360-008 | Oil pressure 0-80 PSI | N/A - VDO Direct | $45 |
| K-type thermocouple | Exhaust temp | 290-2186-ND | $12 |
| 10K NTC 1% | Generic replacement | 490-6429-ND | $2 |

*Note: Marine senders from VDO/Teleflex are best ordered from marine suppliers (Defender, West Marine) rather than DigiKey*

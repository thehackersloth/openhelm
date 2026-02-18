# OpenHelm Power HAT

Power management with graceful shutdown and watchdog protection.

## Overview

The Power HAT provides robust power distribution and system health monitoring for the OpenHelm cluster:
- Wide input voltage (12-48V DC)
- 4 switched outputs with current monitoring
- Hardware watchdog with automatic recovery
- Battery-backed RTC for scheduling
- Graceful shutdown on low voltage

**Cost:** ~$45 | **Location:** `hardware/power-hat/`

---

## Features

| Feature | Component | Notes |
|---------|-----------|-------|
| Input Range | 12-48V DC | Accommodates 12V, 24V, 48V boats |
| Output | 5V 5A per port | 4 independent outputs |
| Switching | TPS2HB16-Q1 | Smart high-side switch |
| Current Sense | INA219 per channel | Per-node monitoring |
| Battery Monitor | INA226 | 16-bit precision |
| Watchdog | ATtiny85 | 30-second timeout |
| RTC | DS3231S | Battery-backed |

---

## Connectors

| Connector | Type | Function |
|-----------|------|----------|
| J1 | Anderson PP45 | Main power input |
| J2-J5 | Terminal Block 2-pos | Power outputs to Pis |
| J6 | 6-pin ISP | ATtiny85 programming |
| J7 | JST-XH 4-pin | Battery bank sense |
| J8 | 2x20 Header | Primary Pi connection |

---

## Power Distribution

### Input Stage

```
Anderson PP45 (12-48V)
    │
    ├── 30A ATO Fuse (F1)
    │
    ├── TVS 1.5KE39CA (Load dump protection)
    │
    ├── MBR1060CT Schottky (Reverse polarity)
    │
    ├── Common Mode Choke (EMI filtering)
    │
    └── 1000uF + 100uF bulk capacitors
```

### Output Stage

Each of 4 outputs:
```
TPS2HB16-Q1 Smart Switch
    │
    ├── 10mΩ current sense resistor
    │
    ├── INA219 monitoring (V, I, P)
    │
    └── Terminal block output (5V 5A)
```

---

## Watchdog System

The ATtiny85 watchdog operates independently of the Pi:

### Normal Operation
1. Pi sends heartbeat pulse every 10 seconds
2. ATtiny85 resets 30-second timeout
3. All systems remain powered

### Watchdog Timeout
1. No heartbeat received for 30 seconds
2. ATtiny85 pulls RESET low on affected Pi
3. 5-second reset pulse
4. Pi reboots

### Configuration

```c
// firmware/watchdog.c
#define HEARTBEAT_PIN   PB0
#define RESET_PIN       PB1
#define TIMEOUT_SEC     30
#define RESET_PULSE_MS  5000
```

---

## Battery Monitoring

The INA226 provides high-precision battery bank monitoring:

| Measurement | Resolution | Range |
|-------------|------------|-------|
| Voltage | 1.25mV | 0-36V |
| Current | 2.5mA | ±100A (with 1mΩ shunt) |
| Power | Calculated | From V × I |

### External Shunt

The external shunt (R7, 1mΩ 3W) mounts at the battery bank:

```
Battery + ──── Shunt ──── Bus
              │    │
              └──┬─┘
                 │
           JST-XH 4-pin to HAT
```

---

## Real-Time Clock

The DS3231S provides:
- ±2ppm accuracy (±1 minute/year)
- Battery backup (CR1220)
- Temperature compensation
- Alarm outputs

### Scheduled Power Control

```python
# Schedule wake-at-anchor mode
import smbus

bus = smbus.SMBus(1)
RTC_ADDR = 0x68

# Set alarm for 0600 daily
bus.write_byte_data(RTC_ADDR, 0x07, 0x00)  # Seconds
bus.write_byte_data(RTC_ADDR, 0x08, 0x00)  # Minutes
bus.write_byte_data(RTC_ADDR, 0x09, 0x06)  # Hours
bus.write_byte_data(RTC_ADDR, 0x0A, 0x80)  # Day (any)
```

---

## Power Sequences

### Normal Startup
1. Input power applied
2. ATtiny85 waits 2 seconds
3. Output 1 enabled (primary Pi)
4. 1-second delay between each output
5. All Pis boot in sequence

### Low Voltage Shutdown
1. INA226 detects battery < 11.5V
2. Warning sent to all Pis via GPIO
3. 60-second countdown
4. Graceful shutdown commands sent
5. All outputs disabled
6. ATtiny85 enters low-power mode
7. Wake on voltage > 12.5V

### Emergency Stop
1. E-Stop button pressed
2. Immediate output disable
3. Watchdog holds outputs off
4. Manual reset required to restart

---

## I2C Addresses

| Address | Device | Function |
|---------|--------|----------|
| 0x40 | INA219 #1 | Output 1 monitoring |
| 0x41 | INA219 #2 | Output 2 monitoring |
| 0x44 | INA219 #3 | Output 3 monitoring |
| 0x45 | INA219 #4 | Output 4 monitoring |
| 0x4A | INA226 | Battery bank |
| 0x68 | DS3231S | Real-time clock |

---

## Status Indicators

| LED | Color | State | Meaning |
|-----|-------|-------|---------|
| LED1 | Green | Solid | Input power OK |
| LED1 | Green | Blink | Battery charging |
| LED2 | Green | Solid | All outputs OK |
| LED2 | Yellow | Blink | Watchdog warning |
| LED3 | Red | Solid | Fault condition |
| LED3 | Red | Blink | Low voltage |

### Buzzer Alarms

| Pattern | Meaning |
|---------|---------|
| 1 beep/10s | Low voltage warning |
| 3 beeps | Watchdog timeout |
| Continuous | Critical fault |

---

## Thermal Management

The LM2596S buck converter requires heatsinking:

- **HS1:** Fischer SK570 heatsink
- **Thermal rating:** 40°C/W with heatsink
- **Max ambient:** 50°C at full load

---

## Protection Features

| Protection | Component | Threshold |
|------------|-----------|-----------|
| Reverse polarity | MBR1060CT | 0.7V drop |
| Load dump | 1.5KE39CA | 44V clamp |
| Overcurrent | TPS2HB16 | 6A per channel |
| Overtemp | TPS2HB16 | 170°C shutdown |
| Short circuit | TPS2HB16 | Cycle retry |

---

## Firmware

### ATtiny85 Watchdog

```c
// firmware/watchdog.c
// Fuses: CKDIV8=0, SUT=10, CKSEL=0010 (8MHz internal)

void main(void) {
    init_pins();
    init_timer();

    while(1) {
        if (heartbeat_received()) {
            reset_timeout();
        }

        if (timeout_expired()) {
            pulse_reset();
        }

        sleep_idle();
    }
}
```

### Shutdown Controller

```c
// firmware/shutdown_controller.c
// Monitors INA226, sends shutdown signals

void check_battery(void) {
    float voltage = ina226_read_voltage();

    if (voltage < LOW_VOLTAGE_THRESHOLD) {
        signal_pis_shutdown();
        start_shutdown_countdown();
    }
}
```

---

## Files

| File | Description |
|------|-------------|
| `bom/power-hat-bom.csv` | Complete parts list |
| `firmware/watchdog.c` | ATtiny85 watchdog code |
| `firmware/shutdown_controller.c` | Shutdown logic |
| `kicad/` | PCB design files |

---

## Assembly Notes

1. Use 4oz copper PCB for power traces
2. Apply thermal paste under buck converter
3. Verify all polarity markings
4. Test watchdog with dummy load before Pi connection
5. Program ATtiny85 via ISP header (J6)

---

## License

**CERN-OHL-S-2.0** (Open Hardware License)

# OpenHelm Marine HAT

Primary navigation interface for Raspberry Pi 5.

## Overview

The Marine HAT provides all essential marine electronics interfaces for the OpenHelm cluster:
- Multi-constellation GNSS (GPS/GLONASS/Galileo/BeiDou)
- NMEA 0183 (isolated RS-422)
- NMEA 2000 (CAN bus)
- AIS data input
- Environmental sensors

**Cost:** ~$85 | **Location:** `hardware/marine-hat/`

---

## Features

| Feature | Component | Notes |
|---------|-----------|-------|
| GPS | u-blox MAX-M10S | Multi-GNSS, 1PPS output |
| NMEA 0183 | 2x isolated RS-422 | Si8641 galvanic isolation |
| NMEA 2000 | MCP2515 + MCP2562 | ISO 11898-2 CAN |
| I2C Bus | 3.3V level | Compass, sensors |
| Power Monitor | INA219 | System voltage/current |
| Environment | BME280 | Temp/humidity/pressure |

---

## Connectors

| Connector | Type | Function |
|-----------|------|----------|
| J1 | Terminal Block 2-pos | 12-32V DC input |
| J2-J3 | DB9 Female | NMEA 0183 ports |
| J4 | M12 5-pin | NMEA 2000 backbone |
| J5 | JST-XH 3-pin | 1-Wire temperature sensors |
| J6 | 2x20 Header | Raspberry Pi GPIO |
| J8 | U.FL | External GPS antenna (optional) |

---

## GPS Configuration

The MAX-M10S is configured for marine use:

```
# u-center configuration
CFG-RATE-MEAS: 100ms (10Hz)
CFG-RATE-NAV: 100ms (10Hz)
CFG-SIGNAL-GPS: enabled
CFG-SIGNAL-GLO: enabled
CFG-SIGNAL-GAL: enabled
CFG-SIGNAL-BDS: enabled
CFG-NAVSPG-DYNMODEL: Sea (5)
```

### 1PPS Output

The 1PPS signal is available on GPIO for time synchronization:
- **Pi GPIO 4** (BCM numbering)
- Rising edge aligned to UTC second

---

## NMEA 0183 Interface

Both ports support:
- **Baud rates:** 4800, 38400, 115200
- **Protocol:** RS-422 (differential, isolated)
- **Sentences:** All standard NMEA 0183 v3.01+

### Port 1 (Instruments)
- Connect to: Wind, depth, speed instruments
- Typical: $IIMWV, $IIDBT, $IIVHW

### Port 2 (AIS/Autopilot)
- Connect to: AIS receiver, autopilot
- Typical: $AIVDM, $AIVDO, $IIHDT

---

## NMEA 2000 Interface

The CAN bus interface connects to the NMEA 2000 backbone:

- **Protocol:** ISO 11898-2 at 250 kbps
- **Connector:** M12 5-pin (standard N2K)
- **Termination:** Switchable 60 ohm (SW1)

### Supported PGNs

| PGN | Description |
|-----|-------------|
| 126992 | System Time |
| 127250 | Vessel Heading |
| 128259 | Speed |
| 128267 | Water Depth |
| 129025 | Position Rapid |
| 129026 | COG/SOG Rapid |
| 129029 | GNSS Position |
| 130306 | Wind Data |

---

## I2C Bus

The HAT provides an I2C bus for additional sensors:

- **Address 0x40:** INA219 (power monitor)
- **Address 0x76:** BME280 (environment)
- **Address 0x1E:** HMC5883L compass (external)

### Adding Sensors

External I2C devices connect via the Pi GPIO header:
- **SDA:** Pin 3 (GPIO 2)
- **SCL:** Pin 5 (GPIO 3)
- **3.3V:** Pin 1 or 17
- **GND:** Pin 6, 9, 14, 20, 25, 30, 34, 39

---

## Power

| Rail | Voltage | Current | Source |
|------|---------|---------|--------|
| Input | 12-32V DC | 500mA max | Boat system |
| 5V | 5.0V | 2A | TPS562201 buck |
| 3.3V | 3.3V | 600mA | AP2112K LDO |

### Protection

- **Reverse polarity:** SS34 Schottky diode
- **Transient:** SMAJ33CA TVS
- **Overcurrent:** 5A PTC resettable fuse

---

## Status LEDs

| LED | Color | Meaning |
|-----|-------|---------|
| LED1 | Green | Power OK |
| LED2 | Green | NMEA RX activity |
| LED3 | Green | CAN activity |
| LED4 | Red | Fault (GPS no fix, etc.) |

---

## Signal K Integration

The Marine HAT data appears in Signal K at:

```json
{
  "navigation": {
    "position": {"latitude": 48.8566, "longitude": 2.3522},
    "courseOverGroundTrue": 125.5,
    "speedOverGround": 6.2
  },
  "environment": {
    "inside": {
      "temperature": 295.15,
      "humidity": 0.65,
      "pressure": 101325
    }
  },
  "electrical": {
    "batteries": {
      "house": {"voltage": 12.8, "current": 15.2}
    }
  }
}
```

---

## Conformal Coating

Apply conformal coating (Dow Corning 3140 or equivalent) to the entire board for marine environment protection. Pay special attention to:
- GPS antenna area
- All connector solder joints
- Crystal oscillators

---

## Assembly Notes

1. Install M2.5 standoffs before populating
2. GPS antenna orientation: facing up (through enclosure lid)
3. Test power before connecting Pi
4. Verify isolation with multimeter between NMEA ports

---

## Files

| File | Description |
|------|-------------|
| `bom/marine-hat-bom.csv` | Complete parts list |
| `firmware/` | ESP32 code (if onboard MCU used) |
| `kicad/` | PCB design files |

---

## License

**CERN-OHL-S-2.0** (Open Hardware License)

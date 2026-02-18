# OpenHelm Sea-Bag Spares Kit

**Philosophy:** Every component should be replaceable at sea with basic tools and a soldering iron. Carry critical spares - the ocean doesn't have DigiKey.

## Spares Priority Levels

| Priority | Replace Within | Description |
|----------|---------------|-------------|
| P1 | Immediately | System won't function without it |
| P2 | 24 hours | Degraded operation possible |
| P3 | When convenient | Nice to have, not critical |

---

## Complete Spares Kit

### Power System (P1 - Critical)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 5 | 30A ATO Fuse | F4253-ND | **Main power fuse - CRITICAL** |
| 3 | 5A PTC Fuse (1206) | F6635CT-ND | Resettable, but carry spares |
| 2 | TVS 33V SMAJ33CA | SMAJ33CALFCT-ND | Transient protection |
| 2 | Schottky 40V 3A SS34 | SS34FA-FDICT-ND | Reverse polarity |
| 2 | TPS562201 Buck | 296-50412-1-ND | 5V regulator |
| 2 | LM2596S-5.0 | LM2596S-5.0/NOPB-ND | Power HAT buck |
| 5 | 4.7uH inductor | SRN6045-4R7MCT-ND | Buck inductor |
| 5 | 100uF 50V electrolytic | P19578CT-ND | Input filtering |
| 10 | 22uF 10V 0805 ceramic | 1276-6455-1-ND | Output caps |

### Microcontrollers (P1)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 2 | ATtiny85-20SU | ATTINY85-20SU-ND | Watchdog MCU |
| 2 | 8MHz Ceramic | 490-1195-1-ND | MCU clock |
| 1 | Pre-programmed ATtiny85 | -- | **Flash firmware before departure!** |

### Communication ICs (P1)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 2 | MCP2515 CAN | MCP2515-I/SO-ND | NMEA 2000 controller |
| 2 | MCP2562 CAN | MCP2562-E/SN-ND | CAN transceiver |
| 2 | MAX3232 | MAX3232CSE+-ND | RS232 for NMEA 0183 |
| 2 | Si8641 Isolator | SI8641BD-B-IS-ND | Galvanic isolation |
| 2 | 16MHz Crystal | 535-10212-1-ND | CAN clock |

### Sensors (P2)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 2 | INA219 | INA219AIDGKR-ND | Power monitor |
| 2 | INA226 | INA226AIDGSR-ND | High-precision monitor |
| 2 | BME280 | 828-1063-1-ND | Environmental sensor |
| 5 | DS18B20 (waterproof) | -- | Temperature probes (Amazon) |

### Connectors (P2 - Frequently Damaged)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 5 | 2-pos Terminal Block | A98333-ND | Power connectors |
| 2 | DB9 Female | A32092-ND | NMEA 0183 |
| 2 | M12 5-pin (N2K) | 1838893-2-ND | NMEA 2000 |
| 5 | JST-XH 3-pin | 455-2248-ND | Sensor connectors |
| 5 | JST-XH 4-pin | 455-2249-ND | Sensor connectors |
| 2 | 2x20 GPIO Header | S7123-ND | Pi connector |
| 3 | PCIe FPC 22-pin Cable | WM25655-ND | **FRAGILE - carry spares!** |
| 2 | M.2 Socket Key A+E | WM14375CT-ND | AI carrier M.2 |
| 2 | M.2 Socket Key M | WM14376CT-ND | Storage M.2 |

### Passive Components Kit (P2)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 50 | 100nF 0402 | 490-16433-1-ND | Universal bypass |
| 20 | 10uF 0603 | 1276-1935-1-ND | Filtering |
| 20 | 4.7k 0402 | RMCF0402FT4K70CT-ND | Pullups |
| 20 | 1k 0402 | RMCF0402FT1K00CT-ND | LED resistors |
| 20 | 10k 0402 | RMCF0402FT10K0CT-ND | General purpose |
| 10 | 120 ohm 0402 | RMCF0402FT120RCT-ND | NMEA termination |
| 10 | 100k 0402 | RMCF0402FT100KCT-ND | Feedback |

### LEDs (P3)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 10 | LED 0603 Green | 160-1446-1-ND | Status |
| 10 | LED 0603 Red | 160-1447-1-ND | Error/fault |
| 5 | LED 0603 Blue | 160-1647-1-ND | Activity |

### Batteries (P1)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 5 | CR1220 Coin Cell | P189-ND | RTC backup |
| 2 | CR2032 Coin Cell | P189-ND | Alternative RTC |

### Hardware (P2)

| Qty | Part | DigiKey PN | Notes |
|-----|------|------------|-------|
| 20 | M2.5 x 11mm Standoff | 732-12932-ND | Pi mounting |
| 20 | M2 x 3mm Screw | 36-9191-3-ND | M.2 mounting |
| 10 | M2 x 5mm Standoff | 732-12928-ND | M.2 standoffs |
| 5 | Thermal Pad 20x20mm | 345-1591-ND | Hailo thermal |

### Complete Backup Units (P1 - If Budget Allows)

| Qty | Part | Cost | Notes |
|-----|------|------|-------|
| 1 | Assembled Marine HAT | ~$50 | Full backup |
| 1 | Assembled Power HAT | ~$60 | Full backup |
| 1 | Raspberry Pi 5 8GB | ~$80 | Full backup |
| 1 | 64GB SD Card (imaged) | ~$15 | **Pre-imaged with OS!** |

---

## Tools Required

### Essential (Carry Aboard)

- Soldering iron (TS100 portable, 12V compatible)
- Solder (lead-free, 0.5mm)
- Flux pen
- Solder wick
- Tweezers (ESD-safe)
- Multimeter
- USB microscope (helpful for 0402)
- Hot air station (optional but helpful)
- Isopropyl alcohol 99%
- ESD mat/wrist strap

### Test Equipment

- USB-C Power Delivery tester
- Logic analyzer (Saleae clone)
- CAN bus analyzer
- NMEA 0183 simulator cable

---

## Pre-Departure Checklist

- [ ] All spares kit items inventoried
- [ ] Spare SD card imaged with latest OS
- [ ] Spare ATtiny85 pre-programmed with watchdog firmware
- [ ] Spare PCIe FPC cables tested
- [ ] Soldering equipment tested and working
- [ ] PDF copies of all schematics on tablet/laptop
- [ ] This document printed (waterproof)

---

## Estimated Spares Kit Cost

| Category | Cost |
|----------|------|
| Power components | $45 |
| Communication ICs | $40 |
| Sensors | $35 |
| Connectors | $50 |
| Passives | $20 |
| LEDs/misc | $15 |
| Batteries | $10 |
| Hardware | $20 |
| **Subtotal (components)** | **$235** |
| Complete backup HATs (optional) | $110 |
| Backup Pi + SD (optional) | $95 |
| **Grand Total (with backups)** | **$440** |

---

## Field Repair Procedures

### Replacing a Buck Converter

1. Power off completely, discharge caps
2. Remove HAT from Pi
3. Heat with hot air at 350°C until chip lifts
4. Clean pads with wick and flux
5. Apply fresh solder to pads
6. Place new chip, reflow with hot air
7. Check for shorts with multimeter
8. Test at bench before reinstalling

### Replacing M.2 Socket

1. This is difficult - the connector is delicate
2. Use hot air at 300°C, work slowly
3. Pre-tin new connector pads
4. Align carefully before reflowing
5. Test continuity on all pins

### Emergency Pi Replacement

1. Shut down gracefully if possible
2. Remove SD card from failed Pi
3. Insert SD card into spare Pi
4. Reconnect HATs to spare Pi
5. Boot and verify all services
6. If SD card suspect, boot from spare pre-imaged card

---

## DigiKey Order Tips

1. **Create a saved cart** with all spares - one-click reorder
2. **Order before departure** - shipping to marina is easy, to Fiji is not
3. **Order extras** of 0402 components - they're tiny and easy to lose
4. **Verify availability** - some parts have long lead times
5. **Consider Mouser/LCSC** as alternatives for some components

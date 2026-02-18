# Bill of Materials

## OpenHelm Marine HAT v0.1

### GPS Module
| Ref | Description | Mfg Part # | DigiKey | Mouser | Qty | Unit $ |
|-----|-------------|------------|---------|--------|-----|--------|
| U1 | GPS Module u-blox | MAX-M10S-00B | [15712906](https://www.digikey.com/en/products/detail/u-blox/MAX-M10S-00B/15712906) | - | 1 | $15.00 |
| J1 | SMA Edge Connector | 142-0701-801 | 712-142-0701-801 | - | 1 | $2.50 |

**Alternatives:**
- NEO-M9N: Older, cheaper (~$12), same pinout
- NEO-M8: Budget option (~$8), less accurate

### IMU (9-DOF)
| Ref | Description | Mfg Part # | DigiKey | Mouser | Qty | Unit $ |
|-----|-------------|------------|---------|--------|-----|--------|
| U2 | 9-DOF IMU | BNO085 | [9445940](https://www.digikey.com/en/products/detail/ceva-technologies-inc/BNO085/9445940) | 994-BNO085 | 1 | $13.05 |

**Alternatives:**
- ICM-20948: Cheaper (~$5), no sensor fusion, recommended by PyPilot
- BNO055: Similar features, older design (~$10)
- LSM9DS1: Budget option (~$4), requires calibration

### CAN Bus (NMEA 2000)
| Ref | Description | Mfg Part # | DigiKey | Mouser | Qty | Unit $ |
|-----|-------------|------------|---------|--------|-----|--------|
| U3 | CAN Controller | MCP2515-I/SO | [593001](https://www.digikey.com/en/products/detail/microchip-technology/MCP2515-I-SO/593001) | 579-MCP2515-I/SO | 1 | $2.24 |
| U4 | Isolated CAN Transceiver | ISO1050DUBR | [2094658](https://www.digikey.com/en/products/detail/texas-instruments/ISO1050DUBR/2094658) | 595-ISO1050DUBR | 1 | $6.85 |
| Y1 | Crystal 8MHz | ABM3-8.000MHZ | - | - | 1 | $0.50 |
| C1,C2 | Cap 22pF 0603 | - | - | - | 2 | $0.05 |

**Alternatives for ISO1050:**
- ADM3053: Analog Devices isolated CAN (~$7)
- TCAN1051: TI alternative, 8-SOIC (~$4, non-isolated)

### NMEA 0183 (RS-422) - 4 Ports
| Ref | Description | Mfg Part # | DigiKey | Mouser | Qty | Unit $ |
|-----|-------------|------------|---------|--------|-----|--------|
| U5-U8 | RS-422 Transceiver | MAX3088CSA+ | - | 700-MAX3088CSA | 4 | $3.50 |
| U9,U10 | Digital Isolator 2-ch | SI8621BC-B-ISR | [336-4774-1-ND](https://www.digikey.com/product-detail/en/silicon-labs/SI8621BC-B-ISR/336-4774-1-ND/8611005) | - | 2 | $3.50 |

**Alternatives for MAX3088:**
- MAX3490: Pin compatible, 3.3V logic (~$2)
- SN65HVD72: TI alternative (~$2)

### RTC
| Ref | Description | Mfg Part # | DigiKey | Mouser | Qty | Unit $ |
|-----|-------------|------------|---------|--------|-----|--------|
| U11 | RTC TCXO | DS3231SN# | [1197576](https://www.digikey.com/en/products/detail/analog-devices-inc-maxim-integrated/DS3231SN/1197576) | 700-DS3231SN# | 1 | $11.40 |
| BT1 | Battery Holder CR1220 | BAT-HLD-001 | - | - | 1 | $0.80 |

**Alternatives:**
- PCF8523: Much cheaper (~$1.50), less accurate
- DS3231M: MEMS version, similar price

### Protection
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| D1-D8 | TVS Array ESD | PESD5V0S2BT | - | 8 | $0.25 |

### Power Regulation
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| U12 | LDO 3.3V 600mA | AP2112K-3.3 | - | 1 | $0.50 |
| C3-C10 | Cap 100nF 0603 | - | - | 8 | $0.05 |
| C11,C12 | Cap 10uF 0805 | - | - | 2 | $0.15 |

### Connectors
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| J2 | 40-pin Header 2x20 | - | - | 1 | $1.50 |
| J3-J6 | Terminal Block 5-pos | - | - | 4 | $1.00 |
| J7 | DeviceNet Micro (N2K) | - | - | 1 | $5.00 |

### PCB
| Ref | Description | Vendor | Qty | Unit $ |
|-----|-------------|--------|-----|--------|
| PCB | 4-layer 80x56mm ENIG | JLCPCB | 5 | $3.00 |

### Marine HAT Total: ~$102 per board

---

## OpenHelm Power HAT v0.1

### Input Protection
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| Q1 | P-Ch MOSFET | Si4435DDY | - | 1 | $1.50 |
| D1 | TVS 33V | SMBJ33A | - | 1 | $0.50 |
| F1 | Polyfuse 5A | - | - | 1 | $0.80 |

### Buck Converter (10-30V to 5V 3A)
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| U1 | Buck Regulator 42V 3A | LM25576MH/NOPB | - | 1 | $6.50 |
| L1 | Inductor 47uH 4A | - | - | 1 | $2.00 |
| D2 | Schottky 3A 60V | SS36 | - | 1 | $0.40 |
| C1 | Input Cap 100uF 50V | - | - | 1 | $1.50 |
| C2,C3 | Output Cap 100uF 10V | - | - | 2 | $0.50 |

**Alternatives for LM25576:**
- TPS54302: Simpler, 28V max input, 3A (~$3)
- LM2596: Classic, less efficient (~$1)

### Safe Shutdown Controller
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| U2 | MCU ATtiny85 | ATTINY85-20SU | [735470](https://www.digikey.com/en/products/detail/microchip-technology/ATTINY85-20SU/735470) | 1 | $1.75 |
| SC1 | Supercapacitor 10F 5.5V | - | - | 1 | $8.00 |
| Q2 | Load Switch MOSFET | Si2301CDS | - | 1 | $0.50 |

### Power Monitoring
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| U3 | 3-Ch Power Monitor | INA3221AIRGVR | [3588826](https://www.digikey.com/en/products/detail/texas-instruments/INA3221AIRGVR/3588826) | 1 | $3.37 |
| R3-R5 | Shunt 10mOhm 1% | - | - | 3 | $0.30 |

### Load Switches (4x 5V outputs)
| Ref | Description | Mfg Part # | DigiKey | Qty | Unit $ |
|-----|-------------|------------|---------|-----|--------|
| U4-U7 | USB Power Switch | TPS2041BDBVR | [1219920](https://www.digikey.com/en/products/detail/texas-instruments/TPS2041BDBVR/1219920) | 4 | $1.20 |

### Power HAT Total: ~$50 per board

---

## Complete Node Costs

| Node | Components | Total |
|------|------------|-------|
| Navigation | Pi 5 8GB + Marine HAT + Power HAT + GPS Ant + SD + Enclosure | ~$332 |
| AI | Pi 5 8GB + Hailo-8L AI Kit + Power HAT + Cameras + SD + Enclosure | ~$335 |
| Network | Pi 5 4GB + Power HAT + WiFi Adapter + SD + Enclosure | ~$195 |
| Storage | Pi 5 4GB + Power HAT + NVMe HAT + 1TB SSD + SD + Enclosure | ~$255 |
| **4-Node Cluster** | | **~$1,117** |

Add sensors and installation: $200-500

**Complete System Estimate: $1,300 - $1,600**

---

## Sourcing Notes

### Primary Suppliers
- **DigiKey** - Main component source, US warehouse
- **Mouser** - Alternative, often better stock on passives
- **LCSC** - Cheaper for passives, ships from China (2-3 weeks)
- **JLCPCB** - PCB fabrication and assembly

### Ordering Tips
1. Order 10% extra passives (they're cheap)
2. Get tape cuts for SMD parts (easier handling)
3. JLCPCB can source and assemble common parts
4. Check stock before finalizing design - avoid obsolete parts

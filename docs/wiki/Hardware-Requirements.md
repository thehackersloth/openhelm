# Hardware Requirements

This guide covers the hardware you need to build an OpenHelm marine computing cluster. Whether you want the full 4-node setup or a minimal single-node system, you will find the specifications and shopping list here.

## Quick Summary

| Configuration | Nodes | Estimated Cost | Use Case |
|--------------|-------|----------------|----------|
| Full Cluster | 4 | $1,300 - $1,600 | Complete boat system |
| Essential | 2 | $600 - $800 | Navigation + Network |
| Minimal | 1 | $300 - $400 | Just navigation |

## Minimum Requirements Per Node

### All Nodes

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| Raspberry Pi | Pi 5, 4GB | Pi 5, 8GB | Pi 4 works but slower |
| MicroSD Card | 32GB A1 | 64GB A2 | Samsung EVO or SanDisk Extreme |
| Power | 5V 3A | 5V 5A | Use official Pi 5 PSU or OpenHelm Power HAT |
| Enclosure | Basic case | IP65 rated | Marine environment needs protection |

### Navigation Node

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| RAM | 8GB | 8GB | OpenCPN needs memory |
| GPS | USB GPS | OpenHelm Marine HAT | Built-in MAX-M10S |
| IMU | Optional | BNO085 or ICM-20948 | Required for PyPilot |
| NMEA | USB adapter | Marine HAT (4x RS-422) | Connect all instruments |
| CAN | Optional | Marine HAT (NMEA 2000) | Modern instruments |

### Network Node

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| RAM | 4GB | 4GB | Runs lightweight services |
| WiFi | Built-in | External adapter | Better range with external |
| Ethernet | Required | Gigabit | Connect to other nodes |
| WAN | Optional | USB WiFi/LTE | Marina WiFi, Starlink |

### Storage Node (NAS)

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| RAM | 4GB | 4GB | File serving is I/O bound |
| Storage | 256GB SSD | 1TB NVMe SSD | NVMe HAT required |
| Backup | Optional | Second drive | RAID or backup target |

### AI Node

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| RAM | 8GB | 8GB | AI models need memory |
| Accelerator | Required | Hailo-8L | 13 TOPS AI accelerator |
| Camera | 1x USB | 2x USB/CSI | Forward + aft views |
| Cooling | Active fan | Heatsink + fan | AI workloads run hot |

## Recommended Hardware

### Raspberry Pi 5

The Pi 5 is strongly recommended for all nodes. Key advantages over Pi 4:
- 2-3x faster CPU
- PCIe for NVMe storage
- Better power management
- Hardware video encode

**Where to Buy:**
- [Raspberry Pi Official](https://www.raspberrypi.com/products/raspberry-pi-5/)
- [Adafruit](https://www.adafruit.com/category/1072)
- [PiShop.us](https://www.pishop.us/product-category/raspberry-pi/raspberry-pi-boards/)
- [The Pi Hut](https://thepihut.com/) (UK)

### MicroSD Cards

A2-rated cards provide better random read/write performance:

| Brand | Model | Size | Price |
|-------|-------|------|-------|
| Samsung | EVO Plus | 64GB | ~$12 |
| Samsung | PRO Endurance | 64GB | ~$15 |
| SanDisk | Extreme | 64GB | ~$14 |
| SanDisk | MAX Endurance | 64GB | ~$18 |

**PRO Endurance** or **MAX Endurance** recommended for 24/7 operation.

### NVMe Storage (NAS Node)

| Brand | Model | Size | Price | Notes |
|-------|-------|------|-------|-------|
| Samsung | 970 EVO Plus | 1TB | ~$100 | Best performance |
| WD | Blue SN570 | 1TB | ~$80 | Good value |
| Crucial | P3 | 1TB | ~$70 | Budget option |

Requires NVMe HAT:
- [Pimoroni NVMe Base](https://shop.pimoroni.com/products/nvme-base) - $15
- [Geekworm X1001](https://geekworm.com/) - $20

### AI Accelerator

| Product | TOPS | Interface | Price | Notes |
|---------|------|-----------|-------|-------|
| Hailo-8L | 13 | M.2 | ~$75 | Best for Pi 5 |
| Coral USB | 4 | USB | ~$60 | Works on any Pi |
| Coral M.2 | 4 | M.2 | ~$35 | Requires adapter |

Hailo-8L recommended - 3x faster than Coral, official Pi support.

**Where to Buy:**
- [Raspberry Pi](https://www.raspberrypi.com/products/ai-kit/) (AI Kit bundle)
- [Mouser](https://www.mouser.com/c/?q=hailo)

### Cameras

| Type | Model | Resolution | Price | Notes |
|------|-------|------------|-------|-------|
| CSI | Pi Camera Module 3 | 12MP | ~$25 | Best quality |
| CSI | Pi Camera 3 Wide | 12MP | ~$35 | 120 degree FOV |
| USB | Logitech C920 | 1080p | ~$70 | Good low light |
| IP | Reolink E1 | 4MP | ~$40 | PoE option |

For object detection, wide-angle cameras recommended for better coverage.

## Commercial HAT Alternatives

If you prefer commercial products over building OpenHelm HATs, these work with OpenHelm software.

### PiCAN-M (Copperhill Technologies)

**Best for:** NMEA 2000 only setups

| Feature | Specification |
|---------|---------------|
| CAN Bus | 1x isolated NMEA 2000 |
| Connector | DeviceNet Micro |
| Isolation | 1500V galvanic |
| Price | ~$60 |

**Where to Buy:** [Copperhill Technologies](https://copperhilltech.com/pican-m-nmea-2000-can-bus-board-for-raspberry-pi/)

**Pros:**
- Plug-and-play NMEA 2000
- Well documented
- Reliable isolation

**Cons:**
- N2K only (no NMEA 0183)
- No GPS or IMU
- Single CAN bus

### MacArthur HAT (Open Source Marine)

**Best for:** Full marine integration

| Feature | Specification |
|---------|---------------|
| CAN Bus | 1x isolated NMEA 2000 |
| Serial | 2x RS-422 (NMEA 0183) |
| GPS | u-blox MAX-M10S |
| IMU | BNO085 9-DOF |
| RTC | DS3231 |
| Price | ~$150 |

**Where to Buy:** [Open Source Marine](https://www.opensourcemarine.com/)

**Pros:**
- Complete marine interface
- High-quality GPS/IMU
- Similar to OpenHelm Marine HAT

**Cons:**
- Higher price
- Only 2x NMEA 0183 ports

### Sailor HAT (Hat Labs)

**Best for:** Power management + basic NMEA

| Feature | Specification |
|---------|---------------|
| Input | 10-32V DC |
| Output | 5V 3A regulated |
| Shutdown | Safe power-off on loss |
| Serial | 1x RS-422 (NMEA 0183) |
| CAN | 1x NMEA 2000 |
| Price | ~$80 |

**Where to Buy:** [Hat Labs](https://hatlabs.fi/product/sailor-hat/)

**Pros:**
- Integrated power + marine I/O
- Wide input voltage
- Safe shutdown

**Cons:**
- Limited serial ports
- No GPS or IMU

### Comparison Table

| Feature | OpenHelm Marine | OpenHelm Power | PiCAN-M | MacArthur | Sailor HAT |
|---------|-----------------|----------------|---------|-----------|------------|
| NMEA 2000 | Yes | - | Yes | Yes | Yes |
| NMEA 0183 | 4 ports | - | - | 2 ports | 1 port |
| GPS | Yes | - | - | Yes | - |
| IMU | Yes | - | - | Yes | - |
| Power Mgmt | - | Yes | - | - | Yes |
| Price | ~$100 | ~$50 | ~$60 | ~$150 | ~$80 |

## What to Buy List

### Full 4-Node Cluster

#### Compute

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| Raspberry Pi 5 8GB | 2 | $80 | $160 |
| Raspberry Pi 5 4GB | 2 | $60 | $120 |
| MicroSD 64GB A2 | 4 | $12 | $48 |
| **Compute Subtotal** | | | **$328** |

#### Storage (NAS Node)

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| NVMe HAT | 1 | $15 | $15 |
| 1TB NVMe SSD | 1 | $80 | $80 |
| **Storage Subtotal** | | | **$95** |

#### AI Node

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| Hailo-8L AI Kit | 1 | $75 | $75 |
| Pi Camera 3 Wide | 2 | $35 | $70 |
| **AI Subtotal** | | | **$145** |

#### Marine Interface (Option A: OpenHelm HATs)

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| OpenHelm Marine HAT PCB + parts | 1 | $102 | $102 |
| OpenHelm Power HAT PCB + parts | 4 | $50 | $200 |
| GPS Antenna (active, SMA) | 1 | $15 | $15 |
| **Marine Subtotal (DIY)** | | | **$317** |

#### Marine Interface (Option B: Commercial HATs)

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| MacArthur HAT | 1 | $150 | $150 |
| Sailor HAT | 3 | $80 | $240 |
| GPS Antenna | 1 | $15 | $15 |
| **Marine Subtotal (Commercial)** | | | **$405** |

#### Network

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| Ethernet Cables (1m) | 4 | $5 | $20 |
| USB WiFi Adapter (optional) | 1 | $20 | $20 |
| **Network Subtotal** | | | **$40** |

#### Enclosures

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| IP65 Enclosure 200x120x75mm | 2 | $20 | $40 |
| IP65 Enclosure 150x100x70mm | 2 | $15 | $30 |
| Cable Glands | 10 | $1 | $10 |
| **Enclosure Subtotal** | | | **$80** |

#### Grand Total

| Configuration | Total |
|---------------|-------|
| **With DIY HATs** | **$1,005 - $1,100** |
| **With Commercial HATs** | **$1,093 - $1,200** |

Add $200-500 for sensors, cables, and installation materials.

### Essential 2-Node System

Navigation + Network nodes only:

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| Raspberry Pi 5 8GB | 1 | $80 | $80 |
| Raspberry Pi 5 4GB | 1 | $60 | $60 |
| MicroSD 64GB A2 | 2 | $12 | $24 |
| MacArthur HAT | 1 | $150 | $150 |
| Sailor HAT | 1 | $80 | $80 |
| GPS Antenna | 1 | $15 | $15 |
| Ethernet Cable | 1 | $5 | $5 |
| Enclosures + glands | 2 | $25 | $50 |
| **Essential Total** | | | **$464** |

### Minimal Single-Node System

Navigation only (good for testing):

| Item | Qty | Unit Price | Total |
|------|-----|------------|-------|
| Raspberry Pi 5 8GB | 1 | $80 | $80 |
| MicroSD 64GB A2 | 1 | $12 | $12 |
| MacArthur HAT | 1 | $150 | $150 |
| GPS Antenna | 1 | $15 | $15 |
| Official Pi 5 PSU | 1 | $12 | $12 |
| **Minimal Total** | | | **$269** |

## Supplier Links

### Raspberry Pi and Accessories

| Supplier | Location | Notes |
|----------|----------|-------|
| [Raspberry Pi](https://www.raspberrypi.com/products/) | UK/Global | Official store |
| [Adafruit](https://www.adafruit.com/) | USA | Great documentation |
| [SparkFun](https://www.sparkfun.com/) | USA | Good for sensors |
| [PiShop.us](https://www.pishop.us/) | USA | Pi specialist |
| [The Pi Hut](https://thepihut.com/) | UK | Large selection |
| [Pimoroni](https://shop.pimoroni.com/) | UK | Quality HATs |
| [BuyaPi.ca](https://www.buyapi.ca/) | Canada | Canadian option |

### Electronics Components

| Supplier | Location | Notes |
|----------|----------|-------|
| [DigiKey](https://www.digikey.com/) | USA | Primary source |
| [Mouser](https://www.mouser.com/) | USA | Good stock |
| [LCSC](https://www.lcsc.com/) | China | Cheapest passives |
| [Arrow](https://www.arrow.com/) | USA | Free shipping |
| [Farnell](https://www.farnell.com/) | UK/EU | European option |
| [RS Components](https://www.rs-online.com/) | UK/EU | Wide selection |

### PCB Fabrication

| Supplier | Location | Notes |
|----------|----------|-------|
| [JLCPCB](https://jlcpcb.com/) | China | Cheapest, assembly available |
| [PCBWay](https://www.pcbway.com/) | China | Good quality |
| [OSH Park](https://oshpark.com/) | USA | Made in USA, purple boards |
| [Aisler](https://aisler.net/) | Germany | EU-based |

### Marine HATs

| Supplier | Product | Link |
|----------|---------|------|
| Copperhill Tech | PiCAN-M | [copperhilltech.com](https://copperhilltech.com/pican-m-nmea-2000-can-bus-board-for-raspberry-pi/) |
| Open Source Marine | MacArthur HAT | [opensourcemarine.com](https://www.opensourcemarine.com/) |
| Hat Labs | Sailor HAT | [hatlabs.fi](https://hatlabs.fi/product/sailor-hat/) |

### Marine Connectors and Cables

| Supplier | Location | Notes |
|----------|----------|-------|
| [Ancor Marine](https://www.ancorproducts.com/) | USA | Marine-grade wire |
| [Blue Sea Systems](https://www.bluesea.com/) | USA | Fuses, breakers |
| [Maretron](https://www.maretron.com/) | USA | NMEA 2000 cables |
| [Actisense](https://actisense.com/) | UK | N2K connectors |

## Tips for Purchasing

1. **Buy Raspberry Pis from authorized resellers** - Avoid counterfeit boards
2. **Order 10% extra passive components** - They are cheap and you will lose some
3. **Get A2-rated SD cards** - A1 cards cause performance issues
4. **Consider endurance-rated SD cards** - Standard cards fail faster in 24/7 use
5. **Use marine-grade wire** - Tinned copper resists corrosion
6. **Buy connectors in bulk** - Much cheaper per unit
7. **Check shipping times from China** - JLCPCB/LCSC can take 2-3 weeks

## Next Steps

- [Getting Started](Getting-Started.md) - Set up your first system
- [Bill of Materials](BOM.md) - Detailed component lists for DIY HATs
- [Marine HAT Build Guide](../hardware-guides/Marine-HAT-Build.md) - Build instructions
- [Power HAT Build Guide](../hardware-guides/Power-HAT-Build.md) - Power management

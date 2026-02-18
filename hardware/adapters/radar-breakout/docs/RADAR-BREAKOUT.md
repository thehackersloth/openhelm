# OpenHelm Universal Radar Breakout Adapter

## Overview

Breakout adapters to connect existing radar scanners to OpenHelm. Supports all major manufacturers' proprietary multi-pin connectors.

**Your existing scanner + our adapter + OpenHelm = Full radar capability**

**Cost:** ~$45 per adapter type

---

## Supported Radars

| Manufacturer | Connector | Interface Type |
|--------------|-----------|----------------|
| Furuno | 7/10/15-pin | Analog video or Ethernet |
| Garmin | 6/10/12-pin | Ethernet |
| Raymarine | 8/10-pin Raynet | Analog or Ethernet |
| Navico (Simrad/Lowrance/B&G) | 5/7/9-pin | Ethernet |
| JRC | 10-pin | Analog video |
| Koden | 12-pin | Analog video |

---

## Furuno Pinouts

### Furuno 10-pin (1623, 1715, 1833, 1835)

```
         ┌─────────────────┐
         │    FURUNO       │
         │    10-PIN       │
         │                 │
    ┌────┴────┐       ┌────┴────┐
    │ 1  2  3 │       │ 6  7  8 │
    │ 4  5    │       │ 9  10   │
    └─────────┘       └─────────┘
```

| Pin | Signal | Color | Connect To |
|-----|--------|-------|------------|
| 1 | +24V Power | Red | Power supply +24V |
| 2 | GND | Black | Power supply GND |
| 3 | Video Out | White | BNC to HAT (Video In) |
| 4 | Video GND | Shield | BNC shield |
| 5 | Trigger | Yellow | BNC to HAT (Trigger In) |
| 6 | Trigger GND | Shield | BNC shield |
| 7 | Serial TX | Green | Optional: control |
| 8 | Serial RX | Blue | Optional: control |
| 9 | Bearing Pulse | Orange | BNC to HAT (Heading) |
| 10 | Shield | Chassis | Enclosure ground |

**Power Requirements:** 24V DC, 2-4A depending on model

---

### Furuno 15-pin (DRS2D, DRS4D, DRS6A older analog)

```
    ┌─────────────────────────────┐
    │      FURUNO 15-PIN          │
    │                             │
    │  1  2  3  4  5  6  7  8     │
    │     9  10 11 12 13 14 15    │
    └─────────────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +24V | Power supply |
| 2 | +24V | Power supply (parallel) |
| 3 | GND | Power GND |
| 4 | GND | Power GND (parallel) |
| 5 | Video | BNC Video In |
| 6 | Video GND | BNC Shield |
| 7 | Trigger | BNC Trigger In |
| 8 | Heading | BNC Heading In |
| 9 | RS-422 TX+ | Serial control (optional) |
| 10 | RS-422 TX- | Serial control |
| 11 | RS-422 RX+ | Serial control |
| 12 | RS-422 RX- | Serial control |
| 13 | Ethernet TX+ | RJ45 pin 1 (if Ethernet model) |
| 14 | Ethernet TX- | RJ45 pin 2 |
| 15 | Ethernet RX+/- | RJ45 pin 3,6 |

---

### Furuno DRS Ethernet (DRS4D-NXT, DRS6A-NXT, DRS12A, DRS25A)

**These models use standard Ethernet!**

```
Scanner ──► Furuno Ethernet Cable ──► RJ45 ──► Pi/HAT directly
```

Just need power:
| Pin | Signal |
|-----|--------|
| 1-2 | +24V |
| 3-4 | GND |
| 5-8 | Ethernet (standard) |

---

## Garmin Pinouts

### Garmin 12-pin (GMR 18, GMR 24, older)

```
    ┌─────────────────────────────┐
    │      GARMIN 12-PIN          │
    │                             │
    │  1  2  3  4  5  6           │
    │  7  8  9  10 11 12          │
    └─────────────────────────────┘
```

| Pin | Signal | Wire Color | Connect To |
|-----|--------|------------|------------|
| 1 | +12V Power | Red | 12V supply |
| 2 | GND | Black | GND |
| 3 | Ethernet TX+ | White/Orange | RJ45 pin 1 |
| 4 | Ethernet TX- | Orange | RJ45 pin 2 |
| 5 | Ethernet RX+ | White/Green | RJ45 pin 3 |
| 6 | Ethernet RX- | Green | RJ45 pin 6 |
| 7 | Reserved | - | NC |
| 8 | Reserved | - | NC |
| 9 | NMEA Out | Blue | Optional: RS-422 |
| 10 | NMEA In | White | Optional: RS-422 |
| 11 | Power Sense | Yellow | Connect to pin 1 |
| 12 | Shield | Drain | Chassis GND |

---

### Garmin 10-pin (xHD, xHD2)

```
    ┌─────────────────────┐
    │   GARMIN 10-PIN     │
    │                     │
    │  1  2  3  4  5      │
    │  6  7  8  9  10     │
    └─────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +12V | Power |
| 2 | +12V | Power (parallel) |
| 3 | GND | Ground |
| 4 | GND | Ground (parallel) |
| 5 | Ethernet TX+ | RJ45 |
| 6 | Ethernet TX- | RJ45 |
| 7 | Ethernet RX+ | RJ45 |
| 8 | Ethernet RX- | RJ45 |
| 9 | Reserved | NC |
| 10 | Shield | Chassis |

---

### Garmin Fantom (18, 24, 54, 124, 254)

Fantom uses **separate power and Ethernet cables**:

**Power Cable (6-pin):**
| Pin | Signal |
|-----|--------|
| 1-2 | +12V |
| 3-4 | GND |
| 5-6 | Reserved |

**Data:** Standard RJ45 Ethernet

---

## Raymarine Pinouts

### Raymarine Raynet (Quantum, Magnum)

```
    ┌─────────────────────┐
    │   RAYNET 10-PIN     │
    │                     │
    │  1  2  3  4  5      │
    │  6  7  8  9  10     │
    └─────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +12V | Power |
| 2 | +12V | Power (parallel) |
| 3 | GND | Ground |
| 4 | GND | Ground (parallel) |
| 5 | Ethernet TX+ | RJ45 pin 1 |
| 6 | Ethernet TX- | RJ45 pin 2 |
| 7 | Ethernet RX+ | RJ45 pin 3 |
| 8 | Ethernet RX- | RJ45 pin 6 |
| 9 | Reserved | NC |
| 10 | Shield | Chassis |

---

### Raymarine 8-pin Analog (Pathfinder, RL70, RL80)

```
    ┌─────────────────┐
    │  RAYMARINE 8-PIN │
    │                  │
    │  1  2  3  4      │
    │  5  6  7  8      │
    └──────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +12V | Power supply |
| 2 | GND | Ground |
| 3 | Video Out | BNC Video In |
| 4 | Video GND | BNC Shield |
| 5 | Trigger | BNC Trigger In |
| 6 | Heading | BNC Heading In |
| 7 | Serial TX | Optional |
| 8 | Serial RX | Optional |

---

## Navico Pinouts (Simrad, Lowrance, B&G)

### Navico 7-pin (BR24, 3G, 4G Broadband)

```
    ┌─────────────────┐
    │   NAVICO 7-PIN   │
    │                  │
    │  1  2  3  4      │
    │  5  6  7         │
    └──────────────────┘
```

| Pin | Signal | Color | Connect To |
|-----|--------|-------|------------|
| 1 | +12V | Red | Power |
| 2 | +12V | Red/White | Power (parallel) |
| 3 | GND | Black | Ground |
| 4 | GND | Black/White | Ground (parallel) |
| 5 | Ethernet+ | Blue pair | RJ45 |
| 6 | Ethernet- | Orange pair | RJ45 |
| 7 | Shield | Drain | Chassis |

---

### Navico 9-pin (Halo 20, 20+, 24, 3, 4, 6)

```
    ┌─────────────────────┐
    │    NAVICO 9-PIN     │
    │                     │
    │  1  2  3  4  5      │
    │  6  7  8  9         │
    └─────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +24V | Power (Halo needs 24V!) |
| 2 | +24V | Power (parallel) |
| 3 | GND | Ground |
| 4 | GND | Ground (parallel) |
| 5 | Ethernet TX+ | RJ45 pin 1 |
| 6 | Ethernet TX- | RJ45 pin 2 |
| 7 | Ethernet RX+ | RJ45 pin 3 |
| 8 | Ethernet RX- | RJ45 pin 6 |
| 9 | Shield | Chassis |

**Note: Halo requires 24V!** Use boost converter if only 12V available.

---

### Navico Yellow Ethernet (NSO, NSS evo2/evo3)

Standard weatherproof RJ45 - direct connection to Pi.

---

## JRC Pinouts

### JRC 10-pin (JMA-1030, JMA-1032, JMA-1034)

```
    ┌─────────────────────┐
    │     JRC 10-PIN      │
    │                     │
    │  1  2  3  4  5      │
    │  6  7  8  9  10     │
    └─────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +24V | Power supply |
| 2 | GND | Ground |
| 3 | Video | BNC Video In |
| 4 | Video GND | BNC Shield |
| 5 | Trigger | BNC Trigger In |
| 6 | Heading | BNC Heading In |
| 7 | Serial TX | Optional |
| 8 | Serial RX | Optional |
| 9 | Reserved | NC |
| 10 | Shield | Chassis |

---

## Koden Pinouts

### Koden 12-pin (MD-3420, MD-3620, MD-3820)

```
    ┌─────────────────────────┐
    │     KODEN 12-PIN        │
    │                         │
    │  1  2  3  4  5  6       │
    │  7  8  9  10 11 12      │
    └─────────────────────────┘
```

| Pin | Signal | Connect To |
|-----|--------|------------|
| 1 | +24V | Power supply |
| 2 | +24V | Power (parallel) |
| 3 | GND | Ground |
| 4 | GND | Ground (parallel) |
| 5 | Video | BNC Video In |
| 6 | Video GND | BNC Shield |
| 7 | Trigger | BNC Trigger In |
| 8 | Heading | BNC Heading In |
| 9 | Serial TX | Optional |
| 10 | Serial RX | Optional |
| 11 | Reserved | NC |
| 12 | Shield | Chassis |

---

## Breakout Wiring Diagram

### Analog Radar (Video Output)

```
                    ┌─────────────────────────────────────────────┐
                    │         RADAR BREAKOUT ADAPTER               │
                    │                                              │
  Radar Scanner     │    ┌───────────────────────────────────┐    │
  Multi-pin ────────┼───►│  Pin 1,2 ──► Fuse ──► +24V out    │    │
  Connector         │    │  Pin 3,4 ──► GND out               │    │
                    │    │                                    │    │
                    │    │  Pin 5 (Video) ──► Buffer ──►──────┼────┼──► BNC Video
                    │    │  Pin 6 (Vid GND) ──►───────────────┼────┼──► BNC Shield
                    │    │                                    │    │
                    │    │  Pin 7 (Trigger) ──► Schmitt ──►───┼────┼──► BNC Trigger
                    │    │                                    │    │
                    │    │  Pin 8 (Heading) ──► Schmitt ──►───┼────┼──► BNC Heading
                    │    │                                    │    │
                    │    │  Pin 9,10 (Serial) ──►─────────────┼────┼──► DB9 (optional)
                    │    │                                    │    │
                    │    └───────────────────────────────────┘    │
                    │                                              │
                    │    ┌───────────────────────────────────┐    │
                    │    │  12V input ──► Boost ──► 24V out  │    │  (if 12V boat)
                    │    └───────────────────────────────────┘    │
                    │                                              │
                    └──────────────────────────────────────────────┘
                                          │
                                          │ BNC cables
                                          ▼
                    ┌──────────────────────────────────────────────┐
                    │           RADAR INTERFACE HAT                 │
                    │                                               │
                    │   Video In ◄───                               │
                    │   Trigger In ◄───                             │
                    │   Heading In ◄───                             │
                    │                                               │
                    └───────────────────────────────────────────────┘
```

### Ethernet Radar

```
                    ┌─────────────────────────────────────────────┐
                    │         RADAR BREAKOUT ADAPTER               │
                    │                                              │
  Radar Scanner     │    ┌───────────────────────────────────┐    │
  Multi-pin ────────┼───►│  Pin 1,2 ──► Fuse ──► +12/24V     │    │
  Connector         │    │  Pin 3,4 ──► GND                   │    │
                    │    │                                    │    │
                    │    │  Pin 5-8 (Ethernet) ──► Magnetics ─┼────┼──► RJ45
                    │    │                                    │    │
                    │    └───────────────────────────────────┘    │
                    │                                              │
                    └──────────────────────────────────────────────┘
                                          │
                                          │ Ethernet
                                          ▼
                    ┌──────────────────────────────────────────────┐
                    │           RASPBERRY PI / HAT                  │
                    │                                               │
                    │   Ethernet ◄───                               │
                    │                                               │
                    └───────────────────────────────────────────────┘
```

---

## Power Requirements

| Manufacturer | Model | Voltage | Current |
|--------------|-------|---------|---------|
| Furuno | 1623/1715 | 24V | 2A |
| Furuno | 1833/1835 | 24V | 3A |
| Furuno | DRS4D | 24V | 2.5A |
| Garmin | GMR 18 | 12V | 2A |
| Garmin | GMR 24 xHD | 12V | 3A |
| Garmin | Fantom 18 | 12V | 2A |
| Raymarine | Quantum | 12V | 1.5A |
| Navico | BR24/3G | 12V | 1.5A |
| Navico | 4G | 12V | 2A |
| Navico | Halo | **24V** | 2A |
| JRC | JMA-1030 | 24V | 2.5A |
| Koden | MD-3420 | 24V | 2A |

**Note:** If your boat is 12V and radar needs 24V, use the boost converter on the breakout board.

---

## Assembly

1. **Identify your radar model** and connector type
2. **Get matching connector** (see BOM for sources)
3. **Build breakout board** or use terminal blocks
4. **Wire according to pinout** for your specific model
5. **Connect power** (12V or 24V as required)
6. **Connect signals** to Radar Interface HAT
7. **Test with radar powered on**

---

## Connector Sources

| Connector | Source |
|-----------|--------|
| Furuno originals | Furuno dealer, eBay |
| Garmin originals | Garmin, West Marine |
| Raymarine Raynet | Raymarine dealer |
| Navico | Simrad/Lowrance dealer |
| Generic circular | Amphenol, TE Connectivity |

Many connectors can be salvaged from dead display units on eBay.

---

## Troubleshooting

### No Video

- Check video cable continuity
- Verify 75Ω termination
- Confirm scanner power on
- Check for video at BNC with oscilloscope

### No Trigger/Sync

- Verify trigger pulse present (scope)
- Check Schmitt trigger supply
- Confirm correct pin assignment

### Ethernet Not Working

- Verify cable pinout (T568B)
- Check magnetics wiring
- Confirm scanner IP address
- Try direct connect first

---

## License

**CERN-OHL-S-2.0**

---

*"Your old scanner, your new display."*

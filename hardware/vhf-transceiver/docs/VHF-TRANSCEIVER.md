# OpenHelm DIY Marine VHF Transceiver

## Overview

A complete open-source marine VHF transceiver designed as a **backup radio** for emergency or secondary use. Features 25W output, DSC Class D capability, and full NMEA integration.

**Cost:** ~$185

**This is a BACKUP radio - not a replacement for a type-approved primary VHF!**

## Features

- **25W / 1W** selectable transmit power
- **All International + USA channels** (1-88)
- **DSC Class D** with GPS integration
- **Dual Watch** (monitor Ch 16 + working channel)
- **NMEA 0183/2000** position and DSC output
- **Weather channels** (WX1-WX7)
- **Scan** with priority channel
- **External mic/speaker** connections

---

## Why Build Your Own?

1. **Backup radio** - Your primary radio dies mid-ocean
2. **Learning** - Understand how marine radio works
3. **Customization** - Integrate tightly with OpenHelm
4. **Repairability** - Every part has a DigiKey number
5. **Cost** - ~$185 vs $300+ for commercial DSC radio

**Important:** This radio is not type-approved. Use as backup only. Your primary radio should be a commercial type-approved unit.

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Frequency Range | 156.025 - 162.025 MHz |
| Channel Spacing | 25 kHz |
| TX Power | 25W / 1W |
| Modulation | FM, 16K0F3E |
| Sensitivity | -120 dBm (12dB SINAD) |
| Audio Output | 2W into 8Ω |
| Current Draw | 7A TX, 0.3A RX |
| Supply Voltage | 12-16V DC |
| DSC | Class D, ITU-R M.493 |

---

## Block Diagram

```
                                    ┌─────────────────┐
Antenna ─────┬──────────────────────│ TX/RX Switch    │
             │                      │ (PE4259)        │
             │                      └────────┬────────┘
             │                               │
             │  ┌────────────────────────────┼────────────────────────┐
             │  │                            │                         │
             │  │    TRANSMIT PATH           │    RECEIVE PATH        │
             │  │                            │                         │
             │  │  ┌─────────┐  ┌─────────┐  │  ┌─────────┐  ┌──────┐ │
             │  │  │ 25W PA  │◄─│ Driver  │  │  │ SAW     │─►│ LNA  │ │
             │  │  │MRF9120  │  │ RF2126  │  │  │ Filter  │  │BGA622│ │
             │  │  └────┬────┘  └────┬────┘  │  └────┬────┘  └──┬───┘ │
             │  │       │            │       │       │          │     │
             │  │  ┌────┴────────────┴───────┴───────┴──────────┴──┐  │
             │  │  │                                                │  │
             │  │  │            ADF7021 TRANSCEIVER                 │  │
             │  │  │                                                │  │
             │  │  │  - Synthesizer (156-162 MHz)                   │  │
             │  │  │  - FM Modulator/Demodulator                    │  │
             │  │  │  - RSSI output                                 │  │
             │  │  │                                                │  │
             │  │  └─────────────────────┬──────────────────────────┘  │
             │  │                        │                             │
             │  └────────────────────────┼─────────────────────────────┘
             │                           │
             │            ┌──────────────┴──────────────┐
             │            │                             │
             │   ┌────────┴────────┐          ┌────────┴────────┐
             │   │  Audio Codec    │          │   STM32G474     │
             │   │  WM8731         │◄────────►│   Controller    │
             │   └────────┬────────┘          └────────┬────────┘
             │            │                            │
             │   ┌────────┴────────┐          ┌────────┴────────┐
             │   │ Mic  │ Speaker  │          │ GPS  │ Display  │
             │   └──────┴──────────┘          └──────┴──────────┘
             │
             └─►[VSWR / Power Meter]
```

---

## Channel Assignment

### International Channels (Simplex)

| Channel | Frequency | Use |
|---------|-----------|-----|
| 6 | 156.300 | Intership Safety |
| 8 | 156.400 | Commercial |
| 9 | 156.450 | Boater Calling |
| 13 | 156.650 | Bridge-to-Bridge (1W) |
| 16 | 156.800 | **Distress/Safety/Calling** |
| 70 | 156.525 | **DSC Only** |

### Recreational Channels

| Channel | Frequency | Use |
|---------|-----------|-----|
| 68 | 156.425 | Marina/Yacht Club |
| 69 | 156.475 | Non-commercial |
| 71 | 156.575 | Non-commercial |
| 72 | 156.625 | Non-commercial |

### Coast Guard / Safety

| Channel | Frequency | Use |
|---------|-----------|-----|
| 22A | 157.100 | USCG Liaison |
| 21A | 157.050 | USCG |
| 83A | 157.175 | USCG |

---

## DSC (Digital Selective Calling)

### What is DSC?

DSC is a digital signaling system that:
- Sends distress alerts with position to Coast Guard
- Calls specific vessels by MMSI
- Automatically switches radios to working channel

### DSC Classes

| Class | Use |
|-------|-----|
| A | SOLAS ships (commercial) |
| B | Non-SOLAS ships |
| D | **Recreational** (this radio) |
| E | Inland waterways |

### Distress Alert

When you press the red DISTRESS button:
1. Radio switches to Channel 70
2. Sends DSC distress frame with:
   - Your MMSI
   - GPS position (if available)
   - Nature of distress
   - Time
3. Switches to Channel 16 for voice
4. Repeats every 3.5-4.5 minutes

**ONLY USE IN ACTUAL EMERGENCY!**

---

## MMSI Registration

Before using DSC, you **must** register for an MMSI:

**USA:**
- Recreational: https://www.boatus.com/mmsi
- Commercial: FCC Ship Station License

**Other countries:**
- Contact your maritime authority

Your MMSI is programmed into the radio's firmware.

---

## NMEA Integration

### Input (from OpenHelm)

| Sentence | Data |
|----------|------|
| $GPGGA | GPS position for DSC |
| $GPRMC | Position + time |
| $GPVTG | Course/speed |

### Output (to OpenHelm)

| Sentence | Data |
|----------|------|
| $CDDSC | Received DSC messages |
| $CDDSE | DSC expansion sentence |
| $CDTLL | Target lat/lon from DSC |

---

## Assembly Notes

### Critical Steps

1. **PA Heatsink** - The MRF9120 needs proper heatsinking. Use thermal compound. Without heatsink, max TX time is ~10 seconds.

2. **RF Shielding** - Use the shield cans. Without them, RX sensitivity will be poor due to local oscillator leakage.

3. **Antenna Connection** - NEVER transmit without antenna! PA will be destroyed.

4. **SWR Check** - Before full power TX, verify SWR < 2:1

5. **Power Supply** - Use heavy wiring. PA draws 7A at 25W output.

### Alignment

1. **Frequency calibration** - Adjust TCXO trimmer for exactly 156.800 MHz on Ch 16
2. **TX power** - Adjust PA bias for 25W output
3. **Deviation** - Set for ±5 kHz FM deviation
4. **Squelch** - Calibrate squelch threshold

---

## Parts Sources

| Part | Source | Notes |
|------|--------|-------|
| ADF7021 | DigiKey | Main transceiver |
| MRF9120 | DigiKey/Mouser | 25W PA |
| TCXO | DigiKey | 0.5ppm for frequency stability |
| SAW Filter | DigiKey | Critical for selectivity |
| RF2126 | DigiKey | Driver stage |
| STM32G474 | DigiKey | Main controller |
| MAX-M10S | DigiKey | GPS module |

See `bom/vhf-transceiver-bom.csv` for complete parts list.

---

## Firmware

The firmware handles:
- Channel/frequency synthesis
- DSC encoding/decoding
- NMEA parsing and output
- Audio processing
- Display and UI

Build with STM32CubeIDE or PlatformIO.

---

## Safety Warnings

1. **FCC License Required** - You need a Ship Station License to transmit on marine VHF (even with a DIY radio)

2. **Distress Alerts** - False distress alerts are **illegal** and can result in prosecution and fines

3. **RF Exposure** - 25W is significant. Keep antenna away from people during TX

4. **Primary Radio** - This is a BACKUP. Carry a type-approved radio as your primary

5. **PA Protection** - Always connect antenna before transmitting

---

## Troubleshooting

### No TX Power
- Check antenna connection
- Verify PA supply voltage (should be ~13.8V under load)
- Check PA bias

### Poor RX Sensitivity
- Check SAW filter orientation
- Verify LNA bias
- Check shielding

### DSC Not Working
- Verify MMSI is programmed
- Check GPS lock (DSC needs position)
- Verify Channel 70 frequency is exact

### Frequency Drift
- Check TCXO supply voltage
- Verify crystal load capacitors
- Let radio warm up for 5 minutes

---

## Legal Notice

This design is provided for educational purposes. Building and operating a marine VHF radio may require licensing in your jurisdiction. The user is responsible for compliance with all applicable regulations.

**CERN-OHL-S-2.0 License** - You can build and modify this design, but must share improvements under the same license.

---

*"The radio you built yourself is the one you can fix yourself."*

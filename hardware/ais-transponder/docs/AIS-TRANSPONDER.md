# OpenHelm AIS Transponder/Receiver

## Overview

Open-source AIS receiver with optional Class B transmit capability. Uses RTL-SDR for receive and Si4463 for transmit.

**Cost:**
- Receive-only: ~$85
- With transmit: ~$145

**Features:**
- Dual-channel AIS reception (161.975 MHz / 162.025 MHz)
- Optional Class B transmit (with proper licensing)
- GPS module for position and timing
- Raspberry Pi HAT form factor
- NMEA output for Signal K integration

---

## Legal Notice

**AIS transmission requires proper licensing!**

- In the US: FCC Ship Station License required
- Must have valid MMSI number assigned
- Transmit power limited by regulations
- Some countries prohibit DIY AIS transmitters

**This design is provided for educational purposes. The receive-only version is legal to operate in most jurisdictions.**

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │           AIS Transponder HAT           │
                    ├─────────────────────────────────────────┤
   VHF Antenna      │                                         │
       │            │  ┌─────────┐      ┌─────────────────┐  │
       ▼            │  │ SAW     │      │    STM32G071    │  │
   ┌───────┐        │  │ Filter  │      │    MCU          │  │
   │       │        │  │ 162MHz  │──────│    - AIS decode │  │
   │ RTL-  │◄───────│  └─────────┘      │    - NMEA out   │  │
   │ SDR   │        │                    │    - I2C slave  │  │
   │       │        │                    └────────┬────────┘  │
   └───┬───┘        │                             │           │
       │            │  ┌─────────┐                │           │
       │  USB       │  │ Si4463  │────────────────┘           │
       │            │  │ TX      │  (optional)                │
       └────────────│  └────┬────┘                            │
                    │       │                                  │
                    │       ▼                                  │
                    │  ┌─────────┐                            │
                    │  │ PA +    │───────► VHF Antenna        │
                    │  │ Filter  │                            │
                    │  └─────────┘                            │
                    │                                          │
                    │  ┌─────────────┐                        │
   GPS Antenna      │  │ MAX-M10S    │                        │
       │            │  │ GPS Module  │────► 1PPS timing       │
       ▼            │  └─────────────┘                        │
   ┌─────────┐      │                                         │
   │ Ceramic │◄─────│                                         │
   │ Antenna │      │         40-pin GPIO Header              │
   └─────────┘      │              ▼ ▼ ▼                      │
                    └──────────────┬─┬─┬──────────────────────┘
                                   │ │ │
                         ┌─────────┴─┴─┴─────────┐
                         │    Raspberry Pi 5     │
                         └───────────────────────┘
```

---

## Hardware Components

### Receive Path

| Component | Function |
|-----------|----------|
| RTL-SDR V3 | Software-defined radio receiver |
| SAW Filter | 162 MHz bandpass for AIS selectivity |
| SMA Connector | External VHF antenna connection |

The RTL-SDR handles both AIS channels simultaneously by tuning to 162.0 MHz (center) with 1.6 MSPS sampling rate.

### Transmit Path (Optional)

| Component | Function |
|-----------|----------|
| Si4463 | ISM band transceiver IC |
| TCXO 30MHz | High-stability clock (0.5 ppm) |
| RF5110G | 2W power amplifier |
| Low-pass Filter | Harmonic suppression |
| TR Switch | TX/RX antenna switching |

### GPS Module

The u-blox MAX-M10S provides:
- Position for Class B static data
- 1PPS timing for TDMA slot synchronization
- UTC time for message timestamps

---

## Assembly

### Required Tools

- Soldering iron with fine tip
- Hot air station (for Si4463 QFN package)
- USB microscope
- Multimeter
- RTL-SDR V3 module (plug-in, no soldering)

### Assembly Order

1. **MCU and power section first**
   - Solder STM32G071
   - Install LM2596 module and AMS1117-3.3
   - Verify 3.3V rail

2. **GPS module**
   - Solder MAX-M10S
   - Install ceramic antenna
   - Test GPS lock

3. **Receive section**
   - Install SAW filter
   - Solder SMA connectors
   - Connect RTL-SDR via USB

4. **Transmit section (optional)**
   - Solder Si4463 carefully (QFN package)
   - Install TCXO
   - Install PA and matching network
   - **DO NOT transmit without proper load/antenna**

5. **GPIO header**
   - Solder 40-pin header
   - Apply conformal coating to entire board

---

## Software Setup

### RTL-SDR Installation

```bash
# Install RTL-SDR driver
sudo apt install rtl-sdr librtlsdr-dev

# Blacklist kernel driver
echo "blacklist dvb_usb_rtl28xxu" | sudo tee /etc/modprobe.d/blacklist-rtl.conf
sudo modprobe -r dvb_usb_rtl28xxu

# Test RTL-SDR
rtl_test -t
```

### AIS Decoder

Use the included `ais_decoder.c` or install rtl-ais:

```bash
# Option 1: Use our decoder
cd /home/dtrainum/openhelm/hardware/ais-transponder/firmware
gcc -O3 -o ais_decoder ais_decoder.c -lrtlsdr -lpthread -lm
sudo mv ais_decoder /usr/local/bin/

# Option 2: Use rtl-ais
git clone https://github.com/dgiardini/rtl-ais.git
cd rtl-ais
make
sudo make install
```

### Systemd Service

```ini
# /etc/systemd/system/openhelm-ais.service
[Unit]
Description=OpenHelm AIS Decoder
After=network.target

[Service]
Type=simple
ExecStart=/usr/local/bin/ais_decoder
StandardOutput=append:/var/log/ais.nmea
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable openhelm-ais
sudo systemctl start openhelm-ais
```

### Signal K Integration

Configure Signal K to read from the NMEA output:

```json
{
  "type": "providers/nmea0183",
  "options": {
    "type": "tcp",
    "host": "localhost",
    "port": 10110
  }
}
```

Or pipe directly:

```bash
ais_decoder | socat - UDP-DATAGRAM:127.0.0.1:10110
```

---

## Antenna Selection

### Receive-Only

Any VHF marine antenna works:
- Shakespeare 5215 (8dB gain, masthead)
- Shakespeare 5104 (3dB, easy install)
- Morad MD220 (professional grade)

### With Transmit

Use a proper AIS antenna with:
- VSWR < 2:1 at 162 MHz
- Proper grounding for TX
- Separation from VHF radio antenna (3+ feet)

**Never transmit without an antenna or proper 50Ω load!**

---

## NMEA Output Format

The decoder outputs standard AIVDM sentences:

```
!AIVDM,1,1,,A,13aKut0P00PCL00000000@000000,0*26
!AIVDM,1,1,,B,ENkb9J@P00PD4P0000000000000000,0*5F
```

Supported message types:
- Type 1, 2, 3: Position reports
- Type 5: Static and voyage data
- Type 18: Standard Class B position
- Type 19: Extended Class B position
- Type 21: Aid to navigation
- Type 24: Class B static data

---

## Transmit Configuration (Class B)

**Only configure transmit if legally licensed!**

### MMSI Programming

```bash
# Write MMSI to EEPROM
i2cset -y 1 0x50 0x00 <mmsi_byte_0>
i2cset -y 1 0x50 0x01 <mmsi_byte_1>
...
```

### Power Calibration

1. Connect RF power meter and 50Ω load
2. Set TX power register to minimum
3. Gradually increase while measuring output
4. Stop at 2W (Class B limit)
5. Store calibration value

---

## Troubleshooting

### No AIS Messages

1. Check antenna connection
2. Verify RTL-SDR detected: `rtl_test -t`
3. Check frequency: should be 162.0 MHz center
4. Test in high-traffic area first
5. Check SAW filter orientation (dot = pin 1)

### GPS Not Locking

1. Verify antenna connection
2. Move to outdoor area with sky view
3. Check 3.3V supply to GPS module
4. Monitor NMEA output: `cat /dev/ttyAMA0`

### High CPU Usage

1. Reduce sample rate (try 1.28 MSPS)
2. Increase decimation
3. Use C decoder instead of Python
4. Ensure Pi is not thermal throttling

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Receive Frequencies | 161.975 MHz, 162.025 MHz |
| Receive Sensitivity | -110 dBm typical |
| Transmit Frequency | 161.975/162.025 MHz (Class B) |
| Transmit Power | 2W maximum |
| Power Input | 5V via GPIO (from Pi) |
| Current Draw | 150mA RX, 800mA TX |
| Operating Temp | -20°C to +55°C |
| Dimensions | 65 x 56 x 15 mm (HAT form factor) |

---

## DigiKey Part Numbers

See `bom/ais-transponder-bom.csv` for complete BOM with DigiKey part numbers.

Key components:
- RTL-SDR V3: Available on Amazon/eBay (~$28)
- Si4463: SI4463-C2A-GMR (DigiKey: SI4463-C2A-GMR-ND)
- MAX-M10S: u-blox GPS (DigiKey: 672-MAX-M10S-ND)
- STM32G071: Main MCU (DigiKey: 497-18298-ND)

---

## License

Hardware: CERN Open Hardware License v2 (CERN-OHL-S-2.0)
Firmware: MIT License

**Remember: Receive is open, transmit requires licensing!**

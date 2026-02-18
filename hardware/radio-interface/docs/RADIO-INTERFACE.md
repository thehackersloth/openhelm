# OpenHelm Radio Interface HAT

## Overview

Universal radio interface for marine VHF and HAM transceivers. Provides audio I/O, PTT control, and CAT/CI-V frequency control.

**Cost:** ~$55

**Supported Radios:**
- Icom marine/HAM (IC-M510, IC-M605, IC-7300, etc.)
- Yaesu (FT-991, FT-891, etc.)
- Kenwood (TM-D710, TS-590, etc.)
- Standard Horizon (GX series)
- Any radio with external speaker/mic jacks

## Features

- **High-quality audio codec** (24-bit, 48kHz)
- **PTT control** (GPIO + CI-V)
- **CI-V/CAT control** for frequency and mode
- **VOX** (voice-operated transmit)
- **DSC decoding** (Digital Selective Calling)
- **Audio isolation** (1500V galvanic)
- **12V switched power** for radio

---

## Connections

### Audio Connectors

| Jack | Function | Pinout |
|------|----------|--------|
| J1 (3.5mm TRRS) | Headset | Tip=Mic, R1=L, R2=R, Sleeve=GND |
| J2 (3.5mm Mono) | PTT footswitch | Tip=PTT, Sleeve=GND |

### Radio Interface Connectors

| Connector | Radio Compatibility |
|-----------|-------------------|
| J3 (3.5mm TRS) | Icom CI-V |
| J4 (8-pin Mini-DIN) | Yaesu CAT / Kenwood |
| J9 (RJ45) | Yaesu/Standard Horizon modular |
| J10 (6-pin Mini-DIN) | Kenwood TM-D710 data |

### Power Connector

| Terminal | Function |
|----------|----------|
| J6 (PP15) | 12V to radio (switched, 10A max) |

---

## Radio-Specific Wiring

### Icom IC-M605 / IC-M510 (Marine VHF)

```
Radio Mic Jack (RJ45) -> HAT J9
Pin 1: AF Out ---------> Audio In
Pin 2: Mic+ -----------> Audio Out
Pin 3: PTT ------------> PTT
Pin 4: GND ------------> GND
Pin 7: +8V ------------> (not used)

CI-V Jack (3.5mm) -> HAT J3
Tip: CI-V Data ----> CI-V
Sleeve: GND -------> GND
```

### Icom IC-7300 (HAM HF)

```
Mic Jack (8-pin round) -> Custom cable to HAT
Pin 1: Mic ------------> Audio Out
Pin 2: GND ------------> GND
Pin 6: PTT ------------> PTT
Pin 7: +8V ------------> (not used)

CI-V Jack -> HAT J3
```

### Yaesu FT-991 / FT-891 (HAM)

```
DATA Jack (6-pin Mini-DIN) -> HAT J10
Pin 1: Data In --------> Audio Out (1200 baud)
Pin 2: GND ------------> GND
Pin 3: PTT ------------> PTT
Pin 4: Data Out -------> Audio In
Pin 5: +13.8V ---------> (not used)

CAT Jack (3.5mm TRS) -> HAT J3
Tip: TX Data ---------> UART TX
Ring: RX Data --------> UART RX
Sleeve: GND ----------> GND
```

### Standard Horizon GX Series

```
External Speaker Jack -> HAT RX Audio
External Mic Jack -> HAT TX Audio + PTT
```

---

## Software Configuration

### CI-V Setup (Icom)

```python
from radio_interface import RadioInterface, CIVController

radio = RadioInterface()

# Connect to Icom radio
radio.connect_civ("/dev/ttyUSB0", address=0x88)

# Set channel 16
radio.set_channel(16)

# Or set frequency directly
radio.set_frequency(156.800)

# PTT control
radio.ptt(True)   # Transmit
radio.ptt(False)  # Receive
```

### Audio Recording

```python
import sounddevice as sd
import numpy as np

# Record marine VHF traffic
def record_traffic():
    recording = sd.rec(int(48000 * 60), samplerate=48000, channels=1)
    sd.wait()
    return recording
```

### DSC Decoding

```python
from radio_interface import DSCDecoder

dsc = DSCDecoder()

def on_dsc_message(msg):
    print(f"DSC from {msg['mmsi']}: {msg['type']}")

dsc.on_message(on_dsc_message)
```

---

## DSC (Digital Selective Calling)

The HAT can decode DSC messages received on Channel 70 (156.525 MHz).

### Decoded Message Types

| Type | Description |
|------|-------------|
| Distress | MAYDAY alert with position |
| All Ships | Broadcast to all vessels |
| Group | Call to group of vessels |
| Individual | Call to specific MMSI |
| Position | Position report request/reply |

### NMEA Output

DSC messages are output as NMEA sentences:

```
$CDDSC,12,3669123456,12,34.1234,N,118.5678,W,121530,14,1234567890*XX
```

Fields:
1. Format specifier
2. MMSI
3. Category (12=distress)
4. Latitude
5. N/S
6. Longitude
7. E/W
8. Time
9. Nature of distress
10. Telephone number

---

## CTCSS/DCS Tones

Software-based tone encoding/decoding using the audio codec.

```python
# Set CTCSS tone for repeater access
radio.set_ctcss_encode(88.5)  # 88.5 Hz tone

# Decode CTCSS
radio.set_ctcss_decode(88.5)
```

---

## Weather Receiver

Monitor NOAA Weather Radio frequencies:

| Frequency | Channel |
|-----------|---------|
| 162.400 | WX1 |
| 162.425 | WX2 |
| 162.450 | WX3 |
| 162.475 | WX4 |
| 162.500 | WX5 |
| 162.525 | WX6 |
| 162.550 | WX7 |

```python
# Scan weather channels
weather_freqs = [162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550]
for freq in weather_freqs:
    radio.set_frequency(freq)
    if radio.is_squelch_open():
        print(f"Weather broadcast on {freq} MHz")
```

---

## SDR Integration

The USB hub (J5) connects RTL-SDR dongles for:
- AIS reception
- Weather satellite (NOAA APT)
- Marine HF SSB monitoring
- Wide-band scanning

```bash
# Start RTL-SDR for AIS
rtl_ais -h 127.0.0.1 -p 10110
```

---

## Safety Features

### PTT Timeout

Automatic TX cutoff after 3 minutes (configurable) prevents stuck transmitter.

### Power Sequencing

12V output has soft-start to prevent inrush current spikes.

### Audio Isolation

1500V galvanic isolation protects Pi from radio ground loops and transients.

---

## Specifications

| Parameter | Value |
|-----------|-------|
| Audio Sample Rate | 48 kHz |
| Audio Resolution | 24-bit |
| Frequency Response | 300 Hz - 3 kHz |
| PTT Sink Current | 100 mA max |
| CI-V Baud Rate | 9600/19200 |
| 12V Output | 10A max (fused) |
| Isolation | 1500V RMS |
| Dimensions | 65 x 56 x 15 mm |

---

## License

Hardware: CERN-OHL-S-2.0
Software: MIT

---

## Important Notes

1. **FCC Licensing Required** - Operating marine VHF requires Ship Station License
2. **HAM License Required** - Amateur radio requires appropriate license class
3. **DSC Registration** - MMSI must be registered for DSC operation
4. **Channel 16 Monitoring** - USCG requires monitoring Ch 16 when underway

---

## DigiKey Part Numbers

See `bom/radio-interface-bom.csv` for complete parts list.

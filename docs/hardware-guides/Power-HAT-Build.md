# OpenHelm Power HAT Build Guide

The Power HAT provides regulated power conversion, intelligent shutdown control, power monitoring, and managed load switching for the OpenHelm system. It accepts a wide input voltage range (10-30V DC) suitable for marine 12V and 24V systems.

**IMPORTANT SAFETY NOTE**: This board handles significant power levels. Assembly errors can result in component damage, fire, or injury. Double-check all work before applying power.

## Component Overview

### Main Regulator: Texas Instruments LM25576
- **Function**: Wide-input synchronous buck regulator
- **Input Range**: 6V to 42V (we use 10-30V for marine compatibility)
- **Output**: 5V at up to 3A continuous
- **Efficiency**: Up to 92% at full load
- **Package**: HTSSOP-20 with PowerPAD (thermal pad underneath)
- **Features**: Adjustable soft-start, current limiting, thermal shutdown
- **Notes**: Requires careful PCB layout for EMI; thermal pad MUST be soldered

### Shutdown Controller: Microchip ATtiny85
- **Function**: Manages safe shutdown sequence with Raspberry Pi
- **Package**: SOIC-8 or DIP-8
- **Features**: Monitors input voltage, signals Pi before power loss, controls main enable
- **Interface**: GPIO to Pi (shutdown request/acknowledge)
- **Power**: 3.3V or 5V operation (we use 3.3V)
- **Programming**: ISP header for AVR programming

### Power Monitor: Texas Instruments INA3221
- **Function**: Triple-channel current/voltage/power monitor
- **Interface**: I2C (address 0x40-0x43)
- **Package**: VQFN-16 (3x3mm)
- **Channels**:
  - CH1: Input voltage/current
  - CH2: 5V rail voltage/current
  - CH3: Battery/supercap voltage
- **Features**: Programmable alerts, averaging, critical/warning thresholds

### Load Switches: Texas Instruments TPS2041 (x3)
- **Function**: Current-limited USB-style load switches
- **Package**: SOIC-8
- **Features**:
  - 500mA per channel (can parallel for more)
  - Overcurrent protection with auto-retry
  - Enable control via GPIO
- **Channels**:
  - SW1: USB port power
  - SW2: Sensor hub power
  - SW3: Auxiliary output

### Energy Storage: Supercapacitor (10F/5.5V or similar)
- **Function**: Provides hold-up power during shutdown sequence
- **Capacity**: Minimum 10F at 5V for ~10 second hold-up
- **Package**: Radial through-hole
- **Notes**: Allows Pi to complete shutdown even if input power is lost

---

## Input/Output Specifications

### Input Power
| Parameter | Min | Typical | Max | Notes |
|-----------|-----|---------|-----|-------|
| Voltage | 10V | 12-24V | 30V | Marine 12V/24V systems |
| Current | - | 0.5A | 3A | Depends on load |
| Reverse polarity | - | - | -30V | Protected by TVS + fuse |
| Transient | - | - | 40V | < 100ms, per ISO 7637 |

### Main 5V Output
| Parameter | Min | Typical | Max | Notes |
|-----------|-----|---------|-----|-------|
| Voltage | 4.9V | 5.0V | 5.1V | Under load |
| Current | 0 | 1.5A | 3A | Continuous |
| Ripple | - | 20mV | 50mV | At full load |
| Regulation | - | 1% | 2% | Line and load |

### Switched Outputs (TPS2041)
| Parameter | Value | Notes |
|-----------|-------|-------|
| Voltage | 5V | From main rail |
| Current (each) | 500mA | Current limited |
| Inrush limiting | Yes | Soft-start built-in |
| Fault indicator | Active low | Per channel |

### Supercapacitor Backup
| Parameter | Value | Notes |
|-----------|-------|-------|
| Voltage | 5V nominal | Charged from main rail |
| Capacity | 10F minimum | Larger = longer hold-up |
| Hold-up time | ~10 seconds | At 1A load |

---

## Schematic Block Diagram

```
  MARINE POWER INPUT (10-30V DC)
          |
          |
     +----+----+
     |  FUSE   |  (5A automotive blade fuse)
     +----+----+
          |
     +----+----+
     |   TVS   |  (SMBJ36A - transient protection)
     +----+----+
          |
     +----+----+
     | REVERSE |  (P-channel MOSFET reverse protection)
     |  PROT   |
     +----+----+
          |
          +------------------+
          |                  |
     +----+----+        +----+----+
     | INA3221 |        |DIVIDER  |  (Voltage sense to ATtiny85)
     |  CH1    |        +----+----+
     |(V/I Mon)|             |
     +----+----+        +----+----+
          |             |ATtiny85 |  <--- ISP Header
          |             |Shutdown |
          |             |  Ctrl   |
          |             +----+----+
          |                  |
          |             EN --+
          |                  |
     +----+----+-------------+
     |      LM25576          |
     |   Buck Regulator      |
     |   10-30V -> 5V/3A     |
     +----------+------------+
                |
      +---------+---------+
      |                   |
 +----+----+         +----+----+
 |SUPERCAP |         | INA3221 |
 | 10F/5V  |         |   CH2   |
 | Hold-up |         |(5V Mon) |
 +----+----+         +----+----+
      |                   |
      +---+-------+-------+
          |       |       |
     +----+--+ +--+---+ +-+-----+
     |TPS2041| |TPS204| |TPS2041|
     |  SW1  | |  SW2 | |  SW3  |
     |  USB  | |Sensor| |  AUX  |
     +---+---+ +--+---+ +---+---+
         |        |         |
     [USB Port] [Sensor] [Aux Out]
                  Hub


To Raspberry Pi:
================

                    +------------------+
                    |   Raspberry Pi   |
                    |    40-pin HDR    |
                    +--------+---------+
                             |
    +----------+-------------+-------------+-----------+
    |          |             |             |           |
+---+---+  +---+---+     +---+---+     +---+---+   +---+---+
|  5V   |  | I2C   |     | GPIO  |     | GPIO  |   | GPIO  |
| Power |  |INA3221|     |SW1 EN |     |SW2 EN |   |SW3 EN |
+-------+  +-------+     +-------+     +-------+   +-------+
                             |
                    +--------+--------+
                    |     ATtiny85    |
                    |  Communication  |
                    +-----------------+
                    GPIO5  - Shutdown request (ATtiny -> Pi)
                    GPIO6  - Shutdown ACK (Pi -> ATtiny)
                    GPIO12 - Power good (ATtiny -> Pi)


Power Sequencing:
=================

Power On:
  1. Input applied -> Supercap charges
  2. ATtiny85 wakes, monitors input voltage
  3. ATtiny85 enables LM25576 when Vin stable
  4. 5V comes up, Pi boots
  5. ATtiny85 asserts POWER_GOOD

Power Off (Commanded):
  1. User requests shutdown via software
  2. Pi signals ATtiny85 (ACK line)
  3. ATtiny85 waits for Pi to halt
  4. ATtiny85 disables LM25576

Power Off (Input Lost):
  1. ATtiny85 detects Vin dropping
  2. ATtiny85 signals Pi to shutdown immediately
  3. Pi performs emergency shutdown
  4. Supercap provides hold-up power (~10 sec)
  5. ATtiny85 disables LM25576 after Pi halts
```

---

## Bill of Materials (Key Components)

| Ref | Component | Package | Qty | Notes |
|-----|-----------|---------|-----|-------|
| U1 | LM25576MH | HTSSOP-20 | 1 | Main buck regulator |
| U2 | ATtiny85 | SOIC-8 | 1 | Shutdown controller |
| U3 | INA3221 | VQFN-16 | 1 | Power monitor |
| U4-U6 | TPS2041 | SOIC-8 | 3 | Load switches |
| C1 | 10F/5.5V | Radial | 1 | Supercapacitor |
| L1 | 33uH/3A | Shielded | 1 | Buck inductor |
| D1 | SS34 | SMA | 1 | Schottky (catch) |
| D2 | SMBJ36A | SMB | 1 | TVS diode |
| Q1 | Si4435 | SOIC-8 | 1 | P-FET reverse prot |
| F1 | 5A Fuse | Blade | 1 | Input protection |
| J1 | Terminal 2P | 5mm | 1 | Power input |
| J2 | 2x20 Header | THT | 1 | Pi GPIO |
| J3 | 2x3 Header | THT | 1 | ISP programming |
| J4 | USB-A | THT | 1 | USB output |

---

## Assembly Order

**CRITICAL: Assemble power components LAST. Test digital/control circuitry first.**

### Phase 1: Control and Monitoring Section

**Build order designed to allow incremental testing.**

1. **ATtiny85 (U2)** - SOIC-8
   - Install with decoupling capacitor (100nF)
   - Add ISP header (J3) for programming
   - **Test point**: Verify 3.3V at VCC after Pi header installed

2. **ISP Header (J3)** - 2x3 through-hole
   - Install now to program ATtiny85 before power section

3. **INA3221 (U3)** - VQFN-16 (challenging!)
   - Apply solder paste to pads
   - Use hot air or reflow
   - Verify orientation (pin 1 dot)
   - Add I2C pull-ups if not elsewhere on board

4. **GPIO Header (J2)** - 40-pin
   - Use Pi or jig for alignment
   - Solder corner pins first, verify, then complete

### Phase 2: Load Switch Section

5. **TPS2041 Load Switches (U4, U5, U6)** - SOIC-8
   - Standard SOIC soldering
   - Add indicator LEDs for fault lines (optional)

6. **USB Connector (J4)** - Through-hole
   - Ensure mechanical stability
   - Solder data lines even if not used (for grounding)

7. **Output Terminal Blocks** - For sensor hub and aux

### Phase 3: Test Control Section

**STOP and test before proceeding to power section!**

```bash
# Program ATtiny85 (see section below)
# Verify I2C detection of INA3221 (address 0x40)
# Test load switch enable/disable via GPIO
```

### Phase 4: Input Protection

8. **Input Terminal Block (J1)** - Heavy gauge
   - Use proper terminal block rated for expected current

9. **Fuse Holder (F1)** - Blade fuse style
   - Easy replacement; install 5A fuse

10. **TVS Diode (D2)** - SMBJ36A, SMB package
    - Observe polarity (band = cathode)

11. **Reverse Protection MOSFET (Q1)** - P-channel
    - Gate to input via resistor
    - Source to input
    - Drain to rest of circuit

### Phase 5: Power Conversion (LAST!)

**Assemble this section last. Errors here can be catastrophic.**

12. **Input Capacitors** - Electrolytics + ceramics
    - At least 100uF electrolytic + 10uF ceramic
    - Voltage rating: minimum 35V (for 30V input)

13. **LM25576 (U1)** - HTSSOP-20 with thermal pad
    - **CRITICAL**: Thermal pad underneath MUST be soldered
    - Apply solder paste to thermal pad area
    - Use hot air from above or reflow
    - Verify connection with continuity to GND plane

14. **Inductor (L1)** - 33uH shielded
    - Position away from sensitive analog circuits
    - Ensure good solder on pads (handles high current)

15. **Output Capacitors** - Low ESR electrolytics + ceramics
    - At least 220uF + 22uF ceramic
    - Voltage rating: 6.3V or higher

16. **Schottky Diode (D1)** - SS34
    - Catch diode for buck; observe polarity

17. **Feedback Resistors** - Set output voltage
    - Calculate per LM25576 datasheet for 5.00V output
    - Use 1% tolerance resistors

18. **Supercapacitor (C1)** - 10F/5.5V
    - Install last (easy to damage with heat)
    - Observe polarity
    - Add charge current limiting resistor if needed

---

## Soldering Tips for Power Components

### LM25576 (HTSSOP-20 with Thermal Pad)

This is the most critical component. The thermal pad provides both heat sinking and electrical connection.

**Method: Controlled Hot Air**

1. Apply solder paste to ALL pads including large thermal pad
2. Place component with tweezers, verify alignment
3. Hot air at 280-300C (lead-free), focus on center/edges
4. Watch for paste to reflow (goes shiny)
5. DO NOT touch component - let it self-align
6. Allow slow cool-down

**Verification:**
- Check continuity from thermal pad to GND
- Visually inspect all pins for solder
- Thermal imaging after power-up to verify pad connection

**If thermal pad not connected:**
- Regulator will overheat and shut down under load
- May work briefly then fail
- Must rework - often requires removal and restart

### INA3221 (VQFN-16)

Small QFN packages require care:

1. Apply flux to pads
2. Small amount of solder paste (stencil preferred)
3. Place component, verify pin 1
4. Hot air reflow at 260-280C
5. After cooling, check for bridges under magnification

**Testing after soldering:**
```bash
i2cdetect -y 1
# Should show 0x40 (or configured address)
```

### Supercapacitor

- These are sensitive to heat - solder quickly
- Observe polarity strictly (will explode if reversed!)
- May need charge limiting resistor (10-100 ohm) in series initially
- Full charge takes several minutes

---

## Testing Procedure

### Stage 0: Visual Inspection

Before applying ANY power:
- [ ] Check for solder bridges (especially on fine-pitch ICs)
- [ ] Verify polarity of all polarized components
- [ ] Check that LM25576 thermal pad appears soldered
- [ ] Confirm fuse is installed
- [ ] Verify input polarity markings

### Stage 1: Bench Supply Testing

**Use a current-limited bench supply for initial testing!**

```
Test Setup:
- Bench supply set to 12V
- Current limit: 100mA initially
- Multimeter on output
- Load: None initially
```

**Test 1.1: Minimum Current (No Enable)**

1. Disconnect ATtiny85 enable signal (or remove ATtiny85)
2. Apply 12V input
3. Current should be < 10mA (just quiescent ICs)
4. LM25576 should NOT be switching (EN pin low)

**Test 1.2: Enable Regulator**

1. Force EN pin high (via jumper to 3.3V or ATtiny85)
2. Output should come up to 5.0V +/- 2%
3. Current at no load: ~20-50mA
4. Check for excessive heat (none expected at no load)

**Test 1.3: Load Testing**

1. Increase current limit on bench supply to 2A
2. Apply 1A load (5 ohm 5W resistor or electronic load)
3. Output should remain at 5.0V +/- 2%
4. Input current: approximately (5V x 1A) / (12V x 0.9) = ~0.46A
5. Check LM25576 temperature (should be warm, not hot)

**Test 1.4: Full Load Test**

1. Increase current limit to 3A
2. Apply 2.5A load
3. Verify output voltage stable
4. Run for 5 minutes, check temperatures

**Test 1.5: Input Range**

1. Vary input from 10V to 30V
2. Verify output remains at 5V throughout
3. Check for audible noise (should be quiet)

### Stage 2: Power Monitor Verification

```bash
# On Raspberry Pi with I2C connected

# Install tools
pip3 install adafruit-circuitpython-ina3221

# Test script
python3 << 'EOF'
import board
import busio
from adafruit_ina3221 import INA3221

i2c = busio.I2C(board.SCL, board.SDA)
ina = INA3221(i2c)

print("Channel 1 (Input):")
print(f"  Voltage: {ina[0].bus_voltage:.2f}V")
print(f"  Current: {ina[0].current:.3f}A")

print("Channel 2 (5V Rail):")
print(f"  Voltage: {ina[1].bus_voltage:.2f}V")
print(f"  Current: {ina[1].current:.3f}A")

print("Channel 3 (Supercap):")
print(f"  Voltage: {ina[2].bus_voltage:.2f}V")
EOF
```

### Stage 3: Load Switch Testing

```bash
# Test each load switch

# Enable SW1 (USB)
gpioset gpiochip0 16=1
# Measure voltage at USB port

# Disable SW1
gpioset gpiochip0 16=0

# Repeat for SW2 (GPIO 20) and SW3 (GPIO 21)
```

### Stage 4: ATtiny85 Functionality

See programming section below. After programming:

```bash
# Monitor shutdown request line
gpioget gpiochip0 5  # Should be 0 normally

# Simulate low battery by reducing input voltage
# ATtiny should assert shutdown request when Vin < 11V

# Acknowledge shutdown
gpioset gpiochip0 6=1

# ATtiny should cut power after delay
```

### Stage 5: Supercapacitor Hold-up Test

1. System running normally
2. Disconnect input power abruptly
3. Measure time until 5V drops below 4.5V
4. Should be > 10 seconds at 1A load
5. Verify ATtiny85 triggered shutdown

### Stage 6: Full Integration with Pi

1. Connect to Raspberry Pi
2. Boot system
3. Verify `openhelm-power-monitor` service running
4. Test commanded shutdown
5. Test power loss recovery

---

## Programming the ATtiny85 Shutdown Controller

### Hardware Setup

**ISP Programming Connection:**
```
ISP Header (J3)        ATtiny85 (SOIC-8)
--------------         -----------------
MISO  (Pin 1) -------> Pin 6 (PB1/MISO)
VCC   (Pin 2) -------> Pin 8 (VCC)
SCK   (Pin 3) -------> Pin 7 (PB2/SCK)
MOSI  (Pin 4) -------> Pin 5 (PB0/MOSI)
RESET (Pin 5) -------> Pin 1 (PB5/RESET)
GND   (Pin 6) -------> Pin 4 (GND)
```

**Programmers supported:**
- USBasp (recommended, cheap and reliable)
- Arduino as ISP
- Atmel ICE

### Software Setup

```bash
# Install avrdude
sudo apt install avrdude

# Test programmer connection (USBasp example)
avrdude -c usbasp -p t85 -v
```

### Firmware Source

Create `attiny85_shutdown.c`:

```c
/*
 * OpenHelm Power HAT - ATtiny85 Shutdown Controller
 *
 * Monitors input voltage and manages safe shutdown sequence.
 *
 * Pins:
 *   PB0 - Voltage sense (ADC0) - divided from input
 *   PB1 - Regulator enable output (active high)
 *   PB2 - Shutdown request to Pi (active high)
 *   PB3 - Shutdown ACK from Pi (active high)
 *   PB4 - Power good indicator (active high)
 */

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/sleep.h>
#include <util/delay.h>

// Thresholds (ADC values, assuming 3.3V ref and voltage divider)
#define VIN_LOW_THRESH    140   // ~10.5V - trigger shutdown
#define VIN_OK_THRESH     160   // ~12V - OK to run
#define VIN_HIGH_THRESH   240   // ~28V - near max

// Timing
#define SHUTDOWN_TIMEOUT  10000 // 10 seconds max wait for Pi

// Pin definitions
#define PIN_VSENSE    PB0
#define PIN_REG_EN    PB1
#define PIN_SHUTDOWN  PB2
#define PIN_ACK       PB3
#define PIN_PWRGOOD   PB4

// States
typedef enum {
    STATE_STARTUP,
    STATE_RUNNING,
    STATE_SHUTDOWN_REQUESTED,
    STATE_WAITING_ACK,
    STATE_POWER_DOWN
} state_t;

volatile state_t state = STATE_STARTUP;

void adc_init(void) {
    ADMUX = (1 << REFS0) | PIN_VSENSE;  // VCC ref, ADC0
    ADCSRA = (1 << ADEN) | (1 << ADPS2) | (1 << ADPS1);  // Enable, /64
}

uint8_t adc_read(void) {
    ADCSRA |= (1 << ADSC);
    while (ADCSRA & (1 << ADSC));
    return ADCH;  // 8-bit result
}

void gpio_init(void) {
    // Outputs
    DDRB |= (1 << PIN_REG_EN) | (1 << PIN_SHUTDOWN) | (1 << PIN_PWRGOOD);
    // Inputs with pull-up
    DDRB &= ~(1 << PIN_ACK);
    PORTB |= (1 << PIN_ACK);
    // Start with regulator disabled
    PORTB &= ~(1 << PIN_REG_EN);
}

void enable_regulator(void) {
    PORTB |= (1 << PIN_REG_EN);
}

void disable_regulator(void) {
    PORTB &= ~(1 << PIN_REG_EN);
}

void request_shutdown(void) {
    PORTB |= (1 << PIN_SHUTDOWN);
}

void clear_shutdown(void) {
    PORTB &= ~(1 << PIN_SHUTDOWN);
}

void set_power_good(uint8_t good) {
    if (good)
        PORTB |= (1 << PIN_PWRGOOD);
    else
        PORTB &= ~(1 << PIN_PWRGOOD);
}

uint8_t ack_received(void) {
    return (PINB & (1 << PIN_ACK)) ? 1 : 0;
}

int main(void) {
    uint16_t shutdown_timer = 0;
    uint8_t vin;

    gpio_init();
    adc_init();

    // Startup delay for voltage stabilization
    _delay_ms(100);

    while (1) {
        vin = adc_read();

        switch (state) {
            case STATE_STARTUP:
                if (vin >= VIN_OK_THRESH) {
                    enable_regulator();
                    _delay_ms(500);  // Wait for 5V stable
                    set_power_good(1);
                    state = STATE_RUNNING;
                }
                break;

            case STATE_RUNNING:
                if (vin < VIN_LOW_THRESH) {
                    // Input voltage low - request shutdown
                    set_power_good(0);
                    request_shutdown();
                    shutdown_timer = 0;
                    state = STATE_SHUTDOWN_REQUESTED;
                } else if (ack_received()) {
                    // Pi requested shutdown via ACK line
                    set_power_good(0);
                    state = STATE_WAITING_ACK;
                }
                break;

            case STATE_SHUTDOWN_REQUESTED:
                shutdown_timer++;
                if (ack_received() || shutdown_timer > SHUTDOWN_TIMEOUT) {
                    state = STATE_WAITING_ACK;
                }
                _delay_ms(1);
                break;

            case STATE_WAITING_ACK:
                // Wait for ACK to go low (Pi halted)
                _delay_ms(100);
                shutdown_timer++;
                if (!ack_received() || shutdown_timer > (SHUTDOWN_TIMEOUT * 2)) {
                    state = STATE_POWER_DOWN;
                }
                break;

            case STATE_POWER_DOWN:
                clear_shutdown();
                disable_regulator();
                // Enter low-power sleep
                set_sleep_mode(SLEEP_MODE_PWR_DOWN);
                sleep_enable();
                sleep_cpu();
                // Will wake on input voltage (via ADC interrupt or reset)
                state = STATE_STARTUP;
                break;
        }

        _delay_ms(10);
    }

    return 0;
}
```

### Compiling and Flashing

```bash
# Compile
avr-gcc -mmcu=attiny85 -Os -o shutdown.elf attiny85_shutdown.c
avr-objcopy -O ihex shutdown.elf shutdown.hex

# Set fuses (8MHz internal oscillator, no clock div)
avrdude -c usbasp -p t85 -U lfuse:w:0xE2:m -U hfuse:w:0xDF:m

# Flash
avrdude -c usbasp -p t85 -U flash:w:shutdown.hex:i

# Verify
avrdude -c usbasp -p t85 -U flash:v:shutdown.hex:i
```

### Pre-compiled Firmware

If you don't want to compile, download pre-compiled firmware:
```bash
wget https://openhelm.io/firmware/power-hat-attiny85-v1.0.hex
avrdude -c usbasp -p t85 -U flash:w:power-hat-attiny85-v1.0.hex:i
```

---

## Troubleshooting

### Power Section Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| No output voltage | EN pin not high | Check ATtiny85, force EN high |
| No output voltage | LM25576 thermal pad not soldered | Rework with hot air |
| Output low (< 4.8V) | Feedback resistors wrong | Recalculate/replace |
| Output high (> 5.2V) | Feedback resistors wrong | Recalculate/replace |
| Output oscillating | Inductor saturating | Use larger inductor |
| Excessive ripple | Output caps insufficient | Add more capacitance |
| Overheating at load | Thermal pad not connected | Rework LM25576 |
| Shuts down under load | Over-current protection | Check for shorts, reduce load |
| High-pitched whine | Light-load mode | Normal; add minimum load if bothersome |

### Input Protection Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Fuse blows immediately | Short circuit | Find and fix short |
| No power with correct polarity | Reverse protection FET failed | Check MOSFET |
| TVS gets hot | Input overvoltage | Check input source |

### INA3221 Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Not detected on I2C | Poor QFN solder | Reflow with hot air |
| Wrong address | Address pins set wrong | Check A0 pin |
| Current reads zero | Shunt resistor open | Check shunt connections |
| Voltage reads wrong | Sense lines swapped | Check IN+/IN- wiring |

### ATtiny85 Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Can't program | ISP connections wrong | Check wiring |
| Can't program | No power to chip | Verify 3.3V at VCC |
| Can't program | Fuses set wrong | Use HV programmer to reset |
| Shutdown not working | Voltage divider wrong | Check ADC input voltage |
| Pi doesn't respond | GPIO conflict | Check Pi pin assignments |

### Load Switch Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Output always off | Enable not connected | Check GPIO wiring |
| Output always on | Enable shorted to VCC | Check for bridge |
| Fault indicator lit | Overcurrent | Reduce load; check for short |
| No fault indication | Fault pin not connected | Check LED/resistor |

### Supercapacitor Issues

| Symptom | Possible Cause | Solution |
|---------|---------------|----------|
| Doesn't charge | Charge resistor too high | Reduce resistance |
| Charges too slowly | Charge resistor too high | Reduce resistance |
| Hold-up time short | Cap too small or degraded | Replace with larger |
| Gets hot | Reversed polarity | STOP - replace immediately |
| Bulging/leaking | Overvoltage or reversed | Replace; check circuit |

---

## Safety Checklist

Before deploying in marine environment:

- [ ] All solder joints inspected and verified
- [ ] Input voltage range tested (10-30V)
- [ ] Output voltage stable under load (4.9-5.1V)
- [ ] Current limit tested (should limit at ~3A)
- [ ] Thermal performance verified (no overheating)
- [ ] Shutdown sequence tested
- [ ] Hold-up time adequate (>10 sec)
- [ ] Load switches working correctly
- [ ] INA3221 reporting accurate values
- [ ] Reverse polarity protection verified (without damaging!)
- [ ] Conformal coating applied (optional but recommended)
- [ ] Vibration/shock resistance adequate
- [ ] Mounting secure

---

## Appendix: Raspberry Pi Configuration

### Enable Power HAT Support

Add to `/boot/config.txt`:

```ini
# I2C for INA3221
dtparam=i2c_arm=on

# GPIO for power management
# GPIO5 = Shutdown request input
# GPIO6 = Shutdown ACK output
dtoverlay=gpio-shutdown,gpio_pin=5,active_low=0
```

### Power Management Service

Create `/etc/systemd/system/openhelm-power.service`:

```ini
[Unit]
Description=OpenHelm Power Management
DefaultDependencies=no
Before=shutdown.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/bin/openhelm-power start
ExecStop=/usr/local/bin/openhelm-power stop

[Install]
WantedBy=multi-user.target
```

Create `/usr/local/bin/openhelm-power`:

```bash
#!/bin/bash

case "$1" in
    start)
        # Signal ready to ATtiny85
        gpioset gpiochip0 6=0
        ;;
    stop)
        # Signal shutdown complete to ATtiny85
        gpioset gpiochip0 6=1
        sleep 2
        ;;
esac
```

---

## Appendix: Design Calculations

### Buck Regulator Component Selection

**Output Inductor:**
```
L = (Vin_max - Vout) * Vout / (Vin_max * fsw * Iripple)
L = (30 - 5) * 5 / (30 * 250kHz * 0.6A) = 27.8uH

Selected: 33uH, 3.5A saturation current
```

**Output Capacitor:**
```
Cout = Iout * D / (fsw * Vripple)
Cout = 3A * 0.17 / (250kHz * 50mV) = 40uF minimum

Selected: 220uF electrolytic + 22uF ceramic
```

**Feedback Resistors (for 5.0V output):**
```
LM25576: Vout = 1.285V * (1 + R1/R2)

For Vout = 5.0V:
R1/R2 = (5.0/1.285) - 1 = 2.89

Selected: R1 = 28.7k (1%), R2 = 10k (1%)
Actual Vout = 1.285 * (1 + 28.7/10) = 4.97V
```

### Supercapacitor Hold-up Time

```
Energy = 0.5 * C * V^2
Hold-up time = (C * (V1^2 - V2^2)) / (2 * P)

For C = 10F, V1 = 5V, V2 = 4.5V, P = 5W:
t = (10 * (25 - 20.25)) / (2 * 5) = 4.75 seconds

For 10+ seconds, need 10F minimum at 1A load.
```

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2024-01 | Initial release |

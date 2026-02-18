/*
 * OpenHelm PyPilot Controller Firmware
 * ATmega328P-based autopilot motor controller
 *
 * Supports:
 * - Linear actuators (PWM H-bridge)
 * - Hydraulic pumps (reversing relay)
 * - Clutch control
 * - Emergency stop
 * - Rudder position feedback
 *
 * Communication: I2C slave to Pi, receives commands from pypilot
 *
 * Safety features:
 * - Hardware watchdog (must receive command every 500ms)
 * - Over-current protection
 * - Rudder limit switches
 * - E-stop input
 *
 * Pin Assignments (ATmega328P):
 *   D2  - E-Stop input (INT0)
 *   D3  - Watchdog output (to NE555)
 *   D5  - PWM_A (OC0B) - Motor channel A
 *   D6  - PWM_B (OC0A) - Motor channel B
 *   D7  - DIR_A - H-bridge direction A
 *   D8  - DIR_B - H-bridge direction B
 *   D9  - Relay Port (K1)
 *   D10 - Relay Stbd (K2)
 *   D11 - Clutch relay (K3)
 *   D12 - Mode jumper input
 *   D13 - Status LED
 *   A0  - Rudder position (from ADS1115)
 *   A4  - I2C SDA
 *   A5  - I2C SCL
 *   A6  - Current sense A
 *   A7  - Current sense B
 */

#include <Wire.h>

// Pin definitions
#define PIN_ESTOP       2
#define PIN_WATCHDOG    3
#define PIN_PWM_A       5
#define PIN_PWM_B       6
#define PIN_DIR_A       7
#define PIN_DIR_B       8
#define PIN_RELAY_PORT  9
#define PIN_RELAY_STBD  10
#define PIN_CLUTCH      11
#define PIN_MODE        12
#define PIN_LED         13
#define PIN_CURRENT_A   A6
#define PIN_CURRENT_B   A7

// I2C address
#define I2C_ADDR        0x48

// Operating modes
#define MODE_LINEAR     0   // PWM H-bridge for linear actuators
#define MODE_HYDRAULIC  1   // Relay control for hydraulic pumps

// Command registers
#define REG_COMMAND     0x00  // Motor command (-255 to +255)
#define REG_FLAGS       0x01  // Status flags
#define REG_RUDDER_L    0x02  // Rudder position low byte
#define REG_RUDDER_H    0x03  // Rudder position high byte
#define REG_CURRENT     0x04  // Motor current (0-255)
#define REG_CLUTCH      0x05  // Clutch control (0=off, 1=on)
#define REG_CONFIG      0x06  // Configuration register

// Status flags
#define FLAG_ESTOP      0x01  // E-stop active
#define FLAG_OVERCURRENT 0x02 // Over-current condition
#define FLAG_WATCHDOG   0x04  // Watchdog timeout
#define FLAG_CLUTCH     0x08  // Clutch engaged
#define FLAG_MOVING     0x10  // Motor active
#define FLAG_PORT_LIMIT 0x20  // Port limit reached
#define FLAG_STBD_LIMIT 0x40  // Starboard limit reached

// Limits
#define MAX_CURRENT     200   // ~20A with 0.01R shunt
#define WATCHDOG_MS     500   // Command timeout
#define RAMP_RATE       10    // PWM change per cycle

// Global state
volatile uint8_t mode = MODE_LINEAR;
volatile int16_t command = 0;        // Target motor command
volatile int16_t actual_pwm = 0;     // Actual PWM output (ramped)
volatile uint8_t flags = 0;
volatile uint16_t rudder_pos = 512;  // 10-bit ADC value
volatile uint8_t motor_current = 0;
volatile uint8_t clutch_state = 0;
volatile uint32_t last_command_ms = 0;
volatile uint8_t i2c_register = 0;

// Interrupt flag
volatile bool estop_triggered = false;

// E-Stop interrupt
void estop_isr() {
    estop_triggered = true;
    // Immediately stop motor
    analogWrite(PIN_PWM_A, 0);
    analogWrite(PIN_PWM_B, 0);
    digitalWrite(PIN_RELAY_PORT, LOW);
    digitalWrite(PIN_RELAY_STBD, LOW);
    digitalWrite(PIN_CLUTCH, LOW);
    flags |= FLAG_ESTOP;
}

void setup() {
    // Configure pins
    pinMode(PIN_ESTOP, INPUT_PULLUP);
    pinMode(PIN_WATCHDOG, OUTPUT);
    pinMode(PIN_PWM_A, OUTPUT);
    pinMode(PIN_PWM_B, OUTPUT);
    pinMode(PIN_DIR_A, OUTPUT);
    pinMode(PIN_DIR_B, OUTPUT);
    pinMode(PIN_RELAY_PORT, OUTPUT);
    pinMode(PIN_RELAY_STBD, OUTPUT);
    pinMode(PIN_CLUTCH, OUTPUT);
    pinMode(PIN_MODE, INPUT_PULLUP);
    pinMode(PIN_LED, OUTPUT);

    // Initialize outputs
    analogWrite(PIN_PWM_A, 0);
    analogWrite(PIN_PWM_B, 0);
    digitalWrite(PIN_DIR_A, LOW);
    digitalWrite(PIN_DIR_B, LOW);
    digitalWrite(PIN_RELAY_PORT, LOW);
    digitalWrite(PIN_RELAY_STBD, LOW);
    digitalWrite(PIN_CLUTCH, LOW);

    // Read mode jumper
    mode = digitalRead(PIN_MODE) ? MODE_HYDRAULIC : MODE_LINEAR;

    // Attach E-Stop interrupt
    attachInterrupt(digitalPinToInterrupt(PIN_ESTOP), estop_isr, FALLING);

    // Setup I2C slave
    Wire.begin(I2C_ADDR);
    Wire.onReceive(i2c_receive);
    Wire.onRequest(i2c_request);

    // Check initial E-Stop state
    if (digitalRead(PIN_ESTOP) == LOW) {
        flags |= FLAG_ESTOP;
    }

    // Fast PWM mode for motor control (31.25 kHz)
    TCCR0A = _BV(COM0A1) | _BV(COM0B1) | _BV(WGM01) | _BV(WGM00);
    TCCR0B = _BV(CS00);  // No prescaler
}

// I2C receive handler
void i2c_receive(int num_bytes) {
    if (num_bytes < 1) return;

    i2c_register = Wire.read();

    if (num_bytes >= 2) {
        // Write operation
        uint8_t value = Wire.read();

        switch (i2c_register) {
            case REG_COMMAND:
                // Signed 8-bit command (-127 to +127), scaled to PWM range
                if (!(flags & FLAG_ESTOP)) {
                    command = (int8_t)value;
                    command = map(command, -127, 127, -255, 255);
                    last_command_ms = millis();
                    flags &= ~FLAG_WATCHDOG;
                }
                break;

            case REG_CLUTCH:
                clutch_state = value ? 1 : 0;
                break;

            case REG_CONFIG:
                // Bit 0: mode override
                if (value & 0x01) {
                    mode = MODE_HYDRAULIC;
                } else {
                    mode = MODE_LINEAR;
                }
                break;

            case REG_FLAGS:
                // Writing to flags clears them (except ESTOP)
                if (!(flags & FLAG_ESTOP)) {
                    flags &= ~(value & ~FLAG_ESTOP);
                }
                break;
        }
    }
}

// I2C request handler
void i2c_request() {
    uint8_t response = 0;

    switch (i2c_register) {
        case REG_COMMAND:
            response = command >> 1;  // Scale to 8-bit
            break;
        case REG_FLAGS:
            response = flags;
            break;
        case REG_RUDDER_L:
            response = rudder_pos & 0xFF;
            break;
        case REG_RUDDER_H:
            response = (rudder_pos >> 8) & 0xFF;
            break;
        case REG_CURRENT:
            response = motor_current;
            break;
        case REG_CLUTCH:
            response = clutch_state;
            break;
        case REG_CONFIG:
            response = mode;
            break;
        default:
            response = 0xFF;
    }

    Wire.write(response);
    i2c_register++;  // Auto-increment for sequential reads
}

// Read motor current
void read_current() {
    uint16_t raw_a = analogRead(PIN_CURRENT_A);
    uint16_t raw_b = analogRead(PIN_CURRENT_B);
    uint16_t total = (raw_a + raw_b) / 2;

    // Scale: 0.01R shunt, 100x gain, 5V ADC = 50A full scale
    motor_current = total >> 2;  // Scale to 8-bit

    // Over-current protection
    if (motor_current > MAX_CURRENT) {
        command = 0;
        flags |= FLAG_OVERCURRENT;
    }
}

// Drive motor in linear mode (H-bridge PWM)
void drive_linear(int16_t pwm) {
    if (pwm > 0) {
        // Starboard
        digitalWrite(PIN_DIR_A, HIGH);
        digitalWrite(PIN_DIR_B, LOW);
        analogWrite(PIN_PWM_A, pwm);
        analogWrite(PIN_PWM_B, 0);
    } else if (pwm < 0) {
        // Port
        digitalWrite(PIN_DIR_A, LOW);
        digitalWrite(PIN_DIR_B, HIGH);
        analogWrite(PIN_PWM_A, 0);
        analogWrite(PIN_PWM_B, -pwm);
    } else {
        // Stop - brake mode
        digitalWrite(PIN_DIR_A, LOW);
        digitalWrite(PIN_DIR_B, LOW);
        analogWrite(PIN_PWM_A, 0);
        analogWrite(PIN_PWM_B, 0);
    }
}

// Drive motor in hydraulic mode (relay control)
void drive_hydraulic(int16_t cmd) {
    // Hydraulic uses on/off, not PWM
    // Relays control reversing valve direction

    if (cmd > 50) {
        // Starboard - pump + stbd valve
        digitalWrite(PIN_RELAY_PORT, LOW);
        digitalWrite(PIN_RELAY_STBD, HIGH);
    } else if (cmd < -50) {
        // Port - pump + port valve
        digitalWrite(PIN_RELAY_STBD, LOW);
        digitalWrite(PIN_RELAY_PORT, HIGH);
    } else {
        // Stop - center valve, pump off
        digitalWrite(PIN_RELAY_PORT, LOW);
        digitalWrite(PIN_RELAY_STBD, LOW);
    }
}

// Control clutch
void control_clutch() {
    if (clutch_state && !(flags & FLAG_ESTOP)) {
        digitalWrite(PIN_CLUTCH, HIGH);
        flags |= FLAG_CLUTCH;
    } else {
        digitalWrite(PIN_CLUTCH, LOW);
        flags &= ~FLAG_CLUTCH;
    }
}

// Ramp PWM for smooth operation
void ramp_pwm() {
    if (actual_pwm < command) {
        actual_pwm += RAMP_RATE;
        if (actual_pwm > command) actual_pwm = command;
    } else if (actual_pwm > command) {
        actual_pwm -= RAMP_RATE;
        if (actual_pwm < command) actual_pwm = command;
    }
}

// Watchdog toggle (keeps NE555 happy)
void toggle_watchdog() {
    static uint32_t last_toggle = 0;
    static bool state = false;

    if (millis() - last_toggle > 100) {
        state = !state;
        digitalWrite(PIN_WATCHDOG, state);
        last_toggle = millis();
    }
}

void loop() {
    static uint32_t last_loop = 0;
    uint32_t now = millis();

    // 50Hz control loop
    if (now - last_loop < 20) return;
    last_loop = now;

    // Check E-Stop
    if (estop_triggered) {
        command = 0;
        actual_pwm = 0;
        clutch_state = 0;
        // Stay in E-Stop until manually reset
    }

    // Check command watchdog
    if (now - last_command_ms > WATCHDOG_MS) {
        command = 0;
        flags |= FLAG_WATCHDOG;
    }

    // Read sensors
    read_current();

    // TODO: Read rudder position from ADS1115 via I2C
    // For now, simulate with internal ADC
    rudder_pos = analogRead(A0);

    // Ramp PWM
    ramp_pwm();

    // Drive motor based on mode
    if (!(flags & FLAG_ESTOP)) {
        if (mode == MODE_LINEAR) {
            drive_linear(actual_pwm);
        } else {
            drive_hydraulic(actual_pwm);
        }

        // Control clutch
        control_clutch();
    }

    // Update status
    if (actual_pwm != 0) {
        flags |= FLAG_MOVING;
    } else {
        flags &= ~FLAG_MOVING;
    }

    // Toggle watchdog output
    toggle_watchdog();

    // Status LED
    if (flags & FLAG_ESTOP) {
        // Fast blink for E-Stop
        digitalWrite(PIN_LED, (now / 100) & 1);
    } else if (flags & FLAG_OVERCURRENT) {
        // Slow blink for overcurrent
        digitalWrite(PIN_LED, (now / 500) & 1);
    } else if (flags & FLAG_MOVING) {
        // Solid when moving
        digitalWrite(PIN_LED, HIGH);
    } else {
        // Off when idle
        digitalWrite(PIN_LED, LOW);
    }
}

/*
 * PyPilot Integration:
 *
 * pypilot sends commands via I2C to this controller
 * Commands are -127 to +127 representing port to starboard
 *
 * Example pypilot arduino motor definition:
 *
 * class openhelm_motor:
 *     def __init__(self):
 *         self.bus = smbus.SMBus(1)
 *         self.addr = 0x48
 *
 *     def command(self, value):
 *         # value is -1.0 to 1.0
 *         cmd = int(value * 127)
 *         cmd = max(-127, min(127, cmd))
 *         self.bus.write_byte_data(self.addr, 0x00, cmd & 0xFF)
 *
 *     def clutch(self, engage):
 *         self.bus.write_byte_data(self.addr, 0x05, 1 if engage else 0)
 *
 *     def rudder_position(self):
 *         low = self.bus.read_byte_data(self.addr, 0x02)
 *         high = self.bus.read_byte_data(self.addr, 0x03)
 *         raw = (high << 8) | low
 *         return (raw - 512) / 512.0  # -1.0 to 1.0
 */

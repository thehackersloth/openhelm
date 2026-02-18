/*
 * OpenHelm Power HAT - ATtiny85 Watchdog Firmware
 *
 * Features:
 * - Heartbeat monitoring from Pi GPIO
 * - Automatic Pi reset on hang (no heartbeat for 60s)
 * - Power sequencing for clean startup
 * - Low voltage warning/shutdown
 * - I2C slave for status reporting
 *
 * Pinout (ATtiny85):
 *   PB0 (pin 5) - I2C SDA
 *   PB1 (pin 6) - Pi Reset (active low)
 *   PB2 (pin 7) - I2C SCL
 *   PB3 (pin 2) - Heartbeat input from Pi
 *   PB4 (pin 3) - Power enable output
 *   ADC2 (pin 3) - Voltage sense (shared with PB4)
 *   ADC3 (pin 2) - Current sense (shared with PB3)
 *
 * Fuses: lfuse=0x62, hfuse=0xDF, efuse=0xFF (8MHz internal)
 *
 * Build: avr-gcc -mmcu=attiny85 -Os -o watchdog.elf watchdog.c
 * Flash: avrdude -c usbasp -p t85 -U flash:w:watchdog.hex
 */

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
#include <avr/sleep.h>
#include <util/delay.h>

// Pin definitions
#define PIN_SDA         PB0
#define PIN_RESET       PB1
#define PIN_SCL         PB2
#define PIN_HEARTBEAT   PB3
#define PIN_POWER_EN    PB4

// I2C slave address
#define I2C_ADDR        0x45

// Timing (in 100ms ticks)
#define HEARTBEAT_TIMEOUT   600     // 60 seconds
#define RESET_PULSE_MS      200     // Reset pulse duration
#define STARTUP_DELAY_MS    2000    // Delay before enabling watchdog
#define UNDERVOLT_THRESHOLD 110     // ~10.5V (ADC counts, 12V system)
#define UNDERVOLT_HYSTERESIS 10

// State machine
typedef enum {
    STATE_STARTUP,
    STATE_RUNNING,
    STATE_WAIT_HEARTBEAT,
    STATE_RESETTING,
    STATE_UNDERVOLT,
    STATE_SHUTDOWN
} system_state_t;

// Global state
volatile system_state_t state = STATE_STARTUP;
volatile uint16_t heartbeat_counter = 0;
volatile uint16_t tick_counter = 0;
volatile uint8_t reset_count = 0;
volatile uint8_t voltage_adc = 0;
volatile uint8_t current_adc = 0;
volatile uint8_t i2c_register = 0;
volatile uint8_t undervolt_flag = 0;

// I2C register map (read-only)
#define REG_STATE       0x00
#define REG_RESET_COUNT 0x01
#define REG_VOLTAGE     0x02
#define REG_CURRENT     0x03
#define REG_UPTIME_L    0x04
#define REG_UPTIME_H    0x05
#define REG_VERSION     0x0F

#define FIRMWARE_VERSION 0x10

// Timer0 interrupt - 100ms tick
ISR(TIMER0_COMPA_vect) {
    tick_counter++;

    // Check heartbeat
    if (PINB & (1 << PIN_HEARTBEAT)) {
        heartbeat_counter = 0;
    } else {
        if (heartbeat_counter < 0xFFFF) {
            heartbeat_counter++;
        }
    }

    // Read ADC (alternate between voltage and current)
    static uint8_t adc_channel = 0;
    if (adc_channel == 0) {
        ADMUX = (1 << ADLAR) | 2;  // ADC2, left-adjust
        adc_channel = 1;
    } else {
        voltage_adc = ADCH;
        ADMUX = (1 << ADLAR) | 3;  // ADC3, left-adjust
        adc_channel = 0;
        current_adc = ADCH;
    }
    ADCSRA |= (1 << ADSC);  // Start conversion
}

// USI I2C interrupt (simplified - production code would be more robust)
ISR(USI_OVF_vect) {
    uint8_t data = USIDR;

    // Handle I2C communication
    static uint8_t i2c_state = 0;

    if (i2c_state == 0) {
        // Address byte
        if ((data >> 1) == I2C_ADDR) {
            i2c_state = 1;
        }
    } else if (i2c_state == 1) {
        // Register address
        i2c_register = data;
        i2c_state = 2;
    } else {
        // Data read
        switch (i2c_register) {
            case REG_STATE:
                USIDR = state;
                break;
            case REG_RESET_COUNT:
                USIDR = reset_count;
                break;
            case REG_VOLTAGE:
                USIDR = voltage_adc;
                break;
            case REG_CURRENT:
                USIDR = current_adc;
                break;
            case REG_UPTIME_L:
                USIDR = tick_counter & 0xFF;
                break;
            case REG_UPTIME_H:
                USIDR = (tick_counter >> 8) & 0xFF;
                break;
            case REG_VERSION:
                USIDR = FIRMWARE_VERSION;
                break;
            default:
                USIDR = 0xFF;
        }
        i2c_register++;
    }

    USISR = (1 << USIOIF);  // Clear overflow flag
}

void init_hardware(void) {
    // Set pin directions
    DDRB = (1 << PIN_RESET) | (1 << PIN_POWER_EN);

    // Start with reset high (not resetting) and power disabled
    PORTB = (1 << PIN_RESET);

    // Enable pull-up on heartbeat input
    PORTB |= (1 << PIN_HEARTBEAT);

    // Timer0 - 100ms interrupt (8MHz / 1024 / 78 ≈ 100Hz, use compare match)
    TCCR0A = (1 << WGM01);              // CTC mode
    TCCR0B = (1 << CS02) | (1 << CS00); // Prescaler 1024
    OCR0A = 78;                          // ~100ms at 8MHz
    TIMSK = (1 << OCIE0A);              // Enable compare match interrupt

    // ADC setup
    ADMUX = (1 << ADLAR) | 2;           // ADC2, left-adjust, Vcc reference
    ADCSRA = (1 << ADEN) | (1 << ADPS2) | (1 << ADPS1); // Enable, prescaler 64

    // USI for I2C slave (simplified setup)
    USICR = (1 << USISIE) | (1 << USIOIE) | (1 << USIWM1) | (1 << USICS1);

    // Enable interrupts
    sei();
}

void reset_pi(void) {
    // Pull reset low
    PORTB &= ~(1 << PIN_RESET);
    _delay_ms(RESET_PULSE_MS);
    PORTB |= (1 << PIN_RESET);

    reset_count++;
    heartbeat_counter = 0;
}

void enable_power(void) {
    PORTB |= (1 << PIN_POWER_EN);
}

void disable_power(void) {
    PORTB &= ~(1 << PIN_POWER_EN);
}

uint8_t check_voltage(void) {
    if (voltage_adc < UNDERVOLT_THRESHOLD) {
        return 0;  // Undervoltage
    }
    if (voltage_adc > (UNDERVOLT_THRESHOLD + UNDERVOLT_HYSTERESIS)) {
        return 1;  // Voltage OK
    }
    return undervolt_flag ? 0 : 1;  // Hysteresis
}

int main(void) {
    init_hardware();

    // Startup delay
    _delay_ms(STARTUP_DELAY_MS);

    // Enable power to Pis
    enable_power();
    state = STATE_RUNNING;

    // Give Pi time to boot before expecting heartbeat
    heartbeat_counter = 0;
    uint16_t startup_grace = 600;  // 60 seconds grace period

    while (1) {
        // Check voltage first
        if (!check_voltage()) {
            undervolt_flag = 1;
            if (state != STATE_UNDERVOLT && state != STATE_SHUTDOWN) {
                state = STATE_UNDERVOLT;
                // Could add buzzer warning here
            }
        } else {
            undervolt_flag = 0;
            if (state == STATE_UNDERVOLT) {
                state = STATE_RUNNING;
            }
        }

        // State machine
        switch (state) {
            case STATE_RUNNING:
                if (startup_grace > 0) {
                    startup_grace--;
                } else if (heartbeat_counter > HEARTBEAT_TIMEOUT) {
                    state = STATE_RESETTING;
                }
                break;

            case STATE_RESETTING:
                reset_pi();
                state = STATE_WAIT_HEARTBEAT;
                break;

            case STATE_WAIT_HEARTBEAT:
                // Wait for Pi to come back
                if (heartbeat_counter == 0) {
                    state = STATE_RUNNING;
                    startup_grace = 600;  // Another grace period
                } else if (heartbeat_counter > (HEARTBEAT_TIMEOUT * 3)) {
                    // Multiple resets failed, give up
                    state = STATE_SHUTDOWN;
                    disable_power();
                }
                break;

            case STATE_UNDERVOLT:
                // Wait for voltage to recover
                // Could implement shutdown after timeout
                break;

            case STATE_SHUTDOWN:
                // Stay shutdown - requires power cycle to recover
                disable_power();
                break;

            default:
                state = STATE_RUNNING;
        }

        // Sleep until next tick
        set_sleep_mode(SLEEP_MODE_IDLE);
        sleep_mode();
    }

    return 0;
}

/*
 * Pi-side heartbeat code (add to systemd service):
 *
 * #!/bin/bash
 * # /usr/local/bin/openhelm-heartbeat.sh
 * GPIO_PIN=17  # BCM pin connected to ATtiny PB3
 *
 * # Export and configure GPIO
 * echo $GPIO_PIN > /sys/class/gpio/export 2>/dev/null
 * echo out > /sys/class/gpio/gpio$GPIO_PIN/direction
 *
 * # Toggle heartbeat every second
 * while true; do
 *     echo 1 > /sys/class/gpio/gpio$GPIO_PIN/value
 *     sleep 0.5
 *     echo 0 > /sys/class/gpio/gpio$GPIO_PIN/value
 *     sleep 0.5
 * done
 */

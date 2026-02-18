/*
 * OpenHelm Power HAT - ATtiny85 Shutdown Controller
 * 
 * Monitors input voltage and manages graceful Pi shutdown
 * when power is removed or voltage drops.
 * 
 * Pinout:
 *   PB0 - Shutdown signal to Pi (active low)
 *   PB1 - Power OK from Pi (high when running)
 *   PB2 - Main power enable (controls load switch)
 *   PB3 - Voltage sense (ADC3, divided input voltage)
 *   PB4 - Status LED
 */

#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/sleep.h>
#include <util/delay.h>

#define PIN_SHUTDOWN    PB0
#define PIN_PI_OK       PB1
#define PIN_POWER_EN    PB2
#define PIN_VSENSE      PB3
#define PIN_LED         PB4

#define THRESHOLD_LOW   1100  // ~8V - start shutdown
#define SHUTDOWN_TIMEOUT_MS  30000

typedef enum {
    STATE_STARTUP,
    STATE_RUNNING,
    STATE_SHUTDOWN,
    STATE_POWER_OFF
} state_t;

volatile state_t state = STATE_STARTUP;
volatile uint16_t shutdown_timer = 0;

void adc_init(void) {
    ADMUX = (1 << MUX1) | (1 << MUX0);
    ADCSRA = (1 << ADEN) | (1 << ADPS2) | (1 << ADPS1);
}

uint16_t adc_read(void) {
    ADCSRA |= (1 << ADSC);
    while (ADCSRA & (1 << ADSC));
    return ADC;
}

uint16_t adc_read_avg(uint8_t samples) {
    uint32_t sum = 0;
    for (uint8_t i = 0; i < samples; i++) {
        sum += adc_read();
        _delay_us(100);
    }
    return sum / samples;
}

void timer_init(void) {
    TCCR0A = (1 << WGM01);
    TCCR0B = (1 << CS01) | (1 << CS00);
    OCR0A = 124;
    TIMSK = (1 << OCIE0A);
}

ISR(TIMER0_COMPA_vect) {
    if (shutdown_timer > 0) shutdown_timer--;
}

void led_set(uint8_t on) {
    if (on) PORTB |= (1 << PIN_LED);
    else PORTB &= ~(1 << PIN_LED);
}

void signal_shutdown(void) { PORTB &= ~(1 << PIN_SHUTDOWN); }
void release_shutdown(void) { PORTB |= (1 << PIN_SHUTDOWN); }
uint8_t pi_is_ok(void) { return (PINB & (1 << PIN_PI_OK)) ? 1 : 0; }
void power_off(void) { PORTB &= ~(1 << PIN_POWER_EN); }
void power_on(void) { PORTB |= (1 << PIN_POWER_EN); }

void init(void) {
    DDRB = (1 << PIN_SHUTDOWN) | (1 << PIN_POWER_EN) | (1 << PIN_LED);
    release_shutdown();
    power_on();
    led_set(0);
    adc_init();
    timer_init();
    sei();
}

int main(void) {
    init();
    
    uint16_t voltage;
    uint8_t low_voltage_count = 0;
    uint8_t led_state = 0;
    uint16_t led_timer = 0;
    
    while (1) {
        voltage = adc_read_avg(8);
        
        switch (state) {
            case STATE_STARTUP:
                if (++led_timer >= 100) {
                    led_timer = 0;
                    led_state = !led_state;
                    led_set(led_state);
                }
                if (pi_is_ok()) {
                    state = STATE_RUNNING;
                    led_set(1);
                }
                break;
                
            case STATE_RUNNING:
                led_set(1);
                if (voltage < THRESHOLD_LOW) {
                    low_voltage_count++;
                    if (low_voltage_count >= 10) {
                        state = STATE_SHUTDOWN;
                        signal_shutdown();
                        shutdown_timer = SHUTDOWN_TIMEOUT_MS;
                    }
                } else {
                    low_voltage_count = 0;
                }
                break;
                
            case STATE_SHUTDOWN:
                if (++led_timer >= 500) {
                    led_timer = 0;
                    led_state = !led_state;
                    led_set(led_state);
                }
                if (!pi_is_ok() || shutdown_timer == 0) {
                    state = STATE_POWER_OFF;
                }
                break;
                
            case STATE_POWER_OFF:
                led_set(0);
                power_off();
                set_sleep_mode(SLEEP_MODE_PWR_DOWN);
                sleep_enable();
                sleep_cpu();
                break;
        }
        _delay_ms(1);
    }
    return 0;
}

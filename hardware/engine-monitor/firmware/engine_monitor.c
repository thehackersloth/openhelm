/*
 * OpenHelm Engine Monitor Firmware
 * STM32G071RB-based universal engine monitoring
 *
 * Supports:
 * - NMEA 2000 modern engines (CAN bus)
 * - Legacy analog senders (Lehman, VDO, etc.)
 * - Custom engine swaps (OM616 Mercedes diesel)
 *
 * Inputs:
 * - RPM (W-terminal, magnetic pickup, or CAN)
 * - Oil pressure (0-5V or resistive 10-180 ohm)
 * - Coolant temperature (NTC thermistor)
 * - Exhaust gas temperature (K-type thermocouple)
 * - Fuel level (resistive or capacitive)
 * - Alternator voltage/current
 *
 * Outputs:
 * - I2C/SPI to Raspberry Pi
 * - NMEA 2000 (PGN 127488, 127489, 127493)
 * - Alarm outputs (buzzer, lamp)
 *
 * Build: STM32CubeIDE or platformio
 */

#include "stm32g0xx_hal.h"
#include <string.h>
#include <math.h>

// Engine profile structure - stored in EEPROM
typedef struct {
    char name[16];              // Engine name
    uint8_t cylinders;          // Number of cylinders
    uint8_t strokes;            // 2 or 4 stroke
    float pulses_per_rev;       // W-terminal pulses per revolution

    // Temperature sensor calibration (Steinhart-Hart coefficients)
    float coolant_a, coolant_b, coolant_c;
    float oil_temp_a, oil_temp_b, oil_temp_c;

    // Pressure sender calibration (resistance to pressure)
    float oil_press_r1, oil_press_p1;   // Point 1 (empty/low)
    float oil_press_r2, oil_press_p2;   // Point 2 (full/high)

    // Fuel level calibration
    float fuel_r_empty, fuel_r_full;

    // Alarm thresholds
    float coolant_warn, coolant_alarm;  // Celsius
    float oil_press_warn, oil_press_alarm; // PSI
    float rpm_max;
    float exhaust_warn, exhaust_alarm;  // Celsius
} engine_profile_t;

// Predefined engine profiles
const engine_profile_t profile_lehman = {
    .name = "Ford Lehman",
    .cylinders = 6,
    .strokes = 4,
    .pulses_per_rev = 3.0,  // W-terminal

    // VDO 323-801-001-022 temp sender (10K NTC)
    .coolant_a = 0.001129148,
    .coolant_b = 0.000234125,
    .coolant_c = 0.0000000876741,

    .oil_temp_a = 0.001129148,
    .oil_temp_b = 0.000234125,
    .oil_temp_c = 0.0000000876741,

    // VDO oil pressure sender 0-80 PSI (10-180 ohm)
    .oil_press_r1 = 10.0, .oil_press_p1 = 0.0,
    .oil_press_r2 = 180.0, .oil_press_p2 = 80.0,

    // Fuel sender (240-33 ohm)
    .fuel_r_empty = 240.0,
    .fuel_r_full = 33.0,

    // Alarm thresholds
    .coolant_warn = 85.0, .coolant_alarm = 95.0,
    .oil_press_warn = 25.0, .oil_press_alarm = 15.0,
    .rpm_max = 2500.0,
    .exhaust_warn = 450.0, .exhaust_alarm = 550.0
};

const engine_profile_t profile_om616 = {
    .name = "OM616 Diesel",
    .cylinders = 4,
    .strokes = 4,
    .pulses_per_rev = 2.0,  // Alternator W-terminal

    // Mercedes oil temp sender
    .coolant_a = 0.001125308,
    .coolant_b = 0.000234711,
    .coolant_c = 0.0000000857561,

    .oil_temp_a = 0.001125308,
    .oil_temp_b = 0.000234711,
    .oil_temp_c = 0.0000000857561,

    // Mercedes oil pressure sender (different curve)
    .oil_press_r1 = 8.0, .oil_press_p1 = 0.0,
    .oil_press_r2 = 180.0, .oil_press_p2 = 100.0,  // 100 PSI

    // Fuel sender
    .fuel_r_empty = 200.0,
    .fuel_r_full = 30.0,

    // OM616 specific thresholds
    .coolant_warn = 90.0, .coolant_alarm = 100.0,
    .oil_press_warn = 20.0, .oil_press_alarm = 10.0,
    .rpm_max = 4200.0,  // Red line
    .exhaust_warn = 400.0, .exhaust_alarm = 500.0
};

const engine_profile_t profile_nmea2000 = {
    .name = "NMEA 2000",
    .cylinders = 0,  // Read from CAN
    .strokes = 4,
    .pulses_per_rev = 0,  // Not used - RPM from CAN

    // Not used for NMEA 2000 - sensors on engine ECU
    .coolant_a = 0, .coolant_b = 0, .coolant_c = 0,
    .oil_temp_a = 0, .oil_temp_b = 0, .oil_temp_c = 0,
    .oil_press_r1 = 0, .oil_press_p1 = 0,
    .oil_press_r2 = 0, .oil_press_p2 = 0,
    .fuel_r_empty = 0, .fuel_r_full = 0,

    // Generic thresholds (override from NMEA 2000 data)
    .coolant_warn = 95.0, .coolant_alarm = 105.0,
    .oil_press_warn = 25.0, .oil_press_alarm = 15.0,
    .rpm_max = 4000.0,
    .exhaust_warn = 450.0, .exhaust_alarm = 550.0
};

// Global state
volatile engine_profile_t *active_profile = &profile_lehman;
volatile uint32_t rpm_pulse_count = 0;
volatile uint32_t rpm_last_calc = 0;
volatile float current_rpm = 0;

typedef struct {
    float rpm;
    float coolant_temp;     // Celsius
    float oil_temp;         // Celsius
    float oil_pressure;     // PSI
    float exhaust_temp;     // Celsius
    float fuel_level;       // 0-100%
    float alternator_volts;
    float alternator_amps;
    uint32_t engine_hours;  // Total hours * 10 (0.1 hour resolution)
    uint8_t alarms;         // Alarm flags
} engine_data_t;

volatile engine_data_t engine = {0};

// Alarm flags
#define ALARM_COOLANT_WARN  0x01
#define ALARM_COOLANT_HIGH  0x02
#define ALARM_OIL_WARN      0x04
#define ALARM_OIL_LOW       0x08
#define ALARM_OVERSPEED     0x10
#define ALARM_EXHAUST_HIGH  0x20
#define ALARM_NO_CHARGE     0x40

// RPM pulse interrupt
void rpm_pulse_handler(void) {
    rpm_pulse_count++;
}

// Calculate RPM from pulse count
void calculate_rpm(void) {
    uint32_t now = HAL_GetTick();
    uint32_t elapsed = now - rpm_last_calc;

    if (elapsed >= 500) {  // Calculate every 500ms
        float pulses = (float)rpm_pulse_count;
        float seconds = (float)elapsed / 1000.0f;
        float revs_per_sec = pulses / (active_profile->pulses_per_rev * seconds);
        current_rpm = revs_per_sec * 60.0f;

        rpm_pulse_count = 0;
        rpm_last_calc = now;

        engine.rpm = current_rpm;
    }
}

// Steinhart-Hart temperature calculation
float calc_temperature(float resistance, float a, float b, float c) {
    if (resistance <= 0) return -273.15;  // Open circuit

    float log_r = logf(resistance);
    float temp_k = 1.0f / (a + b * log_r + c * log_r * log_r * log_r);
    return temp_k - 273.15f;  // Convert to Celsius
}

// Calculate resistance from ADC voltage divider
float calc_resistance(uint16_t adc_value, float r_ref) {
    if (adc_value == 0) return 999999.0f;  // Open circuit
    if (adc_value >= 4095) return 0.0f;    // Short circuit

    // Voltage divider: R_sensor = R_ref * (V_adc / (V_ref - V_adc))
    float v_ratio = (float)adc_value / 4095.0f;
    return r_ref * v_ratio / (1.0f - v_ratio);
}

// Linear interpolation for pressure
float calc_pressure(float resistance, float r1, float p1, float r2, float p2) {
    if (r2 == r1) return p1;
    float slope = (p2 - p1) / (r2 - r1);
    return p1 + slope * (resistance - r1);
}

// Read analog sensors
void read_analog_sensors(void) {
    // These would come from ADS1115 via I2C in real implementation
    // Placeholder ADC reads
    uint16_t coolant_adc = 2048;  // HAL_ADC_GetValue(&hadc1);
    uint16_t oil_temp_adc = 2048;
    uint16_t oil_press_adc = 2048;
    uint16_t fuel_adc = 2048;

    // Calculate coolant temperature
    float coolant_r = calc_resistance(coolant_adc, 2490.0);  // 2.49K reference
    engine.coolant_temp = calc_temperature(coolant_r,
        active_profile->coolant_a,
        active_profile->coolant_b,
        active_profile->coolant_c);

    // Calculate oil temperature
    float oil_temp_r = calc_resistance(oil_temp_adc, 2490.0);
    engine.oil_temp = calc_temperature(oil_temp_r,
        active_profile->oil_temp_a,
        active_profile->oil_temp_b,
        active_profile->oil_temp_c);

    // Calculate oil pressure
    float oil_press_r = calc_resistance(oil_press_adc, 47.0);  // 47 ohm reference
    engine.oil_pressure = calc_pressure(oil_press_r,
        active_profile->oil_press_r1, active_profile->oil_press_p1,
        active_profile->oil_press_r2, active_profile->oil_press_p2);

    // Calculate fuel level
    float fuel_r = calc_resistance(fuel_adc, 47.0);
    engine.fuel_level = 100.0f * (fuel_r - active_profile->fuel_r_empty) /
                        (active_profile->fuel_r_full - active_profile->fuel_r_empty);
    if (engine.fuel_level < 0) engine.fuel_level = 0;
    if (engine.fuel_level > 100) engine.fuel_level = 100;
}

// Read exhaust temperature from MAX31855
void read_exhaust_temp(void) {
    // MAX31855 SPI read (placeholder)
    // uint32_t raw = spi_read_max31855();
    // engine.exhaust_temp = (raw >> 18) * 0.25;  // 0.25C per bit
    engine.exhaust_temp = 350.0;  // Placeholder
}

// Read alternator via INA219
void read_alternator(void) {
    // INA219 I2C read (placeholder)
    // engine.alternator_volts = ina219_read_bus_voltage();
    // engine.alternator_amps = ina219_read_current();
    engine.alternator_volts = 14.2;
    engine.alternator_amps = 35.0;
}

// Check alarm conditions
void check_alarms(void) {
    engine.alarms = 0;

    // Coolant temperature
    if (engine.coolant_temp >= active_profile->coolant_alarm) {
        engine.alarms |= ALARM_COOLANT_HIGH;
    } else if (engine.coolant_temp >= active_profile->coolant_warn) {
        engine.alarms |= ALARM_COOLANT_WARN;
    }

    // Oil pressure (only when engine running)
    if (engine.rpm > 400) {
        if (engine.oil_pressure <= active_profile->oil_press_alarm) {
            engine.alarms |= ALARM_OIL_LOW;
        } else if (engine.oil_pressure <= active_profile->oil_press_warn) {
            engine.alarms |= ALARM_OIL_WARN;
        }
    }

    // Overspeed
    if (engine.rpm >= active_profile->rpm_max) {
        engine.alarms |= ALARM_OVERSPEED;
    }

    // Exhaust temperature
    if (engine.exhaust_temp >= active_profile->exhaust_alarm) {
        engine.alarms |= ALARM_EXHAUST_HIGH;
    }

    // Alternator not charging (when engine running)
    if (engine.rpm > 600 && engine.alternator_volts < 13.0) {
        engine.alarms |= ALARM_NO_CHARGE;
    }
}

// Update engine hours counter
void update_engine_hours(void) {
    static uint32_t last_update = 0;
    uint32_t now = HAL_GetTick();

    // Update every 6 seconds (0.1 hour = 6 minutes, sample every 6 sec)
    if (now - last_update >= 6000) {
        if (engine.rpm > 100) {
            engine.engine_hours++;  // Increment 0.1 hour counter
            // TODO: Save to FRAM periodically
        }
        last_update = now;
    }
}

// NMEA 2000 CAN receive handler
void can_receive_handler(uint32_t pgn, uint8_t *data, uint8_t len) {
    switch (pgn) {
        case 127488:  // Engine Parameters, Rapid Update
            // Bytes 0-1: Engine speed (0.25 RPM/bit)
            engine.rpm = ((data[1] << 8) | data[0]) * 0.25f;
            break;

        case 127489:  // Engine Parameters, Dynamic
            // Byte 0-1: Oil pressure (100 Pa/bit)
            engine.oil_pressure = ((data[1] << 8) | data[0]) * 0.0145f;  // Convert to PSI
            // Byte 2-3: Oil temp (0.1K/bit)
            engine.oil_temp = ((data[3] << 8) | data[2]) * 0.1f - 273.15f;
            // Byte 4-5: Coolant temp (0.01K/bit)
            engine.coolant_temp = ((data[5] << 8) | data[4]) * 0.01f - 273.15f;
            break;

        case 127493:  // Transmission Parameters
            // Handle gear position, etc.
            break;
    }
}

// Send NMEA 2000 engine data
void send_nmea2000_data(void) {
    // PGN 127488: Engine Parameters, Rapid Update
    uint8_t pgn_127488[8] = {0};
    uint16_t rpm_n2k = (uint16_t)(engine.rpm * 4.0f);  // 0.25 RPM/bit
    pgn_127488[0] = rpm_n2k & 0xFF;
    pgn_127488[1] = (rpm_n2k >> 8) & 0xFF;
    // TODO: CAN transmit

    // PGN 127489: Engine Parameters, Dynamic
    uint8_t pgn_127489[26] = {0};
    uint16_t oil_p = (uint16_t)(engine.oil_pressure / 0.0145f);
    uint16_t oil_t = (uint16_t)((engine.oil_temp + 273.15f) * 10.0f);
    uint16_t cool_t = (uint16_t)((engine.coolant_temp + 273.15f) * 100.0f);
    pgn_127489[0] = oil_p & 0xFF;
    pgn_127489[1] = (oil_p >> 8) & 0xFF;
    pgn_127489[2] = oil_t & 0xFF;
    pgn_127489[3] = (oil_t >> 8) & 0xFF;
    pgn_127489[4] = cool_t & 0xFF;
    pgn_127489[5] = (cool_t >> 8) & 0xFF;
    // TODO: CAN transmit
}

int main(void) {
    HAL_Init();
    // SystemClock_Config();  // Configure clocks

    // Initialize peripherals
    // MX_GPIO_Init();
    // MX_ADC1_Init();
    // MX_FDCAN1_Init();
    // MX_I2C1_Init();
    // MX_SPI1_Init();

    // Select engine profile based on jumper or EEPROM
    // active_profile = &profile_om616;

    while (1) {
        // Calculate RPM from pulses
        calculate_rpm();

        // Read analog sensors
        read_analog_sensors();

        // Read thermocouple
        read_exhaust_temp();

        // Read alternator
        read_alternator();

        // Check alarms
        check_alarms();

        // Update engine hours
        update_engine_hours();

        // Send NMEA 2000 data
        send_nmea2000_data();

        // TODO: Respond to I2C/SPI requests from Pi

        HAL_Delay(50);  // 20Hz update rate
    }
}

/*
 * Wiring Guide:
 *
 * LEHMAN ENGINE:
 * - W-terminal → RPM input (green)
 * - Oil pressure sender → 47 ohm + ADC (gray)
 * - Coolant sender → 2.49K + ADC (blue)
 * - Fuel sender → 47 ohm + ADC (pink)
 * - Alternator → INA219 shunt (yellow/red)
 *
 * OM616 SWAP:
 * - VW/Bosch alternator W-terminal → RPM input
 * - Mercedes oil pressure sender (M10x1) → 47 ohm + ADC
 * - Mercedes coolant sender → 2.49K + ADC
 * - Add exhaust thermocouple to manifold
 *
 * NMEA 2000:
 * - Connect to backbone via M12 connector
 * - Set profile jumper to NMEA2000
 * - All data from CAN bus, analog inputs unused
 */

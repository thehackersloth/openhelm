/*
 * OpenHelm Ultrasonic Wind Sensor
 * STM32G071 Firmware
 *
 * Time-of-flight measurement for wind speed and direction
 */

#include "stm32g0xx_hal.h"
#include <math.h>
#include <string.h>
#include <stdio.h>

// =============================================================================
// CONFIGURATION
// =============================================================================

// Transducer arrangement
// Looking down from above:
//       North (0)
//   West (3)   East (1)
//       South (2)

#define TRANSDUCER_COUNT    4
#define TRANSDUCER_NORTH    0
#define TRANSDUCER_EAST     1
#define TRANSDUCER_SOUTH    2
#define TRANSDUCER_WEST     3

// Physical dimensions
#define TRANSDUCER_SPACING  0.10f   // 10cm between opposing transducers

// Ultrasonic frequency
#define ULTRASONIC_FREQ     40000   // 40 kHz

// Speed of sound at 20°C
#define SPEED_OF_SOUND_20C  343.0f  // m/s

// Measurement parameters
#define BURST_CYCLES        8       // TX burst length
#define SAMPLE_RATE         1000000 // 1 MHz timer
#define UPDATE_RATE_HZ      10      // Wind updates per second

// Averaging
#define AVERAGING_SAMPLES   8

// =============================================================================
// DATA STRUCTURES
// =============================================================================

typedef struct {
    float speed_ms;         // Wind speed in m/s
    float angle_deg;        // Apparent wind angle (0=bow, positive=starboard)
    float speed_kn;         // Wind speed in knots
    float temperature_c;    // Air temperature
    float humidity_pct;     // Relative humidity
    uint8_t valid;          // Data validity flag
    uint32_t timestamp;     // Measurement time
} wind_data_t;

typedef struct {
    float heading_offset;   // Compass offset correction
    float speed_factor;     // Speed calibration factor
    float tilt_x;          // Roll angle (degrees)
    float tilt_y;          // Pitch angle (degrees)
} calibration_t;

typedef struct {
    uint32_t tof_ns[4];    // Time-of-flight in nanoseconds
    float velocity[4];      // Wind component velocities
} measurement_t;

// =============================================================================
// GLOBALS
// =============================================================================

static wind_data_t current_wind;
static calibration_t calibration;
static measurement_t measurements[AVERAGING_SAMPLES];
static uint8_t measurement_index = 0;

// NMEA output buffer
static char nmea_buffer[128];

// Hardware handles (from STM32CubeMX)
// extern TIM_HandleTypeDef htim1;  // Burst generation
// extern TIM_HandleTypeDef htim2;  // ToF capture
// extern I2C_HandleTypeDef hi2c1;  // Sensors
// extern UART_HandleTypeDef huart2; // RS-485

// =============================================================================
// SPEED OF SOUND
// =============================================================================

float calculate_speed_of_sound(float temperature_c, float humidity_pct) {
    /*
     * Calculate speed of sound in air with temperature
     * and humidity correction
     *
     * c = 331.3 * sqrt(1 + T/273.15)
     *
     * Humidity correction (approximate):
     * c_humid = c * (1 + 0.0016 * humidity / 100)
     */
    float c = 331.3f * sqrtf(1.0f + temperature_c / 273.15f);
    float c_humid = c * (1.0f + 0.0016f * humidity_pct);
    return c_humid;
}

// =============================================================================
// TIME OF FLIGHT MEASUREMENT
// =============================================================================

void send_burst(uint8_t transducer) {
    /*
     * Send ultrasonic burst from specified transducer
     */
    // Select transducer via MUX
    // HAL_GPIO_WritePin(MUX_A_Port, MUX_A_Pin, (transducer >> 0) & 1);
    // HAL_GPIO_WritePin(MUX_B_Port, MUX_B_Pin, (transducer >> 1) & 1);

    // Enable TX
    // HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_1);

    // Wait for burst completion
    HAL_Delay(1);  // ~40 cycles at 40kHz = 1ms

    // Disable TX
    // HAL_TIM_PWM_Stop(&htim1, TIM_CHANNEL_1);
}

uint32_t measure_tof(uint8_t tx_transducer, uint8_t rx_transducer) {
    /*
     * Measure time-of-flight from TX to RX transducer
     * Returns time in nanoseconds
     */
    uint32_t start_time;
    uint32_t end_time;

    // Reset timer
    // __HAL_TIM_SET_COUNTER(&htim2, 0);

    // Record start time
    start_time = HAL_GetTick() * 1000;  // Convert to us

    // Send burst
    send_burst(tx_transducer);

    // Wait for reception on RX transducer
    // In real implementation, use timer capture interrupt
    // Here simplified with polling
    uint32_t timeout = 1000;  // 1ms timeout (~30cm max distance)
    uint32_t elapsed = 0;

    while (elapsed < timeout) {
        // Check comparator output
        // if (HAL_GPIO_ReadPin(COMP_OUT_Port, COMP_OUT_Pin) == GPIO_PIN_SET) {
        //     end_time = __HAL_TIM_GET_COUNTER(&htim2);
        //     break;
        // }
        elapsed++;
    }

    // Calculate ToF in nanoseconds
    // Each timer tick is 1us with prescaler
    end_time = start_time + elapsed;
    uint32_t tof_ns = (end_time - start_time) * 1000;

    return tof_ns;
}

// =============================================================================
// WIND CALCULATION
// =============================================================================

void measure_wind_component(uint8_t axis, float *velocity, float speed_of_sound) {
    /*
     * Measure wind component along one axis
     *
     * axis 0: North-South
     * axis 1: East-West
     */
    uint8_t tx1, tx2;
    uint32_t tof_forward, tof_reverse;

    if (axis == 0) {
        tx1 = TRANSDUCER_NORTH;
        tx2 = TRANSDUCER_SOUTH;
    } else {
        tx1 = TRANSDUCER_EAST;
        tx2 = TRANSDUCER_WEST;
    }

    // Measure in both directions
    tof_forward = measure_tof(tx1, tx2);   // N->S or E->W
    tof_reverse = measure_tof(tx2, tx1);   // S->N or W->E

    // Convert to seconds
    float t_fwd = tof_forward * 1e-9f;
    float t_rev = tof_reverse * 1e-9f;

    // Avoid division by zero
    if (t_fwd < 1e-6f || t_rev < 1e-6f) {
        *velocity = 0;
        return;
    }

    /*
     * Wind velocity calculation:
     *
     * t_fwd = d / (c + v)  (sound travels with wind)
     * t_rev = d / (c - v)  (sound travels against wind)
     *
     * Solving for v:
     * v = (d/2) * (1/t_fwd - 1/t_rev)
     */
    *velocity = (TRANSDUCER_SPACING / 2.0f) * (1.0f/t_fwd - 1.0f/t_rev);
}

void calculate_wind(void) {
    /*
     * Calculate wind speed and direction from component velocities
     */
    float temperature = current_wind.temperature_c;
    float humidity = current_wind.humidity_pct;
    float c = calculate_speed_of_sound(temperature, humidity);

    float v_ns, v_ew;

    // Measure both components
    measure_wind_component(0, &v_ns, c);  // North-South
    measure_wind_component(1, &v_ew, c);  // East-West

    // Store in circular buffer
    measurements[measurement_index].velocity[0] = v_ns;
    measurements[measurement_index].velocity[1] = v_ew;
    measurement_index = (measurement_index + 1) % AVERAGING_SAMPLES;

    // Average over samples
    float avg_ns = 0, avg_ew = 0;
    for (int i = 0; i < AVERAGING_SAMPLES; i++) {
        avg_ns += measurements[i].velocity[0];
        avg_ew += measurements[i].velocity[1];
    }
    avg_ns /= AVERAGING_SAMPLES;
    avg_ew /= AVERAGING_SAMPLES;

    // Calculate speed and angle
    float speed = sqrtf(avg_ns * avg_ns + avg_ew * avg_ew);
    float angle = atan2f(avg_ew, avg_ns) * 180.0f / M_PI;

    // Apply calibration
    speed *= calibration.speed_factor;
    angle += calibration.heading_offset;

    // Normalize angle to 0-360
    while (angle < 0) angle += 360.0f;
    while (angle >= 360) angle -= 360.0f;

    // Apply tilt compensation
    angle = compensate_tilt(angle, calibration.tilt_x, calibration.tilt_y);

    // Store results
    current_wind.speed_ms = speed;
    current_wind.speed_kn = speed * 1.94384f;  // m/s to knots
    current_wind.angle_deg = angle;
    current_wind.valid = (speed >= 0 && speed < 100);  // Sanity check
    current_wind.timestamp = HAL_GetTick();
}

float compensate_tilt(float angle, float roll, float pitch) {
    /*
     * Compensate wind angle for boat heel/pitch
     * Simplified 2D correction
     */
    // Convert to radians
    float angle_rad = angle * M_PI / 180.0f;
    float roll_rad = roll * M_PI / 180.0f;

    // Apply roll compensation
    // When heeled, horizontal wind component appears rotated
    float corrected = atan2f(sinf(angle_rad) * cosf(roll_rad),
                             cosf(angle_rad));

    return corrected * 180.0f / M_PI;
}

// =============================================================================
// SENSOR READING
// =============================================================================

void read_temperature_humidity(void) {
    /*
     * Read SHT40 temperature and humidity sensor
     */
    uint8_t cmd = 0xFD;  // High precision measurement
    uint8_t data[6];

    // HAL_I2C_Master_Transmit(&hi2c1, 0x44 << 1, &cmd, 1, 100);
    HAL_Delay(10);  // Measurement time
    // HAL_I2C_Master_Receive(&hi2c1, 0x44 << 1, data, 6, 100);

    // Parse temperature (big-endian)
    uint16_t t_raw = (data[0] << 8) | data[1];
    current_wind.temperature_c = -45.0f + 175.0f * (t_raw / 65535.0f);

    // Parse humidity
    uint16_t h_raw = (data[3] << 8) | data[4];
    current_wind.humidity_pct = -6.0f + 125.0f * (h_raw / 65535.0f);

    // Clamp humidity
    if (current_wind.humidity_pct < 0) current_wind.humidity_pct = 0;
    if (current_wind.humidity_pct > 100) current_wind.humidity_pct = 100;
}

void read_compass(float *heading) {
    /*
     * Read BMM150 magnetometer for heading
     */
    // Simplified - in practice, need full calibration
    uint8_t data[8];

    // HAL_I2C_Mem_Read(&hi2c1, 0x10 << 1, 0x42, 1, data, 8, 100);

    int16_t x = (data[1] << 8) | data[0];
    int16_t y = (data[3] << 8) | data[2];

    *heading = atan2f((float)y, (float)x) * 180.0f / M_PI;
    if (*heading < 0) *heading += 360.0f;
}

void read_imu(float *roll, float *pitch) {
    /*
     * Read BMI088 IMU for tilt compensation
     */
    uint8_t data[6];

    // Read accelerometer
    // HAL_I2C_Mem_Read(&hi2c1, 0x18 << 1, 0x12, 1, data, 6, 100);

    int16_t ax = (data[1] << 8) | data[0];
    int16_t ay = (data[3] << 8) | data[2];
    int16_t az = (data[5] << 8) | data[4];

    // Calculate roll and pitch from accelerometer
    *roll = atan2f((float)ay, (float)az) * 180.0f / M_PI;
    *pitch = atan2f(-(float)ax, sqrtf((float)ay*ay + (float)az*az)) * 180.0f / M_PI;
}

// =============================================================================
// NMEA OUTPUT
// =============================================================================

uint8_t nmea_checksum(const char *sentence) {
    uint8_t checksum = 0;
    for (int i = 1; sentence[i] != '*' && sentence[i] != '\0'; i++) {
        checksum ^= sentence[i];
    }
    return checksum;
}

void send_nmea_mwv(void) {
    /*
     * Send MWV - Wind Speed and Angle (Relative)
     * $IIMWV,angle,R,speed,N,A*XX
     */
    sprintf(nmea_buffer, "$IIMWV,%.1f,R,%.1f,N,A*",
            current_wind.angle_deg,
            current_wind.speed_kn);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[8];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // HAL_UART_Transmit(&huart2, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

void send_nmea_vwr(void) {
    /*
     * Send VWR - Relative Wind Speed and Angle
     * $IIVWR,angle,L/R,speed_kn,N,speed_ms,M,speed_kmh,K*XX
     */
    float angle = current_wind.angle_deg;
    char side = 'R';  // Right of bow

    // Convert to 0-180 with L/R indicator
    if (angle > 180) {
        angle = 360 - angle;
        side = 'L';
    }

    float speed_kmh = current_wind.speed_ms * 3.6f;

    sprintf(nmea_buffer, "$IIVWR,%.1f,%c,%.1f,N,%.1f,M,%.1f,K*",
            angle, side,
            current_wind.speed_kn,
            current_wind.speed_ms,
            speed_kmh);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[8];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // HAL_UART_Transmit(&huart2, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

void send_nmea_xdr_temp(void) {
    /*
     * Send XDR with temperature and humidity
     * $IIXDR,C,temp,C,ENV_OUTAIR_T,H,humidity,P,ENV_OUTAIR_H*XX
     */
    sprintf(nmea_buffer, "$IIXDR,C,%.1f,C,ENV_OUTAIR_T,H,%.1f,P,ENV_OUTAIR_H*",
            current_wind.temperature_c,
            current_wind.humidity_pct);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[8];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // HAL_UART_Transmit(&huart2, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

// =============================================================================
// MAIN
// =============================================================================

void wind_sensor_init(void) {
    // Default calibration
    calibration.heading_offset = 0.0f;
    calibration.speed_factor = 1.0f;
    calibration.tilt_x = 0.0f;
    calibration.tilt_y = 0.0f;

    // Initialize wind data
    current_wind.speed_ms = 0;
    current_wind.angle_deg = 0;
    current_wind.speed_kn = 0;
    current_wind.temperature_c = 20.0f;
    current_wind.humidity_pct = 50.0f;
    current_wind.valid = 0;

    // Clear measurement buffer
    memset(measurements, 0, sizeof(measurements));
    measurement_index = 0;
}

void wind_sensor_task(void) {
    /*
     * Main wind sensor task
     * Call at UPDATE_RATE_HZ
     */
    static uint32_t last_update = 0;
    uint32_t now = HAL_GetTick();

    if (now - last_update >= (1000 / UPDATE_RATE_HZ)) {
        last_update = now;

        // Read sensors
        read_temperature_humidity();
        read_imu(&calibration.tilt_x, &calibration.tilt_y);

        // Calculate wind
        calculate_wind();

        // Output NMEA
        if (current_wind.valid) {
            send_nmea_mwv();
            send_nmea_vwr();
        }

        // Temperature every 10 updates
        static uint8_t temp_counter = 0;
        if (++temp_counter >= 10) {
            temp_counter = 0;
            send_nmea_xdr_temp();
        }
    }
}

// =============================================================================
// CALIBRATION
// =============================================================================

void wind_sensor_set_heading_offset(float offset) {
    calibration.heading_offset = offset;
}

void wind_sensor_set_speed_factor(float factor) {
    calibration.speed_factor = factor;
}

// =============================================================================
// GETTERS
// =============================================================================

float wind_get_speed_kn(void) {
    return current_wind.speed_kn;
}

float wind_get_speed_ms(void) {
    return current_wind.speed_ms;
}

float wind_get_angle(void) {
    return current_wind.angle_deg;
}

float wind_get_temperature(void) {
    return current_wind.temperature_c;
}

float wind_get_humidity(void) {
    return current_wind.humidity_pct;
}

uint8_t wind_is_valid(void) {
    return current_wind.valid;
}

/*
 * OpenHelm Sonar/Depth Sounder Interface
 * STM32G474 Firmware
 *
 * CHIRP sonar with fishfinder capability
 */

#include "stm32g4xx_hal.h"
#include <math.h>
#include <string.h>
#include <stdio.h>

// =============================================================================
// CONFIGURATION
// =============================================================================

// Sonar frequencies
#define FREQ_50KHZ          50000
#define FREQ_200KHZ         200000

// CHIRP parameters
#define CHIRP_50_START      42000
#define CHIRP_50_END        58000
#define CHIRP_200_START     180000
#define CHIRP_200_END       220000

// Sample rate
#define ADC_SAMPLE_RATE     40000000    // 40 MSPS
#define PING_RATE           10          // 10 Hz

// Max depth
#define MAX_DEPTH_M         600.0f
#define SPEED_OF_SOUND      1500.0f     // m/s in seawater

// ADC buffer
#define ADC_BUFFER_SIZE     8192

// =============================================================================
// DATA STRUCTURES
// =============================================================================

typedef enum {
    SONAR_IDLE,
    SONAR_TX_50K,
    SONAR_TX_200K,
    SONAR_RX_50K,
    SONAR_RX_200K,
    SONAR_PROCESS
} sonar_state_t;

typedef enum {
    BOTTOM_UNKNOWN,
    BOTTOM_ROCK,
    BOTTOM_SAND,
    BOTTOM_MUD,
    BOTTOM_VEGETATION
} bottom_type_t;

typedef struct {
    float depth_m;              // Depth in meters
    float confidence;           // Detection confidence (0-1)
    bottom_type_t bottom;       // Bottom classification
    float water_temp_c;         // Water temperature
    uint32_t timestamp;         // Tick count
} depth_reading_t;

typedef struct {
    float depth_m;              // Target depth
    float strength;             // Echo strength (0-1)
    float size_cm;              // Estimated size
    uint32_t timestamp;
} fish_target_t;

typedef struct {
    float transducer_offset;    // Below waterline (+) or above (-)
    float keel_offset;          // Depth of keel below transducer
    float shallow_alarm;        // Shallow alarm threshold
    float deep_alarm;           // Deep alarm threshold
    uint8_t dual_freq;          // Use both frequencies
    uint8_t chirp_enabled;      // Use CHIRP mode
    uint8_t fish_symbols;       // Show fish symbols
} sonar_config_t;

// =============================================================================
// GLOBALS
// =============================================================================

static sonar_state_t state = SONAR_IDLE;
static sonar_config_t config;
static depth_reading_t current_depth;
static fish_target_t fish_targets[32];
static uint8_t fish_count = 0;

// ADC buffers (ping-pong)
static uint16_t adc_buffer_a[ADC_BUFFER_SIZE];
static uint16_t adc_buffer_b[ADC_BUFFER_SIZE];
static uint16_t *active_buffer = adc_buffer_a;

// CHIRP waveform tables (generated at startup)
static uint16_t chirp_50k[1024];
static uint16_t chirp_200k[512];

// Matched filter coefficients
static float matched_filter_50k[1024];
static float matched_filter_200k[512];

// NMEA output buffer
static char nmea_buffer[256];

// =============================================================================
// CHIRP GENERATION
// =============================================================================

void generate_chirp_table(uint16_t *table, int len,
                          float f_start, float f_end, float sample_rate) {
    /*
     * Generate linear frequency sweep (CHIRP)
     *
     * phase(t) = 2*pi * (f0*t + k*t^2/2)
     * where k = (f1 - f0) / T
     */
    float duration = len / sample_rate;
    float k = (f_end - f_start) / duration;

    for (int i = 0; i < len; i++) {
        float t = i / sample_rate;
        float phase = 2.0f * M_PI * (f_start * t + 0.5f * k * t * t);
        float sample = sinf(phase);

        // Scale to DAC range (0-4095 for 12-bit)
        table[i] = (uint16_t)((sample + 1.0f) * 2047.5f);
    }
}

void generate_matched_filter(float *filter, uint16_t *chirp, int len) {
    /*
     * Matched filter = time-reversed, conjugate of TX waveform
     * For real signals: just time-reversed
     */
    for (int i = 0; i < len; i++) {
        float sample = (chirp[len - 1 - i] - 2048) / 2048.0f;
        filter[i] = sample;
    }
}

void init_chirp_tables(void) {
    // 50 kHz CHIRP (1ms duration)
    generate_chirp_table(chirp_50k, 1024,
                        CHIRP_50_START, CHIRP_50_END,
                        1000000.0f);
    generate_matched_filter(matched_filter_50k, chirp_50k, 1024);

    // 200 kHz CHIRP (0.5ms duration)
    generate_chirp_table(chirp_200k, 512,
                        CHIRP_200_START, CHIRP_200_END,
                        1000000.0f);
    generate_matched_filter(matched_filter_200k, chirp_200k, 512);
}

// =============================================================================
// TRANSMIT
// =============================================================================

void transmit_ping(int frequency) {
    uint16_t *chirp;
    int len;

    if (frequency == FREQ_50KHZ) {
        chirp = chirp_50k;
        len = 1024;
        state = SONAR_TX_50K;
    } else {
        chirp = chirp_200k;
        len = 512;
        state = SONAR_TX_200K;
    }

    // Start DMA to DAC
    // HAL_DAC_Start_DMA(&hdac, DAC_CHANNEL_1, (uint32_t*)chirp, len, DAC_ALIGN_12B_R);

    // Wait for TX complete (blocking, or use interrupt)
    HAL_Delay(len / 1000);  // Approximate

    // Switch to receive
    state = (frequency == FREQ_50KHZ) ? SONAR_RX_50K : SONAR_RX_200K;
}

// =============================================================================
// RECEIVE AND PROCESS
// =============================================================================

float apply_matched_filter(uint16_t *signal, int sig_len,
                           float *filter, int filt_len) {
    /*
     * Correlate received signal with matched filter
     * Returns peak position (depth in samples)
     */
    float max_corr = 0;
    int max_pos = 0;

    for (int i = 0; i < sig_len - filt_len; i++) {
        float corr = 0;
        for (int j = 0; j < filt_len; j++) {
            float sample = (signal[i + j] - 2048) / 2048.0f;
            corr += sample * filter[j];
        }

        if (corr > max_corr) {
            max_corr = corr;
            max_pos = i;
        }
    }

    return max_pos;
}

float samples_to_depth(float samples, float sample_rate) {
    /*
     * Convert sample position to depth
     *
     * time = samples / sample_rate
     * depth = speed * time / 2 (round trip)
     */
    float time_s = samples / sample_rate;
    float depth_m = SPEED_OF_SOUND * time_s / 2.0f;
    return depth_m;
}

void process_echo(uint16_t *buffer, int len, int frequency) {
    float *filter;
    int filter_len;

    if (frequency == FREQ_50KHZ) {
        filter = matched_filter_50k;
        filter_len = 1024;
    } else {
        filter = matched_filter_200k;
        filter_len = 512;
    }

    // Find bottom echo
    float peak_pos = apply_matched_filter(buffer, len, filter, filter_len);
    float depth = samples_to_depth(peak_pos, ADC_SAMPLE_RATE);

    // Validate depth
    if (depth > 0.5f && depth < MAX_DEPTH_M) {
        current_depth.depth_m = depth;
        current_depth.confidence = 0.9f;  // TODO: calculate from peak strength
        current_depth.timestamp = HAL_GetTick();

        // Classify bottom (simplified)
        current_depth.bottom = classify_bottom(buffer, len, peak_pos);
    }

    // Find fish targets
    detect_fish(buffer, len, frequency);

    state = SONAR_IDLE;
}

bottom_type_t classify_bottom(uint16_t *buffer, int len, float primary_pos) {
    /*
     * Classify bottom based on echo characteristics
     * Hard bottoms have strong secondary echoes
     */
    int primary_idx = (int)primary_pos;

    // Find primary echo strength
    float primary_strength = 0;
    for (int i = primary_idx - 10; i < primary_idx + 10 && i < len; i++) {
        if (i >= 0) {
            float sample = fabsf((buffer[i] - 2048) / 2048.0f);
            if (sample > primary_strength) {
                primary_strength = sample;
            }
        }
    }

    // Look for secondary echo (same depth again)
    int secondary_idx = primary_idx * 2;
    float secondary_strength = 0;

    if (secondary_idx + 10 < len) {
        for (int i = secondary_idx - 10; i < secondary_idx + 10; i++) {
            float sample = fabsf((buffer[i] - 2048) / 2048.0f);
            if (sample > secondary_strength) {
                secondary_strength = sample;
            }
        }
    }

    // Classify based on ratio
    float ratio = (primary_strength > 0) ? secondary_strength / primary_strength : 0;

    if (ratio > 0.7f) {
        return BOTTOM_ROCK;
    } else if (ratio > 0.4f) {
        return BOTTOM_SAND;
    } else if (ratio > 0.2f) {
        return BOTTOM_MUD;
    } else {
        return BOTTOM_VEGETATION;
    }
}

void detect_fish(uint16_t *buffer, int len, int frequency) {
    /*
     * Detect fish targets (echoes above noise floor but below bottom)
     * Real implementation would use more sophisticated detection
     */
    float noise_floor = 100;  // ADC counts
    float fish_threshold = 300;

    fish_count = 0;

    // Skip first samples (TX breakthrough)
    int start_idx = 100;
    int bottom_idx = (int)(current_depth.depth_m * 2 / SPEED_OF_SOUND * ADC_SAMPLE_RATE);

    for (int i = start_idx; i < bottom_idx - 100 && i < len && fish_count < 32; i++) {
        float sample = fabsf((float)buffer[i] - 2048);

        if (sample > fish_threshold) {
            // Found a target
            fish_targets[fish_count].depth_m = samples_to_depth(i, ADC_SAMPLE_RATE);
            fish_targets[fish_count].strength = sample / 2048.0f;
            fish_targets[fish_count].size_cm = estimate_fish_size(sample, fish_targets[fish_count].depth_m);
            fish_targets[fish_count].timestamp = HAL_GetTick();
            fish_count++;

            // Skip past this target
            i += 20;
        }
    }
}

float estimate_fish_size(float echo_strength, float depth) {
    /*
     * Estimate fish size from target strength
     * This is a rough approximation
     *
     * TS = 20 log(L) - 68 (empirical for many species)
     */
    // Account for transmission loss
    float tl = 20.0f * log10f(depth) + depth * 0.01f;  // Spreading + absorption
    float ts = 20.0f * log10f(echo_strength) - 2.0f * tl;

    // Invert TS equation
    float length_cm = powf(10.0f, (ts + 68.0f) / 20.0f);

    // Clamp to reasonable range
    if (length_cm < 5.0f) length_cm = 5.0f;
    if (length_cm > 200.0f) length_cm = 200.0f;

    return length_cm;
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

void send_nmea_dbt(void) {
    /*
     * Send DBT (Depth Below Transducer) sentence
     * $SDDBT,depth_feet,f,depth_meters,M,depth_fathoms,F*XX
     */
    float depth_ft = current_depth.depth_m * 3.28084f;
    float depth_fathoms = current_depth.depth_m * 0.546807f;

    sprintf(nmea_buffer, "$SDDBT,%.1f,f,%.1f,M,%.1f,F*",
            depth_ft, current_depth.depth_m, depth_fathoms);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[4];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // Transmit via UART
    // HAL_UART_Transmit(&huart1, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

void send_nmea_dpt(void) {
    /*
     * Send DPT (Depth) sentence
     * $SDDPT,depth,offset,max_range*XX
     */
    sprintf(nmea_buffer, "$SDDPT,%.1f,%.1f,%.1f*",
            current_depth.depth_m,
            config.transducer_offset,
            MAX_DEPTH_M);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[4];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // HAL_UART_Transmit(&huart1, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

void send_nmea_mtw(void) {
    /*
     * Send MTW (Water Temperature) sentence
     * $SDMTW,temp,C*XX
     */
    sprintf(nmea_buffer, "$SDMTW,%.1f,C*", current_depth.water_temp_c);

    uint8_t cs = nmea_checksum(nmea_buffer);
    char cs_str[4];
    sprintf(cs_str, "%02X\r\n", cs);
    strcat(nmea_buffer, cs_str);

    // HAL_UART_Transmit(&huart1, (uint8_t*)nmea_buffer, strlen(nmea_buffer), 100);
}

// =============================================================================
// ALARMS
// =============================================================================

void check_alarms(void) {
    float depth_below_keel = current_depth.depth_m - config.keel_offset;

    if (depth_below_keel < config.shallow_alarm) {
        // Trigger shallow alarm
        // HAL_GPIO_WritePin(ALARM_GPIO_Port, ALARM_Pin, GPIO_PIN_SET);
        // Could also send proprietary NMEA sentence
    }

    if (current_depth.depth_m > config.deep_alarm) {
        // Trigger deep alarm (lost bottom)
        // HAL_GPIO_WritePin(ALARM_GPIO_Port, ALARM_Pin, GPIO_PIN_SET);
    }
}

// =============================================================================
// MAIN LOOP
// =============================================================================

void sonar_init(void) {
    // Default configuration
    config.transducer_offset = 0.5f;    // 0.5m below waterline
    config.keel_offset = 1.2f;          // 1.2m keel depth
    config.shallow_alarm = 3.0f;        // 3m alarm
    config.deep_alarm = 500.0f;         // 500m (lost bottom)
    config.dual_freq = 1;
    config.chirp_enabled = 1;
    config.fish_symbols = 1;

    // Initialize CHIRP tables
    init_chirp_tables();

    // Initialize depth
    current_depth.depth_m = 0;
    current_depth.confidence = 0;
    current_depth.bottom = BOTTOM_UNKNOWN;
    current_depth.water_temp_c = 20.0f;  // Default

    state = SONAR_IDLE;
}

void sonar_task(void) {
    /*
     * Main sonar processing task
     * Call from main loop or RTOS task
     */
    static uint32_t last_ping = 0;
    uint32_t now = HAL_GetTick();

    if (state == SONAR_IDLE) {
        // Time for next ping?
        if (now - last_ping >= (1000 / PING_RATE)) {
            last_ping = now;

            // Transmit 200 kHz first (shallow/detail)
            transmit_ping(FREQ_200KHZ);

            // Start ADC DMA capture
            // HAL_ADC_Start_DMA(&hadc1, (uint32_t*)active_buffer, ADC_BUFFER_SIZE);
        }
    }
    else if (state == SONAR_RX_200K) {
        // Wait for echo time (based on max range)
        float max_echo_time = 2.0f * MAX_DEPTH_M / SPEED_OF_SOUND;
        HAL_Delay((int)(max_echo_time * 1000));

        // Process 200 kHz
        process_echo(active_buffer, ADC_BUFFER_SIZE, FREQ_200KHZ);

        // Swap buffers
        active_buffer = (active_buffer == adc_buffer_a) ? adc_buffer_b : adc_buffer_a;

        // Transmit 50 kHz if dual-frequency enabled
        if (config.dual_freq) {
            transmit_ping(FREQ_50KHZ);
            // HAL_ADC_Start_DMA(&hadc1, (uint32_t*)active_buffer, ADC_BUFFER_SIZE);
        }
    }
    else if (state == SONAR_RX_50K) {
        float max_echo_time = 2.0f * MAX_DEPTH_M / SPEED_OF_SOUND;
        HAL_Delay((int)(max_echo_time * 1000));

        process_echo(active_buffer, ADC_BUFFER_SIZE, FREQ_50KHZ);
        active_buffer = (active_buffer == adc_buffer_a) ? adc_buffer_b : adc_buffer_a;
    }

    // Send NMEA if we have valid depth
    if (current_depth.confidence > 0.5f) {
        send_nmea_dbt();
        send_nmea_dpt();
        check_alarms();
    }
}

// =============================================================================
// EXTERNAL INTERFACE
// =============================================================================

float sonar_get_depth(void) {
    return current_depth.depth_m;
}

float sonar_get_depth_below_keel(void) {
    return current_depth.depth_m - config.keel_offset;
}

bottom_type_t sonar_get_bottom_type(void) {
    return current_depth.bottom;
}

int sonar_get_fish_count(void) {
    return fish_count;
}

fish_target_t* sonar_get_fish(int index) {
    if (index >= 0 && index < fish_count) {
        return &fish_targets[index];
    }
    return NULL;
}

void sonar_set_shallow_alarm(float depth_m) {
    config.shallow_alarm = depth_m;
}

void sonar_set_transducer_offset(float offset_m) {
    config.transducer_offset = offset_m;
}

void sonar_set_keel_offset(float offset_m) {
    config.keel_offset = offset_m;
}

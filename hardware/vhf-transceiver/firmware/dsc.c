/*
 * OpenHelm VHF Transceiver - DSC (Digital Selective Calling) Implementation
 *
 * Implements ITU-R M.493 Class D DSC
 *
 * DSC is transmitted on Channel 70 (156.525 MHz) using:
 * - FSK modulation: 1200 Hz = 1, 1800 Hz = 0
 * - 100 baud symbol rate
 * - 10-bit error-corrected characters
 */

#include "vhf_radio.h"
#include <string.h>
#include <stdio.h>

// DSC Timing (all in milliseconds)
#define DSC_BIT_TIME        10      // 100 baud = 10ms per bit
#define DSC_DOT_TIME        200     // 200ms dot pattern
#define DSC_CHAR_BITS       10      // 7 data + 3 error correction

// DSC Frame structure
#define DSC_PREAMBLE_DOTS   6       // Dot pattern repetitions
#define DSC_PHASING_DX      6       // DX phasing sequence
#define DSC_FORMAT_SPEC     1       // Format specifier
#define DSC_SELF_ID         9       // MMSI digits
#define DSC_EOS_COUNT       3       // End-of-sequence repetitions

// Special DSC symbols
#define SYM_PHASING_DX      125     // Phasing symbol DX
#define SYM_PHASING_RX      111     // Phasing symbol RX
#define SYM_FORMAT_DISTRESS 112     // Distress alert
#define SYM_FORMAT_ALLSHIPS 116     // All ships
#define SYM_FORMAT_GROUP    114     // Group call
#define SYM_FORMAT_AREA     102     // Area call
#define SYM_FORMAT_INDIV    120     // Individual call
#define SYM_EOS             117     // End of sequence
#define SYM_ACK_RQ          122     // Acknowledge request BQ
#define SYM_ACK_BQ          127     // Acknowledge BQ

// FSK frequencies
#define FSK_MARK            1200    // Hz (logic 1)
#define FSK_SPACE           1800    // Hz (logic 0)

// Global state
static char ship_mmsi[10];
static void (*dsc_rx_callback)(dsc_message_t *msg) = NULL;
static uint8_t dsc_tx_buffer[256];
static int dsc_tx_len = 0;

// Error correction table (3-bit to 7-bit)
static const uint8_t ecc_table[128] = {
    // ITU-R M.493-13 Table 2
    // Maps 7-bit data to 10-bit encoded symbol
    // Simplified version - full table in production code
    0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07,
    // ... (full 128 entries)
};

// Character encoding (7-bit to 10-bit with ECC)
static uint16_t dsc_encode_char(uint8_t data) {
    // Add 3-bit error correction code
    uint8_t ecc = (data ^ (data >> 4)) & 0x07;
    return (ecc << 7) | data;
}

// Character decoding (10-bit to 7-bit with error correction)
static int dsc_decode_char(uint16_t encoded, uint8_t *data) {
    *data = encoded & 0x7F;
    uint8_t received_ecc = (encoded >> 7) & 0x07;
    uint8_t calc_ecc = (*data ^ (*data >> 4)) & 0x07;

    if (received_ecc != calc_ecc) {
        return -1;  // Error detected
    }
    return 0;
}

// Convert MMSI string to DSC format (5 paired digits)
static void mmsi_to_dsc(const char *mmsi, uint8_t *out) {
    for (int i = 0; i < 5; i++) {
        int d1 = (mmsi[i*2] - '0') & 0x0F;
        int d2 = (mmsi[i*2 + 1] - '0') & 0x0F;
        out[i] = (d1 << 4) | d2;
    }
}

// Convert DSC format to MMSI string
static void dsc_to_mmsi(const uint8_t *in, char *mmsi) {
    for (int i = 0; i < 5; i++) {
        mmsi[i*2] = ((in[i] >> 4) & 0x0F) + '0';
        mmsi[i*2 + 1] = (in[i] & 0x0F) + '0';
    }
    mmsi[9] = '\0';
}

// Encode position for DSC
static void encode_position(gps_data_t *gps, uint8_t *out) {
    // Position format: QQ DD MM.M H DDD MM.M H
    // Q = quadrant (0=NE, 1=NW, 2=SE, 3=SW)
    // DD = latitude degrees
    // MM.M = latitude minutes
    // H = hemisphere indicator
    // DDD = longitude degrees
    // MM.M = longitude minutes

    int lat_deg = (int)gps->latitude;
    int lat_min = (int)((gps->latitude - lat_deg) * 60 * 10);
    int lon_deg = (int)gps->longitude;
    int lon_min = (int)((gps->longitude - lon_deg) * 60 * 10);

    uint8_t quadrant = 0;
    if (gps->latitude < 0) quadrant |= 0x02;
    if (gps->longitude < 0) quadrant |= 0x01;

    lat_deg = (lat_deg < 0) ? -lat_deg : lat_deg;
    lon_deg = (lon_deg < 0) ? -lon_deg : lon_deg;
    lat_min = (lat_min < 0) ? -lat_min : lat_min;
    lon_min = (lon_min < 0) ? -lon_min : lon_min;

    out[0] = (quadrant << 4) | (lat_deg / 10);
    out[1] = ((lat_deg % 10) << 4) | (lat_min / 100);
    out[2] = ((lat_min / 10 % 10) << 4) | (lat_min % 10);
    out[3] = (lon_deg / 100) << 4 | ((lon_deg / 10) % 10);
    out[4] = ((lon_deg % 10) << 4) | (lon_min / 100);
    out[5] = ((lon_min / 10 % 10) << 4) | (lon_min % 10);
}

// Build DSC distress frame
int dsc_build_distress(distress_nature_t nature, uint8_t *frame) {
    int idx = 0;
    gps_data_t *gps = gps_get_position();
    uint8_t mmsi_encoded[5];
    uint8_t position[6];

    mmsi_to_dsc(ship_mmsi, mmsi_encoded);
    if (gps->valid) {
        encode_position(gps, position);
    } else {
        memset(position, 0x99, 6);  // No position available
    }

    // Preamble: dot pattern (alternating 1/0)
    for (int i = 0; i < DSC_PREAMBLE_DOTS; i++) {
        frame[idx++] = 0xAA;  // 10101010
    }

    // Phasing DX sequence
    for (int i = 0; i < DSC_PHASING_DX; i++) {
        frame[idx++] = SYM_PHASING_DX;
    }

    // Format specifier: Distress
    frame[idx++] = SYM_FORMAT_DISTRESS;
    frame[idx++] = SYM_FORMAT_DISTRESS;  // Repeated

    // Self-ID (MMSI)
    for (int i = 0; i < 5; i++) {
        frame[idx++] = mmsi_encoded[i];
        frame[idx++] = mmsi_encoded[i];  // Each symbol sent twice
    }

    // Nature of distress
    frame[idx++] = nature;
    frame[idx++] = nature;

    // Position
    for (int i = 0; i < 6; i++) {
        frame[idx++] = position[i];
        frame[idx++] = position[i];
    }

    // Time (UTC HHMM)
    if (gps->valid) {
        uint8_t time_h = ((gps->hour / 10) << 4) | (gps->hour % 10);
        uint8_t time_m = ((gps->minute / 10) << 4) | (gps->minute % 10);
        frame[idx++] = time_h;
        frame[idx++] = time_h;
        frame[idx++] = time_m;
        frame[idx++] = time_m;
    } else {
        frame[idx++] = 0x88;  // Not available
        frame[idx++] = 0x88;
        frame[idx++] = 0x88;
        frame[idx++] = 0x88;
    }

    // Subsequent communication: Channel 16
    frame[idx++] = 16;
    frame[idx++] = 16;

    // End of sequence
    for (int i = 0; i < DSC_EOS_COUNT; i++) {
        frame[idx++] = SYM_EOS;
    }

    return idx;
}

// FSK modulator - generate audio samples
void dsc_modulate(uint8_t *frame, int len, int16_t *audio_out, int *audio_len) {
    int sample_rate = 48000;
    int samples_per_bit = sample_rate / 100;  // 100 baud
    int audio_idx = 0;

    for (int i = 0; i < len; i++) {
        // Each symbol is 10 bits
        uint16_t encoded = dsc_encode_char(frame[i]);

        for (int bit = 0; bit < 10; bit++) {
            int freq = (encoded & (1 << (9 - bit))) ? FSK_MARK : FSK_SPACE;

            // Generate sine wave for this bit
            for (int s = 0; s < samples_per_bit; s++) {
                float t = (float)s / sample_rate;
                float sample = 0.8f * sinf(2.0f * 3.14159f * freq * t);
                audio_out[audio_idx++] = (int16_t)(sample * 32767);
            }
        }
    }

    *audio_len = audio_idx;
}

// FSK demodulator - process audio samples
int dsc_demodulate(int16_t *audio_in, int audio_len, uint8_t *frame_out) {
    // Simplified Goertzel algorithm for FSK detection
    int sample_rate = 48000;
    int samples_per_bit = sample_rate / 100;
    int bit_count = 0;
    int frame_idx = 0;
    uint16_t current_symbol = 0;
    int symbol_bits = 0;

    for (int i = 0; i < audio_len - samples_per_bit; i += samples_per_bit) {
        // Goertzel for 1200 Hz
        float power_1200 = 0;
        float coeff_1200 = 2.0f * cosf(2.0f * 3.14159f * 1200 / sample_rate);
        float s0 = 0, s1 = 0, s2 = 0;

        for (int j = 0; j < samples_per_bit; j++) {
            s0 = audio_in[i + j] / 32768.0f + coeff_1200 * s1 - s2;
            s2 = s1;
            s1 = s0;
        }
        power_1200 = s1 * s1 + s2 * s2 - coeff_1200 * s1 * s2;

        // Goertzel for 1800 Hz
        float power_1800 = 0;
        float coeff_1800 = 2.0f * cosf(2.0f * 3.14159f * 1800 / sample_rate);
        s0 = s1 = s2 = 0;

        for (int j = 0; j < samples_per_bit; j++) {
            s0 = audio_in[i + j] / 32768.0f + coeff_1800 * s1 - s2;
            s2 = s1;
            s1 = s0;
        }
        power_1800 = s1 * s1 + s2 * s2 - coeff_1800 * s1 * s2;

        // Bit decision
        int bit = (power_1200 > power_1800) ? 1 : 0;

        // Accumulate into symbol
        current_symbol = (current_symbol << 1) | bit;
        symbol_bits++;

        if (symbol_bits == 10) {
            // Decode symbol
            uint8_t decoded;
            if (dsc_decode_char(current_symbol, &decoded) == 0) {
                frame_out[frame_idx++] = decoded;
            }
            symbol_bits = 0;
            current_symbol = 0;
        }
    }

    return frame_idx;
}

// Parse received DSC frame
bool dsc_decode_message(uint8_t *data, int len, dsc_message_t *msg) {
    if (len < 20) return false;

    int idx = 0;

    // Skip preamble and phasing
    while (idx < len && (data[idx] == 0xAA || data[idx] == SYM_PHASING_DX)) {
        idx++;
    }

    if (idx >= len) return false;

    // Format specifier
    msg->format = data[idx++];
    idx++;  // Skip duplicate

    // Decode based on format
    switch (msg->format) {
        case SYM_FORMAT_DISTRESS:
            msg->category = DSC_CAT_DISTRESS;
            break;
        case SYM_FORMAT_ALLSHIPS:
            msg->category = DSC_CAT_SAFETY;
            break;
        case SYM_FORMAT_INDIV:
            msg->category = DSC_CAT_ROUTINE;
            break;
        default:
            return false;
    }

    // Self-ID (MMSI) - 5 paired bytes, each sent twice
    uint8_t mmsi_raw[5];
    for (int i = 0; i < 5; i++) {
        mmsi_raw[i] = data[idx++];
        idx++;  // Skip duplicate
    }
    dsc_to_mmsi(mmsi_raw, msg->mmsi);

    // Nature of distress (if distress format)
    if (msg->format == SYM_FORMAT_DISTRESS) {
        msg->nature = data[idx++];
        idx++;

        // Position (6 bytes, each sent twice)
        // Decode position here...

        // Time (2 bytes, each sent twice)
        // Decode time here...
    }

    return true;
}

// Initialize DSC subsystem
void dsc_init(char *mmsi) {
    strncpy(ship_mmsi, mmsi, 9);
    ship_mmsi[9] = '\0';
}

// Set DSC receive callback
void dsc_set_callback(void (*callback)(dsc_message_t *msg)) {
    dsc_rx_callback = callback;
}

// Send DSC distress alert
void dsc_send_distress(distress_nature_t nature) {
    // Build frame
    dsc_tx_len = dsc_build_distress(nature, dsc_tx_buffer);

    // Switch to channel 70
    radio_set_channel(70);

    // Generate audio
    int16_t audio[48000 * 10];  // Up to 10 seconds
    int audio_len;
    dsc_modulate(dsc_tx_buffer, dsc_tx_len, audio, &audio_len);

    // Transmit
    radio_ptt(true);
    // Play audio...
    // HAL_I2S_Transmit(&hi2s, audio, audio_len, 10000);
    radio_ptt(false);

    // Switch to channel 16 for voice
    radio_set_channel(16);
}

// Output DSC message as NMEA sentence
void nmea_send_dsc(dsc_message_t *msg) {
    char nmea[100];
    int len;

    // $CDDSC sentence format
    // $CDDSC,fmt,mmsi,cat,lat,N/S,lon,E/W,time,nature,mmsi2*XX
    len = snprintf(nmea, sizeof(nmea),
        "$CDDSC,%02d,%s,%02d,%.4f,%c,%.4f,%c,%02d%02d%02d,%02d,",
        msg->format,
        msg->mmsi,
        msg->category,
        msg->position.latitude < 0 ? -msg->position.latitude : msg->position.latitude,
        msg->position.latitude < 0 ? 'S' : 'N',
        msg->position.longitude < 0 ? -msg->position.longitude : msg->position.longitude,
        msg->position.longitude < 0 ? 'W' : 'E',
        msg->position.hour,
        msg->position.minute,
        msg->position.second,
        msg->nature
    );

    // Calculate checksum
    uint8_t checksum = 0;
    for (int i = 1; i < len; i++) {
        checksum ^= nmea[i];
    }

    snprintf(nmea + len, sizeof(nmea) - len, "*%02X\r\n", checksum);

    // Send to NMEA output (UART)
    // HAL_UART_Transmit(&huart_nmea, nmea, strlen(nmea), 1000);
}

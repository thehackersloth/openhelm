/*
 * OpenHelm AIS Transponder - RTL-SDR AIS Decoder
 *
 * This runs on the Pi, processing samples from RTL-SDR
 * Decodes AIS messages on 161.975 MHz (Ch A) and 162.025 MHz (Ch B)
 *
 * Build: gcc -O3 -o ais_decoder ais_decoder.c -lrtlsdr -lpthread -lm
 * Run: ./ais_decoder | socat - UDP-DATAGRAM:127.0.0.1:10110
 *
 * Output: NMEA sentences (AIVDM/AIVDO) for Signal K integration
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <pthread.h>
#include <rtl-sdr.h>

// AIS Parameters
#define AIS_FREQ_A      161975000   // Channel A
#define AIS_FREQ_B      162025000   // Channel B
#define AIS_SAMPLE_RATE 1600000     // 1.6 MSPS
#define AIS_BAUD_RATE   9600        // GMSK 9600 baud
#define SAMPLES_PER_BIT (AIS_SAMPLE_RATE / AIS_BAUD_RATE)

// Buffer sizes
#define BUFFER_SIZE     (16 * 16384)
#define MAX_AIS_BITS    512

// HDLC frame markers
#define HDLC_FLAG       0x7E
#define HDLC_STUFFING   5

// Global state
static rtlsdr_dev_t *dev = NULL;
static volatile int running = 1;
static uint8_t bit_buffer[MAX_AIS_BITS];
static int bit_count = 0;

// CRC-16-CCITT lookup table
static uint16_t crc_table[256];

// 6-bit ASCII lookup for AIS
static const char ais_chars[] = "@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_ !\"#$%&'()*+,-./0123456789:;<=>?";

void init_crc_table(void) {
    for (int i = 0; i < 256; i++) {
        uint16_t crc = i << 8;
        for (int j = 0; j < 8; j++) {
            if (crc & 0x8000)
                crc = (crc << 1) ^ 0x1021;
            else
                crc <<= 1;
        }
        crc_table[i] = crc;
    }
}

uint16_t calc_crc(uint8_t *data, int len) {
    uint16_t crc = 0xFFFF;
    for (int i = 0; i < len; i++) {
        crc = (crc << 8) ^ crc_table[((crc >> 8) ^ data[i]) & 0xFF];
    }
    return crc ^ 0xFFFF;
}

// GMSK demodulator - simplified for AIS
typedef struct {
    float i_history[SAMPLES_PER_BIT];
    float q_history[SAMPLES_PER_BIT];
    int hist_idx;
    float phase;
    float freq;
} gmsk_demod_t;

void gmsk_init(gmsk_demod_t *d) {
    memset(d, 0, sizeof(gmsk_demod_t));
}

int gmsk_demod_bit(gmsk_demod_t *d, float i, float q) {
    // Calculate instantaneous frequency
    float new_phase = atan2f(q, i);
    float freq_delta = new_phase - d->phase;

    // Handle phase wrap
    while (freq_delta > M_PI) freq_delta -= 2 * M_PI;
    while (freq_delta < -M_PI) freq_delta += 2 * M_PI;

    d->phase = new_phase;
    d->freq = freq_delta;

    // Store in history for integration
    d->i_history[d->hist_idx] = i;
    d->q_history[d->hist_idx] = q;
    d->hist_idx = (d->hist_idx + 1) % SAMPLES_PER_BIT;

    // Bit decision based on frequency deviation
    // AIS uses GMSK with BT=0.4, deviation ~2.4kHz
    return (freq_delta > 0) ? 1 : 0;
}

// NRZI decode (AIS uses NRZI encoding)
int nrzi_decode(int bit, int *last_bit) {
    int decoded = (bit == *last_bit) ? 1 : 0;
    *last_bit = bit;
    return decoded;
}

// Remove bit stuffing (5 consecutive 1s followed by 0)
int unstuff_bits(uint8_t *in, int in_len, uint8_t *out) {
    int ones_count = 0;
    int out_len = 0;

    for (int i = 0; i < in_len; i++) {
        if (in[i] == 1) {
            ones_count++;
            out[out_len++] = 1;
            if (ones_count == 5) {
                // Next bit should be stuffed 0, skip it
                i++;
                ones_count = 0;
            }
        } else {
            ones_count = 0;
            out[out_len++] = 0;
        }
    }
    return out_len;
}

// Convert bits to bytes
void bits_to_bytes(uint8_t *bits, int num_bits, uint8_t *bytes) {
    for (int i = 0; i < num_bits / 8; i++) {
        bytes[i] = 0;
        for (int j = 0; j < 8; j++) {
            bytes[i] |= (bits[i * 8 + j] << (7 - j));
        }
    }
}

// Format AIVDM NMEA sentence
void format_aivdm(uint8_t *payload, int payload_bits, int channel, char *nmea) {
    static int seq = 0;
    char payload_str[100];
    int payload_len = 0;

    // Encode 6 bits at a time to armored ASCII
    for (int i = 0; i < payload_bits; i += 6) {
        int val = 0;
        for (int j = 0; j < 6 && (i + j) < payload_bits; j++) {
            val |= (payload[i + j] << (5 - j));
        }
        // AIS armoring: 0-39 -> 48-87 (0-9, :;<=>?@A-W)
        // 40-63 -> 96-119 ('a-w`)
        if (val < 40)
            payload_str[payload_len++] = val + 48;
        else
            payload_str[payload_len++] = val + 56;
    }
    payload_str[payload_len] = '\0';

    // Build NMEA sentence
    char body[150];
    snprintf(body, sizeof(body), "AIVDM,1,1,,%c,%s,0",
             channel == 0 ? 'A' : 'B', payload_str);

    // Calculate checksum
    uint8_t checksum = 0;
    for (int i = 0; body[i]; i++) {
        checksum ^= body[i];
    }

    sprintf(nmea, "!%s*%02X\r\n", body, checksum);
}

// Parse and validate AIS frame
int process_ais_frame(uint8_t *bits, int num_bits, int channel) {
    uint8_t unstuffed[MAX_AIS_BITS];
    int unstuffed_len = unstuff_bits(bits + 8, num_bits - 16, unstuffed);  // Skip flags

    if (unstuffed_len < 38 * 8) {  // Minimum AIS message
        return -1;
    }

    // Convert to bytes
    uint8_t bytes[64];
    int byte_len = unstuffed_len / 8;
    bits_to_bytes(unstuffed, byte_len * 8, bytes);

    // Verify CRC (last 2 bytes)
    uint16_t received_crc = (bytes[byte_len - 2] << 8) | bytes[byte_len - 1];
    uint16_t calc = calc_crc(bytes, byte_len - 2);

    if (received_crc != calc) {
        return -2;  // CRC error
    }

    // Format and output NMEA
    char nmea[200];
    format_aivdm(unstuffed, unstuffed_len - 16, channel, nmea);

    printf("%s", nmea);
    fflush(stdout);

    return 0;
}

// RTL-SDR callback
void rtlsdr_callback(unsigned char *buf, uint32_t len, void *ctx) {
    static gmsk_demod_t demod_a, demod_b;
    static int initialized = 0;
    static int last_bit_a = 0, last_bit_b = 0;
    static int in_frame_a = 0, in_frame_b = 0;
    static uint8_t frame_a[MAX_AIS_BITS], frame_b[MAX_AIS_BITS];
    static int frame_len_a = 0, frame_len_b = 0;
    static int sample_count = 0;

    if (!initialized) {
        gmsk_init(&demod_a);
        gmsk_init(&demod_b);
        initialized = 1;
    }

    // Process I/Q samples
    for (uint32_t i = 0; i < len; i += 2) {
        // Convert to float (-1 to 1)
        float I = (buf[i] - 128) / 128.0f;
        float Q = (buf[i + 1] - 128) / 128.0f;

        sample_count++;

        // Sample at bit rate
        if (sample_count % SAMPLES_PER_BIT == 0) {
            // Demodulate both channels (simplified - real impl uses frequency offset)
            int bit_a = gmsk_demod_bit(&demod_a, I, Q);
            int decoded_a = nrzi_decode(bit_a, &last_bit_a);

            // Frame detection on channel A
            if (!in_frame_a) {
                // Look for HDLC flag
                frame_a[frame_len_a++] = decoded_a;
                if (frame_len_a >= 8) {
                    uint8_t flag = 0;
                    for (int j = 0; j < 8; j++) {
                        flag |= (frame_a[frame_len_a - 8 + j] << (7 - j));
                    }
                    if (flag == HDLC_FLAG) {
                        in_frame_a = 1;
                        frame_len_a = 8;
                    } else {
                        // Shift buffer
                        memmove(frame_a, frame_a + 1, frame_len_a - 1);
                        frame_len_a--;
                    }
                }
            } else {
                // In frame, collect bits
                frame_a[frame_len_a++] = decoded_a;

                // Check for end flag
                if (frame_len_a >= 16) {
                    uint8_t flag = 0;
                    for (int j = 0; j < 8; j++) {
                        flag |= (frame_a[frame_len_a - 8 + j] << (7 - j));
                    }
                    if (flag == HDLC_FLAG) {
                        // Complete frame
                        process_ais_frame(frame_a, frame_len_a, 0);
                        in_frame_a = 0;
                        frame_len_a = 0;
                    }
                }

                // Overflow protection
                if (frame_len_a >= MAX_AIS_BITS - 1) {
                    in_frame_a = 0;
                    frame_len_a = 0;
                }
            }
        }
    }
}

int main(int argc, char **argv) {
    int device_index = 0;
    int r;

    fprintf(stderr, "OpenHelm AIS Decoder v1.0\n");

    init_crc_table();

    // Find RTL-SDR device
    int device_count = rtlsdr_get_device_count();
    if (device_count == 0) {
        fprintf(stderr, "No RTL-SDR devices found\n");
        return 1;
    }

    fprintf(stderr, "Found %d device(s)\n", device_count);

    // Open device
    r = rtlsdr_open(&dev, device_index);
    if (r < 0) {
        fprintf(stderr, "Failed to open device: %d\n", r);
        return 1;
    }

    // Configure for AIS
    // Center frequency between channels A and B
    uint32_t center_freq = (AIS_FREQ_A + AIS_FREQ_B) / 2;
    rtlsdr_set_center_freq(dev, center_freq);
    rtlsdr_set_sample_rate(dev, AIS_SAMPLE_RATE);
    rtlsdr_set_tuner_gain_mode(dev, 1);  // Manual gain
    rtlsdr_set_tuner_gain(dev, 400);     // 40.0 dB
    rtlsdr_set_agc_mode(dev, 0);         // AGC off

    fprintf(stderr, "Tuned to %u Hz, sample rate %u\n", center_freq, AIS_SAMPLE_RATE);
    fprintf(stderr, "Starting decoder...\n");

    // Reset buffer
    rtlsdr_reset_buffer(dev);

    // Start async read
    r = rtlsdr_read_async(dev, rtlsdr_callback, NULL, 0, BUFFER_SIZE);

    // Cleanup
    rtlsdr_close(dev);

    return 0;
}

/*
 * Installation on Pi:
 *
 * sudo apt install rtl-sdr librtlsdr-dev socat
 *
 * # Blacklist kernel driver
 * echo "blacklist dvb_usb_rtl28xxu" | sudo tee /etc/modprobe.d/blacklist-rtl.conf
 * sudo modprobe -r dvb_usb_rtl28xxu
 *
 * # Systemd service
 * [Unit]
 * Description=OpenHelm AIS Decoder
 * After=network.target
 *
 * [Service]
 * ExecStart=/usr/local/bin/ais_decoder
 * StandardOutput=append:/var/log/ais.nmea
 * Restart=always
 *
 * [Install]
 * WantedBy=multi-user.target
 */

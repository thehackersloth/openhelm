/*
 * OpenHelm DIY Marine VHF Transceiver
 * Header file for VHF radio firmware
 *
 * MCU: STM32G474RET6
 * RF: ADF7021 Transceiver + MRF9120 PA
 *
 * Features:
 * - 25W transmit power
 * - Dual-watch receive
 * - DSC Class D
 * - GPS integration
 * - NMEA I/O
 */

#ifndef VHF_RADIO_H
#define VHF_RADIO_H

#include <stdint.h>
#include <stdbool.h>

// Channel definitions
#define NUM_CHANNELS        88      // International + USA channels
#define CH_DISTRESS         16
#define CH_DSC              70
#define CH_COAST_GUARD      22
#define CH_BRIDGE           13

// Frequency definitions (MHz * 1000000)
#define FREQ_CH16           156800000
#define FREQ_CH70_DSC       156525000
#define FREQ_BASE           156000000
#define FREQ_STEP           25000

// Power levels
#define PWR_LOW             1       // 1W
#define PWR_HIGH            25      // 25W

// DSC message types
#define DSC_DISTRESS        0x70
#define DSC_ALL_SHIPS       0x73
#define DSC_GROUP           0x74
#define DSC_INDIVIDUAL      0x78
#define DSC_ROUTINE         0x7C

// DSC categories
#define DSC_CAT_SAFETY      8
#define DSC_CAT_URGENCY     10
#define DSC_CAT_DISTRESS    12
#define DSC_CAT_ROUTINE     16

// Nature of distress codes
typedef enum {
    DISTRESS_UNDESIGNATED = 0,
    DISTRESS_FIRE = 1,
    DISTRESS_FLOODING = 2,
    DISTRESS_COLLISION = 3,
    DISTRESS_GROUNDING = 4,
    DISTRESS_LISTING = 5,
    DISTRESS_SINKING = 6,
    DISTRESS_DISABLED = 7,
    DISTRESS_ABANDONING = 8,
    DISTRESS_PIRACY = 10,
    DISTRESS_MOB = 11,          // Man overboard
    DISTRESS_EPIRB = 12
} distress_nature_t;

// Radio state machine
typedef enum {
    RADIO_IDLE,
    RADIO_RECEIVING,
    RADIO_TRANSMITTING,
    RADIO_DSC_RECEIVING,
    RADIO_DSC_TRANSMITTING,
    RADIO_SCANNING,
    RADIO_DUAL_WATCH
} radio_state_t;

// Squelch state
typedef enum {
    SQL_CLOSED,
    SQL_OPEN,
    SQL_BUSY
} squelch_state_t;

// Channel structure
typedef struct {
    uint8_t number;             // Channel number (1-88)
    uint32_t tx_freq;           // TX frequency in Hz
    uint32_t rx_freq;           // RX frequency in Hz
    bool duplex;                // True if TX != RX
    bool international;         // True for INT, false for USA
    char name[16];              // Channel name
    bool enabled;               // Enabled in scan
} vhf_channel_t;

// GPS data structure
typedef struct {
    double latitude;            // Decimal degrees
    double longitude;           // Decimal degrees
    bool valid;                 // GPS fix valid
    uint8_t hour;
    uint8_t minute;
    uint8_t second;
} gps_data_t;

// DSC message structure
typedef struct {
    uint8_t format;             // Message format
    uint8_t category;           // Category (distress, urgency, etc.)
    char mmsi[10];              // 9-digit MMSI + null
    char mmsi_dest[10];         // Destination MMSI (for individual calls)
    gps_data_t position;        // Position data
    distress_nature_t nature;   // Nature of distress
    uint8_t channel;            // Suggested working channel
    bool ack;                   // Acknowledgment required
} dsc_message_t;

// Radio configuration
typedef struct {
    char mmsi[10];              // Ship's MMSI
    char call_sign[10];         // Ship's call sign
    char vessel_name[24];       // Ship name
    uint8_t current_channel;    // Current channel
    uint8_t power_level;        // TX power (1 or 25W)
    uint8_t squelch_level;      // Squelch threshold (0-9)
    bool dual_watch;            // Dual watch enabled
    uint8_t watch_channel;      // Secondary watch channel
    bool scan_enabled;          // Scan mode
    uint8_t scan_channels[16];  // Channels to scan
    bool weather_alert;         // NOAA weather alert enabled
    uint8_t volume;             // Audio volume (0-30)
} radio_config_t;

// Function prototypes

// Initialization
void radio_init(void);
void radio_calibrate(void);

// Channel control
void radio_set_channel(uint8_t channel);
uint8_t radio_get_channel(void);
void radio_set_frequency(uint32_t freq_hz);
uint32_t radio_get_frequency(void);

// PTT control
void radio_ptt(bool enable);
bool radio_is_transmitting(void);

// Power control
void radio_set_power(uint8_t power_w);
uint8_t radio_get_power(void);
void radio_power_on(void);
void radio_power_off(void);

// Squelch
void radio_set_squelch(uint8_t level);
squelch_state_t radio_get_squelch(void);

// Volume
void radio_set_volume(uint8_t level);
uint8_t radio_get_volume(void);

// Scanning
void radio_scan_start(void);
void radio_scan_stop(void);
void radio_dual_watch_enable(bool enable);

// DSC functions
void dsc_init(char *mmsi);
void dsc_send_distress(distress_nature_t nature);
void dsc_send_distress_ack(dsc_message_t *msg);
void dsc_send_all_ships(uint8_t category, const char *message);
void dsc_send_individual(const char *dest_mmsi, uint8_t channel);
bool dsc_decode_message(uint8_t *data, int len, dsc_message_t *msg);
void dsc_set_callback(void (*callback)(dsc_message_t *msg));

// GPS interface
void gps_update(gps_data_t *gps);
gps_data_t *gps_get_position(void);
bool gps_is_valid(void);

// NMEA interface
void nmea_output_enable(bool enable);
void nmea_send_dsc(dsc_message_t *msg);
void nmea_send_position(void);
void nmea_process_input(uint8_t *data, int len);

// Audio
void audio_set_gain(uint8_t tx_gain, uint8_t rx_gain);
void audio_enable_vox(bool enable, uint8_t threshold);

// Status
radio_state_t radio_get_state(void);
int radio_get_rssi(void);          // Signal strength in dBm
float radio_get_vswr(void);        // VSWR (requires SWR bridge)
float radio_get_temperature(void); // PA temperature

// Configuration
void config_save(radio_config_t *cfg);
void config_load(radio_config_t *cfg);
void config_factory_reset(void);

// Display
void display_init(void);
void display_update(void);
void display_show_channel(uint8_t channel, const char *name);
void display_show_dsc(dsc_message_t *msg);

// Built-in channel table
extern const vhf_channel_t channel_table[NUM_CHANNELS];

// Standard channel definitions
#define DEFINE_CHANNEL(num, tx, rx, dup, intl, nm) \
    {num, tx, rx, dup, intl, nm, true}

// International channel table (partial - full table in .c file)
/*
 * International Channels:
 * Ch 6:  156.300 MHz - Intership Safety
 * Ch 8:  156.400 MHz - Commercial Intership
 * Ch 9:  156.450 MHz - Boater Calling
 * Ch 10: 156.500 MHz - Commercial
 * Ch 12: 156.600 MHz - Port Operations
 * Ch 13: 156.650 MHz - Bridge-to-Bridge (1W)
 * Ch 14: 156.700 MHz - Port Operations
 * Ch 16: 156.800 MHz - Distress/Safety/Calling
 * Ch 17: 156.850 MHz - State Control
 * Ch 22: 157.100 MHz - Coast Guard Liaison
 * Ch 67: 156.375 MHz - Commercial
 * Ch 68: 156.425 MHz - Non-commercial
 * Ch 69: 156.475 MHz - Non-commercial
 * Ch 70: 156.525 MHz - DSC Only (no voice)
 * Ch 71: 156.575 MHz - Non-commercial
 * Ch 72: 156.625 MHz - Non-commercial
 * Ch 73: 156.675 MHz - Port Operations
 * Ch 74: 156.725 MHz - Port Operations
 * Ch 77: 156.875 MHz - Port Operations (1W)
 * Ch 79: 156.975 MHz - Commercial
 * Ch 80: 157.025 MHz - Commercial
 * Ch 88: 157.425 MHz - Commercial
 */

#endif // VHF_RADIO_H

# OpenHelm Marine HAT

Raspberry Pi HAT for marine navigation integration.

## Features

- **GPS**: u-blox MAX-M10S module with SMA antenna connector
- **IMU**: BNO085 9-DOF sensor for compass, heel, and trim
- **NMEA 2000**: Isolated CAN bus (MCP2515 + ISO1050)
- **NMEA 0183**: 4x RS-422 ports with isolation (MAX3088 + SI8621)
- **RTC**: DS3231 temperature-compensated real-time clock with battery backup
- **Protection**: TVS arrays on all external connections

## Specifications

| Parameter | Value |
|-----------|-------|
| Input Voltage | 3.3V or 5V from Pi |
| GPS Sensitivity | -167 dBm |
| IMU Update Rate | Up to 400 Hz |
| CAN Bus Speed | 250 kbps (NMEA 2000) |
| RS-422 Speed | Up to 38.4 kbps |
| RTC Accuracy | ±2 ppm |
| Dimensions | 80 x 56 mm |

## Pinout

### 40-Pin Header

| Pin | Function | Pin | Function |
|-----|----------|-----|----------|
| 1 | 3.3V | 2 | 5V |
| 3 | I2C SDA (IMU, RTC) | 4 | 5V |
| 5 | I2C SCL (IMU, RTC) | 6 | GND |
| 7 | GPS PPS | 8 | UART TX (GPS) |
| 9 | GND | 10 | UART RX (GPS) |
| 11 | NMEA1 RX | 12 | - |
| 13 | NMEA2 RX | 14 | GND |
| 15 | NMEA3 RX | 16 | NMEA4 RX |
| 17 | 3.3V | 18 | - |
| 19 | SPI MOSI (CAN) | 20 | GND |
| 21 | SPI MISO (CAN) | 22 | CAN INT |
| 23 | SPI CLK (CAN) | 24 | SPI CE0 (CAN) |
| 25 | GND | 26 | - |

### External Connectors

- **J1**: SMA GPS Antenna
- **J2-J5**: 5-pin terminal blocks (NMEA 0183 ports)
- **J6**: DeviceNet Micro (NMEA 2000)

## Assembly

See [Marine HAT Build Guide](../../docs/hardware-guides/Marine-HAT-Build.md)

## Software Setup

```bash
# Enable I2C
sudo raspi-config nonint do_i2c 0

# Enable SPI (for CAN)
sudo raspi-config nonint do_spi 0

# Enable serial (for GPS)
sudo raspi-config nonint do_serial 2

# Install CAN tools
sudo apt install can-utils

# Configure CAN interface
sudo ip link set can0 type can bitrate 250000
sudo ip link set up can0
```

## Testing

```bash
# Test GPS
cat /dev/ttyAMA0

# Test I2C devices
i2cdetect -y 1
# Should see: 0x28 (BNO085), 0x68 (DS3231)

# Test CAN bus
candump can0
```

## Files

- `kicad/` - KiCad project files
- `gerbers/` - Manufacturing files
- `bom/` - Bill of materials
- `assembly/` - Assembly drawings

## License

CERN Open Hardware License v2 - Strongly Reciprocal (CERN-OHL-S-2.0)

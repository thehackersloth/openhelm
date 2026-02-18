# Signal K Integration

## What is Signal K?

Signal K is the open data standard for marine electronics. It provides:
- Unified JSON data format for all marine data
- Translation between NMEA 0183, NMEA 2000, and other protocols
- REST API and WebSocket streaming
- Extensive plugin ecosystem

In OpenHelm, Signal K runs on the Navigation Node as the central data hub.

## Installation

Signal K is pre-installed in the Navigation Node image. For manual setup:

```bash
# Install Node.js
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo bash -
sudo apt install -y nodejs

# Install Signal K
sudo npm install -g signalk-server
signalk-server-setup
```

## Configuration

### Web Interface

Access at `http://navigation.local:3000`

Default credentials:
- Username: `admin`
- Password: (set during setup)

### Data Sources

#### NMEA 0183 (Serial)

```json
{
  "id": "nmea0183-gps",
  "type": "nmea0183-serial",
  "options": {
    "device": "/dev/ttyUSB0",
    "baudrate": 4800
  }
}
```

#### NMEA 2000 (CAN)

```json
{
  "id": "nmea2000",
  "type": "nmea2000-canbus",
  "options": {
    "interface": "can0"
  }
}
```

#### AIS (dAISy)

```json
{
  "id": "ais-daisy",
  "type": "nmea0183-serial",
  "options": {
    "device": "/dev/ttyAMA0",
    "baudrate": 38400
  }
}
```

### MQTT Bridge

Install the MQTT plugin:

```bash
npm install @signalk/signalk-to-mqtt
```

Configure in Signal K admin:
- MQTT Broker: `mqtt://network.local:1883`
- Topic Prefix: `openhelm/nav`
- Send Delta: Yes
- Send Full: No

## Key Data Paths

### Navigation

| Path | Description | Units |
|------|-------------|-------|
| `navigation.position.latitude` | Latitude | degrees |
| `navigation.position.longitude` | Longitude | degrees |
| `navigation.speedOverGround` | SOG | m/s |
| `navigation.courseOverGround` | COG | radians |
| `navigation.headingMagnetic` | Heading | radians |
| `navigation.headingTrue` | True heading | radians |

### Environment

| Path | Description | Units |
|------|-------------|-------|
| `environment.depth.belowTransducer` | Depth | meters |
| `environment.wind.speedApparent` | AWS | m/s |
| `environment.wind.angleApparent` | AWA | radians |
| `environment.wind.speedTrue` | TWS | m/s |
| `environment.wind.angleTrueWater` | TWA | radians |

### Steering

| Path | Description | Units |
|------|-------------|-------|
| `steering.rudderAngle` | Rudder position | radians |
| `steering.autopilot.state` | AP state | string |
| `steering.autopilot.target.headingMagnetic` | AP target | radians |

## REST API Examples

### Get Current Position

```bash
curl http://navigation.local:3000/signalk/v1/api/vessels/self/navigation/position
```

Response:
```json
{
  "value": {
    "latitude": 45.123456,
    "longitude": -123.654321
  },
  "timestamp": "2024-02-16T12:34:56.789Z"
}
```

### Get All Navigation Data

```bash
curl http://navigation.local:3000/signalk/v1/api/vessels/self/navigation
```

### Get AIS Vessels

```bash
curl http://navigation.local:3000/signalk/v1/api/vessels
```

## WebSocket Streaming

### Subscribe to Updates

```javascript
const ws = new WebSocket('ws://navigation.local:3000/signalk/v1/stream?subscribe=all');

ws.onmessage = (event) => {
  const delta = JSON.parse(event.data);
  
  delta.updates?.forEach(update => {
    update.values?.forEach(value => {
      console.log(`${value.path}: ${value.value}`);
    });
  });
};
```

### Subscribe to Specific Paths

```javascript
const subscription = {
  context: "vessels.self",
  subscribe: [
    { path: "navigation.position" },
    { path: "navigation.speedOverGround" },
    { path: "environment.depth.belowTransducer" }
  ]
};

ws.send(JSON.stringify(subscription));
```

## Essential Plugins

### Pre-Installed

| Plugin | Purpose |
|--------|---------|
| `signalk-to-mqtt` | Bridge to MQTT bus |
| `signalk-autopilot` | PyPilot integration |
| `signalk-anchoralarm` | Anchor watch |
| `signalk-derived-data` | Calculated values |

### Recommended

```bash
# Install via npm or Signal K admin UI

# Anchor alarm with notifications
npm install signalk-anchoralarm-plugin

# Dashboard widgets
npm install @signalk/instrumentpanel

# Data logging
npm install signalk-to-influxdb

# Notifications
npm install signalk-pushover-notification
```

## PyPilot Integration

Signal K connects to PyPilot for autopilot control.

### Install PyPilot Plugin

```bash
npm install signalk-pypilot
```

### Configuration

In Signal K admin → Server → Plugin Config → PyPilot:

```json
{
  "enabled": true,
  "host": "localhost",
  "port": 23322
}
```

### Control Autopilot via API

```bash
# Engage autopilot in compass mode
curl -X PUT http://navigation.local:3000/signalk/v1/api/vessels/self/steering/autopilot/state \
  -H "Content-Type: application/json" \
  -d '{"value": "enabled"}'

# Set target heading (in radians)
curl -X PUT http://navigation.local:3000/signalk/v1/api/vessels/self/steering/autopilot/target/headingMagnetic \
  -H "Content-Type: application/json" \
  -d '{"value": 1.57}'
```

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      HARDWARE INPUTS                         │
│  GPS (USB) │ AIS (dAISy) │ Depth/Wind (NMEA) │ N2K (CAN)    │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────┐
│                      SIGNAL K SERVER                          │
│  ┌────────────┐  ┌────────────┐  ┌────────────────────────┐  │
│  │ Connection │  │ Connection │  │ Connection             │  │
│  │ nmea0183   │  │ canbus     │  │ pypilot                │  │
│  └─────┬──────┘  └─────┬──────┘  └──────────┬─────────────┘  │
│        │               │                     │                │
│        └───────────────┴─────────────────────┘                │
│                         │                                     │
│                         ▼                                     │
│                  ┌─────────────┐                              │
│                  │ Data Store  │                              │
│                  │ (full model)│                              │
│                  └──────┬──────┘                              │
│                         │                                     │
│         ┌───────────────┼───────────────┐                     │
│         │               │               │                     │
│         ▼               ▼               ▼                     │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐              │
│  │ MQTT       │  │ InfluxDB   │  │ WebSocket  │              │
│  │ Plugin     │  │ Plugin     │  │ Stream     │              │
│  └─────┬──────┘  └─────┬──────┘  └─────┬──────┘              │
└────────┼───────────────┼───────────────┼──────────────────────┘
         │               │               │
         ▼               ▼               ▼
    ┌─────────┐    ┌─────────┐    ┌─────────────┐
    │ MQTT    │    │InfluxDB │    │ Dashboard   │
    │ Broker  │    │ on NAS  │    │ Web UI      │
    └─────────┘    └─────────┘    └─────────────┘
```

## Troubleshooting

### Check Data Flow

```bash
# View incoming NMEA
cat /dev/ttyUSB0

# Check Signal K logs
journalctl -u signalk -f

# Test REST API
curl http://localhost:3000/signalk/v1/api/

# View WebSocket stream
wscat -c ws://localhost:3000/signalk/v1/stream
```

### Common Issues

| Problem | Solution |
|---------|----------|
| No GPS data | Check USB device permissions, add user to dialout group |
| CAN not working | Verify `can0` interface is up: `ip link show can0` |
| MQTT not publishing | Check broker connection and plugin configuration |
| AIS not showing | Verify baud rate (38400 for AIS) |

### Restart Signal K

```bash
sudo systemctl restart signalk
```

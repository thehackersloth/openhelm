# Communication Protocol

## Overview

OpenHelm uses a layered communication stack optimized for reliability and simplicity on isolated boat networks.

```
┌─────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                     │
│   Dashboard │ OpenCPN │ PyPilot │ Grafana │ AI Services │
└─────────────────────────────────────────────────────────┘
                            │
┌─────────────────────────────────────────────────────────┐
│                    PROTOCOL LAYER                        │
│        Signal K (marine data) │ REST/WebSocket (control) │
└─────────────────────────────────────────────────────────┘
                            │
┌─────────────────────────────────────────────────────────┐
│                    MESSAGING LAYER                       │
│                    MQTT (Mosquitto)                      │
└─────────────────────────────────────────────────────────┘
                            │
┌─────────────────────────────────────────────────────────┐
│                    DISCOVERY LAYER                       │
│                    mDNS (Avahi)                          │
└─────────────────────────────────────────────────────────┘
                            │
┌─────────────────────────────────────────────────────────┐
│                    NETWORK LAYER                         │
│              TCP/IP over WiFi or Ethernet                │
└─────────────────────────────────────────────────────────┘
```

## MQTT Topic Structure

All inter-node communication uses MQTT. The Network Node runs Mosquitto broker.

### Topic Hierarchy

```
openhelm/
├── nav/                    # Navigation data
│   ├── position/           # GPS position
│   │   ├── latitude
│   │   ├── longitude
│   │   ├── altitude
│   │   └── speed
│   ├── heading/
│   │   ├── magnetic
│   │   └── true
│   ├── depth/
│   ├── wind/
│   │   ├── apparent/
│   │   └── true/
│   └── ais/
│       └── vessels/        # AIS targets
│           └── {mmsi}/
├── autopilot/              # PyPilot control
│   ├── state               # engaged, standby, etc.
│   ├── mode                # compass, gps, wind
│   ├── command/            # Commands TO autopilot
│   │   ├── engage
│   │   ├── disengage
│   │   └── heading
│   └── status/             # Status FROM autopilot
│       ├── heading
│       └── rudder
├── ai/                     # AI node data
│   ├── detections/         # Object detections
│   │   └── {class}/        # boat, buoy, person, etc.
│   ├── alerts/             # Collision warnings
│   ├── voice/
│   │   ├── command         # Recognized commands
│   │   └── response        # TTS responses
│   └── cameras/
│       └── {id}/
│           ├── status
│           └── snapshot
├── sensors/                # All sensor data
│   ├── temperature/
│   │   └── {location}/
│   ├── tanks/
│   │   └── {name}/
│   │       ├── level
│   │       └── capacity
│   ├── battery/
│   │   ├── voltage
│   │   ├── current
│   │   └── soc
│   └── bilge/
│       └── {pump}/
├── system/                 # System status
│   ├── nodes/
│   │   └── {hostname}/
│   │       ├── online
│   │       ├── uptime
│   │       ├── cpu
│   │       ├── memory
│   │       └── temperature
│   ├── network/
│   │   ├── clients
│   │   └── internet
│   └── alerts/
│       └── {priority}/
└── config/                 # Configuration (retained)
    └── {node}/
```

### Message Format

All messages are JSON:

```json
{
  "timestamp": "2024-02-16T12:34:56.789Z",
  "source": "nav-node",
  "value": 45.123456,
  "units": "degrees"
}
```

### QoS Levels

| Data Type | QoS | Retained | Rationale |
|-----------|-----|----------|-----------|
| Position, heading | 0 | No | High frequency, loss OK |
| Sensor readings | 0 | Yes | Periodic, want last value |
| Alerts | 1 | No | Must deliver |
| Commands | 1 | No | Must deliver |
| Configuration | 1 | Yes | Must persist |

## Signal K Integration

Signal K runs on the Navigation Node and bridges to MQTT.

### Signal K to MQTT Bridge

```javascript
// signalk-to-mqtt plugin configuration
{
  "enabled": true,
  "broker": "mqtt://network.local:1883",
  "topicPrefix": "openhelm/nav",
  "paths": [
    "navigation.position",
    "navigation.headingMagnetic",
    "navigation.speedOverGround",
    "environment.depth.belowTransducer",
    "environment.wind.*"
  ]
}
```

### MQTT to Signal K Bridge

Commands from the dashboard flow back via MQTT:

```
openhelm/autopilot/command/heading → Signal K → PyPilot
```

## Service Discovery

### Avahi Service Definitions

Each node advertises its services. Example for Navigation Node:

```xml
<!-- /etc/avahi/services/signalk.service -->
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">Signal K on %h</name>
  <service>
    <type>_signalk-http._tcp</type>
    <port>3000</port>
  </service>
  <service>
    <type>_signalk-ws._tcp</type>
    <port>3000</port>
  </service>
</service-group>
```

### Discovering Services

```bash
# List all OpenHelm services
avahi-browse -a | grep -E "(signalk|mqtt|opencpn|openhelm)"

# Resolve specific service
avahi-resolve -n navigation.local
```

### Standard Service Names

| Service | mDNS Name | Port |
|---------|-----------|------|
| MQTT Broker | mqtt.local | 1883 |
| Signal K | signalk.local | 3000 |
| OpenCPN Web | opencpn.local | 8080 |
| Dashboard | dashboard.local | 80 |
| Grafana | grafana.local | 3000 |
| InfluxDB | influxdb.local | 8086 |

## REST API

### OpenCPN Web Control API

The `opencpn-web-control` plugin exposes:

```
GET  /api/v1/position          # Current position
GET  /api/v1/route             # Active route
GET  /api/v1/routes            # All routes
POST /api/v1/routes            # Create route
GET  /api/v1/waypoints         # All waypoints
POST /api/v1/waypoints         # Create waypoint
GET  /api/v1/ais               # AIS targets
GET  /api/v1/chart/viewport    # Current view
POST /api/v1/chart/viewport    # Pan/zoom chart
WS   /api/v1/stream            # Real-time updates
```

### WebSocket Events

```javascript
// Connect to OpenCPN WebSocket
const ws = new WebSocket('ws://navigation.local:8080/api/v1/stream');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  switch(data.type) {
    case 'position':
      updatePosition(data.lat, data.lon);
      break;
    case 'ais':
      updateAISTarget(data.mmsi, data);
      break;
    case 'alert':
      showAlert(data.message);
      break;
  }
};
```

## Network Configuration

### IP Address Scheme

```
192.168.88.0/24         # Boat network

192.168.88.1            # Network Node (gateway)
192.168.88.10           # Navigation Node
192.168.88.20           # Storage Node
192.168.88.30           # AI Node
192.168.88.100-199      # DHCP pool for clients
```

### Firewall Rules (Network Node)

```bash
# Allow MQTT
iptables -A INPUT -p tcp --dport 1883 -j ACCEPT

# Allow HTTP/HTTPS
iptables -A INPUT -p tcp --dport 80 -j ACCEPT
iptables -A INPUT -p tcp --dport 443 -j ACCEPT

# Allow mDNS
iptables -A INPUT -p udp --dport 5353 -j ACCEPT

# Forward between nodes
iptables -A FORWARD -i wlan0 -o eth0 -j ACCEPT
iptables -A FORWARD -i eth0 -o wlan0 -j ACCEPT
```

## Error Handling

### Reconnection Strategy

All clients implement exponential backoff:

```
Initial delay: 1 second
Max delay: 60 seconds
Backoff multiplier: 2
Jitter: ±10%
```

### Offline Operation

Each node caches last-known values:

- Navigation continues with last GPS fix aging indicator
- Dashboard shows stale data with timestamp
- AI continues detection with local inference
- NAS buffers writes for later sync

### Network Partition Recovery

When network returns:
1. Nodes re-register with Avahi
2. MQTT clients reconnect and receive retained messages
3. Time-series data syncs to InfluxDB
4. Dashboard refreshes all values

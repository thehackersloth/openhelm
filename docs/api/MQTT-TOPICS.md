# OpenHelm MQTT Topics Reference

This document describes the MQTT topic hierarchy used by OpenHelm for inter-component communication.

## Overview

OpenHelm uses MQTT as its internal message bus for:
- Real-time sensor data distribution
- Inter-node communication
- Command and control messages
- Event notifications

**Default Broker:** `localhost:1883`
**Topic Prefix:** `openhelm/`
**QoS Levels:** 0 (fire-and-forget), 1 (at-least-once), 2 (exactly-once)

## Topic Structure

```
openhelm/
├── nodes/{node_id}/
│   ├── status                 # Node health status
│   ├── command                # Commands to node
│   ├── sensors/{type}/{id}    # Sensor readings
│   └── power/{channel}        # Power monitoring
├── signalk/{path}             # Signal K data
├── nmea/{sentence_type}       # Raw NMEA sentences
├── events/{event_type}        # System events
├── clients/{client_id}/       # Client status
└── ai/{model}/{detection}     # AI inference results
```

## Core Topics

### Node Status

**Topic:** `openhelm/nodes/{node_id}/status`
**Retain:** Yes
**QoS:** 1

Published by each node on connect/disconnect and periodically.

```json
{
  "status": "online",
  "timestamp": 1705329600.0,
  "uptime": 86400,
  "cpu_percent": 45.2,
  "memory_percent": 62.1,
  "temperature": 52.3,
  "load_average": [0.5, 0.4, 0.3]
}
```

**Status Values:**
- `online` - Node operational
- `offline` - Node disconnected (via LWT)
- `error` - Node experiencing errors
- `maintenance` - Node in maintenance mode

### Node Commands

**Topic:** `openhelm/nodes/{node_id}/command`
**QoS:** 1

Commands sent to specific nodes.

```json
{
  "action": "restart_service",
  "service": "signalk",
  "timestamp": 1705329600.0
}
```

**Common Actions:**
- `restart_service` - Restart a service
- `shutdown` - Graceful shutdown
- `reboot` - Reboot node
- `update` - Trigger update
- `sync` - Force data sync

### Sensor Data

**Topic:** `openhelm/nodes/{node_id}/sensors/{sensor_type}/{sensor_id}`
**QoS:** 0

Real-time sensor readings.

```json
{
  "value": 24.5,
  "unit": "celsius",
  "sensor_type": "temperature",
  "sensor_id": "engine_coolant",
  "timestamp": 1705329600.0,
  "quality": "good"
}
```

**Sensor Types:**
- `temperature` - Temperature sensors
- `pressure` - Pressure sensors
- `voltage` - Voltage monitors
- `current` - Current monitors
- `level` - Tank level sensors
- `flow` - Flow meters
- `position` - GPS/positioning
- `acceleration` - IMU/accelerometers
- `humidity` - Humidity sensors

### Power Monitoring

**Topic:** `openhelm/nodes/{node_id}/power/{channel}`
**QoS:** 0

Power system data from Power HAT.

```json
{
  "channel": "house_bank",
  "voltage": 12.8,
  "current": -5.2,
  "power": 66.56,
  "state_of_charge": 85,
  "temperature": 24,
  "timestamp": 1705329600.0
}
```

**Channels:**
- `house_bank` - House battery bank
- `start_battery` - Engine start battery
- `solar_1`, `solar_2` - Solar panel inputs
- `alternator` - Alternator input
- `shore_power` - Shore power input

## Signal K Integration

**Topic:** `openhelm/signalk/{path}`

Signal K data republished to MQTT. Path dots are converted to slashes.

**Examples:**
- `openhelm/signalk/navigation/position`
- `openhelm/signalk/environment/wind/speedApparent`
- `openhelm/signalk/electrical/batteries/house/voltage`

```json
{
  "value": {"latitude": 41.5236, "longitude": -70.6711},
  "timestamp": "2024-01-15T14:30:00Z",
  "source": "gps.internal"
}
```

## NMEA Sentences

**Topic:** `openhelm/nmea/{sentence_type}`
**QoS:** 0

Raw NMEA sentences for debugging and integration.

**Examples:**
- `openhelm/nmea/RMC` - Recommended Minimum
- `openhelm/nmea/GGA` - GPS Fix
- `openhelm/nmea/DBT` - Depth Below Transducer
- `openhelm/nmea/MWV` - Wind Speed and Angle

```json
{
  "raw": "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A",
  "parsed": {
    "time": "12:35:19",
    "status": "A",
    "latitude": 48.117,
    "longitude": 11.517
  },
  "source": "marine_hat",
  "timestamp": 1705329600.0
}
```

## System Events

**Topic:** `openhelm/events/{event_type}`
**QoS:** 1 (for important events)

System-wide event notifications.

### Alarm Events

**Topic:** `openhelm/events/alarm`

```json
{
  "id": "alarm_12345",
  "type": "anchor_drag",
  "severity": "alert",
  "message": "Anchor position exceeded watch radius",
  "data": {
    "radius": 50,
    "current_distance": 62
  },
  "timestamp": 1705329600.0
}
```

**Alarm Types:**
- `anchor_drag` - Anchor watch violation
- `low_battery` - Battery below threshold
- `depth_alarm` - Shallow water warning
- `collision_warning` - AIS collision detection
- `mob` - Man overboard
- `bilge_high` - Bilge level high
- `fire_detection` - Smoke/fire detected
- `engine_alarm` - Engine fault

### MOB Events

**Topic:** `openhelm/events/mob`

```json
{
  "id": "mob_12345",
  "action": "triggered",
  "position": {
    "latitude": 41.5236,
    "longitude": -70.6711
  },
  "vessel_position": {
    "latitude": 41.5240,
    "longitude": -70.6720
  },
  "bearing": 145,
  "distance": 0.05,
  "timestamp": 1705329600.0
}
```

**Actions:**
- `triggered` - MOB event started
- `position_update` - Position update
- `rescued` - Person recovered
- `cancelled` - Event cancelled

### Watch Events

**Topic:** `openhelm/events/watch`

```json
{
  "action": "change",
  "previous_watch": ["Sarah", "Alex"],
  "current_watch": ["Mike", "Jamie"],
  "timestamp": 1705329600.0
}
```

## AI/Vision Topics

**Topic:** `openhelm/ai/{model}/{detection_type}`

AI inference results from Hailo accelerator.

### Object Detection

**Topic:** `openhelm/ai/yolo/detection`

```json
{
  "frame_id": 12345,
  "detections": [
    {
      "class": "vessel",
      "confidence": 0.94,
      "bbox": [100, 200, 300, 400],
      "bearing": 45,
      "estimated_distance": 500
    }
  ],
  "camera": "forward",
  "timestamp": 1705329600.0
}
```

### Night Watch Alerts

**Topic:** `openhelm/ai/night_watch/alert`

```json
{
  "type": "vessel_detected",
  "bearing": 270,
  "distance_estimate": 2000,
  "lights": ["red", "green", "white"],
  "confidence": 0.87,
  "frame_snapshot": "base64...",
  "timestamp": 1705329600.0
}
```

## Communications Topics

### VHF Radio

**Topic:** `openhelm/comms/radio/status`

```json
{
  "connected": true,
  "channel": 16,
  "frequency": 156.800,
  "power": "high",
  "mode": "rx",
  "squelch": 3,
  "dsc_enabled": true,
  "mmsi": "123456789"
}
```

**Topic:** `openhelm/comms/radio/dsc`

DSC messages received.

```json
{
  "type": "safety",
  "from_mmsi": "003669999",
  "from_name": "Coast Guard",
  "message": "Weather warning issued",
  "timestamp": 1705329600.0
}
```

### Satellite

**Topic:** `openhelm/comms/satellite/status`

```json
{
  "provider": "iridium",
  "connected": true,
  "signal_strength": 4,
  "battery_level": 78,
  "credits": 156,
  "pending_messages": 2
}
```

**Topic:** `openhelm/comms/satellite/message`

```json
{
  "id": "msg_12345",
  "direction": "outbound",
  "to": "home@email.com",
  "text": "All well. Position 48°51N 002°21W",
  "status": "pending",
  "timestamp": 1705329600.0
}
```

### Winlink

**Topic:** `openhelm/comms/winlink/status`

```json
{
  "callsign": "WA1ABC",
  "connected": false,
  "last_check": 1705329600.0,
  "pending_outbound": 2,
  "mode": "idle"
}
```

## Client Topics

**Topic:** `openhelm/clients/{client_id}/status`
**Retain:** Yes (via LWT)

Client connection status.

```json
{
  "status": "online",
  "timestamp": 1705329600.0
}
```

## Wildcards

MQTT wildcards can be used for subscriptions:

- `openhelm/nodes/+/status` - All node status
- `openhelm/nodes/helm/sensors/#` - All sensors from helm node
- `openhelm/events/#` - All events
- `openhelm/signalk/navigation/#` - All navigation data

## Best Practices

### Publishing

1. **Always include timestamp** - Unix timestamp in payload
2. **Use appropriate QoS** - QoS 0 for frequent sensor data, QoS 1 for events
3. **Retain sparingly** - Only status topics that need persistence
4. **JSON payloads** - Always use JSON for interoperability

### Subscribing

1. **Use wildcards wisely** - Avoid `#` at top level
2. **Filter client-side** - Subscribe to parent, filter in code
3. **Handle reconnects** - Re-subscribe on reconnect
4. **Process asynchronously** - Don't block in callbacks

## Python Example

```python
from openhelm.mqtt import MQTTClient

# Create client
client = MQTTClient(host="localhost", topic_prefix="openhelm")

# Connect
client.connect()

# Subscribe to all sensor data
def on_sensor(topic, payload):
    print(f"Sensor: {payload['sensor_id']} = {payload['value']}")

client.subscribe("openhelm/nodes/+/sensors/#", on_sensor)

# Publish sensor data
client.publish_sensor(
    node_id="helm",
    sensor_type="temperature",
    sensor_id="cabin",
    value=22.5,
    unit="celsius"
)

# Publish status
client.publish_status("helm", "online", cpu_percent=45.2)
```

## Topic Reference Table

| Topic Pattern | Direction | QoS | Retain | Description |
|--------------|-----------|-----|--------|-------------|
| `nodes/{id}/status` | Pub | 1 | Yes | Node health |
| `nodes/{id}/command` | Sub | 1 | No | Node commands |
| `nodes/{id}/sensors/{type}/{id}` | Pub | 0 | No | Sensor data |
| `nodes/{id}/power/{ch}` | Pub | 0 | No | Power data |
| `signalk/{path}` | Pub | 0 | No | Signal K data |
| `nmea/{type}` | Pub | 0 | No | NMEA sentences |
| `events/alarm` | Pub | 1 | No | Alarms |
| `events/mob` | Pub | 1 | No | MOB events |
| `events/watch` | Pub | 1 | No | Watch changes |
| `ai/{model}/{type}` | Pub | 0 | No | AI detections |
| `comms/radio/status` | Pub | 0 | Yes | Radio status |
| `comms/satellite/status` | Pub | 0 | Yes | Sat status |
| `comms/winlink/status` | Pub | 0 | Yes | Winlink status |
| `clients/{id}/status` | Pub | 1 | Yes | Client status |

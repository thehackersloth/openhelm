# OpenHelm Core Library

Python library for interacting with OpenHelm marine computing cluster components.

## Installation

```bash
pip install openhelm

# With sensor support
pip install openhelm[sensors]

# For development
pip install openhelm[dev]
```

## Quick Start

### MQTT Communication

```python
from openhelm.mqtt import MQTTClient

# Connect to boat's MQTT broker
client = MQTTClient(host="network.local")
client.connect()

# Subscribe to navigation data
@client.subscribe("openhelm/nav/position/#")
def on_position(topic, payload):
    print(f"Position: {payload['latitude']}, {payload['longitude']}")

# Publish sensor data
client.publish("openhelm/sensors/temperature/cabin", {
    "value": 22.5,
    "units": "celsius"
})

client.loop_forever()
```

### Signal K Client

```python
from openhelm.signalk import SignalKClient

sk = SignalKClient(host="navigation.local")

# Get current position
position = sk.get("navigation.position")
print(f"Lat: {position['latitude']}, Lon: {position['longitude']}")

# Get depth
depth = sk.get("environment.depth.belowTransducer")
print(f"Depth: {depth} meters")

# Stream real-time updates
for update in sk.stream(["navigation.position", "navigation.speedOverGround"]):
    print(update)
```

### Service Discovery

```python
from openhelm.discovery import discover_services

# Find all OpenHelm nodes
nodes = discover_services()
for node in nodes:
    print(f"{node.name}: {node.address}:{node.port}")

# Find specific service
signalk = discover_services(service_type="_signalk-http._tcp")
```

### Power Monitoring

```python
from openhelm.power import PowerMonitor

pm = PowerMonitor()  # Uses I2C address 0x40

print(f"Input Voltage: {pm.input_voltage:.2f}V")
print(f"Input Current: {pm.input_current:.3f}A")
print(f"Power: {pm.power_watts:.2f}W")

# Control load switches
from openhelm.power import LoadSwitch

gps_power = LoadSwitch(1)
gps_power.enable()
print(f"GPS current: {gps_power.current}mA")
```

### Sensor Reading

```python
from openhelm.sensors import DS18B20, IMU

# Temperature sensors (1-Wire)
for sensor in DS18B20.discover():
    print(f"{sensor.id}: {sensor.temperature}°C")

# IMU (BNO085)
imu = IMU()
print(f"Heading: {imu.heading}°")
print(f"Heel: {imu.roll}°")
print(f"Pitch: {imu.pitch}°")
```

## Modules

- `openhelm.mqtt` - MQTT client wrapper with JSON encoding
- `openhelm.signalk` - Signal K REST and WebSocket client
- `openhelm.discovery` - mDNS/Avahi service discovery
- `openhelm.config` - Configuration management
- `openhelm.power` - Power HAT interface (INA3221, load switches)
- `openhelm.sensors` - Sensor abstractions (I2C, 1-Wire)
- `openhelm.watchdog` - Hardware and software watchdog management

## Configuration

Configuration via YAML or environment variables:

```yaml
# /etc/openhelm/config.yaml
mqtt:
  host: network.local
  port: 1883

signalk:
  host: navigation.local
  port: 3000

node:
  name: cabin-sensors
  type: sensor
```

Or environment variables:
```bash
export OPENHELM_MQTT_HOST=network.local
export OPENHELM_SIGNALK_HOST=navigation.local
```

## Development

```bash
# Clone and install
git clone https://github.com/openhelm/openhelm.git
cd openhelm/software/openhelm-core
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black .
ruff check .
```

## License

MIT License

# OpenCPN Web Control Plugin

A REST API and WebSocket interface plugin for OpenCPN, enabling remote control and monitoring of navigation data.

## Features

- **REST API** for accessing navigation data, routes, and waypoints
- **Real-time streaming** via Server-Sent Events (SSE)
- **CORS enabled** for browser-based clients
- **Embedded HTTP server** using cpp-httplib (no external dependencies at runtime)
- **Thread-safe** design for concurrent access

## API Endpoints

### Position

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/position` | Current GPS position |
| GET | `/api/v1/position/history` | Position history (if available) |

### Routes

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/routes` | List all routes |
| GET | `/api/v1/routes/:guid` | Get specific route |
| POST | `/api/v1/routes` | Create new route |
| PUT | `/api/v1/routes/:guid` | Update route |
| DELETE | `/api/v1/routes/:guid` | Delete route |
| POST | `/api/v1/routes/:guid/activate` | Activate route for navigation |

### Waypoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/waypoints` | List all waypoints |
| GET | `/api/v1/waypoints/:guid` | Get specific waypoint |
| POST | `/api/v1/waypoints` | Create new waypoint |
| PUT | `/api/v1/waypoints/:guid` | Update waypoint |
| DELETE | `/api/v1/waypoints/:guid` | Delete waypoint |

### System

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/status` | Plugin and server status |
| GET | `/api/v1/config` | Get configuration |
| PUT | `/api/v1/config` | Update configuration |

### Streaming

| Endpoint | Description |
|----------|-------------|
| `/api/v1/events` | Server-Sent Events stream for real-time updates |

## Building

### Prerequisites

- CMake 3.12 or higher
- C++17 compatible compiler (GCC 7+, Clang 5+, MSVC 2017+)
- OpenCPN SDK (optional for standalone development)
- Git (for fetching dependencies)

### Build Steps

```bash
# Clone repository (if not already present)
cd /path/to/opencpn-web-control

# Create build directory
mkdir build && cd build

# Configure (Release build)
cmake .. -DCMAKE_BUILD_TYPE=Release

# Build
cmake --build . --parallel

# Install (optional)
sudo cmake --install .
```

### Build Options

| Option | Default | Description |
|--------|---------|-------------|
| `OPENCPN_PREFIX` | auto-detect | Path to OpenCPN installation |
| `OPENCPN_WEB_CONTROL_USE_SYSTEM_HTTPLIB` | OFF | Use system cpp-httplib |
| `OPENCPN_WEB_CONTROL_ENABLE_SSL` | OFF | Enable HTTPS support |

### Cross-Compilation

For Raspberry Pi or other ARM targets:

```bash
cmake .. -DCMAKE_TOOLCHAIN_FILE=/path/to/arm-toolchain.cmake
```

## Installation

### Linux

```bash
# Build and install
cd build
sudo cmake --install .

# Or copy manually
sudo cp libopencpn_web_control_pi.so /usr/lib/opencpn/
```

### Windows

Copy `opencpn_web_control_pi.dll` to the OpenCPN plugins directory.

### macOS

Copy `opencpn_web_control_pi.dylib` to `OpenCPN.app/Contents/PlugIns/`.

## Configuration

The plugin reads configuration from OpenCPN's config file:

```ini
[Settings/WebControl]
HttpPort=8080
BindAddress=0.0.0.0
WebSocketEnabled=true
```

## Usage Examples

### Get Current Position

```bash
curl http://localhost:8080/api/v1/position
```

Response:
```json
{
  "latitude": 47.6062,
  "longitude": -122.3321,
  "cog": 270.5,
  "sog": 5.2,
  "hdm": 268.0,
  "hdt": 270.0,
  "variation": 2.0,
  "satellites": 12,
  "timestamp": 1708123456,
  "valid": true
}
```

### Create a Waypoint

```bash
curl -X POST http://localhost:8080/api/v1/waypoints \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Marina Entrance",
    "latitude": 47.6295,
    "longitude": -122.3463,
    "symbol": "anchor"
  }'
```

### Subscribe to Real-Time Updates (SSE)

```javascript
const events = new EventSource('http://localhost:8080/api/v1/events');

events.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Position update:', data);
};
```

## Architecture

```
opencpn-web-control/
├── CMakeLists.txt           # Build configuration
├── README.md                # This file
└── src/
    ├── opencpn_web_control_pi.h   # Main plugin header
    ├── opencpn_web_control_pi.cpp # Plugin implementation
    ├── web_server.h               # HTTP server wrapper
    ├── web_server.cpp             # Server implementation
    ├── api_handlers.h             # REST API handlers
    └── api_handlers.cpp           # Handler implementation
```

## Dependencies

- **cpp-httplib** - Header-only HTTP server library (fetched via CMake)
- **nlohmann/json** - JSON parsing library (fetched via CMake)
- **OpenCPN SDK** - Plugin interface (optional for development)

## Development

### Standalone Development

The plugin can be built without OpenCPN installed for development purposes:

```bash
cmake .. -DOPENCPN_PREFIX=""
```

This creates stub headers for the OpenCPN API.

### Testing the API

Start OpenCPN with the plugin loaded, then:

```bash
# Check status
curl http://localhost:8080/api/v1/status

# List routes
curl http://localhost:8080/api/v1/routes

# List waypoints
curl http://localhost:8080/api/v1/waypoints
```

## License

GPLv2+ - See OpenCPN plugin licensing requirements.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Related Projects

- [OpenCPN](https://opencpn.org/) - Chart plotter and navigation software
- [cpp-httplib](https://github.com/yhirose/cpp-httplib) - C++ HTTP/HTTPS server and client library
- [OpenHelm](https://github.com/openhelm) - Open-source marine electronics project

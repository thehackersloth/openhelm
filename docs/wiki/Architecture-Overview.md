# Architecture Overview

## Cluster Topology

```
                         ┌─────────────────┐
                         │   BOAT NETWORK  │
                         │   (Network Pi)  │
                         │                 │
                         │ • Web Dashboard │
                         │ • Reverse Proxy │
                         │ • MQTT Broker   │
                         │ • DHCP/DNS      │
                         │ • mDNS/Avahi    │
                         └────────┬────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
┌───────────────┐       ┌─────────────────┐       ┌─────────────────┐
│  NAVIGATION   │       │      NAS        │       │       AI        │
│   (Nav Pi)    │       │   (NAS Pi)      │       │    (AI Pi)      │
│               │       │                 │       │                 │
│ • OpenCPN     │◄─────►│ • Chart Storage │◄─────►│ • Object Detect │
│ • web-control │       │ • Video Archive │       │ • Collision Warn│
│ • Signal K    │       │ • Logs/Tracks   │       │ • Weather AI    │
│ • PyPilot     │       │ • Backups       │       │ • Voice Control │
│ • NMEA input  │       │ • SMB/NFS       │       │ • AIS Analysis  │
└───────────────┘       └─────────────────┘       └─────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────────────┐
│                        HARDWARE BUS                               │
│  GPS │ AIS │ Radar │ Depth │ Wind │ Autopilot │ Cameras │ NMEA2k │
└───────────────────────────────────────────────────────────────────┘
```

## Design Principles

### 1. Each Node Operates Independently
If network fails, core function continues. Navigation Pi navigates. AI Pi detects. NAS stores locally.

### 2. Fail Safely
Watchdogs restart services, not the whole system. Supercapacitors enable graceful shutdown.

### 3. Local-First
Don't depend on internet for basic operation. Work offline, sync when connected.

### 4. Simple Recovery
SD card swap restores function. No complex re-configuration.

### 5. Observable
Know what's happening without SSH. Dashboard shows all.

## Communication Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| Discovery | mDNS/Avahi | Zero-config node finding |
| Messaging | MQTT (Mosquitto) | Pub/sub for all data |
| Marine Data | Signal K | NMEA translation, standard format |
| Control | REST/WebSocket | Dashboard to services |
| Storage | NFS/SMB | Shared files across nodes |

## Node Responsibilities

### Navigation Node (Primary)
- OpenCPN chart plotter
- opencpn-web-control plugin (REST/WS API)
- Signal K server (main instance)
- PyPilot autopilot control
- NMEA hardware connections
- GPS, AIS, depth, wind input

### Network Node (Gateway)
- WiFi access point (hostapd)
- DHCP/DNS (dnsmasq)
- Mosquitto MQTT broker
- Reverse proxy (nginx)
- Web dashboard host
- mDNS service registry
- Optional: WAN uplink (marina WiFi, Starlink)

### Storage Node (Archive)
- NFS/SMB file server
- InfluxDB time-series database
- Chart storage and sync
- Video recording archive
- Log aggregation
- Backup service

### AI Node (Intelligence)
- Hailo-8L accelerator
- Object detection (YOLOv8)
- Camera feed processing
- Collision warning
- AIS track prediction
- Voice control (Vosk + Porcupine)
- Optional: Local LLM

## Data Flow

```
[Sensors] → [NMEA] → [Navigation Pi] → [Signal K] → [MQTT] → [All Nodes]
                                            ↓
                                    [InfluxDB on NAS]
                                            ↓
                                    [Grafana Dashboards]
```

## Service Discovery

All nodes run Avahi. Services register automatically:

```
navigation.local    - Navigation node
network.local       - Network node  
storage.local       - Storage node
ai.local            - AI node

mqtt.local:1883     - MQTT broker
signalk.local:3000  - Signal K API
dashboard.local:80  - Web dashboard
```

## Reliability Features

### Hardware Watchdog
Each Pi runs hardware watchdog (`/dev/watchdog`) to recover from kernel panics.

### Service Watchdog
systemd monitors services with `WatchdogSec=30` and auto-restarts on failure.

### Power Management
OpenHelm Power HAT provides:
- Wide input (10-30V DC)
- Supercapacitor holdup (30 sec)
- Graceful shutdown on power loss
- Power monitoring (INA3221)

### Network Partition Tolerance
Nodes continue primary function during network outage. Data syncs when network returns.

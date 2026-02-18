# Storage Node (NAS Node)

The Storage Node provides centralized data storage, time-series databases, and media archiving for the OpenHelm cluster. It serves charts to the Navigation Node, stores sensor logs in InfluxDB, archives security camera footage, and maintains backups of critical data.

## Table of Contents

- [Overview](#overview)
- [Hardware Requirements](#hardware-requirements)
- [NVMe SSD Setup](#nvme-ssd-setup)
- [Samba Configuration](#samba-configuration)
- [NFS Configuration](#nfs-configuration)
- [InfluxDB Setup](#influxdb-setup)
- [Grafana Installation](#grafana-installation)
- [Video Recording](#video-recording)
- [Backup Strategy](#backup-strategy)
- [Chart Management](#chart-management)
- [Storage Monitoring](#storage-monitoring)
- [Data Retention Policies](#data-retention-policies)

---

## Overview

The Storage Node serves as the data backbone of the OpenHelm system:

| Function | Technology | Purpose |
|----------|------------|---------|
| File Server | Samba/NFS | Shared storage for all nodes |
| Chart Storage | NFS mount | Serve nautical charts to Navigation Node |
| Time-Series DB | InfluxDB 2.x | Store sensor readings, NMEA data |
| Dashboards | Grafana | Visualize historical data |
| Video Archive | FFmpeg/Frigate | IP camera recording and object detection |
| Backups | Litestream/rsync | SQLite replication and file sync |

### Network Identity

```
Hostname: storage.local
mDNS:     storage._openhelm._tcp.local
IP:       Assigned via DHCP (recommend static lease)
```

### Services and Ports

| Service | Port | Protocol |
|---------|------|----------|
| Samba | 445 | TCP |
| NFS | 2049 | TCP/UDP |
| InfluxDB | 8086 | TCP |
| Grafana | 3000 | TCP |
| Frigate | 5000 | TCP |

---

## Hardware Requirements

### Base Components

| Component | Specification | Notes |
|-----------|---------------|-------|
| Raspberry Pi 5 | 4GB RAM minimum | 8GB recommended for Frigate |
| NVMe HAT | PCIe to M.2 adapter | Pimoroni, Geekworm, or Argon |
| NVMe SSD | 1TB minimum | Samsung 980, WD SN770, or Crucial P3 |
| MicroSD | 32GB Class 10 | Boot only (OS moves to NVMe) |
| Power Supply | 27W USB-C PD | Official Pi 5 PSU or OpenHelm Power HAT |
| Cooling | Active or passive | Required for sustained NVMe operation |

### Recommended NVMe HATs

1. **Pimoroni NVMe Base** - Compact, well-supported
2. **Geekworm X1001** - Good airflow design
3. **Argon ONE V3 M.2** - Integrated case with fan
4. **52Pi N04** - Budget option

### Power Considerations

NVMe SSDs draw 2-5W depending on activity. Ensure your power supply provides:

- Pi 5: 5V @ 5A (25W)
- NVMe overhead: 5W
- Total: 30W minimum recommended

If using OpenHelm Power HAT, the 10-30V DC input handles this automatically.

---

## NVMe SSD Setup

### Step 1: Physical Installation

1. Power off the Pi 5 completely
2. Attach the NVMe HAT to the PCIe connector
3. Insert the M.2 NVMe SSD into the HAT
4. Secure with the provided screw

### Step 2: Enable PCIe and Boot from NVMe

Edit the boot configuration:

```bash
sudo nano /boot/firmware/config.txt
```

Add these lines:

```ini
# Enable PCIe
dtparam=pciex1

# Enable Gen 3 speeds (optional, increases performance)
dtparam=pciex1_gen=3

# Set NVMe as boot device
BOOT_ORDER=0xf416
```

Update the EEPROM bootloader:

```bash
sudo rpi-eeprom-config --edit
```

Set the boot order:

```ini
[all]
BOOT_UART=1
WAKE_ON_GPIO=1
BOOT_ORDER=0xf416
```

The `0xf416` boot order means:
- Try NVMe first (6)
- Then SD card (1)
- Then USB (4)
- Then network (f)

### Step 3: Clone SD Card to NVMe

Install and run the SD card copier:

```bash
sudo apt update
sudo apt install -y rpi-clone
```

Identify your NVMe drive:

```bash
lsblk
# Should show nvme0n1
```

Clone the SD card:

```bash
sudo rpi-clone nvme0n1 -f
```

### Step 4: Verify and Reboot

After cloning completes:

```bash
sudo reboot
```

Verify you're running from NVMe:

```bash
findmnt /
# Should show /dev/nvme0n1p2
```

### Step 5: Expand Filesystem

If the filesystem wasn't auto-expanded:

```bash
sudo raspi-config --expand-rootfs
sudo reboot
```

### Partition Layout

For optimal storage organization, consider this partition scheme:

```bash
# View current layout
sudo fdisk -l /dev/nvme0n1
```

Recommended layout:

| Partition | Size | Mount Point | Purpose |
|-----------|------|-------------|---------|
| nvme0n1p1 | 512MB | /boot/firmware | Boot |
| nvme0n1p2 | 64GB | / | Root filesystem |
| nvme0n1p3 | Remaining | /data | Storage data |

Create the data partition:

```bash
sudo fdisk /dev/nvme0n1
# n (new partition)
# p (primary)
# 3 (partition number)
# (accept defaults for start/end)
# w (write)

sudo mkfs.ext4 -L openhelm-data /dev/nvme0n1p3
sudo mkdir -p /data
sudo mount /dev/nvme0n1p3 /data
```

Add to `/etc/fstab`:

```bash
echo 'LABEL=openhelm-data /data ext4 defaults,noatime 0 2' | sudo tee -a /etc/fstab
```

---

## Samba Configuration

Samba provides Windows and macOS compatible file sharing.

### Installation

```bash
sudo apt update
sudo apt install -y samba samba-common-bin
```

### Create Storage Directories

```bash
sudo mkdir -p /data/charts
sudo mkdir -p /data/video
sudo mkdir -p /data/backups
sudo mkdir -p /data/logs
sudo mkdir -p /data/tracks
sudo mkdir -p /data/public

# Set permissions
sudo chown -R nobody:nogroup /data/public
sudo chmod -R 0775 /data
```

### Configuration

Edit the Samba configuration:

```bash
sudo nano /etc/samba/smb.conf
```

Replace or append:

```ini
[global]
   workgroup = OPENHELM
   server string = OpenHelm Storage Node
   netbios name = STORAGE
   security = user
   map to guest = Bad User
   dns proxy = no

   # Performance tuning for Pi
   socket options = TCP_NODELAY IPTOS_LOWDELAY
   read raw = yes
   write raw = yes
   max xmit = 65535
   dead time = 15
   getwd cache = yes

   # macOS compatibility
   min protocol = SMB2
   vfs objects = fruit streams_xattr
   fruit:metadata = stream
   fruit:model = RackMac
   fruit:posix_rename = yes
   fruit:veto_appledouble = no
   fruit:wipe_intentionally_left_blank_rfork = yes
   fruit:delete_empty_adfiles = yes

[charts]
   comment = Nautical Charts
   path = /data/charts
   browseable = yes
   read only = no
   guest ok = no
   valid users = @openhelm
   create mask = 0664
   directory mask = 0775

[video]
   comment = Camera Recordings
   path = /data/video
   browseable = yes
   read only = yes
   guest ok = no
   valid users = @openhelm

[backups]
   comment = System Backups
   path = /data/backups
   browseable = yes
   read only = no
   guest ok = no
   valid users = @openhelm
   create mask = 0600
   directory mask = 0700

[tracks]
   comment = GPS Tracks and Logs
   path = /data/tracks
   browseable = yes
   read only = no
   guest ok = no
   valid users = @openhelm

[public]
   comment = Public Share
   path = /data/public
   browseable = yes
   read only = no
   guest ok = yes
   create mask = 0666
   directory mask = 0777
```

### Create Samba User

```bash
# Create system group
sudo groupadd openhelm

# Create user
sudo useradd -M -G openhelm -s /usr/sbin/nologin smbuser

# Set Samba password
sudo smbpasswd -a smbuser
sudo smbpasswd -e smbuser
```

### Enable and Start

```bash
sudo systemctl enable smbd nmbd
sudo systemctl restart smbd nmbd
```

### Test Connection

From Windows:
```
\\storage.local\charts
```

From macOS:
```
smb://storage.local/charts
```

From Linux:
```bash
smbclient //storage.local/charts -U smbuser
```

---

## NFS Configuration

NFS provides high-performance file sharing for Linux nodes (Navigation, AI, Network).

### Installation

```bash
sudo apt install -y nfs-kernel-server
```

### Configure Exports

```bash
sudo nano /etc/exports
```

Add the following:

```bash
# OpenHelm NFS Exports
# Syntax: path client(options)

# Charts - read-write for navigation node
/data/charts    192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)

# Video - read-only for AI node processing
/data/video     192.168.4.0/24(ro,sync,no_subtree_check)

# Tracks - read-write for all nodes
/data/tracks    192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)

# Backups - restricted to specific nodes
/data/backups   navigation.local(rw,sync,no_subtree_check,no_root_squash)
/data/backups   network.local(rw,sync,no_subtree_check,no_root_squash)
/data/backups   ai.local(rw,sync,no_subtree_check,no_root_squash)

# Logs - read-write for all nodes
/data/logs      192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)
```

### Apply Configuration

```bash
sudo exportfs -ra
sudo systemctl enable nfs-kernel-server
sudo systemctl restart nfs-kernel-server
```

### Verify Exports

```bash
sudo exportfs -v
```

### Client Mount (on other nodes)

On Navigation Node, Network Node, or AI Node:

```bash
# Install NFS client
sudo apt install -y nfs-common

# Create mount points
sudo mkdir -p /mnt/charts
sudo mkdir -p /mnt/tracks

# Mount manually
sudo mount -t nfs storage.local:/data/charts /mnt/charts
sudo mount -t nfs storage.local:/data/tracks /mnt/tracks

# Add to /etc/fstab for automatic mounting
echo 'storage.local:/data/charts /mnt/charts nfs defaults,_netdev,x-systemd.automount 0 0' | sudo tee -a /etc/fstab
echo 'storage.local:/data/tracks /mnt/tracks nfs defaults,_netdev,x-systemd.automount 0 0' | sudo tee -a /etc/fstab
```

### NFS Performance Tuning

For better performance over WiFi or slow networks:

```bash
sudo nano /etc/default/nfs-kernel-server
```

```ini
RPCNFSDCOUNT=8
RPCMOUNTDOPTS="--manage-gids"
```

---

## InfluxDB Setup

InfluxDB stores time-series data from all sensors: GPS positions, depth, wind, engine data, etc.

### Installation

```bash
# Add InfluxDB repository
curl -fsSL https://repos.influxdata.com/influxdata-archive_compat.key | sudo gpg --dearmor -o /etc/apt/trusted.gpg.d/influxdata.gpg
echo "deb [signed-by=/etc/apt/trusted.gpg.d/influxdata.gpg] https://repos.influxdata.com/debian stable main" | sudo tee /etc/apt/sources.list.d/influxdb.list

# Install InfluxDB 2.x
sudo apt update
sudo apt install -y influxdb2

# Enable and start
sudo systemctl enable influxdb
sudo systemctl start influxdb
```

### Initial Setup

Access the web UI at `http://storage.local:8086` or use the CLI:

```bash
influx setup \
  --username admin \
  --password openhelm-secure-password \
  --org openhelm \
  --bucket marine_data \
  --retention 365d \
  --force
```

### Create Additional Buckets

```bash
# Store the token from setup
export INFLUX_TOKEN="your-admin-token-here"

# Sensor data - 1 year retention
influx bucket create \
  --name sensors \
  --org openhelm \
  --retention 365d

# System metrics - 30 day retention
influx bucket create \
  --name system_metrics \
  --org openhelm \
  --retention 30d

# Camera events - 90 day retention
influx bucket create \
  --name camera_events \
  --org openhelm \
  --retention 90d

# High-resolution data - 7 day retention (then downsampled)
influx bucket create \
  --name sensors_raw \
  --org openhelm \
  --retention 7d
```

### Create API Tokens

```bash
# Read-only token for Grafana
influx auth create \
  --org openhelm \
  --description "Grafana read access" \
  --read-bucket sensors \
  --read-bucket marine_data \
  --read-bucket system_metrics \
  --read-bucket camera_events

# Write token for Signal K
influx auth create \
  --org openhelm \
  --description "Signal K writer" \
  --write-bucket sensors \
  --write-bucket marine_data

# Write token for system metrics
influx auth create \
  --org openhelm \
  --description "Telegraf system metrics" \
  --write-bucket system_metrics
```

### InfluxDB Configuration

```bash
sudo nano /etc/influxdb/config.toml
```

```toml
bolt-path = "/var/lib/influxdb/influxd.bolt"
engine-path = "/var/lib/influxdb/engine"

[http]
  bind-address = ":8086"

[storage-cache]
  # Limit cache for Pi 5 memory
  snapshot-memory-size = 26214400

[storage-wal]
  # Optimize for SSD
  wal-fsync-delay = "100ms"
```

### Example Data Write (from Signal K)

Signal K can write directly to InfluxDB. Configure in Signal K:

```json
{
  "type": "providers",
  "data": {
    "id": "influxdb",
    "enabled": true,
    "type": "InfluxDB",
    "options": {
      "url": "http://storage.local:8086",
      "token": "your-signalk-token",
      "org": "openhelm",
      "bucket": "marine_data"
    }
  }
}
```

### Example Queries

Query via CLI or Grafana:

```flux
// Get last hour of depth readings
from(bucket: "marine_data")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "navigation")
  |> filter(fn: (r) => r._field == "depth")

// Average wind speed over 10 minute windows
from(bucket: "marine_data")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "wind_speed")
  |> aggregateWindow(every: 10m, fn: mean)

// GPS track for the day
from(bucket: "marine_data")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "navigation")
  |> filter(fn: (r) => r._field == "latitude" or r._field == "longitude")
  |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
```

---

## Grafana Installation

Grafana provides beautiful dashboards for visualizing sensor data.

### Installation

```bash
# Add Grafana repository
curl -fsSL https://apt.grafana.com/gpg.key | sudo gpg --dearmor -o /etc/apt/trusted.gpg.d/grafana.gpg
echo "deb [signed-by=/etc/apt/trusted.gpg.d/grafana.gpg] https://apt.grafana.com stable main" | sudo tee /etc/apt/sources.list.d/grafana.list

# Install
sudo apt update
sudo apt install -y grafana

# Enable and start
sudo systemctl enable grafana-server
sudo systemctl start grafana-server
```

### Initial Configuration

Access Grafana at `http://storage.local:3000`

Default credentials:
- Username: `admin`
- Password: `admin` (change on first login)

### Add InfluxDB Data Source

1. Go to Configuration > Data Sources
2. Add data source > InfluxDB
3. Configure:

```yaml
Name: OpenHelm InfluxDB
Query Language: Flux
URL: http://localhost:8086
Organization: openhelm
Token: <grafana-read-token>
Default Bucket: marine_data
```

### Example Dashboard JSON

Save as `/data/grafana/dashboards/marine-overview.json`:

```json
{
  "dashboard": {
    "title": "Marine Overview",
    "uid": "marine-overview",
    "panels": [
      {
        "title": "Depth",
        "type": "gauge",
        "gridPos": {"h": 8, "w": 6, "x": 0, "y": 0},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -5m)\n  |> filter(fn: (r) => r._measurement == \"navigation\")\n  |> filter(fn: (r) => r._field == \"depth\")\n  |> last()"
          }
        ],
        "fieldConfig": {
          "defaults": {
            "unit": "lengthm",
            "min": 0,
            "max": 100,
            "thresholds": {
              "steps": [
                {"color": "red", "value": 0},
                {"color": "yellow", "value": 3},
                {"color": "green", "value": 10}
              ]
            }
          }
        }
      },
      {
        "title": "Speed Over Ground",
        "type": "gauge",
        "gridPos": {"h": 8, "w": 6, "x": 6, "y": 0},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -5m)\n  |> filter(fn: (r) => r._measurement == \"navigation\")\n  |> filter(fn: (r) => r._field == \"sog\")\n  |> last()"
          }
        ],
        "fieldConfig": {
          "defaults": {
            "unit": "velocityknot",
            "min": 0,
            "max": 15
          }
        }
      },
      {
        "title": "Wind Speed History",
        "type": "timeseries",
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -6h)\n  |> filter(fn: (r) => r._measurement == \"environment\")\n  |> filter(fn: (r) => r._field == \"wind_speed\")\n  |> aggregateWindow(every: 1m, fn: mean)"
          }
        ]
      },
      {
        "title": "GPS Track",
        "type": "geomap",
        "gridPos": {"h": 12, "w": 12, "x": 0, "y": 8},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -24h)\n  |> filter(fn: (r) => r._measurement == \"navigation\")\n  |> filter(fn: (r) => r._field == \"latitude\" or r._field == \"longitude\")\n  |> pivot(rowKey:[\"_time\"], columnKey: [\"_field\"], valueColumn: \"_value\")"
          }
        ]
      },
      {
        "title": "Engine RPM",
        "type": "timeseries",
        "gridPos": {"h": 6, "w": 12, "x": 12, "y": 8},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -2h)\n  |> filter(fn: (r) => r._measurement == \"propulsion\")\n  |> filter(fn: (r) => r._field == \"rpm\")"
          }
        ]
      },
      {
        "title": "Battery Voltage",
        "type": "stat",
        "gridPos": {"h": 6, "w": 6, "x": 12, "y": 14},
        "targets": [
          {
            "query": "from(bucket: \"marine_data\")\n  |> range(start: -5m)\n  |> filter(fn: (r) => r._measurement == \"electrical\")\n  |> filter(fn: (r) => r._field == \"voltage\")\n  |> last()"
          }
        ],
        "fieldConfig": {
          "defaults": {
            "unit": "volt",
            "thresholds": {
              "steps": [
                {"color": "red", "value": 11.5},
                {"color": "yellow", "value": 12.0},
                {"color": "green", "value": 12.5}
              ]
            }
          }
        }
      }
    ]
  }
}
```

### Provision Dashboards Automatically

```bash
sudo nano /etc/grafana/provisioning/dashboards/openhelm.yaml
```

```yaml
apiVersion: 1

providers:
  - name: 'OpenHelm'
    orgId: 1
    folder: 'OpenHelm'
    type: file
    disableDeletion: false
    editable: true
    options:
      path: /data/grafana/dashboards
```

### Additional Dashboard Ideas

1. **Engine Dashboard** - RPM, oil pressure, coolant temp, fuel level
2. **Electrical Dashboard** - Battery banks, solar input, charging status
3. **Weather Dashboard** - Barometric pressure trends, wind patterns
4. **Anchor Watch** - Position drift, depth changes, GPS accuracy
5. **Passage Stats** - Distance traveled, average speed, fuel consumption

---

## Video Recording

Record and manage IP camera footage from onboard cameras.

### Option 1: FFmpeg Direct Recording

Simple recording without AI detection.

#### Installation

```bash
sudo apt install -y ffmpeg
```

#### Recording Script

Create `/usr/local/bin/openhelm-recorder.sh`:

```bash
#!/bin/bash

# Configuration
CAMERA_URL="rtsp://camera.local:554/stream1"
OUTPUT_DIR="/data/video"
SEGMENT_TIME=3600  # 1 hour segments
RETENTION_DAYS=30

# Create dated directory
DATE_DIR="$OUTPUT_DIR/$(date +%Y/%m/%d)"
mkdir -p "$DATE_DIR"

# Record with segment rotation
ffmpeg -rtsp_transport tcp \
    -i "$CAMERA_URL" \
    -c:v copy \
    -c:a aac \
    -f segment \
    -segment_time $SEGMENT_TIME \
    -segment_format mp4 \
    -strftime 1 \
    -reset_timestamps 1 \
    "$DATE_DIR/camera_%H-%M-%S.mp4"
```

#### Systemd Service

Create `/etc/systemd/system/openhelm-recorder@.service`:

```ini
[Unit]
Description=OpenHelm Camera Recorder %i
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=openhelm
ExecStart=/usr/local/bin/openhelm-recorder.sh %i
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable for each camera:

```bash
sudo systemctl enable openhelm-recorder@bow
sudo systemctl enable openhelm-recorder@stern
sudo systemctl start openhelm-recorder@bow
```

### Option 2: Frigate NVR (Recommended)

Frigate provides AI-powered object detection and smart recording.

#### Prerequisites

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# Create directories
mkdir -p /data/frigate/config
mkdir -p /data/frigate/media
```

#### Frigate Configuration

Create `/data/frigate/config/config.yml`:

```yaml
mqtt:
  enabled: true
  host: network.local
  port: 1883
  topic_prefix: frigate
  client_id: frigate

database:
  path: /media/frigate/frigate.db

detectors:
  # Use CPU detection (or configure Coral/Hailo if available)
  cpu:
    type: cpu
    num_threads: 4

ffmpeg:
  hwaccel_args: []

cameras:
  bow_camera:
    ffmpeg:
      inputs:
        - path: rtsp://192.168.4.101:554/stream1
          roles:
            - detect
            - record
    detect:
      enabled: true
      width: 1280
      height: 720
      fps: 5
    record:
      enabled: true
      retain:
        days: 7
        mode: motion
      events:
        retain:
          default: 30
          mode: active_objects
    snapshots:
      enabled: true
      retain:
        default: 30
    objects:
      track:
        - person
        - boat
        - bird
      filters:
        person:
          min_score: 0.6
          threshold: 0.7
        boat:
          min_score: 0.5
          threshold: 0.6

  stern_camera:
    ffmpeg:
      inputs:
        - path: rtsp://192.168.4.102:554/stream1
          roles:
            - detect
            - record
    detect:
      enabled: true
      width: 1280
      height: 720
      fps: 5
    record:
      enabled: true
      retain:
        days: 7
        mode: motion
    objects:
      track:
        - person
        - boat

  engine_room:
    ffmpeg:
      inputs:
        - path: rtsp://192.168.4.103:554/stream1
          roles:
            - record
    detect:
      enabled: false
    record:
      enabled: true
      retain:
        days: 3
```

#### Docker Compose

Create `/data/frigate/docker-compose.yml`:

```yaml
version: "3.9"
services:
  frigate:
    container_name: frigate
    image: ghcr.io/blakeblackshear/frigate:stable
    restart: unless-stopped
    privileged: true
    shm_size: "256mb"
    volumes:
      - /etc/localtime:/etc/localtime:ro
      - /data/frigate/config:/config
      - /data/video:/media/frigate
      - type: tmpfs
        target: /tmp/cache
        tmpfs:
          size: 1000000000
    ports:
      - "5000:5000"
      - "8554:8554"  # RTSP restream
      - "8555:8555/tcp"  # WebRTC
      - "8555:8555/udp"
    environment:
      FRIGATE_RTSP_PASSWORD: "openhelm"
```

#### Start Frigate

```bash
cd /data/frigate
docker compose up -d
```

Access Frigate UI at `http://storage.local:5000`

#### MQTT Integration

Frigate publishes events to MQTT for integration with the OpenHelm dashboard:

```
frigate/events           - All detection events
frigate/bow_camera/motion - Motion detected
frigate/bow_camera/person - Person detected
frigate/bow_camera/boat   - Boat detected
```

---

## Backup Strategy

### Litestream for SQLite Replication

Litestream continuously replicates SQLite databases to remote storage or another node.

#### Installation

```bash
wget https://github.com/benbjohnson/litestream/releases/download/v0.3.13/litestream-v0.3.13-linux-arm64.deb
sudo dpkg -i litestream-v0.3.13-linux-arm64.deb
```

#### Configuration

Create `/etc/litestream.yml`:

```yaml
dbs:
  # Signal K database
  - path: /home/openhelm/.signalk/signalk.db
    replicas:
      - type: file
        path: /data/backups/signalk
        retention: 72h
        sync-interval: 60s

  # Frigate database
  - path: /data/frigate/config/frigate.db
    replicas:
      - type: file
        path: /data/backups/frigate
        retention: 168h
        sync-interval: 300s

  # OpenCPN settings (if using SQLite)
  - path: /home/openhelm/.opencpn/opencpn.db
    replicas:
      - type: file
        path: /data/backups/opencpn
        retention: 168h
        sync-interval: 300s

  # Optional: S3-compatible backup (when internet available)
  # - path: /home/openhelm/.signalk/signalk.db
  #   replicas:
  #     - type: s3
  #       bucket: openhelm-backups
  #       path: signalk
  #       endpoint: https://s3.amazonaws.com
  #       region: us-east-1
```

#### Systemd Service

```bash
sudo systemctl enable litestream
sudo systemctl start litestream
```

#### Restore from Backup

```bash
# Restore Signal K database
litestream restore -o /home/openhelm/.signalk/signalk.db /data/backups/signalk

# Restore to specific timestamp
litestream restore -o /tmp/signalk.db -timestamp 2024-01-15T10:30:00Z /data/backups/signalk
```

### rsync for File Backups

#### Backup Script

Create `/usr/local/bin/openhelm-backup.sh`:

```bash
#!/bin/bash

# OpenHelm Backup Script
# Runs daily via cron

set -e

BACKUP_DIR="/data/backups"
DATE=$(date +%Y-%m-%d)
LOG_FILE="/var/log/openhelm-backup.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Create backup directories
mkdir -p "$BACKUP_DIR/navigation"
mkdir -p "$BACKUP_DIR/network"
mkdir -p "$BACKUP_DIR/ai"
mkdir -p "$BACKUP_DIR/charts"

log "Starting OpenHelm backup..."

# Backup Navigation Node configs
log "Backing up Navigation Node..."
rsync -avz --delete \
    --exclude '*.log' \
    --exclude 'cache/' \
    openhelm@navigation.local:/home/openhelm/.opencpn/ \
    "$BACKUP_DIR/navigation/opencpn/" 2>&1 | tee -a "$LOG_FILE"

rsync -avz --delete \
    openhelm@navigation.local:/home/openhelm/.signalk/ \
    "$BACKUP_DIR/navigation/signalk/" 2>&1 | tee -a "$LOG_FILE"

# Backup Network Node configs
log "Backing up Network Node..."
rsync -avz --delete \
    openhelm@network.local:/etc/mosquitto/ \
    "$BACKUP_DIR/network/mosquitto/" 2>&1 | tee -a "$LOG_FILE"

rsync -avz --delete \
    openhelm@network.local:/etc/nginx/ \
    "$BACKUP_DIR/network/nginx/" 2>&1 | tee -a "$LOG_FILE"

# Backup AI Node configs
log "Backing up AI Node..."
rsync -avz --delete \
    openhelm@ai.local:/home/openhelm/.openhelm/ \
    "$BACKUP_DIR/ai/config/" 2>&1 | tee -a "$LOG_FILE"

# Backup InfluxDB
log "Backing up InfluxDB..."
influx backup "$BACKUP_DIR/influxdb/$DATE" \
    --org openhelm \
    --token "$INFLUX_TOKEN" 2>&1 | tee -a "$LOG_FILE"

# Keep only last 7 InfluxDB backups
find "$BACKUP_DIR/influxdb" -maxdepth 1 -type d -mtime +7 -exec rm -rf {} \;

# Backup Grafana
log "Backing up Grafana..."
cp -r /var/lib/grafana "$BACKUP_DIR/grafana/$DATE"
find "$BACKUP_DIR/grafana" -maxdepth 1 -type d -mtime +7 -exec rm -rf {} \;

# Create compressed archive for off-boat backup
log "Creating compressed archive..."
tar -czf "$BACKUP_DIR/openhelm-backup-$DATE.tar.gz" \
    -C "$BACKUP_DIR" \
    navigation network ai influxdb/$DATE grafana/$DATE

# Keep only last 30 days of archives
find "$BACKUP_DIR" -name "openhelm-backup-*.tar.gz" -mtime +30 -delete

log "Backup complete!"
```

#### Cron Schedule

```bash
sudo crontab -e
```

Add:

```cron
# Daily backup at 3 AM
0 3 * * * /usr/local/bin/openhelm-backup.sh

# Chart sync every 6 hours
0 */6 * * * rsync -avz /data/charts/ /data/backups/charts/
```

#### SSH Key Setup for Passwordless Backup

```bash
# Generate key on storage node
ssh-keygen -t ed25519 -f ~/.ssh/openhelm_backup -N ""

# Copy to other nodes
ssh-copy-id -i ~/.ssh/openhelm_backup.pub openhelm@navigation.local
ssh-copy-id -i ~/.ssh/openhelm_backup.pub openhelm@network.local
ssh-copy-id -i ~/.ssh/openhelm_backup.pub openhelm@ai.local
```

---

## Chart Management

### Directory Structure

```
/data/charts/
├── CM93/
│   └── ...
├── ENC/
│   ├── US5CA/
│   └── US6CA/
├── RNC/
│   └── BSB/
├── MBTiles/
│   ├── openstreetmap.mbtiles
│   └── satellite.mbtiles
└── Weather/
    ├── grib/
    └── gribs-archive/
```

### Chart Download Script

Create `/usr/local/bin/update-charts.sh`:

```bash
#!/bin/bash

# Update NOAA ENC Charts
CHART_DIR="/data/charts/ENC"
NOAA_URL="https://charts.noaa.gov/ENCs/All_ENCs.zip"

echo "Downloading latest NOAA ENC charts..."
wget -q --show-progress -O /tmp/enc_update.zip "$NOAA_URL"

echo "Extracting..."
unzip -o -q /tmp/enc_update.zip -d "$CHART_DIR"

rm /tmp/enc_update.zip

echo "Charts updated: $(date)"
```

### OpenCPN Chart Sync

On Navigation Node, mount charts from storage:

```bash
# /etc/fstab entry on navigation node
storage.local:/data/charts /home/openhelm/Charts nfs defaults,_netdev,x-systemd.automount 0 0
```

Configure OpenCPN to use `/home/openhelm/Charts` as chart directory.

### Chart Catalog

Create `/data/charts/catalog.json` for tracking:

```json
{
  "charts": [
    {
      "name": "NOAA ENC US West Coast",
      "type": "ENC",
      "path": "ENC/US5CA",
      "updated": "2024-01-15",
      "source": "NOAA"
    },
    {
      "name": "OpenSeaMap",
      "type": "MBTiles",
      "path": "MBTiles/openstreetmap.mbtiles",
      "updated": "2024-01-10",
      "source": "OpenSeaMap.org"
    }
  ],
  "last_sync": "2024-01-15T10:30:00Z"
}
```

---

## Storage Monitoring

### Telegraf for System Metrics

```bash
# Install Telegraf
curl -fsSL https://repos.influxdata.com/influxdata-archive_compat.key | sudo gpg --dearmor -o /etc/apt/trusted.gpg.d/influxdata.gpg
sudo apt update
sudo apt install -y telegraf
```

Configure `/etc/telegraf/telegraf.conf`:

```toml
[global_tags]
  node = "storage"

[agent]
  interval = "10s"
  round_interval = true
  hostname = "storage"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "openhelm"
  bucket = "system_metrics"

[[inputs.cpu]]
  percpu = true
  totalcpu = true

[[inputs.disk]]
  mount_points = ["/", "/data"]
  ignore_fs = ["tmpfs", "devtmpfs"]

[[inputs.diskio]]
  devices = ["nvme0n1"]

[[inputs.mem]]

[[inputs.net]]
  interfaces = ["eth0", "wlan0"]

[[inputs.system]]

[[inputs.temp]]

[[inputs.smart]]
  path_smartctl = "/usr/sbin/smartctl"
  path_nvme = "/usr/sbin/nvme"
  use_sudo = true

[[inputs.processes]]

[[inputs.nfsd]]
```

### Storage Alert Script

Create `/usr/local/bin/storage-alerts.sh`:

```bash
#!/bin/bash

# Storage monitoring and alerting
# Publishes alerts to MQTT

MQTT_HOST="network.local"
MQTT_TOPIC="openhelm/alerts/storage"

# Disk usage threshold (percent)
DISK_THRESHOLD=85

# Temperature threshold (Celsius)
TEMP_THRESHOLD=70

check_disk() {
    local usage=$(df /data | awk 'NR==2 {print $5}' | tr -d '%')
    if [ "$usage" -gt "$DISK_THRESHOLD" ]; then
        mosquitto_pub -h "$MQTT_HOST" -t "$MQTT_TOPIC" -m "{\"type\":\"disk\",\"severity\":\"warning\",\"message\":\"Storage at ${usage}%\",\"timestamp\":\"$(date -Iseconds)\"}"
    fi
}

check_nvme_health() {
    local temp=$(sudo nvme smart-log /dev/nvme0n1 | grep "temperature" | awk '{print $3}')
    if [ "$temp" -gt "$TEMP_THRESHOLD" ]; then
        mosquitto_pub -h "$MQTT_HOST" -t "$MQTT_TOPIC" -m "{\"type\":\"temperature\",\"severity\":\"warning\",\"message\":\"NVMe at ${temp}C\",\"timestamp\":\"$(date -Iseconds)\"}"
    fi

    # Check wear level
    local wear=$(sudo nvme smart-log /dev/nvme0n1 | grep "percentage_used" | awk '{print $3}')
    if [ "$wear" -gt 80 ]; then
        mosquitto_pub -h "$MQTT_HOST" -t "$MQTT_TOPIC" -m "{\"type\":\"wear\",\"severity\":\"critical\",\"message\":\"NVMe wear at ${wear}%\",\"timestamp\":\"$(date -Iseconds)\"}"
    fi
}

check_services() {
    for service in smbd nfs-kernel-server influxdb grafana-server; do
        if ! systemctl is-active --quiet "$service"; then
            mosquitto_pub -h "$MQTT_HOST" -t "$MQTT_TOPIC" -m "{\"type\":\"service\",\"severity\":\"critical\",\"message\":\"${service} is down\",\"timestamp\":\"$(date -Iseconds)\"}"
        fi
    done
}

# Run checks
check_disk
check_nvme_health
check_services
```

Add to cron:

```cron
*/5 * * * * /usr/local/bin/storage-alerts.sh
```

### Grafana Storage Dashboard

Add to storage monitoring dashboard:

```json
{
  "title": "Storage Health",
  "panels": [
    {
      "title": "Disk Usage",
      "type": "gauge",
      "targets": [{
        "query": "from(bucket: \"system_metrics\")\n  |> range(start: -5m)\n  |> filter(fn: (r) => r._measurement == \"disk\")\n  |> filter(fn: (r) => r.path == \"/data\")\n  |> filter(fn: (r) => r._field == \"used_percent\")\n  |> last()"
      }],
      "fieldConfig": {
        "defaults": {
          "unit": "percent",
          "max": 100,
          "thresholds": {
            "steps": [
              {"color": "green", "value": 0},
              {"color": "yellow", "value": 70},
              {"color": "red", "value": 85}
            ]
          }
        }
      }
    },
    {
      "title": "NVMe Temperature",
      "type": "stat",
      "targets": [{
        "query": "from(bucket: \"system_metrics\")\n  |> range(start: -5m)\n  |> filter(fn: (r) => r._measurement == \"smart_device\")\n  |> filter(fn: (r) => r._field == \"temp_c\")\n  |> last()"
      }],
      "fieldConfig": {
        "defaults": {
          "unit": "celsius",
          "thresholds": {
            "steps": [
              {"color": "green", "value": 0},
              {"color": "yellow", "value": 55},
              {"color": "red", "value": 70}
            ]
          }
        }
      }
    },
    {
      "title": "Disk I/O",
      "type": "timeseries",
      "targets": [{
        "query": "from(bucket: \"system_metrics\")\n  |> range(start: -1h)\n  |> filter(fn: (r) => r._measurement == \"diskio\")\n  |> filter(fn: (r) => r._field == \"read_bytes\" or r._field == \"write_bytes\")\n  |> derivative(unit: 1s, nonNegative: true)"
      }]
    }
  ]
}
```

---

## Data Retention Policies

### InfluxDB Retention

Configure bucket retention in InfluxDB:

| Bucket | Retention | Purpose |
|--------|-----------|---------|
| sensors_raw | 7 days | High-frequency sensor data (1 Hz) |
| marine_data | 365 days | Aggregated marine data (1 min averages) |
| system_metrics | 30 days | Node health metrics |
| camera_events | 90 days | Detection events and metadata |

### Downsampling Tasks

Create in InfluxDB for automatic data reduction:

```flux
// Downsample raw sensor data to 1-minute averages
option task = {
  name: "downsample_sensors",
  every: 5m,
}

from(bucket: "sensors_raw")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "sensors")
  |> aggregateWindow(every: 1m, fn: mean)
  |> to(bucket: "marine_data", org: "openhelm")
```

### Video Retention

Configure in Frigate config or via cleanup script:

```bash
#!/bin/bash
# /usr/local/bin/video-cleanup.sh

# Keep motion clips for 7 days
find /data/video/recordings -name "*.mp4" -mtime +7 -delete

# Keep event clips for 30 days
find /data/video/clips -name "*.mp4" -mtime +30 -delete

# Keep snapshots for 30 days
find /data/video/snapshots -name "*.jpg" -mtime +30 -delete

# Remove empty directories
find /data/video -type d -empty -delete
```

### Backup Retention

| Data Type | On-Node | Archive |
|-----------|---------|---------|
| InfluxDB backups | 7 days | 30 days |
| Configuration backups | 30 days | 90 days |
| Chart updates | Current | 2 versions |
| System logs | 7 days | 30 days |

### Cleanup Cron Jobs

```cron
# Daily cleanup at 4 AM
0 4 * * * /usr/local/bin/video-cleanup.sh
0 4 * * * find /var/log -name "*.gz" -mtime +7 -delete
0 4 * * * find /data/backups -name "*.tar.gz" -mtime +30 -delete

# Weekly optimization
0 5 * * 0 fstrim /data
```

---

## Troubleshooting

### NVMe Not Detected

```bash
# Check PCIe connection
lspci | grep -i nvme

# Check dmesg for errors
dmesg | grep -i nvme

# Verify config.txt settings
cat /boot/firmware/config.txt | grep pcie
```

### Samba Connection Issues

```bash
# Test configuration
testparm

# Check service status
systemctl status smbd nmbd

# View active connections
smbstatus

# Check firewall
sudo ufw status
```

### NFS Mount Failures

```bash
# Check exports
showmount -e localhost

# Check RPC services
rpcinfo -p

# Mount with verbose
sudo mount -v -t nfs storage.local:/data/charts /mnt/charts
```

### InfluxDB Issues

```bash
# Check service
systemctl status influxdb

# View logs
journalctl -u influxdb -f

# Check disk space
df -h /var/lib/influxdb
```

---

## Related Documentation

- [Architecture Overview](../Architecture-Overview.md)
- [Navigation Node](Navigation-Node.md)
- [Network Node](Network-Node.md)
- [AI Node](AI-Node.md)
- [Bill of Materials](../BOM.md)

---

*Last updated: February 2026*

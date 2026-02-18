# Network Node

The Network Node is the communications backbone of the OpenHelm marine computing cluster. It provides WiFi access point capabilities, message brokering, service discovery, and reverse proxy functions to unify all nodes under a single, reliable network.

## Overview

| Function | Technology | Port |
|----------|------------|------|
| WiFi Access Point | hostapd | - |
| DHCP Server | dnsmasq | 67/udp |
| DNS Server | dnsmasq | 53/udp |
| MQTT Broker | Mosquitto | 1883, 8883 (TLS) |
| Reverse Proxy | Nginx | 80, 443 |
| Service Discovery | Avahi/mDNS | 5353/udp |
| Dashboard | Static hosting | 80 |

**IP Scheme:** `192.168.88.0/24`

| Device | Static IP |
|--------|-----------|
| Network Node (this) | 192.168.88.1 |
| Navigation Node | 192.168.88.10 |
| Storage Node | 192.168.88.20 |
| AI Node | 192.168.88.30 |
| DHCP Pool (clients) | 192.168.88.100-199 |

---

## Hardware Requirements

### Minimum

| Component | Specification | Notes |
|-----------|---------------|-------|
| Raspberry Pi | Pi 5, 4GB RAM | Pi 4 4GB acceptable |
| Storage | 32GB microSD A2 | Samsung EVO Plus recommended |
| Power | 5V 5A USB-C | Official Pi 5 PSU or Power HAT |
| Cooling | Active cooler | Pi 5 requires active cooling under load |

### Required Accessories

| Component | Model | Purpose |
|-----------|-------|---------|
| External WiFi Adapter | ALFA AWUS036ACM | 2.4/5GHz AP with better range |
| USB Extension | Short USB 3.0 cable | Keep adapter away from Pi RF noise |
| Ethernet Cable | Cat6, 0.5-1m | Connect to boat network switch |

### Recommended

| Component | Model | Purpose |
|-----------|-------|---------|
| Ethernet Switch | TP-Link TL-SG108 | Connect all nodes |
| Secondary WiFi | Built-in or USB | WAN uplink (marina WiFi) |
| Antenna Extension | RP-SMA cable + panel antenna | Improved cockpit coverage |

### WiFi Adapter Selection

The external WiFi adapter is critical for reliable AP operation. Requirements:

1. **AP Mode Support** - Must support `nl80211` driver and AP mode
2. **5GHz Capable** - Cleaner spectrum on boats
3. **External Antenna** - Better range and positioning flexibility
4. **Linux Support** - Mainline kernel driver preferred

**Tested Adapters:**

| Adapter | Chipset | Driver | 5GHz | Recommendation |
|---------|---------|--------|------|----------------|
| ALFA AWUS036ACM | MediaTek MT7612U | mt76 | Yes | Best choice |
| ALFA AWUS036ACHM | MediaTek MT7610U | mt76 | Yes | Good budget option |
| Panda PAU09 | Ralink RT5572 | rt2800usb | Yes | Works, weaker signal |

**Avoid:** Realtek 8812AU/8814AU - driver issues, unreliable AP mode.

---

## Network Interface Configuration

The Network Node uses two network interfaces:

- `eth0` - Wired connection to boat switch (static IP)
- `wlan1` - External USB adapter for Access Point
- `wlan0` - (Optional) Built-in WiFi for WAN uplink

### /etc/network/interfaces.d/eth0

```bash
# Boat network - static IP
auto eth0
iface eth0 inet static
    address 192.168.88.1
    netmask 255.255.255.0
    gateway 192.168.88.1
```

### /etc/network/interfaces.d/wlan1

```bash
# Access Point interface - managed by hostapd
auto wlan1
iface wlan1 inet static
    address 192.168.88.1
    netmask 255.255.255.0
```

### Disable NetworkManager for AP Interface

```bash
# /etc/NetworkManager/conf.d/unmanaged.conf
[keyfile]
unmanaged-devices=interface-name:wlan1
```

---

## hostapd - Access Point Configuration

### Installation

```bash
sudo apt update
sudo apt install hostapd
sudo systemctl unmask hostapd
sudo systemctl enable hostapd
```

### /etc/hostapd/hostapd.conf

```bash
# Interface configuration
interface=wlan1
driver=nl80211
hw_mode=a
channel=36
country_code=US

# SSID and security
ssid=OpenHelm
wpa=2
wpa_passphrase=YOUR_SECURE_PASSPHRASE_HERE
wpa_key_mgmt=WPA-PSK
wpa_pairwise=CCMP
rsn_pairwise=CCMP

# 802.11ac (WiFi 5) settings
ieee80211ac=1
ieee80211d=1
ieee80211h=1

# WMM for QoS (required for 802.11n/ac)
wmm_enabled=1

# Band steering - prefer 5GHz
# ieee80211n=1
# ht_capab=[HT40+][SHORT-GI-20][SHORT-GI-40][DSSS_CCK-40]

# VHT capabilities for 80MHz channels (if supported)
vht_oper_chwidth=1
vht_oper_centr_freq_seg0_idx=42

# Beacon and DTIM settings
beacon_int=100
dtim_period=2

# Maximum stations
max_num_sta=20

# Logging
logger_syslog=-1
logger_syslog_level=2
logger_stdout=-1
logger_stdout_level=2

# Control interface for hostapd_cli
ctrl_interface=/var/run/hostapd
ctrl_interface_group=0
```

### /etc/default/hostapd

```bash
DAEMON_CONF="/etc/hostapd/hostapd.conf"
```

### 2.4GHz Fallback Configuration

If 5GHz is unavailable or range is more important than speed:

```bash
# /etc/hostapd/hostapd-2.4ghz.conf
interface=wlan1
driver=nl80211
hw_mode=g
channel=6
country_code=US

ssid=OpenHelm
wpa=2
wpa_passphrase=YOUR_SECURE_PASSPHRASE_HERE
wpa_key_mgmt=WPA-PSK
wpa_pairwise=CCMP
rsn_pairwise=CCMP

ieee80211n=1
wmm_enabled=1
ht_capab=[HT40+][SHORT-GI-20][SHORT-GI-40]

max_num_sta=20
```

### Verify AP Mode Support

```bash
# Check adapter capabilities
iw list | grep -A 10 "Supported interface modes"

# Should show:
#   * AP
#   * AP/VLAN

# Check current mode
iw dev wlan1 info
```

---

## dnsmasq - DHCP and DNS

### Installation

```bash
sudo apt install dnsmasq
sudo systemctl enable dnsmasq
```

### /etc/dnsmasq.conf

```bash
# Listen on boat network interfaces
interface=eth0
interface=wlan1
bind-interfaces

# Never forward plain names (without domain)
domain-needed
bogus-priv

# Local domain
domain=boat.local
local=/boat.local/

# DHCP configuration
dhcp-range=192.168.88.100,192.168.88.199,255.255.255.0,24h
dhcp-option=option:router,192.168.88.1
dhcp-option=option:dns-server,192.168.88.1

# Static leases for OpenHelm nodes
dhcp-host=dc:a6:32:xx:xx:xx,navigation,192.168.88.10
dhcp-host=dc:a6:32:yy:yy:yy,storage,192.168.88.20
dhcp-host=dc:a6:32:zz:zz:zz,ai,192.168.88.30

# Local DNS entries for nodes
address=/network.boat.local/192.168.88.1
address=/navigation.boat.local/192.168.88.10
address=/storage.boat.local/192.168.88.20
address=/ai.boat.local/192.168.88.30

# Service aliases
address=/mqtt.boat.local/192.168.88.1
address=/dashboard.boat.local/192.168.88.1
address=/signalk.boat.local/192.168.88.10
address=/grafana.boat.local/192.168.88.20

# Also resolve without .boat.local suffix
address=/network.local/192.168.88.1
address=/navigation.local/192.168.88.10
address=/storage.local/192.168.88.20
address=/ai.local/192.168.88.30
address=/mqtt.local/192.168.88.1

# Upstream DNS (when WAN available)
server=8.8.8.8
server=8.8.4.4
# Or use Cloudflare
# server=1.1.1.1
# server=1.0.0.1

# Cache size
cache-size=1000

# DHCP logging
log-dhcp

# Lease file location
dhcp-leasefile=/var/lib/misc/dnsmasq.leases
```

### /etc/resolv.conf

```bash
nameserver 127.0.0.1
search boat.local
```

### Testing DHCP and DNS

```bash
# Test DNS resolution
dig @127.0.0.1 navigation.boat.local

# View current leases
cat /var/lib/misc/dnsmasq.leases

# Monitor DHCP activity
journalctl -fu dnsmasq
```

---

## Mosquitto - MQTT Broker

MQTT is the primary inter-node communication protocol for OpenHelm. All sensor data, commands, and status messages flow through the broker.

### Installation

```bash
sudo apt install mosquitto mosquitto-clients
sudo systemctl enable mosquitto
```

### /etc/mosquitto/mosquitto.conf

```bash
# General configuration
pid_file /run/mosquitto/mosquitto.pid
persistence true
persistence_location /var/lib/mosquitto/
log_dest syslog
log_dest stdout
log_type error
log_type warning
log_type notice
log_type information

# Default listener (unencrypted, local network only)
listener 1883 0.0.0.0
protocol mqtt

# WebSocket listener (for browser clients)
listener 9001 0.0.0.0
protocol websockets

# Authentication
allow_anonymous false
password_file /etc/mosquitto/passwd

# ACL for topic permissions
acl_file /etc/mosquitto/acl

# Connection limits
max_connections 100
max_queued_messages 1000

# Persistence for retained messages
autosave_interval 300
autosave_on_changes true

# Include additional config files
include_dir /etc/mosquitto/conf.d
```

### /etc/mosquitto/conf.d/tls.conf (Optional but Recommended)

```bash
# TLS encrypted listener
listener 8883 0.0.0.0
protocol mqtt
cafile /etc/mosquitto/certs/ca.crt
certfile /etc/mosquitto/certs/server.crt
keyfile /etc/mosquitto/certs/server.key
tls_version tlsv1.2
require_certificate false
```

### Create Users

```bash
# Create password file
sudo mosquitto_passwd -c /etc/mosquitto/passwd openhelm
# Enter password when prompted

# Add additional users
sudo mosquitto_passwd /etc/mosquitto/passwd navigation
sudo mosquitto_passwd /etc/mosquitto/passwd storage
sudo mosquitto_passwd /etc/mosquitto/passwd ai
sudo mosquitto_passwd /etc/mosquitto/passwd dashboard
```

### /etc/mosquitto/acl

```bash
# OpenHelm MQTT Access Control List

# Admin user - full access
user openhelm
topic readwrite #

# Navigation node
user navigation
topic readwrite openhelm/navigation/#
topic readwrite openhelm/signalk/#
topic readwrite openhelm/nmea/#
topic readwrite openhelm/autopilot/#
topic read openhelm/ai/#
topic read openhelm/weather/#
topic write openhelm/status/navigation

# Storage node
user storage
topic read openhelm/#
topic readwrite openhelm/storage/#
topic write openhelm/status/storage

# AI node
user ai
topic read openhelm/navigation/#
topic read openhelm/signalk/#
topic read openhelm/cameras/#
topic readwrite openhelm/ai/#
topic write openhelm/alerts/#
topic write openhelm/status/ai

# Dashboard (read-only + commands)
user dashboard
topic read openhelm/#
topic write openhelm/commands/#
```

### MQTT Topic Structure

```
openhelm/
├── status/
│   ├── navigation          # Node heartbeat and health
│   ├── storage
│   ├── ai
│   └── network
├── navigation/
│   ├── position            # GPS position {lat, lon, sog, cog}
│   ├── heading             # Compass heading
│   ├── depth               # Depth sounder
│   ├── wind/
│   │   ├── apparent        # AWA, AWS
│   │   └── true            # TWA, TWS
│   ├── route/
│   │   ├── active          # Current route info
│   │   ├── waypoint        # Next waypoint
│   │   └── xte             # Cross-track error
│   └── anchor/
│       ├── status          # Set/cleared
│       ├── position        # Anchor position
│       └── alarm           # Drag alarm
├── signalk/
│   └── delta               # Signal K delta messages
├── nmea/
│   ├── 0183/               # Raw NMEA 0183 sentences
│   └── 2000/               # NMEA 2000 PGNs (decoded)
├── autopilot/
│   ├── status              # Engaged/standby
│   ├── mode                # Compass/GPS/Wind
│   ├── heading/
│   │   ├── command         # Commanded heading
│   │   └── actual          # Current heading
│   └── commands/
│       ├── engage
│       ├── disengage
│       └── adjust          # +1, -1, +10, -10
├── ai/
│   ├── detections          # Object detection results
│   ├── collision/
│   │   ├── warning         # Collision warnings
│   │   └── targets         # Tracked vessels
│   ├── weather/
│   │   └── prediction      # AI weather analysis
│   └── voice/
│       └── command         # Voice command results
├── cameras/
│   ├── bow/frame           # Base64 JPEG frames
│   ├── stern/frame
│   └── mast/frame
├── alerts/
│   ├── critical            # Immediate action required
│   ├── warning             # Attention needed
│   └── info                # Informational
├── storage/
│   ├── status              # Disk usage, health
│   └── sync                # Sync status
├── commands/
│   ├── navigation/         # Commands to nav node
│   ├── autopilot/          # Autopilot commands
│   └── system/             # System-wide commands
└── weather/
    ├── current             # Current conditions
    └── forecast            # Weather forecast data
```

### Message Format (JSON)

```json
{
  "timestamp": "2024-01-15T14:32:00.123Z",
  "source": "navigation",
  "data": {
    "latitude": 37.7749,
    "longitude": -122.4194,
    "sog": 6.5,
    "cog": 245.3
  }
}
```

### Testing MQTT

```bash
# Subscribe to all topics
mosquitto_sub -h localhost -u openhelm -P password -t 'openhelm/#' -v

# Publish test message
mosquitto_pub -h localhost -u openhelm -P password \
  -t 'openhelm/test' -m '{"test": "hello"}'

# Monitor broker status
mosquitto_sub -h localhost -u openhelm -P password -t '$SYS/#' -v
```

---

## Nginx - Reverse Proxy

Nginx routes all HTTP traffic to appropriate backend services, providing a unified web interface.

### Installation

```bash
sudo apt install nginx
sudo systemctl enable nginx
```

### /etc/nginx/nginx.conf

```nginx
user www-data;
worker_processes auto;
pid /run/nginx.pid;
include /etc/nginx/modules-enabled/*.conf;

events {
    worker_connections 768;
    multi_accept on;
}

http {
    # Basic settings
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    keepalive_timeout 65;
    types_hash_max_size 2048;

    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # SSL settings
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    # Logging
    access_log /var/log/nginx/access.log;
    error_log /var/log/nginx/error.log;

    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types text/plain text/css text/xml application/json application/javascript
               application/xml+rss text/javascript image/svg+xml;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=general:10m rate=10r/s;
    limit_conn_zone $binary_remote_addr zone=addr:10m;

    # Upstream definitions
    upstream signalk {
        server 192.168.88.10:3000;
        keepalive 32;
    }

    upstream opencpn {
        server 192.168.88.10:8080;
        keepalive 32;
    }

    upstream grafana {
        server 192.168.88.20:3000;
        keepalive 32;
    }

    upstream ai_api {
        server 192.168.88.30:8000;
        keepalive 32;
    }

    # WebSocket upgrade map
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    # Include site configurations
    include /etc/nginx/conf.d/*.conf;
    include /etc/nginx/sites-enabled/*;
}
```

### /etc/nginx/sites-available/openhelm

```nginx
# Main OpenHelm reverse proxy configuration

server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name dashboard.boat.local network.boat.local network.local _;

    root /var/www/openhelm-dashboard;
    index index.html;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Dashboard - static files
    location / {
        try_files $uri $uri/ /index.html;
        expires 1h;
        add_header Cache-Control "public, immutable";
    }

    # Signal K API and WebSocket
    location /signalk/ {
        proxy_pass http://signalk/signalk/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 86400;
        proxy_send_timeout 86400;
    }

    # OpenCPN Web Control API
    location /opencpn/ {
        proxy_pass http://opencpn/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 86400;
    }

    # Grafana dashboards
    location /grafana/ {
        proxy_pass http://grafana/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # AI Node API
    location /ai/ {
        proxy_pass http://ai_api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300;
    }

    # AI camera streams
    location /cameras/ {
        proxy_pass http://ai_api/cameras/;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        chunked_transfer_encoding off;
    }

    # MQTT over WebSocket
    location /mqtt {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }

    # Health check endpoint
    location /health {
        access_log off;
        return 200 'OK';
        add_header Content-Type text/plain;
    }

    # Node status API
    location /api/status {
        alias /var/www/openhelm-dashboard/api/status.json;
        add_header Content-Type application/json;
        expires -1;
    }
}

# HTTPS server (optional, for WAN access)
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name dashboard.boat.local;

    ssl_certificate /etc/nginx/ssl/openhelm.crt;
    ssl_certificate_key /etc/nginx/ssl/openhelm.key;

    # Include same location blocks as port 80
    include /etc/nginx/snippets/openhelm-locations.conf;
}
```

### Enable Site

```bash
sudo ln -s /etc/nginx/sites-available/openhelm /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

---

## Avahi - Service Discovery

Avahi provides zero-configuration networking via mDNS, allowing devices to discover OpenHelm services without manual configuration.

### Installation

```bash
sudo apt install avahi-daemon avahi-utils
sudo systemctl enable avahi-daemon
```

### /etc/avahi/avahi-daemon.conf

```ini
[server]
host-name=network
domain-name=local
use-ipv4=yes
use-ipv6=no
allow-interfaces=eth0,wlan1
deny-interfaces=wlan0
ratelimit-interval-usec=1000000
ratelimit-burst=1000

[wide-area]
enable-wide-area=no

[publish]
publish-addresses=yes
publish-hinfo=yes
publish-workstation=no
publish-domain=yes
publish-dns-servers=192.168.88.1
publish-resolv-conf-dns-servers=no

[reflector]
enable-reflector=yes
reflect-ipv=no

[rlimits]
rlimit-core=0
rlimit-data=4194304
rlimit-fsize=0
rlimit-nofile=768
rlimit-stack=4194304
rlimit-nproc=3
```

### Service Definitions

#### /etc/avahi/services/mqtt.service

```xml
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name>OpenHelm MQTT Broker</name>
  <service>
    <type>_mqtt._tcp</type>
    <port>1883</port>
    <txt-record>version=2.0</txt-record>
    <txt-record>boat=openhelm</txt-record>
  </service>
</service-group>
```

#### /etc/avahi/services/http.service

```xml
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name>OpenHelm Dashboard</name>
  <service>
    <type>_http._tcp</type>
    <port>80</port>
    <txt-record>path=/</txt-record>
    <txt-record>boat=openhelm</txt-record>
  </service>
</service-group>
```

#### /etc/avahi/services/signalk.service

```xml
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name>OpenHelm Signal K</name>
  <service>
    <type>_signalk-http._tcp</type>
    <port>80</port>
    <txt-record>path=/signalk</txt-record>
    <txt-record>version=2.0</txt-record>
  </service>
  <service>
    <type>_signalk-ws._tcp</type>
    <port>80</port>
    <txt-record>path=/signalk/v1/stream</txt-record>
  </service>
</service-group>
```

### Browse Services

```bash
# List all services on the network
avahi-browse -art

# Find specific service types
avahi-browse -rt _mqtt._tcp
avahi-browse -rt _http._tcp

# Resolve hostname
avahi-resolve -n navigation.local
```

---

## Firewall Configuration

### iptables Rules

#### /etc/iptables/rules.v4

```bash
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]

# Loopback
-A INPUT -i lo -j ACCEPT
-A OUTPUT -o lo -j ACCEPT

# Established connections
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT

# ICMP (ping)
-A INPUT -p icmp --icmp-type echo-request -j ACCEPT

# SSH (rate limited)
-A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -m recent --set
-A INPUT -p tcp --dport 22 -m conntrack --ctstate NEW -m recent --update --seconds 60 --hitcount 4 -j DROP
-A INPUT -p tcp --dport 22 -j ACCEPT

# DNS
-A INPUT -p udp --dport 53 -j ACCEPT
-A INPUT -p tcp --dport 53 -j ACCEPT

# DHCP
-A INPUT -p udp --dport 67 -j ACCEPT

# HTTP/HTTPS
-A INPUT -p tcp --dport 80 -j ACCEPT
-A INPUT -p tcp --dport 443 -j ACCEPT

# MQTT
-A INPUT -p tcp --dport 1883 -j ACCEPT
-A INPUT -p tcp --dport 8883 -j ACCEPT
-A INPUT -p tcp --dport 9001 -j ACCEPT

# mDNS
-A INPUT -p udp --dport 5353 -j ACCEPT

# Drop invalid packets
-A INPUT -m conntrack --ctstate INVALID -j DROP

# Log dropped packets (optional, can be noisy)
# -A INPUT -j LOG --log-prefix "iptables-dropped: " --log-level 4

COMMIT

*nat
:PREROUTING ACCEPT [0:0]
:INPUT ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]

# NAT for WAN uplink (when connected)
-A POSTROUTING -o wlan0 -j MASQUERADE

COMMIT
```

### Enable IP Forwarding

```bash
# /etc/sysctl.d/99-openhelm.conf
net.ipv4.ip_forward=1
net.ipv4.conf.all.forwarding=1

# Apply immediately
sudo sysctl -p /etc/sysctl.d/99-openhelm.conf
```

### Apply and Persist Rules

```bash
sudo apt install iptables-persistent

# Save current rules
sudo iptables-save > /etc/iptables/rules.v4
sudo ip6tables-save > /etc/iptables/rules.v6

# Rules load automatically on boot via netfilter-persistent service
```

### nftables Alternative

For newer systems preferring nftables:

#### /etc/nftables.conf

```
#!/usr/sbin/nft -f

flush ruleset

table inet filter {
    chain input {
        type filter hook input priority 0; policy drop;

        # Established connections
        ct state established,related accept

        # Loopback
        iif lo accept

        # ICMP
        icmp type echo-request accept

        # Services
        tcp dport { 22, 53, 80, 443, 1883, 8883, 9001 } accept
        udp dport { 53, 67, 5353 } accept
    }

    chain forward {
        type filter hook forward priority 0; policy drop;

        # Allow forwarding for NAT
        ct state established,related accept
        iif eth0 oif wlan0 accept
        iif wlan1 oif wlan0 accept
    }

    chain output {
        type filter hook output priority 0; policy accept;
    }
}

table inet nat {
    chain postrouting {
        type nat hook postrouting priority 100;
        oif wlan0 masquerade
    }
}
```

---

## Optional: WAN Uplink

The Network Node can bridge the boat network to the internet via marina WiFi or Starlink.

### Marina WiFi Bridging

Use the built-in WiFi (`wlan0`) to connect to marina networks while the external adapter (`wlan1`) serves the AP.

#### /etc/wpa_supplicant/wpa_supplicant-wlan0.conf

```bash
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1
country=US

# Priority-ordered networks
network={
    ssid="Marina_WiFi"
    psk="marina_password"
    priority=10
    id_str="marina"
}

network={
    ssid="Backup_Network"
    psk="backup_password"
    priority=5
    id_str="backup"
}

# Open networks (captive portals)
network={
    ssid="Marina_Guest"
    key_mgmt=NONE
    priority=1
    id_str="guest"
}
```

#### /etc/network/interfaces.d/wlan0

```bash
# WAN uplink interface
allow-hotplug wlan0
iface wlan0 inet dhcp
    wpa-conf /etc/wpa_supplicant/wpa_supplicant-wlan0.conf
    post-up /usr/local/bin/openhelm-wan-up.sh
    pre-down /usr/local/bin/openhelm-wan-down.sh
```

#### /usr/local/bin/openhelm-wan-up.sh

```bash
#!/bin/bash
# Called when WAN interface comes up

# Enable NAT
iptables -t nat -A POSTROUTING -o wlan0 -j MASQUERADE
iptables -A FORWARD -i eth0 -o wlan0 -j ACCEPT
iptables -A FORWARD -i wlan1 -o wlan0 -j ACCEPT
iptables -A FORWARD -i wlan0 -o eth0 -m state --state RELATED,ESTABLISHED -j ACCEPT
iptables -A FORWARD -i wlan0 -o wlan1 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Update resolv.conf with upstream DNS
echo "nameserver 8.8.8.8" >> /etc/resolv.conf

# Notify via MQTT
mosquitto_pub -h localhost -u openhelm -P password \
  -t 'openhelm/status/network/wan' \
  -m '{"connected": true, "interface": "wlan0", "timestamp": "'$(date -Iseconds)'"}'

logger "OpenHelm WAN uplink connected on wlan0"
```

#### /usr/local/bin/openhelm-wan-down.sh

```bash
#!/bin/bash
# Called when WAN interface goes down

# Disable NAT rules for this interface
iptables -t nat -D POSTROUTING -o wlan0 -j MASQUERADE 2>/dev/null
iptables -D FORWARD -i eth0 -o wlan0 -j ACCEPT 2>/dev/null
iptables -D FORWARD -i wlan1 -o wlan0 -j ACCEPT 2>/dev/null

# Notify via MQTT
mosquitto_pub -h localhost -u openhelm -P password \
  -t 'openhelm/status/network/wan' \
  -m '{"connected": false, "interface": "wlan0", "timestamp": "'$(date -Iseconds)'"}'

logger "OpenHelm WAN uplink disconnected"
```

### Starlink Integration

Starlink connects via Ethernet. Configure as a secondary WAN interface.

#### /etc/network/interfaces.d/eth1

```bash
# Starlink WAN interface
auto eth1
iface eth1 inet dhcp
    post-up /usr/local/bin/openhelm-starlink-up.sh
    pre-down /usr/local/bin/openhelm-starlink-down.sh
```

#### /usr/local/bin/openhelm-starlink-up.sh

```bash
#!/bin/bash
# Starlink connection handler

# Set as default gateway with higher priority than WiFi
ip route add default via $(ip route show dev eth1 | grep default | awk '{print $3}') dev eth1 metric 50

# Enable NAT for Starlink
iptables -t nat -A POSTROUTING -o eth1 -j MASQUERADE
iptables -A FORWARD -i eth0 -o eth1 -j ACCEPT
iptables -A FORWARD -i wlan1 -o eth1 -j ACCEPT
iptables -A FORWARD -i eth1 -o eth0 -m state --state RELATED,ESTABLISHED -j ACCEPT
iptables -A FORWARD -i eth1 -o wlan1 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Access Starlink statistics API
# curl http://192.168.100.1/api/v1/status

mosquitto_pub -h localhost -u openhelm -P password \
  -t 'openhelm/status/network/wan' \
  -m '{"connected": true, "interface": "eth1", "type": "starlink", "timestamp": "'$(date -Iseconds)'"}'

logger "OpenHelm Starlink connected on eth1"
```

### Captive Portal Handler

Many marina networks require captive portal login. This script automates detection and notification.

#### /usr/local/bin/openhelm-captive-check.sh

```bash
#!/bin/bash
# Check for captive portal and notify dashboard

CAPTIVE_CHECK_URL="http://connectivitycheck.gstatic.com/generate_204"

check_captive() {
    response=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$CAPTIVE_CHECK_URL")

    if [ "$response" = "204" ]; then
        echo "no_captive"
    elif [ "$response" = "302" ] || [ "$response" = "200" ]; then
        echo "captive_detected"
    else
        echo "no_internet"
    fi
}

status=$(check_captive)

mosquitto_pub -h localhost -u openhelm -P password \
  -t 'openhelm/status/network/captive' \
  -m "{\"status\": \"$status\", \"timestamp\": \"$(date -Iseconds)\"}"

if [ "$status" = "captive_detected" ]; then
    logger "OpenHelm: Captive portal detected - manual login required"
fi
```

Add to cron for periodic checking:

```bash
# /etc/cron.d/openhelm-captive
*/5 * * * * root /usr/local/bin/openhelm-captive-check.sh
```

---

## Monitoring and Dashboard Hosting

### Dashboard Deployment

The Network Node hosts the OpenHelm dashboard, a static web application.

```bash
# Dashboard location
sudo mkdir -p /var/www/openhelm-dashboard

# Deploy from build
sudo cp -r /path/to/openhelm-dashboard/dist/* /var/www/openhelm-dashboard/

# Set permissions
sudo chown -R www-data:www-data /var/www/openhelm-dashboard
```

### System Monitoring Script

#### /usr/local/bin/openhelm-monitor.sh

```bash
#!/bin/bash
# Publish system metrics to MQTT

MQTT_HOST="localhost"
MQTT_USER="openhelm"
MQTT_PASS="password"
TOPIC_BASE="openhelm/status/network"

# CPU temperature
cpu_temp=$(vcgencmd measure_temp | grep -oP '\d+\.\d+')

# CPU usage
cpu_usage=$(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1)

# Memory usage
mem_total=$(free -m | awk '/Mem:/ {print $2}')
mem_used=$(free -m | awk '/Mem:/ {print $3}')
mem_percent=$(awk "BEGIN {printf \"%.1f\", ($mem_used/$mem_total)*100}")

# Disk usage
disk_percent=$(df -h / | awk 'NR==2 {print $5}' | tr -d '%')

# Network stats
rx_bytes=$(cat /sys/class/net/eth0/statistics/rx_bytes 2>/dev/null || echo 0)
tx_bytes=$(cat /sys/class/net/eth0/statistics/tx_bytes 2>/dev/null || echo 0)

# WiFi client count
wifi_clients=$(iw dev wlan1 station dump 2>/dev/null | grep -c "Station" || echo 0)

# Uptime
uptime_seconds=$(awk '{print int($1)}' /proc/uptime)

# Services status
hostapd_status=$(systemctl is-active hostapd)
mosquitto_status=$(systemctl is-active mosquitto)
nginx_status=$(systemctl is-active nginx)
dnsmasq_status=$(systemctl is-active dnsmasq)

# Build JSON payload
payload=$(cat <<EOF
{
  "timestamp": "$(date -Iseconds)",
  "hostname": "$(hostname)",
  "uptime_seconds": $uptime_seconds,
  "cpu": {
    "temperature": $cpu_temp,
    "usage_percent": $cpu_usage
  },
  "memory": {
    "total_mb": $mem_total,
    "used_mb": $mem_used,
    "percent": $mem_percent
  },
  "disk": {
    "percent": $disk_percent
  },
  "network": {
    "rx_bytes": $rx_bytes,
    "tx_bytes": $tx_bytes,
    "wifi_clients": $wifi_clients
  },
  "services": {
    "hostapd": "$hostapd_status",
    "mosquitto": "$mosquitto_status",
    "nginx": "$nginx_status",
    "dnsmasq": "$dnsmasq_status"
  }
}
EOF
)

mosquitto_pub -h "$MQTT_HOST" -u "$MQTT_USER" -P "$MQTT_PASS" \
  -t "$TOPIC_BASE/metrics" -m "$payload"
```

### Systemd Timer for Monitoring

#### /etc/systemd/system/openhelm-monitor.service

```ini
[Unit]
Description=OpenHelm Network Monitor
After=mosquitto.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/openhelm-monitor.sh
User=root
```

#### /etc/systemd/system/openhelm-monitor.timer

```ini
[Unit]
Description=Run OpenHelm Monitor every 10 seconds

[Timer]
OnBootSec=30
OnUnitActiveSec=10

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl enable --now openhelm-monitor.timer
```

### Node Health Checking

#### /usr/local/bin/openhelm-health-check.sh

```bash
#!/bin/bash
# Check health of all OpenHelm nodes

declare -A NODES=(
    ["navigation"]="192.168.88.10"
    ["storage"]="192.168.88.20"
    ["ai"]="192.168.88.30"
)

declare -A SERVICES=(
    ["navigation"]="3000"  # Signal K
    ["storage"]="3000"     # Grafana
    ["ai"]="8000"          # AI API
)

for node in "${!NODES[@]}"; do
    ip="${NODES[$node]}"
    port="${SERVICES[$node]}"

    # Ping check
    if ping -c 1 -W 2 "$ip" > /dev/null 2>&1; then
        ping_status="up"
    else
        ping_status="down"
    fi

    # Service check
    if nc -z -w2 "$ip" "$port" 2>/dev/null; then
        service_status="up"
    else
        service_status="down"
    fi

    payload="{\"node\": \"$node\", \"ip\": \"$ip\", \"ping\": \"$ping_status\", \"service\": \"$service_status\", \"timestamp\": \"$(date -Iseconds)\"}"

    mosquitto_pub -h localhost -u openhelm -P password \
      -t "openhelm/status/nodes/$node" -m "$payload"

    # Alert if node is down
    if [ "$ping_status" = "down" ]; then
        mosquitto_pub -h localhost -u openhelm -P password \
          -t "openhelm/alerts/warning" \
          -m "{\"type\": \"node_down\", \"node\": \"$node\", \"timestamp\": \"$(date -Iseconds)\"}"
    fi
done
```

---

## Security Considerations

### General Hardening

1. **Change Default Passwords**
   - Raspberry Pi OS default user
   - MQTT broker users
   - WiFi passphrase

2. **SSH Security**
   ```bash
   # /etc/ssh/sshd_config additions
   PermitRootLogin no
   PasswordAuthentication no
   PubkeyAuthentication yes
   MaxAuthTries 3
   ClientAliveInterval 300
   ClientAliveCountMax 2
   ```

3. **Automatic Updates**
   ```bash
   sudo apt install unattended-upgrades
   sudo dpkg-reconfigure unattended-upgrades
   ```

### WiFi Security

1. **Use WPA3 if supported**
   ```bash
   # In hostapd.conf
   wpa=2
   wpa_key_mgmt=SAE WPA-PSK
   ieee80211w=2
   sae_password=YOUR_SECURE_PASSPHRASE
   ```

2. **Strong Passphrase** - Minimum 20 characters, random

3. **MAC Filtering** (defense in depth, not sole protection)
   ```bash
   # /etc/hostapd/hostapd.conf
   macaddr_acl=1
   accept_mac_file=/etc/hostapd/accept.mac
   ```

4. **Hidden SSID** (optional, minor security benefit)
   ```bash
   ignore_broadcast_ssid=1
   ```

### MQTT Security

1. **Always use authentication** - Never allow anonymous
2. **Use TLS** for any traffic that might leave the boat network
3. **Restrict topic access** via ACL
4. **Rate limiting** (add to mosquitto.conf):
   ```bash
   max_inflight_messages 20
   max_queued_messages 100
   ```

### Network Isolation

1. **VLANs** (if using managed switch)
   - VLAN 10: OpenHelm nodes
   - VLAN 20: Guest WiFi
   - VLAN 30: IoT devices

2. **Guest Network** (separate hostapd instance)
   ```bash
   # /etc/hostapd/hostapd-guest.conf
   interface=wlan1
   bss=wlan1_guest
   ssid=OpenHelm-Guest
   # ... isolated network config
   ```

### Intrusion Detection

#### fail2ban Configuration

```bash
sudo apt install fail2ban
```

#### /etc/fail2ban/jail.local

```ini
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 3

[sshd]
enabled = true
port = ssh
filter = sshd
logpath = /var/log/auth.log
maxretry = 3

[nginx-http-auth]
enabled = true
port = http,https
filter = nginx-http-auth
logpath = /var/log/nginx/error.log
```

### Backup and Recovery

1. **Regular config backups**
   ```bash
   tar -czf /backup/network-config-$(date +%Y%m%d).tar.gz \
     /etc/hostapd \
     /etc/dnsmasq.conf \
     /etc/mosquitto \
     /etc/nginx \
     /etc/avahi
   ```

2. **SD Card imaging** - Keep a known-good image

3. **Configuration management** - Store configs in git

### Physical Security

1. Secure physical access to the Network Node
2. Use tamper-evident enclosure
3. Disable USB boot if not needed:
   ```bash
   # In /boot/config.txt
   program_usb_boot_mode=0
   ```

---

## Troubleshooting

### WiFi AP Not Starting

```bash
# Check hostapd status
sudo systemctl status hostapd

# View detailed errors
sudo hostapd -dd /etc/hostapd/hostapd.conf

# Common issues:
# - Channel not supported: check `iw list`
# - Interface in use: `sudo ip link set wlan1 down` first
# - Driver issues: check `dmesg | grep wlan`
```

### DHCP Not Working

```bash
# Check dnsmasq status
sudo systemctl status dnsmasq

# Test DNS resolution
dig @127.0.0.1 navigation.boat.local

# View DHCP leases
cat /var/lib/misc/dnsmasq.leases

# Monitor DHCP requests
sudo tcpdump -i eth0 port 67 or port 68
```

### MQTT Connection Issues

```bash
# Test local connection
mosquitto_pub -h localhost -u openhelm -P password -t test -m "hello"
mosquitto_sub -h localhost -u openhelm -P password -t test

# Check broker logs
journalctl -fu mosquitto

# Verify listeners
netstat -tlnp | grep mosquitto
```

### Nginx Proxy Errors

```bash
# Test configuration
sudo nginx -t

# Check upstream connectivity
curl -v http://192.168.88.10:3000/

# View error logs
tail -f /var/log/nginx/error.log
```

### mDNS Not Resolving

```bash
# Check avahi daemon
sudo systemctl status avahi-daemon

# Browse local services
avahi-browse -art

# Resolve specific host
avahi-resolve -n navigation.local

# Check for conflicts
avahi-browse -art | grep -i openhelm
```

---

## Quick Reference

### Service Commands

```bash
# WiFi AP
sudo systemctl restart hostapd
sudo hostapd_cli status

# DHCP/DNS
sudo systemctl restart dnsmasq
dig @127.0.0.1 navigation.boat.local

# MQTT
sudo systemctl restart mosquitto
mosquitto_sub -h localhost -u openhelm -P password -t '#' -v

# Reverse Proxy
sudo nginx -t && sudo systemctl reload nginx

# Service Discovery
sudo systemctl restart avahi-daemon
avahi-browse -art
```

### Network Diagnostics

```bash
# Connected WiFi clients
iw dev wlan1 station dump

# DHCP leases
cat /var/lib/misc/dnsmasq.leases

# Network interfaces
ip addr show

# Routing table
ip route show

# Firewall rules
sudo iptables -L -n -v
```

### Log Locations

| Service | Log Location |
|---------|--------------|
| hostapd | `journalctl -u hostapd` |
| dnsmasq | `journalctl -u dnsmasq` |
| mosquitto | `journalctl -u mosquitto` |
| nginx | `/var/log/nginx/` |
| avahi | `journalctl -u avahi-daemon` |
| system | `journalctl -b` |

---

## See Also

- [Architecture Overview](../Architecture-Overview.md)
- [Navigation Node](Navigation-Node.md)
- [Storage Node](Storage-Node.md)
- [AI Node](AI-Node.md)
- [Communication Protocol](../Communication-Protocol.md)

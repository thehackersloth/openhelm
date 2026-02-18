#!/usr/bin/env bash
#
# OpenHelm Network Node Setup Script
# Configures WiFi AP, DHCP, DNS, MQTT, and reverse proxy
#

set -euo pipefail

log_info() {
    echo "[SETUP-NET] $*"
}

log_error() {
    echo "[SETUP-NET] ERROR: $*" >&2
}

# ============================================================================
# Network Interface Configuration
# ============================================================================
setup_network_interfaces() {
    log_info "Configuring network interfaces..."

    # Configure eth0 as WAN (DHCP client)
    cat > /etc/network/interfaces.d/eth0 <<'EOF'
# WAN interface - connects to external network
auto eth0
allow-hotplug eth0
iface eth0 inet dhcp
    metric 100
EOF

    # Configure wlan0 as AP
    cat > /etc/network/interfaces.d/wlan0 <<'EOF'
# WiFi Access Point interface
auto wlan0
allow-hotplug wlan0
iface wlan0 inet static
    address 192.168.4.1
    netmask 255.255.255.0
    network 192.168.4.0
    broadcast 192.168.4.255
EOF

    # Prevent wpa_supplicant from managing wlan0
    cat > /etc/systemd/system/wpa_supplicant@.service.d/override.conf <<'EOF'
[Unit]
ConditionPathExists=!/etc/hostapd/hostapd.conf
EOF
    mkdir -p /etc/systemd/system/wpa_supplicant@.service.d

    log_info "Network interfaces configured"
}

# ============================================================================
# Hostapd (WiFi Access Point) Configuration
# ============================================================================
setup_hostapd() {
    log_info "Configuring hostapd..."

    # Copy configuration
    if [ -f /tmp/config/hostapd.conf ]; then
        cp /tmp/config/hostapd.conf /etc/hostapd/hostapd.conf
    fi

    # Configure hostapd to use our config
    cat > /etc/default/hostapd <<'EOF'
# OpenHelm hostapd configuration
DAEMON_CONF="/etc/hostapd/hostapd.conf"
EOF

    # Unmask and enable hostapd
    systemctl unmask hostapd
    systemctl enable hostapd.service

    log_info "Hostapd configured"
}

# ============================================================================
# Dnsmasq (DHCP/DNS) Configuration
# ============================================================================
setup_dnsmasq() {
    log_info "Configuring dnsmasq..."

    # Backup original config
    if [ -f /etc/dnsmasq.conf ]; then
        mv /etc/dnsmasq.conf /etc/dnsmasq.conf.orig
    fi

    # Copy configuration
    if [ -f /tmp/config/dnsmasq.conf ]; then
        cp /tmp/config/dnsmasq.conf /etc/dnsmasq.conf
    fi

    # Create directory for additional configs
    mkdir -p /etc/dnsmasq.d

    # Enable dnsmasq
    systemctl enable dnsmasq.service

    log_info "Dnsmasq configured"
}

# ============================================================================
# Mosquitto (MQTT) Configuration
# ============================================================================
setup_mosquitto() {
    log_info "Configuring Mosquitto MQTT broker..."

    # Create mosquitto directories
    mkdir -p /var/lib/mosquitto
    mkdir -p /var/log/mosquitto
    mkdir -p /etc/mosquitto/conf.d

    # Copy configuration
    if [ -f /tmp/config/mosquitto.conf ]; then
        cp /tmp/config/mosquitto.conf /etc/mosquitto/mosquitto.conf
    fi

    # Set permissions
    chown -R mosquitto:mosquitto /var/lib/mosquitto
    chown -R mosquitto:mosquitto /var/log/mosquitto

    # Create password file (empty, to be configured later)
    touch /etc/mosquitto/passwd
    chown mosquitto:mosquitto /etc/mosquitto/passwd
    chmod 600 /etc/mosquitto/passwd

    # Enable mosquitto
    systemctl enable mosquitto.service

    # Create Avahi service for MQTT
    cat > /etc/avahi/services/mqtt.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">MQTT Broker on %h</name>
  <service>
    <type>_mqtt._tcp</type>
    <port>1883</port>
  </service>
</service-group>
EOF

    log_info "Mosquitto configured"
}

# ============================================================================
# Nginx (Reverse Proxy) Configuration
# ============================================================================
setup_nginx() {
    log_info "Configuring Nginx reverse proxy..."

    # Create directories
    mkdir -p /etc/nginx/sites-available
    mkdir -p /etc/nginx/sites-enabled
    mkdir -p /etc/nginx/ssl
    mkdir -p /var/www/html

    # Copy configuration
    if [ -f /tmp/config/nginx.conf ]; then
        cp /tmp/config/nginx.conf /etc/nginx/nginx.conf
    fi

    # Create default landing page
    cat > /var/www/html/index.html <<'EOF'
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OpenHelm</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1a365d 0%, #2d5a87 100%);
            color: white;
            min-height: 100vh;
            margin: 0;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
        }
        h1 { font-size: 3rem; margin-bottom: 0.5rem; }
        p { font-size: 1.2rem; opacity: 0.8; }
        .services {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
            margin-top: 2rem;
            max-width: 800px;
            padding: 0 1rem;
        }
        .service {
            background: rgba(255,255,255,0.1);
            padding: 1.5rem;
            border-radius: 8px;
            text-decoration: none;
            color: white;
            transition: transform 0.2s, background 0.2s;
        }
        .service:hover {
            background: rgba(255,255,255,0.2);
            transform: translateY(-2px);
        }
        .service h3 { margin: 0 0 0.5rem 0; }
        .service p { margin: 0; font-size: 0.9rem; }
    </style>
</head>
<body>
    <h1>OpenHelm</h1>
    <p>Marine Navigation System</p>
    <div class="services">
        <a href="/signalk/" class="service">
            <h3>Signal K</h3>
            <p>Marine data server</p>
        </a>
        <a href="/grafana/" class="service">
            <h3>Grafana</h3>
            <p>Data visualization</p>
        </a>
        <a href="/dashboard/" class="service">
            <h3>Dashboard</h3>
            <p>System overview</p>
        </a>
    </div>
</body>
</html>
EOF

    # Remove default site if exists
    rm -f /etc/nginx/sites-enabled/default

    # Generate self-signed SSL certificate for initial setup
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/openhelm.key \
        -out /etc/nginx/ssl/openhelm.crt \
        -subj "/CN=openhelm.local/O=OpenHelm/C=US" 2>/dev/null || true

    # Set permissions
    chmod 600 /etc/nginx/ssl/openhelm.key
    chown www-data:www-data /etc/nginx/ssl/openhelm.key

    # Enable nginx
    systemctl enable nginx.service

    log_info "Nginx configured"
}

# ============================================================================
# IP Forwarding and NAT
# ============================================================================
setup_routing() {
    log_info "Configuring IP forwarding and NAT..."

    # Create iptables rules for NAT
    cat > /etc/iptables/rules.v4 <<'EOF'
*nat
:PREROUTING ACCEPT [0:0]
:INPUT ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]

# NAT for WiFi clients to access WAN
-A POSTROUTING -o eth0 -j MASQUERADE

COMMIT

*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]

# Allow loopback
-A INPUT -i lo -j ACCEPT

# Allow established connections
-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT
-A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT

# Allow SSH
-A INPUT -p tcp --dport 22 -j ACCEPT

# Allow DHCP
-A INPUT -i wlan0 -p udp --dport 67:68 -j ACCEPT

# Allow DNS
-A INPUT -p udp --dport 53 -j ACCEPT
-A INPUT -p tcp --dport 53 -j ACCEPT

# Allow HTTP/HTTPS
-A INPUT -p tcp --dport 80 -j ACCEPT
-A INPUT -p tcp --dport 443 -j ACCEPT

# Allow MQTT
-A INPUT -p tcp --dport 1883 -j ACCEPT
-A INPUT -p tcp --dport 8883 -j ACCEPT

# Allow mDNS
-A INPUT -p udp --dport 5353 -j ACCEPT

# Allow OpenHelm services
-A INPUT -p tcp --dport 8080 -j ACCEPT
-A INPUT -p tcp --dport 3000 -j ACCEPT

# Allow ICMP (ping)
-A INPUT -p icmp -j ACCEPT

# Forward traffic between wlan0 and eth0
-A FORWARD -i wlan0 -o eth0 -j ACCEPT
-A FORWARD -i eth0 -o wlan0 -m state --state RELATED,ESTABLISHED -j ACCEPT

COMMIT
EOF

    # Enable iptables persistence
    systemctl enable netfilter-persistent.service

    log_info "Routing configured"
}

# ============================================================================
# kplex (NMEA Multiplexer) Configuration
# ============================================================================
setup_kplex() {
    log_info "Configuring kplex NMEA multiplexer..."

    # Create kplex configuration
    mkdir -p /etc/kplex
    cat > /etc/kplex/kplex.conf <<'EOF'
# OpenHelm kplex Configuration
# NMEA 0183 multiplexer

# TCP server for NMEA output
[tcp]
direction=out
mode=server
port=10110
address=0.0.0.0

# UDP broadcast for NMEA
[udp]
direction=out
port=10110
address=192.168.4.255

# Serial input (example - configure as needed)
#[serial]
#direction=in
#filename=/dev/ttyUSB0
#baud=4800

# TCP input from Signal K
#[tcp]
#direction=in
#address=localhost
#port=10111
EOF

    # Create systemd service for kplex
    cat > /etc/systemd/system/kplex.service <<'EOF'
[Unit]
Description=NMEA Multiplexer
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/kplex -f /etc/kplex/kplex.conf
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    # Enable kplex (but don't start by default - needs configuration)
    # systemctl enable kplex.service

    log_info "kplex configured"
}

# ============================================================================
# Avahi Services for Network Node
# ============================================================================
setup_net_avahi() {
    log_info "Configuring network node Avahi services..."

    # Update OpenHelm service type
    cat > /etc/avahi/services/openhelm.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm Network on %h</name>
  <service>
    <type>_openhelm._tcp</type>
    <port>8080</port>
    <txt-record>version=1.0</txt-record>
    <txt-record>type=net</txt-record>
  </service>
  <service>
    <type>_http._tcp</type>
    <port>80</port>
    <txt-record>path=/</txt-record>
  </service>
</service-group>
EOF

    log_info "Network node Avahi services configured"
}

# ============================================================================
# WireGuard VPN Configuration
# ============================================================================
setup_wireguard() {
    log_info "Preparing WireGuard VPN..."

    # Create WireGuard directory
    mkdir -p /etc/wireguard
    chmod 700 /etc/wireguard

    # Create placeholder configuration
    cat > /etc/wireguard/README <<'EOF'
OpenHelm WireGuard VPN Configuration

To set up WireGuard:

1. Generate keys:
   wg genkey | tee privatekey | wg pubkey > publickey

2. Create wg0.conf:
   [Interface]
   PrivateKey = <your-private-key>
   Address = 10.0.0.1/24
   ListenPort = 51820

   [Peer]
   PublicKey = <peer-public-key>
   AllowedIPs = 10.0.0.2/32

3. Enable and start:
   systemctl enable wg-quick@wg0
   systemctl start wg-quick@wg0
EOF

    log_info "WireGuard prepared"
}

# ============================================================================
# Main
# ============================================================================
main() {
    log_info "Starting OpenHelm Network Node setup..."

    setup_network_interfaces
    setup_hostapd
    setup_dnsmasq
    setup_mosquitto
    setup_nginx
    setup_routing
    setup_kplex
    setup_net_avahi
    setup_wireguard

    # Update version file
    echo "Network Node" >> /opt/openhelm/version

    log_info "OpenHelm Network Node setup complete"
}

main "$@"

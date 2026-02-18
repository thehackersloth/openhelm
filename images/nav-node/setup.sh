#!/usr/bin/env bash
#
# OpenHelm Navigation Node Setup Script
# Configures OpenCPN, Signal K, PyPilot, and navigation services
#

set -euo pipefail

log_info() {
    echo "[SETUP-NAV] $*"
}

log_error() {
    echo "[SETUP-NAV] ERROR: $*" >&2
}

# ============================================================================
# Signal K Installation and Configuration
# ============================================================================
setup_signalk() {
    log_info "Installing Signal K server..."

    # Create signalk user
    if ! id "signalk" &>/dev/null; then
        useradd -r -s /bin/false -d /var/lib/signalk signalk
    fi

    # Create directories
    mkdir -p /var/lib/signalk
    mkdir -p /opt/signalk

    # Install Signal K server via npm
    npm install -g signalk-server

    # Copy default configuration
    if [ -f /tmp/config/signalk-defaults.json ]; then
        cp /tmp/config/signalk-defaults.json /var/lib/signalk/settings.json
    fi

    # Set permissions
    chown -R signalk:signalk /var/lib/signalk
    chown -R signalk:signalk /opt/signalk

    # Create systemd service
    cat > /etc/systemd/system/signalk.service <<'EOF'
[Unit]
Description=Signal K Server
Documentation=https://signalk.org
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=signalk
Group=signalk
WorkingDirectory=/var/lib/signalk
ExecStart=/usr/bin/signalk-server --config-path /var/lib/signalk
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

# Security hardening
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/signalk
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

    # Enable service
    systemctl enable signalk.service

    # Create Avahi service for Signal K
    cat > /etc/avahi/services/signalk.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">Signal K on %h</name>
  <service>
    <type>_signalk-http._tcp</type>
    <port>3000</port>
    <txt-record>path=/signalk</txt-record>
    <txt-record>version=2.0</txt-record>
  </service>
  <service>
    <type>_signalk-ws._tcp</type>
    <port>3000</port>
    <txt-record>path=/signalk/v1/stream</txt-record>
  </service>
</service-group>
EOF

    log_info "Signal K installation complete"
}

# ============================================================================
# PyPilot Installation and Configuration
# ============================================================================
setup_pypilot() {
    log_info "Installing PyPilot..."

    # Create pypilot user
    if ! id "pypilot" &>/dev/null; then
        useradd -r -s /bin/false -d /var/lib/pypilot -G gpio,i2c,spi,dialout pypilot
    fi

    # Create directories
    mkdir -p /var/lib/pypilot
    mkdir -p /opt/pypilot

    # Clone and install PyPilot
    cd /opt/pypilot
    if [ ! -d "pypilot" ]; then
        git clone --depth 1 https://github.com/pypilot/pypilot.git
    fi

    cd pypilot
    pip3 install --system .

    # Set permissions
    chown -R pypilot:pypilot /var/lib/pypilot
    chown -R pypilot:pypilot /opt/pypilot

    # Create systemd service for pypilot
    cat > /etc/systemd/system/pypilot.service <<'EOF'
[Unit]
Description=PyPilot Autopilot Server
Documentation=https://pypilot.org
After=network.target

[Service]
Type=simple
User=pypilot
Group=pypilot
WorkingDirectory=/var/lib/pypilot
ExecStart=/usr/local/bin/pypilot
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

    # Create systemd service for pypilot_boatimu
    cat > /etc/systemd/system/pypilot-imu.service <<'EOF'
[Unit]
Description=PyPilot IMU Service
Documentation=https://pypilot.org
After=network.target

[Service]
Type=simple
User=pypilot
Group=pypilot
ExecStart=/usr/local/bin/pypilot_boatimu
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

    # Enable services (but not started by default - needs configuration)
    # systemctl enable pypilot.service
    # systemctl enable pypilot-imu.service

    log_info "PyPilot installation complete"
}

# ============================================================================
# OpenCPN Configuration
# ============================================================================
setup_opencpn() {
    log_info "Configuring OpenCPN..."

    # Create OpenCPN directories
    mkdir -p /home/openhelm/.opencpn
    mkdir -p /var/lib/opencpn/charts

    # Copy systemd service
    if [ -f /tmp/systemd/opencpn.service ]; then
        cp /tmp/systemd/opencpn.service /etc/systemd/system/
        systemctl enable opencpn.service
    fi

    # Create default OpenCPN config
    cat > /home/openhelm/.opencpn/opencpn.conf <<'EOF'
[Settings]
UIexpert=1
InlandEcdis=0
DarkDecorations=1
ShowStatusBar=1
ShowMenuBar=1
DefaultFontSize=12

[Settings/NMEADataSource]
Source=SignalK
SignalKHost=localhost
SignalKPort=3000

[Settings/AIS]
bShowCOG=1
bShowHeading=1
ShowAreaNotices=1
SoundAISAlert=1

[Directories]
ChartDir=/var/lib/opencpn/charts
GPXIODir=/var/lib/opencpn/gpx
TCDataDir=/var/lib/opencpn/tide
EOF

    # Set permissions
    chown -R openhelm:openhelm /home/openhelm/.opencpn
    chown -R openhelm:openhelm /var/lib/opencpn

    # Configure X11 for OpenCPN display
    cat > /home/openhelm/.xinitrc <<'EOF'
#!/bin/sh
# Disable screen blanking
xset s off
xset -dpms
xset s noblank

# Hide cursor after 5 seconds of inactivity
unclutter -idle 5 &

# Start OpenCPN
exec opencpn
EOF
    chmod +x /home/openhelm/.xinitrc
    chown openhelm:openhelm /home/openhelm/.xinitrc

    # Configure LightDM for auto-login
    mkdir -p /etc/lightdm/lightdm.conf.d
    cat > /etc/lightdm/lightdm.conf.d/50-openhelm.conf <<'EOF'
[Seat:*]
autologin-user=openhelm
autologin-user-timeout=0
user-session=openbox
EOF

    log_info "OpenCPN configuration complete"
}

# ============================================================================
# GPSD Configuration
# ============================================================================
setup_gpsd() {
    log_info "Configuring GPSD..."

    # Configure GPSD
    cat > /etc/default/gpsd <<'EOF'
# OpenHelm GPSD Configuration

# Start the gpsd daemon automatically
START_DAEMON="true"

# Devices to use (will be auto-detected if empty)
DEVICES="/dev/serial0 /dev/ttyUSB0"

# Other options
GPSD_OPTIONS="-n -G"

# Socket for gpsd
GPSD_SOCKET="/var/run/gpsd.sock"
EOF

    # Create udev rules for GPS devices
    cat > /etc/udev/rules.d/99-gps.rules <<'EOF'
# USB GPS devices
SUBSYSTEM=="tty", ATTRS{idVendor}=="1546", SYMLINK+="gps%n", MODE="0666"
SUBSYSTEM=="tty", ATTRS{idVendor}=="067b", ATTRS{idProduct}=="2303", SYMLINK+="gps%n", MODE="0666"

# Serial GPS on Pi
KERNEL=="serial0", SYMLINK+="gps0", MODE="0666"
KERNEL=="ttyAMA0", SYMLINK+="gps1", MODE="0666"
EOF

    # Enable GPSD service
    systemctl enable gpsd.service
    systemctl enable gpsd.socket

    log_info "GPSD configuration complete"
}

# ============================================================================
# CAN Bus Configuration
# ============================================================================
setup_canbus() {
    log_info "Configuring CAN bus for NMEA 2000..."

    # Enable SPI for CAN controllers
    if ! grep -q "^dtoverlay=mcp2515" /boot/config.txt 2>/dev/null; then
        cat >> /boot/config.txt <<'EOF'

# CAN bus configuration for NMEA 2000
dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=25
dtoverlay=spi-bcm2835-overlay
EOF
    fi

    # Create CAN interface configuration
    cat > /etc/network/interfaces.d/can0 <<'EOF'
# NMEA 2000 CAN interface
allow-hotplug can0
iface can0 can static
    bitrate 250000
    up /sbin/ip link set $IFACE txqueuelen 1000
EOF

    # Create systemd service for CAN interface
    cat > /etc/systemd/system/can-setup.service <<'EOF'
[Unit]
Description=Setup CAN interface for NMEA 2000
After=network-pre.target
Before=network.target

[Service]
Type=oneshot
ExecStart=/sbin/ip link set can0 up type can bitrate 250000
ExecStop=/sbin/ip link set can0 down
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

    log_info "CAN bus configuration complete"
}

# ============================================================================
# Avahi Services for Navigation
# ============================================================================
setup_nav_avahi() {
    log_info "Configuring navigation Avahi services..."

    # Update OpenHelm service type
    cat > /etc/avahi/services/openhelm.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm Navigation on %h</name>
  <service>
    <type>_openhelm._tcp</type>
    <port>8080</port>
    <txt-record>version=1.0</txt-record>
    <txt-record>type=nav</txt-record>
  </service>
</service-group>
EOF

    # GPSD service
    cat > /etc/avahi/services/gpsd.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">GPSD on %h</name>
  <service>
    <type>_gpsd._tcp</type>
    <port>2947</port>
  </service>
</service-group>
EOF

    log_info "Navigation Avahi services configured"
}

# ============================================================================
# Firewall Rules for Navigation
# ============================================================================
setup_nav_firewall() {
    log_info "Configuring navigation firewall rules..."

    # Signal K
    ufw allow 3000/tcp comment 'Signal K HTTP/WS'

    # GPSD
    ufw allow 2947/tcp comment 'GPSD'

    # PyPilot
    ufw allow 23322/tcp comment 'PyPilot'

    # X11 (local only)
    ufw allow from 127.0.0.1 to any port 6000 comment 'X11 local'

    log_info "Navigation firewall rules configured"
}

# ============================================================================
# Main
# ============================================================================
main() {
    log_info "Starting OpenHelm Navigation Node setup..."

    setup_gpsd
    setup_signalk
    setup_pypilot
    setup_opencpn
    setup_canbus
    setup_nav_avahi
    setup_nav_firewall

    # Update version file
    echo "Navigation Node" >> /opt/openhelm/version

    log_info "OpenHelm Navigation Node setup complete"
}

main "$@"

#!/usr/bin/env bash
#
# OpenHelm Common Setup Script
# Configures watchdog, avahi, docker, and other common services
#
# This script is run during image build in chroot environment
#

set -euo pipefail

# Logging
log_info() {
    echo "[SETUP-COMMON] $*"
}

log_error() {
    echo "[SETUP-COMMON] ERROR: $*" >&2
}

# ============================================================================
# Watchdog Configuration
# ============================================================================
setup_watchdog() {
    log_info "Configuring hardware watchdog..."

    # Enable watchdog kernel module
    if ! grep -q "bcm2835_wdt" /etc/modules; then
        echo "bcm2835_wdt" >> /etc/modules
    fi

    # Configure watchdog daemon
    cat > /etc/watchdog.conf <<'EOF'
# OpenHelm Watchdog Configuration

# Hardware watchdog device
watchdog-device = /dev/watchdog

# Watchdog timeout (seconds) - RPi hardware watchdog max is 15s
watchdog-timeout = 14

# Interval to write to watchdog device
interval = 10

# Maximum allowed load average (15 min)
max-load-15 = 25

# Minimum free memory (pages)
min-memory = 1

# Repair binary to run before reboot
#repair-binary = /usr/sbin/repair

# Test binary to run periodically
#test-binary = /usr/sbin/test.sh

# Realtime priority
realtime = yes
priority = 1

# Log watchdog messages
log-dir = /var/log/watchdog

# Ping addresses (check network connectivity)
#ping = 192.168.1.1

# Interface to check
#interface = eth0

# Files to monitor for changes
#file = /var/log/syslog
#change = 300

# Temperature monitoring (milli-celsius)
temperature-sensor = /sys/class/thermal/thermal_zone0/temp
max-temperature = 80000
EOF

    # Create log directory
    mkdir -p /var/log/watchdog

    # Enable watchdog service
    systemctl enable watchdog.service

    log_info "Watchdog configuration complete"
}

# ============================================================================
# Avahi (mDNS/Bonjour) Configuration
# ============================================================================
setup_avahi() {
    log_info "Configuring Avahi mDNS..."

    # Configure avahi-daemon
    cat > /etc/avahi/avahi-daemon.conf <<'EOF'
# OpenHelm Avahi Configuration

[server]
host-name-from-machine-id=no
use-ipv4=yes
use-ipv6=yes
allow-interfaces=eth0,wlan0
deny-interfaces=docker0
ratelimit-interval-usec=1000000
ratelimit-burst=1000

[wide-area]
enable-wide-area=yes

[publish]
disable-publishing=no
disable-user-service-publishing=no
add-service-cookie=yes
publish-addresses=yes
publish-hinfo=yes
publish-workstation=yes
publish-domain=yes

[reflector]
enable-reflector=no

[rlimits]
rlimit-core=0
rlimit-data=4194304
rlimit-fsize=0
rlimit-nofile=768
rlimit-stack=4194304
rlimit-nproc=3
EOF

    # Configure NSS to use mDNS
    if ! grep -q "mdns_minimal" /etc/nsswitch.conf; then
        sed -i 's/hosts:.*/hosts:          files mdns_minimal [NOTFOUND=return] dns mdns/' /etc/nsswitch.conf
    fi

    # Create OpenHelm base service file
    mkdir -p /etc/avahi/services
    cat > /etc/avahi/services/openhelm.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm on %h</name>
  <service>
    <type>_openhelm._tcp</type>
    <port>8080</port>
    <txt-record>version=1.0</txt-record>
    <txt-record>type=base</txt-record>
  </service>
</service-group>
EOF

    # Enable avahi service
    systemctl enable avahi-daemon.service

    log_info "Avahi configuration complete"
}

# ============================================================================
# Docker Configuration
# ============================================================================
setup_docker() {
    log_info "Configuring Docker..."

    # Create docker group if it doesn't exist
    if ! getent group docker > /dev/null; then
        groupadd docker
    fi

    # Add openhelm user to docker group
    if id "openhelm" &>/dev/null; then
        usermod -aG docker openhelm
    fi

    # Configure Docker daemon
    mkdir -p /etc/docker
    cat > /etc/docker/daemon.json <<'EOF'
{
    "storage-driver": "overlay2",
    "log-driver": "json-file",
    "log-opts": {
        "max-size": "10m",
        "max-file": "3"
    },
    "default-ulimits": {
        "nofile": {
            "Name": "nofile",
            "Hard": 64000,
            "Soft": 64000
        }
    },
    "live-restore": true,
    "userland-proxy": false,
    "experimental": false,
    "metrics-addr": "127.0.0.1:9323",
    "dns": ["8.8.8.8", "8.8.4.4"]
}
EOF

    # Enable Docker service
    systemctl enable docker.service
    systemctl enable containerd.service

    log_info "Docker configuration complete"
}

# ============================================================================
# System Configuration
# ============================================================================
setup_system() {
    log_info "Configuring system settings..."

    # Configure kernel parameters
    cat > /etc/sysctl.d/99-openhelm.conf <<'EOF'
# OpenHelm System Configuration

# Network performance
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.core.rmem_default = 1048576
net.core.wmem_default = 1048576
net.core.optmem_max = 65536
net.ipv4.tcp_rmem = 4096 1048576 16777216
net.ipv4.tcp_wmem = 4096 1048576 16777216
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_slow_start_after_idle = 0
net.ipv4.tcp_tw_reuse = 1
net.core.netdev_max_backlog = 16384

# Memory management
vm.swappiness = 10
vm.vfs_cache_pressure = 50
vm.dirty_ratio = 10
vm.dirty_background_ratio = 5

# File system
fs.file-max = 2097152
fs.inotify.max_user_watches = 524288

# Enable IP forwarding (for router nodes)
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1
EOF

    # Configure limits
    cat > /etc/security/limits.d/openhelm.conf <<'EOF'
# OpenHelm Limits Configuration
*       soft    nofile      65535
*       hard    nofile      65535
*       soft    nproc       65535
*       hard    nproc       65535
root    soft    nofile      65535
root    hard    nofile      65535
EOF

    # Configure journald for persistent logging with size limits
    mkdir -p /etc/systemd/journald.conf.d
    cat > /etc/systemd/journald.conf.d/openhelm.conf <<'EOF'
[Journal]
Storage=persistent
SystemMaxUse=100M
SystemMaxFileSize=50M
MaxRetentionSec=1week
Compress=yes
EOF

    # Enable hardware RNG
    systemctl enable rng-tools.service 2>/dev/null || true

    log_info "System configuration complete"
}

# ============================================================================
# I2C Configuration
# ============================================================================
setup_i2c() {
    log_info "Configuring I2C..."

    # Enable I2C in config.txt
    if ! grep -q "^dtparam=i2c_arm=on" /boot/config.txt 2>/dev/null; then
        echo "dtparam=i2c_arm=on" >> /boot/config.txt
    fi

    # Load I2C kernel module
    if ! grep -q "^i2c-dev" /etc/modules; then
        echo "i2c-dev" >> /etc/modules
    fi

    # Create udev rules for I2C permissions
    cat > /etc/udev/rules.d/99-i2c.rules <<'EOF'
SUBSYSTEM=="i2c-dev", MODE="0666"
EOF

    log_info "I2C configuration complete"
}

# ============================================================================
# Serial Port Configuration
# ============================================================================
setup_serial() {
    log_info "Configuring serial ports..."

    # Disable serial console to free up UART
    systemctl disable serial-getty@ttyAMA0.service 2>/dev/null || true
    systemctl disable serial-getty@ttyS0.service 2>/dev/null || true

    # Enable UART in config.txt
    if ! grep -q "^enable_uart=1" /boot/config.txt 2>/dev/null; then
        echo "enable_uart=1" >> /boot/config.txt
    fi

    # Remove console from cmdline.txt
    if [ -f /boot/cmdline.txt ]; then
        sed -i 's/console=serial0,[0-9]* //g' /boot/cmdline.txt
        sed -i 's/console=ttyAMA0,[0-9]* //g' /boot/cmdline.txt
    fi

    # Create udev rules for serial permissions
    cat > /etc/udev/rules.d/99-serial.rules <<'EOF'
# USB serial adapters
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", MODE="0666"
SUBSYSTEM=="tty", ATTRS{idVendor}=="067b", MODE="0666"
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", MODE="0666"
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", MODE="0666"

# Raspberry Pi UART
KERNEL=="ttyAMA0", MODE="0666"
KERNEL=="ttyS0", MODE="0666"
KERNEL=="serial0", MODE="0666"
EOF

    log_info "Serial port configuration complete"
}

# ============================================================================
# Network Configuration
# ============================================================================
setup_network() {
    log_info "Configuring network..."

    # Enable predictable network interface names
    ln -sf /dev/null /etc/systemd/network/99-default.link 2>/dev/null || true

    # Configure basic network wait service
    mkdir -p /etc/systemd/system/network-online.target.wants

    # Enable network services
    systemctl enable systemd-networkd.service
    systemctl enable systemd-resolved.service

    log_info "Network configuration complete"
}

# ============================================================================
# Time Synchronization
# ============================================================================
setup_time() {
    log_info "Configuring time synchronization..."

    # Configure chrony for time sync
    cat > /etc/chrony/chrony.conf <<'EOF'
# OpenHelm Chrony Configuration

# NTP servers
pool pool.ntp.org iburst maxsources 4
pool time.google.com iburst maxsources 2

# Record the rate at which the system clock gains/loses time
driftfile /var/lib/chrony/drift

# Allow the system clock to be stepped in the first three updates
makestep 1 3

# Enable kernel synchronization of the real-time clock (RTC)
rtcsync

# Serve time to the local network
allow 192.168.0.0/16
allow 10.0.0.0/8
allow 172.16.0.0/12

# Specify directory for log files
logdir /var/log/chrony

# Select which information is logged
log measurements statistics tracking
EOF

    # Enable chrony
    systemctl enable chrony.service

    # Set timezone to UTC by default
    timedatectl set-timezone UTC 2>/dev/null || true

    log_info "Time synchronization configuration complete"
}

# ============================================================================
# OpenHelm Directory Structure
# ============================================================================
setup_openhelm_dirs() {
    log_info "Creating OpenHelm directory structure..."

    # Create standard directories
    mkdir -p /opt/openhelm/{bin,lib,config,data,logs}
    mkdir -p /var/lib/openhelm
    mkdir -p /var/log/openhelm

    # Set permissions
    chown -R openhelm:openhelm /opt/openhelm 2>/dev/null || true
    chown -R openhelm:openhelm /var/lib/openhelm 2>/dev/null || true
    chown -R openhelm:openhelm /var/log/openhelm 2>/dev/null || true

    # Create version file
    echo "OpenHelm Base Image" > /opt/openhelm/version
    date -u +"%Y-%m-%d %H:%M:%S UTC" >> /opt/openhelm/version

    log_info "OpenHelm directory structure created"
}

# ============================================================================
# Firewall Configuration
# ============================================================================
setup_firewall() {
    log_info "Configuring firewall..."

    # Configure UFW defaults
    ufw default deny incoming
    ufw default allow outgoing

    # Allow SSH
    ufw allow ssh

    # Allow mDNS
    ufw allow 5353/udp

    # Allow HTTP/HTTPS
    ufw allow 80/tcp
    ufw allow 443/tcp

    # Allow common OpenHelm ports
    ufw allow 8080/tcp   # Web interface
    ufw allow 1883/tcp   # MQTT
    ufw allow 8883/tcp   # MQTT over TLS

    # Don't enable by default - let node-specific setup decide
    # ufw --force enable

    log_info "Firewall configuration complete (not enabled)"
}

# ============================================================================
# Main
# ============================================================================
main() {
    log_info "Starting OpenHelm common setup..."

    setup_system
    setup_watchdog
    setup_avahi
    setup_docker
    setup_i2c
    setup_serial
    setup_network
    setup_time
    setup_openhelm_dirs
    setup_firewall

    log_info "OpenHelm common setup complete"
}

main "$@"

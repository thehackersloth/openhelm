#!/usr/bin/env bash
#
# OpenHelm NAS/Storage Node Setup Script
# Configures Samba, NFS, InfluxDB, Grafana, and storage services
#

set -euo pipefail

log_info() {
    echo "[SETUP-NAS] $*"
}

log_error() {
    echo "[SETUP-NAS] ERROR: $*" >&2
}

# ============================================================================
# Storage Directories
# ============================================================================
setup_storage_dirs() {
    log_info "Creating storage directories..."

    # Create main storage directories
    mkdir -p /srv/openhelm/{charts,logs,backups,media,data}
    mkdir -p /srv/openhelm/charts/{raster,vector,cm93}
    mkdir -p /srv/openhelm/logs/{nmea,signalk,system}
    mkdir -p /srv/openhelm/backups/{configs,databases}

    # Create mount point for external storage
    mkdir -p /mnt/external

    # Set permissions
    chown -R openhelm:openhelm /srv/openhelm
    chmod -R 775 /srv/openhelm

    log_info "Storage directories created"
}

# ============================================================================
# Samba Configuration
# ============================================================================
setup_samba() {
    log_info "Configuring Samba file sharing..."

    # Backup original config
    if [ -f /etc/samba/smb.conf ]; then
        mv /etc/samba/smb.conf /etc/samba/smb.conf.orig
    fi

    # Copy configuration
    if [ -f /tmp/config/smb.conf ]; then
        cp /tmp/config/smb.conf /etc/samba/smb.conf
    fi

    # Create Samba user (no login shell)
    if ! pdbedit -L | grep -q "openhelm"; then
        (echo "openhelm"; echo "openhelm") | smbpasswd -s -a openhelm 2>/dev/null || true
    fi

    # Enable Samba services
    systemctl enable smbd.service
    systemctl enable nmbd.service

    # Create Avahi service for Samba
    cat > /etc/avahi/services/samba.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm Files on %h</name>
  <service>
    <type>_smb._tcp</type>
    <port>445</port>
  </service>
</service-group>
EOF

    log_info "Samba configured"
}

# ============================================================================
# NFS Configuration
# ============================================================================
setup_nfs() {
    log_info "Configuring NFS file sharing..."

    # Create exports file
    cat > /etc/exports <<'EOF'
# OpenHelm NFS Exports
# Format: directory   client(options)

# Charts directory - read-only to all OpenHelm nodes
/srv/openhelm/charts    192.168.4.0/24(ro,sync,no_subtree_check)

# Logs directory - read-write to all OpenHelm nodes
/srv/openhelm/logs      192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)

# Data directory - read-write to all OpenHelm nodes
/srv/openhelm/data      192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)

# Backups directory - read-write to all OpenHelm nodes
/srv/openhelm/backups   192.168.4.0/24(rw,sync,no_subtree_check,no_root_squash)
EOF

    # Enable NFS server
    systemctl enable nfs-kernel-server.service

    log_info "NFS configured"
}

# ============================================================================
# InfluxDB Configuration
# ============================================================================
setup_influxdb() {
    log_info "Configuring InfluxDB..."

    # Create InfluxDB directories
    mkdir -p /var/lib/influxdb2
    mkdir -p /etc/influxdb2

    # Create initial configuration
    cat > /etc/influxdb2/config.toml <<'EOF'
# OpenHelm InfluxDB Configuration

bolt-path = "/var/lib/influxdb2/influxd.bolt"
engine-path = "/var/lib/influxdb2/engine"
http-bind-address = ":8086"
reporting-disabled = true
storage-cache-max-memory-size = 256000000
storage-cache-snapshot-memory-size = 25000000

[storage-series-id-set-cache-size]
series-id-set-cache-size = 100

[http]
flux-enabled = true
pprof-disabled = true

[logging]
level = "warn"
EOF

    # Create setup script for first boot
    cat > /opt/openhelm/bin/influxdb-setup.sh <<'EOF'
#!/bin/bash
# First-time InfluxDB setup

if [ ! -f /var/lib/influxdb2/.setup_done ]; then
    echo "Setting up InfluxDB..."

    # Wait for InfluxDB to start
    sleep 10

    # Setup InfluxDB with initial user and bucket
    influx setup \
        --username admin \
        --password openhelm \
        --org openhelm \
        --bucket navigation \
        --retention 30d \
        --force

    # Create additional buckets
    influx bucket create --name system --retention 7d
    influx bucket create --name sensors --retention 90d
    influx bucket create --name ais --retention 24h

    touch /var/lib/influxdb2/.setup_done
    echo "InfluxDB setup complete"
fi
EOF
    chmod +x /opt/openhelm/bin/influxdb-setup.sh

    # Create systemd service for setup
    cat > /etc/systemd/system/influxdb-setup.service <<'EOF'
[Unit]
Description=InfluxDB First-Time Setup
After=influxdb.service
Requires=influxdb.service

[Service]
Type=oneshot
ExecStart=/opt/openhelm/bin/influxdb-setup.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

    # Enable InfluxDB
    systemctl enable influxdb.service
    systemctl enable influxdb-setup.service

    # Create Avahi service for InfluxDB
    cat > /etc/avahi/services/influxdb.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">InfluxDB on %h</name>
  <service>
    <type>_influxdb._tcp</type>
    <port>8086</port>
  </service>
</service-group>
EOF

    log_info "InfluxDB configured"
}

# ============================================================================
# Grafana Configuration
# ============================================================================
setup_grafana() {
    log_info "Configuring Grafana..."

    # Create Grafana configuration
    cat > /etc/grafana/grafana.ini <<'EOF'
# OpenHelm Grafana Configuration

[server]
protocol = http
http_port = 3000
domain = localhost
root_url = %(protocol)s://%(domain)s:%(http_port)s/grafana/
serve_from_sub_path = true

[database]
type = sqlite3
path = grafana.db

[session]
provider = file
provider_config = sessions

[analytics]
reporting_enabled = false
check_for_updates = false

[security]
admin_user = admin
admin_password = openhelm
secret_key = openhelm_secret_change_me
disable_gravatar = true

[users]
allow_sign_up = false
allow_org_create = false

[auth.anonymous]
enabled = true
org_name = OpenHelm
org_role = Viewer

[dashboards]
versions_to_keep = 5

[alerting]
enabled = true

[unified_alerting]
enabled = true

[log]
mode = console
level = warn

[log.console]
format = text
EOF

    # Create provisioning directories
    mkdir -p /etc/grafana/provisioning/{datasources,dashboards,notifiers}

    # Configure InfluxDB datasource
    cat > /etc/grafana/provisioning/datasources/influxdb.yaml <<'EOF'
apiVersion: 1

datasources:
  - name: InfluxDB
    type: influxdb
    access: proxy
    url: http://localhost:8086
    jsonData:
      version: Flux
      organization: openhelm
      defaultBucket: navigation
    secureJsonData:
      token: # Will be set after InfluxDB setup
EOF

    # Enable Grafana
    systemctl enable grafana-server.service

    # Create Avahi service for Grafana
    cat > /etc/avahi/services/grafana.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">Grafana on %h</name>
  <service>
    <type>_http._tcp</type>
    <port>3000</port>
    <txt-record>path=/grafana</txt-record>
  </service>
</service-group>
EOF

    log_info "Grafana configured"
}

# ============================================================================
# PostgreSQL Configuration
# ============================================================================
setup_postgresql() {
    log_info "Configuring PostgreSQL..."

    # PostgreSQL will be configured on first boot
    cat > /opt/openhelm/bin/postgresql-setup.sh <<'EOF'
#!/bin/bash
# First-time PostgreSQL setup

if [ ! -f /var/lib/postgresql/.setup_done ]; then
    echo "Setting up PostgreSQL..."

    # Create openhelm database and user
    sudo -u postgres psql -c "CREATE USER openhelm WITH PASSWORD 'openhelm';"
    sudo -u postgres psql -c "CREATE DATABASE openhelm OWNER openhelm;"
    sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE openhelm TO openhelm;"

    touch /var/lib/postgresql/.setup_done
    echo "PostgreSQL setup complete"
fi
EOF
    chmod +x /opt/openhelm/bin/postgresql-setup.sh

    # Create systemd service for setup
    cat > /etc/systemd/system/postgresql-setup.service <<'EOF'
[Unit]
Description=PostgreSQL First-Time Setup
After=postgresql.service
Requires=postgresql.service

[Service]
Type=oneshot
ExecStart=/opt/openhelm/bin/postgresql-setup.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

    # Enable services
    systemctl enable postgresql.service
    systemctl enable postgresql-setup.service

    log_info "PostgreSQL configured"
}

# ============================================================================
# Redis Configuration
# ============================================================================
setup_redis() {
    log_info "Configuring Redis..."

    # Configure Redis
    cat > /etc/redis/redis.conf <<'EOF'
# OpenHelm Redis Configuration

# Network
bind 127.0.0.1 192.168.4.3
port 6379
protected-mode yes

# Memory
maxmemory 128mb
maxmemory-policy allkeys-lru

# Persistence
save 900 1
save 300 10
save 60 10000
dbfilename dump.rdb
dir /var/lib/redis

# Logging
loglevel notice
logfile /var/log/redis/redis-server.log

# Connections
timeout 0
tcp-keepalive 300
EOF

    # Enable Redis
    systemctl enable redis-server.service

    log_info "Redis configured"
}

# ============================================================================
# USB Automount Configuration
# ============================================================================
setup_usb_automount() {
    log_info "Configuring USB automount..."

    # Configure usbmount
    if [ -f /etc/usbmount/usbmount.conf ]; then
        cat > /etc/usbmount/usbmount.conf <<'EOF'
# OpenHelm USB mount configuration
ENABLED=1
MOUNTPOINTS="/mnt/external/usb0 /mnt/external/usb1 /mnt/external/usb2 /mnt/external/usb3"
FILESYSTEMS="vfat ext2 ext3 ext4 ntfs exfat hfsplus"
MOUNTOPTIONS="sync,noexec,nodev,noatime,nodiratime"
FS_MOUNTOPTIONS="-fstype=vfat,gid=users,dmask=0007,fmask=0117"
VERBOSE=no
EOF
    fi

    # Create mount directories
    mkdir -p /mnt/external/usb{0,1,2,3}

    log_info "USB automount configured"
}

# ============================================================================
# Backup Scripts
# ============================================================================
setup_backup_scripts() {
    log_info "Creating backup scripts..."

    # Create backup script
    cat > /opt/openhelm/bin/backup.sh <<'EOF'
#!/bin/bash
# OpenHelm Backup Script

set -euo pipefail

BACKUP_DIR="/srv/openhelm/backups"
DATE=$(date +%Y%m%d_%H%M%S)

# Backup InfluxDB
echo "Backing up InfluxDB..."
influx backup "${BACKUP_DIR}/databases/influxdb_${DATE}" --org openhelm

# Backup PostgreSQL
echo "Backing up PostgreSQL..."
sudo -u postgres pg_dumpall > "${BACKUP_DIR}/databases/postgresql_${DATE}.sql"

# Backup configurations
echo "Backing up configurations..."
tar -czf "${BACKUP_DIR}/configs/config_${DATE}.tar.gz" \
    /etc/influxdb2 \
    /etc/grafana \
    /etc/samba \
    /etc/exports \
    /opt/openhelm/config

# Cleanup old backups (keep 7 days)
find "${BACKUP_DIR}" -type f -mtime +7 -delete

echo "Backup complete: ${DATE}"
EOF
    chmod +x /opt/openhelm/bin/backup.sh

    # Create cron job for daily backups
    cat > /etc/cron.d/openhelm-backup <<'EOF'
# OpenHelm daily backup at 3am
0 3 * * * root /opt/openhelm/bin/backup.sh >> /var/log/openhelm/backup.log 2>&1
EOF

    log_info "Backup scripts created"
}

# ============================================================================
# SMART Disk Monitoring
# ============================================================================
setup_smart_monitoring() {
    log_info "Configuring SMART disk monitoring..."

    # Configure smartd
    cat > /etc/smartd.conf <<'EOF'
# OpenHelm SMART monitoring configuration
# Monitor all disks, run short self-test weekly, send alerts
DEVICESCAN -a -o on -S on -n standby,q -s (S/../.././02|L/../../6/03) -W 4,45,50 -m root
EOF

    # Enable smartd
    systemctl enable smartd.service

    log_info "SMART monitoring configured"
}

# ============================================================================
# Avahi Services for NAS
# ============================================================================
setup_nas_avahi() {
    log_info "Configuring NAS Avahi services..."

    # Update OpenHelm service type
    cat > /etc/avahi/services/openhelm.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm Storage on %h</name>
  <service>
    <type>_openhelm._tcp</type>
    <port>8080</port>
    <txt-record>version=1.0</txt-record>
    <txt-record>type=nas</txt-record>
  </service>
</service-group>
EOF

    log_info "NAS Avahi services configured"
}

# ============================================================================
# Firewall Rules for NAS
# ============================================================================
setup_nas_firewall() {
    log_info "Configuring NAS firewall rules..."

    # Samba
    ufw allow 139/tcp comment 'Samba NetBIOS'
    ufw allow 445/tcp comment 'Samba SMB'
    ufw allow 137/udp comment 'Samba NetBIOS'
    ufw allow 138/udp comment 'Samba NetBIOS'

    # NFS
    ufw allow 2049/tcp comment 'NFS'
    ufw allow 111/tcp comment 'RPC'
    ufw allow 111/udp comment 'RPC'

    # InfluxDB
    ufw allow 8086/tcp comment 'InfluxDB'

    # Grafana
    ufw allow 3000/tcp comment 'Grafana'

    # PostgreSQL (internal only)
    ufw allow from 192.168.4.0/24 to any port 5432 comment 'PostgreSQL'

    # Redis (internal only)
    ufw allow from 192.168.4.0/24 to any port 6379 comment 'Redis'

    log_info "NAS firewall rules configured"
}

# ============================================================================
# Main
# ============================================================================
main() {
    log_info "Starting OpenHelm NAS Node setup..."

    setup_storage_dirs
    setup_samba
    setup_nfs
    setup_influxdb
    setup_grafana
    setup_postgresql
    setup_redis
    setup_usb_automount
    setup_backup_scripts
    setup_smart_monitoring
    setup_nas_avahi
    setup_nas_firewall

    # Update version file
    echo "NAS Node" >> /opt/openhelm/version

    log_info "OpenHelm NAS Node setup complete"
}

main "$@"

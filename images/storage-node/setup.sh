#!/bin/bash
# OpenHelm Storage Node Setup Script
# Run after base image installation

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STORAGE_DIR="/mnt/data"
BACKUP_DIR="/mnt/backup"

echo "=== OpenHelm Storage Node Setup ==="

# Create storage directories
echo "Creating storage directories..."
sudo mkdir -p "$STORAGE_DIR"/{charts,logs,media,backups,influxdb,grafana}
sudo mkdir -p "$BACKUP_DIR"

# Set up NVMe if present
if [ -b /dev/nvme0n1 ]; then
    echo "NVMe drive detected, checking partitions..."
    if ! mountpoint -q "$STORAGE_DIR"; then
        # Format only if not already formatted
        if ! blkid /dev/nvme0n1p1 &>/dev/null; then
            echo "Formatting NVMe drive..."
            sudo parted /dev/nvme0n1 --script mklabel gpt
            sudo parted /dev/nvme0n1 --script mkpart primary ext4 0% 100%
            sudo mkfs.ext4 -L openhelm-data /dev/nvme0n1p1
        fi

        # Add to fstab
        if ! grep -q "openhelm-data" /etc/fstab; then
            echo "LABEL=openhelm-data $STORAGE_DIR ext4 defaults,noatime 0 2" | sudo tee -a /etc/fstab
        fi
        sudo mount -a
    fi
fi

# Configure Samba
echo "Configuring Samba..."
sudo cp "$SCRIPT_DIR/config/smb.conf" /etc/samba/smb.conf

# Create samba user
if ! pdbedit -L | grep -q openhelm; then
    echo "Creating Samba user 'openhelm'..."
    echo -e "openhelm\nopenhelm" | sudo smbpasswd -a -s openhelm
fi

sudo systemctl enable smbd nmbd
sudo systemctl restart smbd nmbd

# Configure InfluxDB
echo "Configuring InfluxDB..."
sudo systemctl enable influxdb
sudo systemctl start influxdb

# Wait for InfluxDB to start
sleep 5

# Initialize InfluxDB (only on first run)
if ! influx bucket list --org openhelm &>/dev/null 2>&1; then
    echo "Initializing InfluxDB..."
    influx setup \
        --org openhelm \
        --bucket marine_data \
        --username admin \
        --password openhelm123 \
        --retention 365d \
        --force
fi

# Configure Grafana
echo "Configuring Grafana..."
sudo cp "$SCRIPT_DIR/config/grafana.ini" /etc/grafana/grafana.ini
sudo mkdir -p /etc/grafana/provisioning/{datasources,dashboards}
sudo cp "$SCRIPT_DIR/config/grafana-datasource.yml" /etc/grafana/provisioning/datasources/
sudo cp "$SCRIPT_DIR/config/grafana-dashboards.yml" /etc/grafana/provisioning/dashboards/
sudo mkdir -p /var/lib/grafana/dashboards
sudo cp "$SCRIPT_DIR/dashboards/"*.json /var/lib/grafana/dashboards/ 2>/dev/null || true

sudo systemctl enable grafana-server
sudo systemctl restart grafana-server

# Set up backup cron jobs
echo "Configuring backup jobs..."
cat << 'EOF' | sudo tee /etc/cron.d/openhelm-backup
# OpenHelm Backup Jobs
# Backup InfluxDB daily at 3 AM
0 3 * * * root /usr/local/bin/openhelm-backup-influxdb.sh

# Backup charts weekly on Sunday at 4 AM
0 4 * * 0 root /usr/local/bin/openhelm-backup-charts.sh

# Cleanup old backups monthly
0 5 1 * * root find /mnt/data/backups -type f -mtime +90 -delete
EOF

# Install backup scripts
sudo cp "$SCRIPT_DIR/scripts/openhelm-backup-influxdb.sh" /usr/local/bin/
sudo cp "$SCRIPT_DIR/scripts/openhelm-backup-charts.sh" /usr/local/bin/
sudo chmod +x /usr/local/bin/openhelm-backup-*.sh

# Set permissions
sudo chown -R openhelm:openhelm "$STORAGE_DIR"
sudo chmod -R 775 "$STORAGE_DIR"

# Install systemd services
echo "Installing systemd services..."
sudo cp "$SCRIPT_DIR/systemd/"*.service /etc/systemd/system/
sudo systemctl daemon-reload

# Enable services
sudo systemctl enable openhelm-storage-monitor.service

# Configure MQTT bridge for data logging
echo "Configuring MQTT data logger..."
sudo cp "$SCRIPT_DIR/config/mqtt-logger.yml" /etc/openhelm/

echo "=== Storage Node Setup Complete ==="
echo "Samba shares available at: \\\\$(hostname).local"
echo "Grafana dashboard: http://$(hostname).local:3000"
echo "InfluxDB UI: http://$(hostname).local:8086"

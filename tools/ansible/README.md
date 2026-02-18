# OpenHelm Ansible Playbooks

Ansible playbooks for deploying and managing the OpenHelm marine navigation cluster.

## Overview

These playbooks configure a 4-node Raspberry Pi cluster for marine navigation:

| Node | Role | Services |
|------|------|----------|
| nav-node | Navigation | OpenCPN, Signal K, PyPilot, NMEA |
| net-node | Network | WiFi AP, DHCP/DNS, MQTT, Nginx |
| nas-node | Storage | Samba, InfluxDB, Grafana, Backups |
| ai-node | AI | Hailo Runtime, Camera, Voice Control |

## Prerequisites

### Control Machine

```bash
# Install Ansible
pip3 install ansible

# Install required collections
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
```

### Target Nodes

- Raspberry Pi 4 or 5 with Raspberry Pi OS (64-bit)
- SSH enabled with key-based authentication
- User `openhelm` created with sudo access

## Directory Structure

```
ansible/
├── ansible.cfg           # Ansible configuration
├── inventory.yml         # Cluster inventory
├── site.yml              # Main playbook
├── group_vars/
│   └── all.yml           # Global variables
└── roles/
    ├── common/           # Common configuration
    │   ├── tasks/
    │   ├── handlers/
    │   └── templates/
    ├── navigation/       # Navigation node
    ├── network/          # Network node
    ├── storage/          # Storage node
    └── ai/               # AI node
```

## Quick Start

### 1. Generate SSH Key

```bash
# Generate cluster SSH key
ssh-keygen -t ed25519 -f ~/.ssh/openhelm_cluster -C "openhelm-cluster"

# Copy to all nodes
for node in 192.168.4.1 192.168.4.10 192.168.4.20 192.168.4.30; do
  ssh-copy-id -i ~/.ssh/openhelm_cluster.pub openhelm@$node
done
```

### 2. Update Inventory

Edit `inventory.yml` to match your network configuration:

```yaml
navigation_nodes:
  hosts:
    nav-node-01:
      ansible_host: 192.168.4.10  # Update IP
```

### 3. Update Variables

Edit `group_vars/all.yml` for your environment:

```yaml
network:
  wifi:
    ssid: "YourBoatName"
    password: "your-secure-password"
    country_code: "US"  # Your country code

system:
  timezone: "America/New_York"  # Your timezone
```

### 4. Run Playbooks

```bash
# Test connectivity
ansible all -m ping

# Dry run (check mode)
ansible-playbook site.yml --check

# Deploy entire cluster
ansible-playbook site.yml

# Deploy specific role
ansible-playbook site.yml -l navigation_nodes

# Run specific tags
ansible-playbook site.yml --tags common
```

## Usage Examples

### Configure All Nodes

```bash
ansible-playbook site.yml
```

### Configure Specific Node Type

```bash
# Navigation node only
ansible-playbook site.yml -l navigation_nodes

# Network node only
ansible-playbook site.yml -l network_nodes

# Storage node only
ansible-playbook site.yml -l storage_nodes

# AI node only
ansible-playbook site.yml -l ai_nodes
```

### Run Specific Tasks

```bash
# Common tasks only
ansible-playbook site.yml --tags common

# Firewall configuration
ansible-playbook site.yml --tags firewall

# Update packages
ansible-playbook site.yml --tags packages -e system_upgrade=true

# Signal K only
ansible-playbook site.yml -l navigation_nodes --tags signalk
```

### Ad-hoc Commands

```bash
# Check all node status
ansible all -m ping

# Get disk usage
ansible all -a "df -h"

# Restart a service
ansible navigation_nodes -m systemd -a "name=signalk state=restarted" --become

# Check service status
ansible all -m shell -a "systemctl status openhelm-*" --become
```

## Roles

### Common Role

Applied to all nodes:
- Hostname configuration
- SSH key deployment and hardening
- Base package installation
- Hardware watchdog
- Avahi/mDNS
- Static IP configuration
- Firewall (UFW)
- NTP (Chrony)

### Navigation Role

Navigation-specific services:
- **OpenCPN**: Chart plotting software
- **Signal K**: Marine data server
- **PyPilot**: Open source autopilot
- **GPSD**: GPS daemon
- **NMEA**: Serial and TCP multiplexing

### Network Role

Network infrastructure:
- **hostapd**: WiFi access point
- **dnsmasq**: DHCP and DNS server
- **Mosquitto**: MQTT broker
- **Nginx**: Reverse proxy for all services

### Storage Role

Data storage and visualization:
- **Samba**: File sharing (Charts, Logs, Waypoints)
- **InfluxDB**: Time-series database
- **Grafana**: Data visualization
- **Backup scripts**: Automated cluster backups

### AI Role

AI and automation:
- **Hailo runtime**: Neural network acceleration
- **Camera streaming**: MJPEG/RTSP server
- **Voice control**: Vosk + Porcupine wake word
- **AI API**: FastAPI REST interface

## Variables

### Global Variables (group_vars/all.yml)

| Variable | Description | Default |
|----------|-------------|---------|
| `cluster_name` | Cluster identifier | `openhelm` |
| `cluster_domain` | mDNS domain | `openhelm.local` |
| `network.subnet` | Cluster subnet | `192.168.4.0/24` |
| `network.wifi.ssid` | WiFi network name | `OpenHelm` |
| `network.wifi.password` | WiFi password | (set in vault) |
| `system.timezone` | System timezone | `UTC` |
| `backup.enabled` | Enable backups | `true` |
| `backup.retention_days` | Backup retention | `30` |

### Node-specific Variables

Set in `inventory.yml` for each host:

| Variable | Description |
|----------|-------------|
| `ansible_host` | Node IP address |
| `node_hostname` | Node hostname |
| `node_role` | Node role (navigation/network/storage/ai) |

## Security

### Secrets Management

Use Ansible Vault for sensitive data:

```bash
# Create vault password file
echo "your-vault-password" > .vault_password
chmod 600 .vault_password

# Encrypt sensitive variables
ansible-vault encrypt_string 'your-wifi-password' --name 'vault_wifi_password'
```

Add to `group_vars/all.yml`:
```yaml
network:
  wifi:
    password: "{{ vault_wifi_password }}"
```

### SSH Hardening

The common role configures:
- Key-based authentication only
- Root login disabled
- Client keepalive
- Fail2ban (optional)

## Troubleshooting

### Common Issues

**SSH Connection Failed**
```bash
# Check SSH key
ssh -i ~/.ssh/openhelm_cluster openhelm@192.168.4.10

# Verbose mode
ansible all -m ping -vvv
```

**Service Not Starting**
```bash
# Check service status
ansible navigation_nodes -m shell -a "journalctl -u signalk -n 50" --become

# Check configuration
ansible navigation_nodes -m shell -a "cat /var/lib/signalk/settings.json" --become
```

**Network Connectivity**
```bash
# Check from network node
ansible net-node-01 -m shell -a "ping -c 3 192.168.4.10"

# Check DNS
ansible all -m shell -a "nslookup signalk.openhelm.local"
```

### Logs

Check logs on nodes:
```bash
# Ansible log
tail -f ansible.log

# Node logs
journalctl -u signalk -f
journalctl -u mosquitto -f
journalctl -u grafana-server -f
```

## Maintenance

### Updating Nodes

```bash
# Update all packages
ansible-playbook site.yml --tags packages -e system_upgrade=true

# Reboot all nodes
ansible all -m reboot --become
```

### Backup and Restore

Backups run automatically at 3 AM. Manual backup:

```bash
ansible nas-node-01 -m shell -a "/opt/openhelm/scripts/backup/backup-cluster.sh" --become
```

### Adding a New Node

1. Add to `inventory.yml`
2. Configure SSH access
3. Run playbook:
   ```bash
   ansible-playbook site.yml -l new_node
   ```

## Contributing

1. Test changes in check mode first
2. Follow Ansible best practices
3. Keep playbooks idempotent
4. Document new variables

## License

MIT License - See LICENSE file for details.

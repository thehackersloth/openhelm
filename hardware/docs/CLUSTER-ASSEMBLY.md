# OpenHelm Cluster Assembly Guide

## Cluster Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    OpenHelm Pi Cluster                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐ │
│  │  nav-pi   │  │   ai-pi   │  │storage-pi │  │network-pi │ │
│  │           │  │           │  │           │  │           │ │
│  │ Marine HAT│  │AI Carrier │  │Storage HAT│  │ Power HAT │ │
│  │  + NMEA   │  │ + Hailo-8L│  │ + 2x NVMe │  │  + WiFi   │ │
│  └─────┬─────┘  └─────┬─────┘  └─────┬─────┘  └─────┬─────┘ │
│        │              │              │              │        │
│        └──────────────┴──────────────┴──────────────┘        │
│                          │                                   │
│                    Gigabit Switch                            │
│                          │                                   │
└──────────────────────────┼───────────────────────────────────┘
                           │
                    ┌──────┴──────┐
                    │  12V/24V DC │
                    │  Ship Power │
                    └─────────────┘
```

---

## Bill of Materials - Complete System

### Raspberry Pi Units

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 3 | Raspberry Pi 5 8GB | RPi Foundation | $80 x 3 = $240 |
| 1 | Raspberry Pi 5 4GB | RPi Foundation | $60 |
| 4 | 64GB A2 microSD | SanDisk Extreme | $12 x 4 = $48 |
| 4 | Pi 5 Active Cooler | RPi Foundation | $5 x 4 = $20 |
| 4 | USB-C PD Cable 1m | Anker | $10 x 4 = $40 |

### Custom HATs (PCB + Components)

| Qty | Part | PCB Cost | Components | Total |
|-----|------|----------|------------|-------|
| 1 | Marine HAT v1.0 | $5 | $45 | $50 |
| 1 | Power HAT v1.0 | $6 | $55 | $61 |
| 1 | AI Carrier HAT | $8 | $35 | $43 |
| 1 | Storage HAT | $9 | $40 | $49 |

### AI Acceleration

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 1 | Hailo-8L M.2 Module | Hailo/Arrow | $99 |
| 4 | USB Camera 1080p | Various | $25 x 4 = $100 |

### Storage

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 2 | WD Red SN700 1TB NVMe | Western Digital | $95 x 2 = $190 |

### Networking

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 1 | Gigabit Switch 5-port | TP-Link | $20 |
| 1 | Alfa AWUS036ACH (long-range) | Alfa Network | $50 |
| 4 | Cat6 Ethernet 0.3m | Various | $3 x 4 = $12 |

### Marine Interfaces

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 1 | USB GPS (backup) | u-blox | $35 |
| 1 | USB AIS Receiver | dAISy | $65 |
| 2 | NMEA 0183 Cable | Various | $15 x 2 = $30 |
| 1 | NMEA 2000 Starter Kit | Actisense | $85 |

### Enclosure & Mounting

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 1 | IP65 Enclosure 300x200x120mm | Hammond | $65 |
| 4 | Panel Mount USB-C | Adafruit | $8 x 4 = $32 |
| 1 | Panel Mount Ethernet (x6) | Amphenol | $45 |
| 1 | DIN Rail Kit | Various | $20 |
| 1 | 12V DC Panel Mount | Switchcraft | $15 |
| 1 | Cable Glands (pack) | Various | $15 |

### Power

| Qty | Part | Supplier | Est. Cost |
|-----|------|----------|-----------|
| 1 | Anderson PP45 Connectors | Anderson | $12 |
| 1 | 10AWG Marine Wire (10m) | Ancor | $25 |
| 1 | Fuse Block 6-circuit | Blue Sea | $35 |

---

## Cost Summary

| Category | Cost |
|----------|------|
| Raspberry Pi Units | $408 |
| Custom HATs | $203 |
| AI Acceleration | $199 |
| Storage | $190 |
| Networking | $82 |
| Marine Interfaces | $215 |
| Enclosure & Mounting | $192 |
| Power | $72 |
| **Subtotal** | **$1,561** |
| Spares Kit (recommended) | $440 |
| **Grand Total** | **$2,001** |

---

## Assembly Steps

### Step 1: Prepare SD Cards

```bash
# Flash all 4 SD cards with Raspberry Pi OS Lite (64-bit)
# Use Raspberry Pi Imager

# Configure each with unique hostname:
# - nav-pi
# - ai-pi
# - storage-pi
# - network-pi

# Enable SSH, set same password for all
# Configure WiFi for initial setup (will be disabled later)
```

### Step 2: Assemble HATs

1. **Marine HAT** → nav-pi
   - Solder all SMD components
   - Apply conformal coating
   - Stack onto Pi with 11mm standoffs
   - Connect NMEA cables to DB9 ports

2. **AI Carrier** → ai-pi
   - Install Hailo-8L module in M.2 slot
   - Apply thermal pad and heatsink
   - Connect PCIe FPC cable to Pi
   - Stack with GPIO header

3. **Storage HAT** → storage-pi
   - Install both NVMe drives
   - Apply thermal pads
   - Connect PCIe cable
   - Ensure airflow for drives

4. **Power HAT** → network-pi
   - This Pi manages power for cluster
   - Connect to main 12V/24V input
   - Distribute 5V to other Pis via USB-C

### Step 3: Network Setup

```bash
# On each Pi, set static IP:
# nav-pi:     192.168.4.10
# ai-pi:      192.168.4.11
# storage-pi: 192.168.4.12
# network-pi: 192.168.4.1 (gateway)

# network-pi runs DHCP for boat devices
```

### Step 4: Install K3s

```bash
# On network-pi (master):
curl -sfL https://get.k3s.io | sh -s - server \
  --disable traefik \
  --disable servicelb \
  --write-kubeconfig-mode 644

# Get token:
cat /var/lib/rancher/k3s/server/node-token

# On other nodes (workers):
curl -sfL https://get.k3s.io | K3S_URL=https://192.168.4.1:6443 \
  K3S_TOKEN=<token> sh -

# Label nodes:
kubectl label node nav-pi openhelm.io/role=navigation
kubectl label node ai-pi openhelm.io/role=ai openhelm.io/gpu=hailo-8l
kubectl label node storage-pi openhelm.io/role=storage
kubectl label node network-pi openhelm.io/role=network

# Taint AI node:
kubectl taint node ai-pi gpu=hailo:NoSchedule
```

### Step 5: Deploy OpenHelm

```bash
# Clone repo (on network-pi):
git clone https://github.com/openhelm/openhelm.git
cd openhelm/k3s

# Apply base configuration:
kubectl apply -f base/

# Deploy applications:
kubectl apply -f apps/

# Verify:
kubectl get pods -n openhelm -o wide
```

### Step 6: Enclosure Assembly

1. Mount DIN rail inside enclosure
2. Mount Pis with HATs on DIN rail clips
3. Install panel-mount connectors:
   - USB-C (charging/data)
   - Ethernet (x6 ports)
   - 12V DC input
   - NMEA 0183 DB9 (x2)
   - NMEA 2000 M12
4. Route cables with service loops
5. Install cable glands for external cables
6. Apply marine-grade silicone to all seams

### Step 7: Power Wiring

```
Ship 12V/24V ──┬── 30A Fuse ── Power HAT ── 5V Distribution
               │
               └── Direct to network-pi backup

5V Distribution:
Power HAT USB-C ─┬── nav-pi USB-C
                 ├── ai-pi USB-C
                 └── storage-pi USB-C
```

### Step 8: Testing

```bash
# Check all nodes:
kubectl get nodes

# Check all pods running:
kubectl get pods -A

# Test NMEA input:
cat /dev/ttyUSB0

# Test AI inference:
curl http://ai-inference.openhelm.svc.cluster.local:8080/health

# Test storage:
kubectl exec -it postgresql-0 -- psql -U openhelm -c "SELECT 1"

# Test dashboard:
curl http://192.168.4.1
```

---

## Waterproofing Notes

1. **Conformal coat all PCBs** - Use MG Chemicals 422B or similar
2. **Use marine-grade connectors** - All panel mounts should be IP67+
3. **Silicone seal the enclosure** - But leave drain holes at bottom
4. **Desiccant packs inside** - Replace monthly in humid climates
5. **Cable glands** - Size appropriately, don't over-tighten

---

## Ventilation

The enclosure needs airflow for ~50W heat dissipation:

- 2x 40mm fans (IP68 rated)
- Intake at bottom, exhaust at top
- Filtered vents (prevent salt spray)
- Fan controller on network-pi monitors temps

---

## Maintenance Schedule

| Interval | Task |
|----------|------|
| Weekly | Check dashboard for errors |
| Monthly | Verify backup integrity |
| Monthly | Check cable connections |
| 6 months | Replace desiccant packs |
| Yearly | Inspect conformal coating |
| Yearly | Test all failover scenarios |
| Yearly | Full system backup to external drive |

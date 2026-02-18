# OpenHelm Storage HAT

High-speed NVMe and SATA storage for charts, media, and logging.

## Overview

The Storage HAT provides enterprise-grade storage connectivity for the OpenHelm cluster:
- Dual M.2 NVMe slots (PCIe 3.0)
- Dual SATA ports (via USB 3.0)
- PCIe switch for multi-drive support
- Hot-swap capability

**Cost:** ~$55 | **Location:** `hardware/storage-hat/`

---

## Features

| Feature | Component | Notes |
|---------|-----------|-------|
| NVMe Slots | 2x M.2 2280 Key M | PCIe Gen3 x1 each |
| PCIe Switch | ASM2824 | 4-port switch |
| SATA Ports | 2x SATA III | Via JMS586 USB |
| USB 3.0 | USB-C connector | Data and alternate power |
| Activity | 5 LEDs | Per-drive status |

---

## Storage Configurations

### Configuration 1: NVMe Mirrored
```
[NVMe 1] ────┐
             ├── RAID 1 Mirror (ZFS/mdadm)
[NVMe 2] ────┘
```
- **Use case:** OS, critical data
- **Capacity:** 1TB usable
- **Performance:** Read: 2GB/s, Write: 1GB/s

### Configuration 2: NVMe + SATA Archive
```
[NVMe 1] ──── Fast storage (OS, charts)
[SATA 1] ──── Archive (media, logs)
[SATA 2] ──── Backup
```
- **Use case:** Mixed workloads
- **Capacity:** 1TB fast + 4TB archive

### Configuration 3: SATA Only
```
[SATA 1] ────┐
             ├── ZFS Mirror
[SATA 2] ────┘
```
- **Use case:** Budget build, legacy SSDs
- **Capacity:** 2TB usable

---

## Connectors

| Connector | Type | Function |
|-----------|------|----------|
| J1-J2 | M.2 Key M 2280 | NVMe SSD slots |
| J3 | FPC 22-pin | Pi 5 PCIe connector |
| J4-J5 | SATA Data | 7-pin SATA |
| J6-J7 | SATA Power | 15-pin SATA |
| J8 | USB-C | USB 3.0 to Pi |
| J10 | Barrel 5.5x2.1mm | Optional external 5V |
| J11 | 2x20 Header | Pi GPIO |

---

## PCIe Configuration

The ASM2824 PCIe switch provides:

```
Pi 5 PCIe (Gen3 x1)
    │
    └── ASM2824 Switch
            │
            ├── Port 0: NVMe Slot 1
            └── Port 1: NVMe Slot 2
```

### Pi 5 PCIe Enable

Add to `/boot/firmware/config.txt`:
```ini
# Enable external PCIe
dtparam=pciex1
dtparam=pciex1_gen=3

# Increase CMA for DMA
dtoverlay=vc4-kms-v3d,cma-512
```

---

## Recommended Drives

### NVMe (NAS-Optimized)

| Drive | Capacity | TBW | Price | Notes |
|-------|----------|-----|-------|-------|
| WD Red SN700 | 1TB | 2000 | ~$95 | Low power, NAS firmware |
| Samsung 980 Pro | 1TB | 600 | ~$120 | High performance |
| Sabrent Rocket Q | 2TB | 700 | ~$150 | Good value |

### SATA (Archive)

| Drive | Capacity | Price | Notes |
|-------|----------|-------|-------|
| Samsung 870 EVO | 2TB | ~$170 | Excellent reliability |
| WD Blue SA510 | 2TB | ~$140 | Good value |
| Crucial MX500 | 2TB | ~$150 | Strong endurance |

---

## Power Requirements

| Rail | Voltage | Current | Notes |
|------|---------|---------|-------|
| Input | 5V | 4A max | From Pi or external |
| 3.3V | 3.3V | 10A | TPS568230 buck |
| NVMe | 3.3V | 2.5A each | Peak during write |
| SATA | 5V | 1A each | Via Molex |

### Power Budgeting

```
NVMe x2:     2 × 2.5A × 3.3V = 16.5W
SATA x2:     2 × 1.0A × 5.0V = 10.0W
Controller:                   =  3.0W
────────────────────────────────────
Total:                        = 29.5W (max)
Typical:                      = 12.0W (idle)
```

---

## Thermal Management

### Heatsink Requirements

| Component | Heatsink | Notes |
|-----------|----------|-------|
| ASM2824 | 40x40x10mm | Required |
| NVMe SSDs | OEM or 22x80mm | Recommended |

### Airflow

```
┌─────────────────────────┐
│  FAN (40mm 5V)          │
│    ↓↓↓↓↓↓↓↓↓           │
│ [NVMe 1] [NVMe 2]       │
│ [ASM2824 + Heatsink]    │
│ [SATA ports]            │
│    ↑↑↑↑↑↑↑↑↑           │
│  Intake                 │
└─────────────────────────┘
```

---

## Status LEDs

| LED | Color | State | Meaning |
|-----|-------|-------|---------|
| LED1 | Blue | Blink | NVMe 1 activity |
| LED2 | Blue | Blink | NVMe 2 activity |
| LED3 | Green | Blink | SATA 1 activity |
| LED4 | Green | Blink | SATA 2 activity |
| LED5 | Yellow | Solid | Power good |

---

## ZFS Configuration

Recommended ZFS pool for sailing:

```bash
# Create mirrored pool
zpool create tank mirror /dev/nvme0n1 /dev/nvme1n1

# Enable compression
zfs set compression=lz4 tank

# Create datasets
zfs create tank/charts      # Electronic charts
zfs create tank/media       # Photos, video
zfs create tank/logs        # System logs, NMEA data
zfs create tank/backup      # Pi image backups

# Set quotas
zfs set quota=500G tank/charts
zfs set quota=800G tank/media

# Enable regular scrubs (weekly)
# Add to crontab: 0 3 * * 0 zpool scrub tank
```

---

## Backup Strategy

### Automatic Backups

```bash
# Daily incremental to SATA archive
zfs snapshot tank@daily-$(date +%Y%m%d)
zfs send -i tank@previous tank@daily-$(date +%Y%m%d) | \
    zfs receive archive/backup

# Weekly full to external USB
rsync -av /tank/ /mnt/usb_backup/
```

### Offshore Considerations

1. **Before departure:** Full backup to shore drive
2. **Daily at sea:** Snapshot to local archive
3. **In port:** Sync to shore backup if WiFi available
4. **Monthly:** Verify backup integrity with `zpool scrub`

---

## Performance Tuning

### Pi 5 Optimizations

```bash
# Increase read-ahead for large files
echo 4096 > /sys/block/nvme0n1/queue/read_ahead_kb

# Use deadline scheduler for predictable latency
echo mq-deadline > /sys/block/nvme0n1/queue/scheduler

# Enable TRIM (if supported)
fstrim -v /tank
```

### ZFS Tuning for ARM64

```bash
# /etc/modprobe.d/zfs.conf
options zfs zfs_arc_max=536870912  # 512MB ARC cache
options zfs zfs_vdev_cache_size=67108864  # 64MB vdev cache
```

---

## Files

| File | Description |
|------|-------------|
| `bom/storage-hat-bom.csv` | Complete parts list |
| `kicad/` | PCB design files |

---

## Assembly Notes

1. Controlled impedance PCB required for PCIe traces
2. Check M.2 standoff height matches SSD type
3. Apply thermal pads to NVMe slots
4. Verify USB-C cable supports USB 3.0 speeds
5. Test each slot individually before RAID configuration

---

## License

**CERN-OHL-S-2.0** (Open Hardware License)

# OpenHelm Hardware

Open-source marine-grade hardware for the OpenHelm sailing computer cluster.

**Total System Cost:** ~$1,200 (complete, excluding external equipment)

> **See [INDEX.md](INDEX.md) for complete hardware reference with all modules, costs, and file locations.**

## Design Philosophy

1. **Field Repairable** - Every component has a DigiKey part number. You can fix it mid-ocean.
2. **Marine Grade** - Designed for salt spray, vibration, and voltage transients.
3. **Modular** - HATs can be replaced independently.
4. **Open Source** - CERN-OHL-S-2.0 license. Modify, improve, share.

## Quick Reference

### Core Cluster HATs (~$250)

| Module | Purpose | Cost |
|--------|---------|------|
| [Marine HAT](marine-hat/) | NMEA/GPS/AIS interface | ~$85 |
| [Power HAT](power-hat/) | Power management, watchdog | ~$45 |
| [Storage HAT](storage-hat/) | NVMe/SATA storage | ~$55 |
| [AI Carrier](ai-carrier/) | Hailo-8 AI accelerator | ~$65 |

### Communications (~$380)

| Module | Purpose | Cost |
|--------|---------|------|
| [VHF Transceiver](vhf-transceiver/) | DIY backup VHF with DSC | ~$185 |
| [Radio Interface](radio-interface/) | Commercial radio control | ~$55 |
| [Satcom Interface](satcom-interface/) | Iridium/inReach gateway | ~$45 |
| [Weather Receiver](weather-receiver/) | NOAA/Navtex/WeatherFax | ~$95 |

### Sensors (~$320)

| Module | Purpose | Cost |
|--------|---------|------|
| [Radar Interface](radar-interface/) | Furuno/Garmin radar | ~$75 |
| [Sonar Interface](sonar-interface/) | CHIRP depth/fishfinder | ~$95 |
| [Wind Sensor](wind-sensor/) | Ultrasonic masthead | ~$65 |
| [AIS Transponder](ais-transponder/) | AIS receive + Class B TX | ~$85 |

### Control (~$140)

| Module | Purpose | Cost |
|--------|---------|------|
| [PyPilot Controller](pypilot-controller/) | Autopilot drive | ~$75 |
| [Engine Monitor](engine-monitor/) | Engine instrumentation | ~$65 |

### Adapters (~$80)

| Module | Purpose | Cost |
|--------|---------|------|
| [Radar Breakout](adapters/radar-breakout/) | Legacy radar connectors | ~$45 |
| [Transducer Breakout](adapters/transducer-breakout/) | All transducer types | ~$35 |

### Enclosures

| Design | Purpose |
|--------|---------|
| [Cluster Box](enclosures/cluster-box/) | IP65 enclosure for 4-Pi cluster |
| [Helm Display](enclosures/helm-display/) | Waterproof 7" display mount |
| [Engine Panel](enclosures/engine-panel/) | Engine gauges panel mount |

## File Structure

```
hardware/
├── marine-hat/
│   ├── bom/                 # Bill of Materials (CSV with DigiKey PNs)
│   ├── kicad/               # KiCad schematic and PCB files
│   ├── firmware/            # (none for this HAT)
│   └── docs/                # Assembly instructions
├── power-hat/
│   ├── bom/
│   ├── kicad/
│   ├── firmware/            # ATtiny85 watchdog code
│   └── docs/
├── ai-carrier/
│   ├── bom/
│   ├── kicad/
│   └── docs/
├── storage-hat/
│   ├── bom/
│   ├── kicad/
│   └── docs/
├── pypilot-controller/
│   ├── bom/
│   ├── firmware/            # ATmega328P Arduino code
│   └── docs/
├── engine-monitor/
│   ├── bom/
│   ├── firmware/            # STM32 code
│   └── docs/                # Engine profiles (Lehman, OM616, etc.)
├── ais-transponder/
│   ├── bom/
│   ├── firmware/            # RTL-SDR decoder, STM32 controller
│   └── docs/
├── enclosures/
│   ├── cluster-box/         # OpenSCAD for 3D printing
│   ├── helm-display/
│   └── engine-panel/
└── docs/
    ├── SPARES-KIT.md        # What to carry for repairs
    └── CLUSTER-ASSEMBLY.md  # Complete build guide
```

## Manufacturing

### PCB Specifications

| Parameter | Value |
|-----------|-------|
| Layers | 4 |
| Thickness | 1.6mm |
| Copper | 1oz outer, 0.5oz inner |
| Finish | ENIG (lead-free) |
| Solder Mask | Matte black |
| Silkscreen | White |
| Min trace/space | 0.15mm/0.15mm |
| Min via | 0.3mm drill, 0.6mm pad |

### Recommended Fabricators

- **JLCPCB** - Good for prototypes, SMT assembly available
- **PCBWay** - Higher quality, better for production
- **OSH Park** - US-based, excellent quality

### Conformal Coating

**Required for marine use!**

Apply MG Chemicals 422B or equivalent silicone conformal coat to all PCBs. Mask connectors before coating.

## Assembly

See [CLUSTER-ASSEMBLY.md](docs/CLUSTER-ASSEMBLY.md) for complete build instructions.

### Required Tools

- Soldering iron (TS100 recommended - 12V portable)
- Hot air station (optional but helpful for 0402)
- Solder (lead-free, 0.5mm)
- Flux pen
- Tweezers (ESD-safe)
- USB microscope
- Multimeter

## Total System Cost

### Hardware Modules Only (~$1,200)

| Category | Modules | Cost |
|----------|---------|------|
| Core Cluster | Marine, Power, Storage, AI | ~$250 |
| Communications | VHF, Radio, Satcom, Weather | ~$380 |
| Sensors | Radar, Sonar, Wind, AIS | ~$320 |
| Control | PyPilot, Engine Monitor | ~$140 |
| Adapters | Radar/Transducer breakouts | ~$80 |
| **Hardware Total** | | **~$1,170** |

### Complete System (~$2,500)

| Category | Cost |
|----------|------|
| Hardware modules | ~$1,200 |
| Raspberry Pi 5 (4x) | ~$300 |
| NVMe storage (2x 1TB) | ~$200 |
| Hailo-8L AI module | ~$100 |
| Enclosures | ~$100 |
| Cables and connectors | ~$150 |
| Spares kit | ~$150 |
| **Complete System** | **~$2,200** |

> See [MASTER-BOM.csv](MASTER-BOM.csv) for complete parts list with DigiKey part numbers.

## Spares

See [SPARES-KIT.md](docs/SPARES-KIT.md) for recommended spare parts to carry.

**Budget: ~$235 for components, ~$440 including backup HATs**

## Supported Engine Types

The Engine Monitor supports multiple engine profiles:

| Engine | Sensor Types | Notes |
|--------|-------------|-------|
| Ford Lehman 120/135 | VDO analog | Classic marine diesel |
| Mercedes OM616/617 | Mercedes analog | Common swap engine |
| Volvo Penta D1/D2 | NMEA 2000 | Modern electronic |
| Yanmar 3GM/3YM | VDO/Yanmar | Common sailboat engine |
| Westerbeke | VDO analog | Generator/propulsion |
| Custom | Configurable | Build your own profile |

See [engine-monitor/docs/ENGINE-PROFILES.md](engine-monitor/docs/ENGINE-PROFILES.md) for calibration details.

## Autopilot Compatibility

The PyPilot Controller supports:

| Motor Type | Examples |
|------------|----------|
| Linear Actuator | Jefa, Lecomble & Schmitt, Navpilot |
| Hydraulic Pump | Raymarine, Simrad, generic reversing |
| Wheel Pilot | Wheel-mounted drive units |

See [pypilot-controller/docs/PYPILOT-CONTROLLER.md](pypilot-controller/docs/PYPILOT-CONTROLLER.md) for installation.

## License

Hardware designs are licensed under **CERN Open Hardware Licence Version 2 - Strongly Reciprocal (CERN-OHL-S-2.0)**.

This means:
- You can manufacture and sell these designs
- You must share any modifications under the same license
- You must provide attribution to the OpenHelm project

## Contributing

1. Fork the repository
2. Make improvements to KiCad files
3. Update BOMs with any new components
4. Submit pull request with photos of working hardware

## Support

- GitHub Issues: Bug reports and feature requests
- Discussions: Questions and community help

---

**Remember:** The best repair is prevention. Use conformal coating, good cable management, and regular inspections. But when things break (and they will), this hardware is designed so you can fix it yourself, anywhere in the world.

*Fair winds and following seas!*

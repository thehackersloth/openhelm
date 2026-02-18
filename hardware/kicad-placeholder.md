# KiCAD PCB Design Files

## Status: In Development

KiCAD schematic and PCB layout files will be added here.

## Directory Structure

Each module's `kicad/` folder will contain:

```
kicad/
├── project.kicad_pro     # Project file
├── schematic.kicad_sch   # Schematic
├── pcb.kicad_pcb         # PCB layout
├── symbols/              # Custom symbols
├── footprints/           # Custom footprints
├── 3dmodels/            # 3D models
└── gerbers/             # Manufacturing files
```

## Design Rules

All PCBs follow these specifications:

| Parameter | Value |
|-----------|-------|
| Layers | 4 (typical), 6 (high-speed) |
| Copper | 1oz standard, 2oz power |
| Min trace | 0.15mm |
| Min space | 0.15mm |
| Via drill | 0.3mm |
| Finish | ENIG or HASL |

## Contributing

See `CONTRIBUTING.md` in the root directory for design guidelines.

## License

**CERN-OHL-S-2.0**

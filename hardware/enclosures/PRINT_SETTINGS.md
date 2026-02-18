# OpenHelm 3D Printing Guide

Complete guide for 3D printing OpenHelm enclosures and components for marine environments.

## Material Selection

### Recommended Materials (in order of preference)

| Material | UV Resistance | Water Resistance | Temperature | Marine Suitability |
|----------|--------------|------------------|-------------|-------------------|
| **ASA** | Excellent | Excellent | -40 to 100°C | ★★★★★ Best choice |
| **PETG** | Good | Very Good | -20 to 70°C | ★★★★☆ Good choice |
| **ABS** | Fair | Good | -20 to 80°C | ★★★☆☆ Indoor only |
| **PLA** | Poor | Poor | 0 to 50°C | ★☆☆☆☆ Not recommended |

### ASA (Recommended for all outdoor components)
- **Best for:** Wind sensor, satcom dome, helm display, any masthead/deck mount
- **Pros:** UV stable, weather resistant, excellent layer adhesion
- **Cons:** Requires enclosure, prone to warping, fumes during printing
- **Post-processing:** Vapor smooth with acetone for waterproofing

### PETG (Good for protected installations)
- **Best for:** Below-deck enclosures, HAT cases, cluster box
- **Pros:** Easy to print, good water resistance, no enclosure needed
- **Cons:** Scratches easily, moderate UV resistance
- **Post-processing:** Light sanding, clear coat for UV protection

---

## Print Settings by Component

### Cluster Box Enclosure
```
File: cluster-box/cluster_enclosure.scad

Material:      PETG or ASA
Layer Height:  0.20mm
Nozzle:        0.4mm
Infill:        25%
Infill Type:   Gyroid or Grid
Walls:         3 (1.2mm total)
Top/Bottom:    4 layers
Supports:      Yes (for lid lip only)
Bed Adhesion:  Brim (8mm)
Print Time:    ~8-10 hours (base), ~3 hours (lid)

Temperature (PETG):
  - Bed: 80°C
  - Nozzle: 235-245°C
  - Enclosure: Not required

Temperature (ASA):
  - Bed: 100-110°C
  - Nozzle: 250-260°C
  - Enclosure: Required (45-50°C)
```

### Helm Display Enclosure
```
File: helm-display/helm_display_enclosure.scad

Material:      ASA (required - outdoor use)
Layer Height:  0.20mm
Nozzle:        0.4mm
Infill:        30%
Infill Type:   Gyroid
Walls:         4 (1.6mm total for water resistance)
Top/Bottom:    5 layers
Supports:      Yes (touching buildplate only)
Bed Adhesion:  Brim (10mm)
Print Time:    ~12-15 hours (body), ~4 hours (cover)

Temperature:
  - Bed: 100-110°C
  - Nozzle: 255-265°C
  - Enclosure: Required (50°C)

Special Notes:
  - Print body face-down for smooth display bezel
  - Use 100% infill around mounting points
  - Vapor smooth for IP67 rating
```

### Wind Sensor Enclosure
```
File: wind-sensor/wind_sensor_enclosure.scad

Material:      ASA (required - masthead mount)
Layer Height:  0.15mm (smooth finish)
Nozzle:        0.4mm
Infill:        35%
Infill Type:   Gyroid
Walls:         4
Top/Bottom:    5 layers
Supports:      Yes (for transducer arms)
Bed Adhesion:  Raft
Print Time:    ~6 hours (body), ~2 hours (each arm)

Temperature:
  - Bed: 105°C
  - Nozzle: 260°C
  - Enclosure: Required (55°C)

Special Notes:
  - Print body dome-up for best surface finish
  - Print arms separately for strength
  - Vapor smooth entire assembly
  - Apply UV protective clear coat
```

### HAT Enclosure (Universal)
```
File: hat-case/hat_enclosure.scad

Material:      PETG (indoor) or ASA (outdoor)
Layer Height:  0.20mm
Nozzle:        0.4mm
Infill:        20%
Infill Type:   Grid
Walls:         3
Top/Bottom:    4 layers
Supports:      No (designed support-free)
Bed Adhesion:  Brim (5mm)
Print Time:    ~3-4 hours (base), ~1 hour (lid)

Temperature (PETG):
  - Bed: 75-80°C
  - Nozzle: 240°C

Special Notes:
  - Print base upright (open side up)
  - Print lid face-down
  - Check clearance fits your specific HAT
```

### AIS Module Enclosure
```
File: ais-module/ais_enclosure.scad

Material:      ASA (required - RF shielding location)
Layer Height:  0.20mm
Nozzle:        0.4mm
Infill:        30%
Infill Type:   Gyroid
Walls:         4
Top/Bottom:    5 layers
Supports:      Yes (for connector cutouts)
Bed Adhesion:  Brim (10mm)
Print Time:    ~10-12 hours (body), ~3 hours (lid)

Temperature:
  - Bed: 100-110°C
  - Nozzle: 255°C
  - Enclosure: Required

Special Notes:
  - SMA connector cutouts may need cleanup
  - Use support interface for clean removal
  - Install brass heat-set inserts for M3 screws
```

---

## Post-Processing Guide

### Vapor Smoothing (ASA/ABS)
1. Place print in sealed container with acetone-soaked paper towels
2. Do NOT submerge - vapor only
3. Check every 2-3 minutes
4. Remove when surface becomes glossy
5. Air cure for 24 hours
6. Results in near-watertight surface

### Heat-Set Brass Inserts
- Use M2.5 or M3 brass inserts for all screw points
- Print hole 0.2mm smaller than insert OD
- Install with soldering iron at 200°C
- Push straight in, don't angle
- Wait 30 seconds before removing iron

### Sealing for Marine Use
1. Apply silicone gasket to mating surfaces
2. Use marine-grade sealant (3M 4200/5200) on joints
3. Install IP67 cable glands in all cable ports
4. Test water resistance before installation

### UV Protection
- Apply 2-3 coats of UV-resistant clear coat
- Use automotive-grade clear for best results
- Reapply annually for outdoor installations

---

## Hardware Specifications

### Fasteners (Stainless Steel Only)
| Component | Screw Size | Length | Quantity |
|-----------|-----------|--------|----------|
| HAT Mount | M2.5 | 6mm | 4 |
| PCB Standoff | M2.5 | 12mm | 4 |
| Lid Screws | M3 | 8-12mm | 4-6 |
| Flange Mount | M5 | 16mm | 4 |

### Cable Glands
| Port Size | Gland Size | Cable OD |
|-----------|-----------|----------|
| 12mm | PG7 | 3-6.5mm |
| 16mm | PG9 | 4-8mm |
| 20mm | PG11 | 5-10mm |
| 25mm | PG13.5 | 6-12mm |

### O-Rings and Gaskets
- Use silicone O-rings for lid seals
- Shore hardness: 40-50A
- Standard sizes: 2mm cord diameter
- Cut gasket channel slightly smaller for compression

---

## Troubleshooting

### Warping (ASA)
- Increase bed temperature to 110°C
- Use enclosure at 50-55°C
- Add mouse ears to corners
- Use large brim (10mm+)

### Layer Adhesion Issues
- Increase nozzle temperature by 5°C
- Reduce cooling fan to 50%
- Slow down print speed for walls

### Support Removal Damage
- Use support interface layers (2-3)
- Increase support Z distance to 0.2mm
- Use tree supports for complex overhangs

### Dimensional Accuracy
- Calibrate extruder e-steps
- Enable pressure advance/linear advance
- Print tolerance test cube first
- Adjust horizontal expansion in slicer

---

## Quality Checklist

Before installation, verify:
- [ ] No visible layer separation
- [ ] All mounting holes are clear
- [ ] Lid fits snugly (0.3mm gap)
- [ ] Gasket groove is clean
- [ ] No warping on flat surfaces
- [ ] Connector cutouts are properly sized
- [ ] Heat-set inserts installed straight
- [ ] Vapor smoothing complete (if required)
- [ ] Waterproof test passed

---

## File Formats

Each enclosure includes:
- `.scad` - OpenSCAD source (parametric, editable)
- `.stl` - Pre-generated mesh (print-ready)
- `.3mf` - With print settings (if available)
- `.step` - For CAD import (if available)

To generate STL from OpenSCAD:
```bash
openscad -o output.stl input.scad
```

For custom modifications, edit the `.scad` file parameters.

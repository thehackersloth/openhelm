/*
 * OpenHelm HAT Enclosure
 * Universal case for Raspberry Pi HAT modules
 * Compatible with: Marine HAT, Power HAT, Storage HAT
 *
 * Print Settings:
 *   Material: PETG or ASA
 *   Layer Height: 0.2mm
 *   Infill: 20%
 *   Walls: 3
 *   Top/Bottom Layers: 4
 *   Supports: No (designed for support-free printing)
 *   Bed Temp: 80°C (PETG)
 *   Nozzle: 240°C (PETG)
 *
 * Hardware Required:
 *   - 4x M2.5x12mm brass standoffs
 *   - 4x M2.5x6mm screws (bottom)
 *   - 4x M2.5x8mm screws (top)
 *   - 4x M3x8mm screws (lid)
 */

// HAT dimensions (standard Raspberry Pi HAT)
hat_width = 65;
hat_depth = 56.5;
hat_height = 20;  // Max component height

// Pi mounting holes (from corner)
hat_hole_x = 3.5;
hat_hole_y = 3.5;
hat_hole_spacing_x = 58;
hat_hole_spacing_y = 49;

// Enclosure
wall = 2.5;
clearance = 1;
standoff_height = 5;
lid_lip = 3;

enclosure_width = hat_width + 2*wall + 2*clearance;
enclosure_depth = hat_depth + 2*wall + 2*clearance;
enclosure_height = hat_height + standoff_height + wall + 3;

$fn = 32;

module enclosure_base() {
    difference() {
        // Outer box
        hull() {
            for (x = [3, enclosure_width-3]) {
                for (y = [3, enclosure_depth-3]) {
                    translate([x, y, 0])
                        cylinder(h=enclosure_height - lid_lip, r=3);
                }
            }
        }

        // Inner cavity
        translate([wall, wall, wall])
            cube([enclosure_width - 2*wall,
                  enclosure_depth - 2*wall,
                  enclosure_height]);

        // GPIO slot (for stacking or cable access)
        translate([-1, (enclosure_depth - 55)/2, wall + standoff_height])
            cube([wall + 2, 55, 12]);

        // Ventilation slots (sides)
        for (i = [0:4]) {
            // Left
            translate([-1, 10 + i*10, enclosure_height/2])
                cube([wall + 2, 5, 8]);
            // Right
            translate([enclosure_width - wall - 1, 10 + i*10, enclosure_height/2])
                cube([wall + 2, 5, 8]);
        }

        // Connector cutouts (customize per HAT)
        // Front - USB/power
        translate([enclosure_width - wall - 1, enclosure_depth/2 - 8, wall + standoff_height + 2])
            cube([wall + 2, 16, 10]);

        // Back - misc connectors
        translate([wall - 1, 10, wall + standoff_height + 2])
            cube([wall + 2, 12, 8]);
        translate([wall - 1, enclosure_depth - 22, wall + standoff_height + 2])
            cube([wall + 2, 12, 8]);
    }

    // HAT mounting standoffs
    standoff_positions = [
        [wall + clearance + hat_hole_x, wall + clearance + hat_hole_y],
        [wall + clearance + hat_hole_x + hat_hole_spacing_x, wall + clearance + hat_hole_y],
        [wall + clearance + hat_hole_x, wall + clearance + hat_hole_y + hat_hole_spacing_y],
        [wall + clearance + hat_hole_x + hat_hole_spacing_x, wall + clearance + hat_hole_y + hat_hole_spacing_y]
    ];

    for (pos = standoff_positions) {
        translate([pos[0], pos[1], wall])
            difference() {
                cylinder(h=standoff_height, d=6);
                translate([0, 0, -1])
                    cylinder(h=standoff_height + 2, d=2.5);  // M2.5 hole
            }
    }

    // Lid screw bosses
    boss_inset = 5;
    for (x = [boss_inset, enclosure_width - boss_inset]) {
        for (y = [boss_inset, enclosure_depth - boss_inset]) {
            translate([x, y, wall])
                difference() {
                    cylinder(h=enclosure_height - wall - lid_lip - 1, d=7);
                    translate([0, 0, enclosure_height - wall - lid_lip - 6])
                        cylinder(h=7, d=2.8);  // M3 tap hole
                }
        }
    }
}

module enclosure_lid() {
    difference() {
        union() {
            // Main lid
            hull() {
                for (x = [3, enclosure_width-3]) {
                    for (y = [3, enclosure_depth-3]) {
                        translate([x, y, 0])
                            cylinder(h=wall, r=3);
                    }
                }
            }

            // Inner lip
            translate([wall + 0.3, wall + 0.3, -lid_lip])
                difference() {
                    cube([enclosure_width - 2*wall - 0.6,
                          enclosure_depth - 2*wall - 0.6,
                          lid_lip]);
                    translate([1.5, 1.5, -1])
                        cube([enclosure_width - 2*wall - 3.6,
                              enclosure_depth - 2*wall - 3.6,
                              lid_lip + 2]);
                }
        }

        // Screw holes
        boss_inset = 5;
        for (x = [boss_inset, enclosure_width - boss_inset]) {
            for (y = [boss_inset, enclosure_depth - boss_inset]) {
                translate([x, y, -lid_lip - 1]) {
                    cylinder(h=lid_lip + wall + 2, d=3.2);  // M3 clearance
                    translate([0, 0, lid_lip + wall - 1.5])
                        cylinder(h=2, d1=3.2, d2=6);  // Countersink
                }
            }
        }

        // LED windows (optional - for status LEDs)
        translate([enclosure_width - 12, enclosure_depth - 10, -1])
            cylinder(h=wall + 2, d=3);
        translate([enclosure_width - 12, enclosure_depth - 16, -1])
            cylinder(h=wall + 2, d=3);
    }
}

module din_rail_clip() {
    // Standard DIN rail is 35mm wide
    din_width = 35;
    clip_height = 15;
    clip_depth = 10;

    difference() {
        // Main body
        cube([enclosure_width, clip_depth, clip_height]);

        // DIN rail channel
        translate([(enclosure_width - din_width)/2, -1, 5])
            cube([din_width, clip_depth - 3, clip_height]);

        // Clip springs
        translate([(enclosure_width - din_width)/2 - 1, clip_depth - 4, 4])
            cube([3, 5, 8]);
        translate([(enclosure_width + din_width)/2 - 2, clip_depth - 4, 4])
            cube([3, 5, 8]);
    }

    // Mounting holes to enclosure
    for (x = [10, enclosure_width - 10]) {
        translate([x, clip_depth/2, 0])
            difference() {
                cylinder(h=5, d=8);
                translate([0, 0, -1])
                    cylinder(h=7, d=3.2);
            }
    }
}

// Base
enclosure_base();

// Lid (offset for preview)
translate([0, 0, enclosure_height + 10])
    enclosure_lid();

// DIN rail clip (offset for preview)
translate([0, enclosure_depth + 20, 0])
    din_rail_clip();

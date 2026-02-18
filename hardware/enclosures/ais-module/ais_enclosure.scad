/*
 * OpenHelm AIS Transponder Enclosure
 * IP67 rated housing for AIS module
 *
 * Print Settings:
 *   Material: ASA (required for UV/weather)
 *   Layer Height: 0.2mm
 *   Infill: 25%
 *   Walls: 4 (water resistance)
 *   Top/Bottom Layers: 5
 *   Supports: Yes (for connector cutouts)
 *   Bed Temp: 100°C
 *   Nozzle: 250-260°C
 *
 * Post-Processing:
 *   - Vapor smooth for water seal
 *   - Install PG7/PG9 cable glands
 *   - Use silicone O-ring gasket
 *   - Stainless steel M3 hardware
 *
 * Antenna Connectors:
 *   - 2x SMA for VHF TX/RX
 *   - 1x SMA for GPS
 */

// Module dimensions
pcb_width = 100;
pcb_depth = 70;
pcb_height = 25;

// Enclosure
wall = 4;
clearance = 2;
gasket_groove = 2;

enclosure_width = pcb_width + 2*wall + 2*clearance;
enclosure_depth = pcb_depth + 2*wall + 2*clearance;
enclosure_height = pcb_height + wall + 10;

// Mounting flange
flange_width = 15;

// SMA connector dimensions
sma_diameter = 6.5;
sma_flat = 8;

$fn = 48;

module rounded_rect(w, d, h, r) {
    hull() {
        for (x = [r, w-r]) {
            for (y = [r, d-r]) {
                translate([x, y, 0])
                    cylinder(h=h, r=r);
            }
        }
    }
}

module sma_cutout() {
    // SMA connector hole with flat edges
    hull() {
        cylinder(h=wall+2, d=sma_diameter);
        translate([0, 0, wall])
            cylinder(h=2, d=sma_flat);
    }
}

module enclosure_body() {
    difference() {
        union() {
            // Main body
            rounded_rect(enclosure_width, enclosure_depth, enclosure_height, 5);

            // Mounting flanges
            for (x = [-flange_width, enclosure_width]) {
                translate([x, 10, 0])
                    rounded_rect(flange_width, enclosure_depth - 20, wall, 3);
            }
        }

        // Inner cavity
        translate([wall, wall, wall])
            rounded_rect(enclosure_width - 2*wall,
                        enclosure_depth - 2*wall,
                        enclosure_height,
                        3);

        // Gasket groove for lid
        translate([wall/2, wall/2, enclosure_height - gasket_groove])
            difference() {
                rounded_rect(enclosure_width - wall,
                            enclosure_depth - wall,
                            gasket_groove + 1,
                            4);
                translate([gasket_groove, gasket_groove, -1])
                    rounded_rect(enclosure_width - wall - 2*gasket_groove,
                                enclosure_depth - wall - 2*gasket_groove,
                                gasket_groove + 3,
                                3);
            }

        // SMA connectors (back panel)
        for (i = [0:2]) {
            translate([20 + i*25, -1, enclosure_height/2 + 5])
                rotate([-90, 0, 0])
                    sma_cutout();
        }

        // NMEA/Power cable gland (PG9 = 15.5mm)
        translate([enclosure_width - 25, enclosure_depth + 1, enclosure_height/2])
            rotate([90, 0, 0])
                cylinder(h=wall+2, d=15.5);

        // USB programming port
        translate([enclosure_width + 1, enclosure_depth/2, enclosure_height/2 + 5])
            rotate([0, -90, 0])
                cube([8, 12, wall+2]);

        // Mounting holes in flanges
        for (x = [-flange_width/2, enclosure_width + flange_width/2]) {
            for (y = [20, enclosure_depth - 20]) {
                translate([x, y, -1])
                    cylinder(h=wall+2, d=5);  // M5 clearance
            }
        }

        // Heatsink ventilation (internal baffled)
        for (i = [0:5]) {
            translate([15 + i*12, wall - 1, enclosure_height - 8])
                rotate([-90, 0, 0])
                    hull() {
                        cylinder(h=3, r=2);
                        translate([0, 0, 0])
                            cylinder(h=3, r=2);
                    }
        }
    }

    // PCB mounting standoffs
    standoff_positions = [
        [wall + clearance + 5, wall + clearance + 5],
        [wall + clearance + pcb_width - 5, wall + clearance + 5],
        [wall + clearance + 5, wall + clearance + pcb_depth - 5],
        [wall + clearance + pcb_width - 5, wall + clearance + pcb_depth - 5]
    ];

    for (pos = standoff_positions) {
        translate([pos[0], pos[1], wall])
            difference() {
                cylinder(h=5, d=8);
                translate([0, 0, -1])
                    cylinder(h=7, d=3);  // M3 tap
            }
    }

    // Lid screw bosses
    corner_inset = 8;
    for (x = [corner_inset, enclosure_width - corner_inset]) {
        for (y = [corner_inset, enclosure_depth - corner_inset]) {
            translate([x, y, enclosure_height - 12])
                difference() {
                    cylinder(h=12, d=8);
                    translate([0, 0, 4])
                        cylinder(h=9, d=3);  // M3 tap
                }
        }
    }
}

module enclosure_lid() {
    lid_thickness = 3;

    difference() {
        union() {
            // Main lid
            rounded_rect(enclosure_width, enclosure_depth, lid_thickness, 5);

            // Gasket lip
            translate([wall/2 + gasket_groove/2 + 0.2,
                      wall/2 + gasket_groove/2 + 0.2,
                      -gasket_groove + 0.5])
                rounded_rect(enclosure_width - wall - gasket_groove - 0.4,
                            enclosure_depth - wall - gasket_groove - 0.4,
                            gasket_groove,
                            3);
        }

        // Screw holes
        corner_inset = 8;
        for (x = [corner_inset, enclosure_width - corner_inset]) {
            for (y = [corner_inset, enclosure_depth - corner_inset]) {
                translate([x, y, -gasket_groove - 1]) {
                    cylinder(h=lid_thickness + gasket_groove + 2, d=3.4);  // M3 clearance
                    translate([0, 0, gasket_groove + lid_thickness - 1.5])
                        cylinder(h=2, d1=3.4, d2=6.5);  // Countersink
                }
            }
        }

        // Status LED windows
        translate([enclosure_width - 15, 15, -1])
            cylinder(h=lid_thickness + 2, d=4);
        translate([enclosure_width - 15, 22, -1])
            cylinder(h=lid_thickness + 2, d=4);
        translate([enclosure_width - 15, 29, -1])
            cylinder(h=lid_thickness + 2, d=4);

        // Label recess
        translate([15, enclosure_depth - 35, lid_thickness - 0.5])
            rounded_rect(50, 20, 1, 2);
    }
}

// Main body
enclosure_body();

// Lid (offset for preview)
translate([0, 0, enclosure_height + 15])
    enclosure_lid();

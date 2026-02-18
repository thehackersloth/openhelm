/*
 * OpenHelm Cluster Box Enclosure
 * 4-node Raspberry Pi CM4 cluster with HATs
 *
 * Print Settings:
 *   Material: PETG or ASA (marine environment)
 *   Layer Height: 0.2mm
 *   Infill: 20-30%
 *   Walls: 3
 *   Top/Bottom Layers: 4
 *   Supports: Yes (for lid lip)
 *   Bed Temp: 80°C (PETG), 100°C (ASA)
 *   Nozzle: 240°C (PETG), 250°C (ASA)
 *
 * Post-Processing:
 *   - Install brass heat-set inserts for screws
 *   - Apply marine-grade sealant on seams
 *   - Add cable glands (PG7/PG9) to cable ports
 */

// Main dimensions (mm)
box_width = 200;
box_depth = 150;
box_height = 80;
wall_thickness = 3;
corner_radius = 5;

// Pi stack dimensions
pi_width = 85;
pi_depth = 56;
pi_spacing = 20;  // Vertical spacing between boards
num_boards = 4;

// Ventilation
vent_width = 40;
vent_height = 5;
vent_spacing = 10;
num_vents = 5;

// Mounting
mount_hole_diameter = 4;
mount_standoff_height = 8;
mount_standoff_diameter = 8;

// Cable ports
cable_port_diameter = 20;  // For PG13.5 gland

module rounded_box(w, d, h, r) {
    hull() {
        for (x = [r, w-r]) {
            for (y = [r, d-r]) {
                translate([x, y, 0])
                    cylinder(h=h, r=r, $fn=32);
            }
        }
    }
}

module enclosure_base() {
    difference() {
        // Outer shell
        rounded_box(box_width, box_depth, box_height, corner_radius);

        // Inner cavity
        translate([wall_thickness, wall_thickness, wall_thickness])
            rounded_box(box_width - 2*wall_thickness,
                       box_depth - 2*wall_thickness,
                       box_height,
                       corner_radius - wall_thickness);

        // Side ventilation slots
        for (i = [0:num_vents-1]) {
            // Left side
            translate([-1, box_depth/2 - (num_vents*vent_spacing)/2 + i*vent_spacing, box_height/2])
                rotate([0, 90, 0])
                    hull() {
                        cylinder(h=wall_thickness+2, r=vent_height/2, $fn=16);
                        translate([0, vent_width, 0])
                            cylinder(h=wall_thickness+2, r=vent_height/2, $fn=16);
                    }

            // Right side
            translate([box_width-wall_thickness-1, box_depth/2 - (num_vents*vent_spacing)/2 + i*vent_spacing, box_height/2])
                rotate([0, 90, 0])
                    hull() {
                        cylinder(h=wall_thickness+2, r=vent_height/2, $fn=16);
                        translate([0, vent_width, 0])
                            cylinder(h=wall_thickness+2, r=vent_height/2, $fn=16);
                    }
        }

        // Cable ports (front and back)
        translate([box_width/4, -1, box_height/2])
            rotate([-90, 0, 0])
                cylinder(h=wall_thickness+2, d=cable_port_diameter, $fn=32);

        translate([3*box_width/4, -1, box_height/2])
            rotate([-90, 0, 0])
                cylinder(h=wall_thickness+2, d=cable_port_diameter, $fn=32);

        translate([box_width/2, box_depth-wall_thickness-1, box_height/2])
            rotate([-90, 0, 0])
                cylinder(h=wall_thickness+2, d=cable_port_diameter, $fn=32);
    }

    // Pi mounting standoffs
    pi_origin_x = (box_width - pi_width) / 2;
    pi_origin_y = (box_depth - pi_depth) / 2;

    for (x = [3.5, pi_width - 3.5]) {
        for (y = [3.5, pi_depth - 3.5]) {
            translate([pi_origin_x + x, pi_origin_y + y, wall_thickness])
                difference() {
                    cylinder(h=mount_standoff_height, d=mount_standoff_diameter, $fn=24);
                    translate([0, 0, -1])
                        cylinder(h=mount_standoff_height+2, d=2.5, $fn=16);  // M2.5 hole
                }
        }
    }

    // Lid mounting bosses
    boss_inset = 10;
    for (x = [boss_inset, box_width - boss_inset]) {
        for (y = [boss_inset, box_depth - boss_inset]) {
            translate([x, y, box_height - 8])
                difference() {
                    cylinder(h=8, d=10, $fn=24);
                    translate([0, 0, 2])
                        cylinder(h=7, d=4, $fn=16);  // Heat-set insert hole
                }
        }
    }
}

module enclosure_lid() {
    lip_height = 5;
    lip_thickness = 2;

    difference() {
        union() {
            // Main lid
            rounded_box(box_width, box_depth, wall_thickness, corner_radius);

            // Inner lip
            translate([wall_thickness + 0.3, wall_thickness + 0.3, -lip_height])
                difference() {
                    rounded_box(box_width - 2*wall_thickness - 0.6,
                               box_depth - 2*wall_thickness - 0.6,
                               lip_height,
                               corner_radius - wall_thickness);
                    translate([lip_thickness, lip_thickness, -1])
                        rounded_box(box_width - 2*wall_thickness - 2*lip_thickness - 0.6,
                                   box_depth - 2*wall_thickness - 2*lip_thickness - 0.6,
                                   lip_height + 2,
                                   corner_radius - wall_thickness - lip_thickness);
                }
        }

        // Screw holes
        boss_inset = 10;
        for (x = [boss_inset, box_width - boss_inset]) {
            for (y = [boss_inset, box_depth - boss_inset]) {
                translate([x, y, -lip_height - 1]) {
                    cylinder(h=lip_height + wall_thickness + 2, d=4.2, $fn=16);  // M4 clearance
                    translate([0, 0, lip_height + wall_thickness - 2])
                        cylinder(h=3, d=8, $fn=24);  // Countersink
                }
            }
        }

        // Top ventilation (optional)
        for (i = [0:4]) {
            translate([box_width/2 - 30 + i*15, box_depth/2, -1])
                hull() {
                    cylinder(h=wall_thickness+2, r=3, $fn=16);
                    translate([0, 40, 0])
                        cylinder(h=wall_thickness+2, r=3, $fn=16);
                }
        }
    }
}

// Render base
enclosure_base();

// Render lid (positioned above for preview)
translate([0, 0, box_height + 20])
    enclosure_lid();

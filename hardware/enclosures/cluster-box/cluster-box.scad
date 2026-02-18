/*
 * OpenHelm Cluster Box Enclosure
 * 3D Printable IP65-rated enclosure for Raspberry Pi cluster
 *
 * Fits: 4x Raspberry Pi 5 with HATs, Gigabit switch, power distribution
 *
 * Print settings:
 * - Material: PETG or ASA (UV resistant for deck mounting)
 * - Layer height: 0.2mm
 * - Infill: 20-30%
 * - Walls: 3 perimeters minimum
 * - Support: Yes (for lid clips and standoffs)
 *
 * Assembly:
 * - Print base and lid separately
 * - Install brass inserts for screws
 * - Add silicone gasket to lid groove
 * - Use M3 stainless screws (marine grade)
 */

// All dimensions in mm

// Enclosure dimensions
box_width = 300;
box_depth = 200;
box_height = 120;
wall_thickness = 3;
corner_radius = 8;

// Lid parameters
lid_height = 25;
lid_lip = 5;
gasket_groove_width = 3;
gasket_groove_depth = 2;

// Pi mounting
pi_width = 85;
pi_depth = 56;
pi_hole_spacing_x = 58;
pi_hole_spacing_y = 49;
standoff_height = 11;
standoff_dia = 6;
standoff_hole = 2.5;  // M2.5

// Ventilation
vent_slot_width = 3;
vent_slot_length = 40;
vent_spacing = 6;
num_vents = 8;

// Cable gland holes
gland_dia = 20;  // PG13.5
gland_positions = [
    [60, -box_depth/2],   // NMEA 0183 #1
    [90, -box_depth/2],   // NMEA 0183 #2
    [120, -box_depth/2],  // NMEA 2000
    [-60, -box_depth/2],  // Power input
    [-90, -box_depth/2],  // Ethernet run
];

// Panel mount holes
usb_hole_width = 12;
usb_hole_height = 6;
usb_positions = [
    [-box_width/2, 30],   // USB-C #1
    [-box_width/2, 50],   // USB-C #2
    [-box_width/2, 70],   // USB-C #3
    [-box_width/2, 90],   // USB-C #4
];

ethernet_hole_dia = 24;  // Panel mount RJ45
ethernet_positions = [
    [box_width/2, 25],
    [box_width/2, 55],
    [box_width/2, 85],
];

// SMA antenna holes
sma_hole_dia = 6.5;
sma_positions = [
    [-100, box_depth/2],  // GPS
    [-70, box_depth/2],   // VHF/AIS
    [-40, box_depth/2],   // WiFi #1
    [-10, box_depth/2],   // WiFi #2
];

// Modules

module rounded_box(w, d, h, r) {
    hull() {
        for (x = [-w/2+r, w/2-r]) {
            for (y = [-d/2+r, d/2-r]) {
                translate([x, y, 0])
                    cylinder(r=r, h=h, $fn=32);
            }
        }
    }
}

module pi_standoffs(x_offset, y_offset) {
    translate([x_offset, y_offset, wall_thickness]) {
        for (x = [-pi_hole_spacing_x/2, pi_hole_spacing_x/2]) {
            for (y = [-pi_hole_spacing_y/2, pi_hole_spacing_y/2]) {
                translate([x, y, 0])
                    difference() {
                        cylinder(d=standoff_dia, h=standoff_height, $fn=16);
                        cylinder(d=standoff_hole, h=standoff_height+1, $fn=16);
                    }
            }
        }
    }
}

module vent_slots() {
    for (i = [0:num_vents-1]) {
        translate([-box_width/2 + 30 + i * vent_spacing, box_depth/2 - wall_thickness/2, box_height - lid_height - 10])
            rotate([90, 0, 0])
                hull() {
                    cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                    translate([0, vent_slot_length, 0])
                        cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                }
    }
    // Matching vents on opposite side
    for (i = [0:num_vents-1]) {
        translate([-box_width/2 + 30 + i * vent_spacing, -box_depth/2 + wall_thickness/2, 15])
            rotate([90, 0, 0])
                hull() {
                    cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                    translate([0, vent_slot_length, 0])
                        cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                }
    }
}

module cable_glands() {
    for (pos = gland_positions) {
        translate([pos[0], pos[1], box_height/2])
            rotate([90, 0, 0])
                cylinder(d=gland_dia, h=wall_thickness+1, $fn=32);
    }
}

module usb_holes() {
    for (pos = usb_positions) {
        translate([pos[0], 0, pos[1]])
            rotate([0, 90, 0])
                hull() {
                    translate([0, -usb_hole_width/2 + usb_hole_height/2, 0])
                        cylinder(d=usb_hole_height, h=wall_thickness+1, $fn=16);
                    translate([0, usb_hole_width/2 - usb_hole_height/2, 0])
                        cylinder(d=usb_hole_height, h=wall_thickness+1, $fn=16);
                }
    }
}

module ethernet_holes() {
    for (pos = ethernet_positions) {
        translate([pos[0], 0, pos[1]])
            rotate([0, 90, 0])
                cylinder(d=ethernet_hole_dia, h=wall_thickness+1, $fn=32);
    }
}

module sma_holes() {
    for (pos = sma_positions) {
        translate([pos[0], pos[1], box_height - lid_height - 15])
            rotate([90, 0, 0])
                cylinder(d=sma_hole_dia, h=wall_thickness+1, $fn=16);
    }
}

// Main box base
module box_base() {
    difference() {
        // Outer shell
        rounded_box(box_width, box_depth, box_height - lid_height, corner_radius);

        // Inner cavity
        translate([0, 0, wall_thickness])
            rounded_box(box_width - wall_thickness*2, box_depth - wall_thickness*2,
                       box_height - lid_height, corner_radius - wall_thickness);

        // Lid lip cutout
        translate([0, 0, box_height - lid_height - lid_lip])
            difference() {
                rounded_box(box_width - wall_thickness, box_depth - wall_thickness,
                           lid_lip + 1, corner_radius - wall_thickness/2);
                rounded_box(box_width - wall_thickness*2 - 2, box_depth - wall_thickness*2 - 2,
                           lid_lip + 2, corner_radius - wall_thickness - 1);
            }

        // Cutouts for connectors
        cable_glands();
        usb_holes();
        ethernet_holes();
        sma_holes();
        vent_slots();
    }

    // Pi mounting standoffs
    // nav-pi position
    pi_standoffs(-box_width/4 + 20, box_depth/4 - 10);
    // ai-pi position
    pi_standoffs(box_width/4 - 20, box_depth/4 - 10);
    // storage-pi position
    pi_standoffs(-box_width/4 + 20, -box_depth/4 + 10);
    // network-pi position
    pi_standoffs(box_width/4 - 20, -box_depth/4 + 10);

    // Switch mounting area (center)
    translate([0, 0, wall_thickness]) {
        // Simple platform for switch
        difference() {
            cube([70, 30, 5], center=true);
            // Mounting holes
            for (x = [-25, 25]) {
                for (y = [-10, 10]) {
                    translate([x, y, 0])
                        cylinder(d=3, h=10, center=true, $fn=16);
                }
            }
        }
    }

    // DIN rail mounting tabs (external)
    for (y = [-box_depth/3, box_depth/3]) {
        translate([0, y, 0])
            difference() {
                translate([0, 0, wall_thickness/2])
                    cube([35, 10, wall_thickness], center=true);
                cylinder(d=4, h=wall_thickness*2, center=true, $fn=16);
            }
    }
}

// Lid
module box_lid() {
    difference() {
        union() {
            // Main lid
            rounded_box(box_width, box_depth, lid_height, corner_radius);

            // Inner lip (fits inside base)
            translate([0, 0, -lid_lip + 0.5])
                difference() {
                    rounded_box(box_width - wall_thickness - 0.5, box_depth - wall_thickness - 0.5,
                               lid_lip, corner_radius - wall_thickness/2 - 0.25);
                    rounded_box(box_width - wall_thickness*2 - 2.5, box_depth - wall_thickness*2 - 2.5,
                               lid_lip + 1, corner_radius - wall_thickness - 1.25);
                }
        }

        // Inner cavity (for electronics clearance)
        translate([0, 0, -lid_lip - 5])
            rounded_box(box_width - wall_thickness*4, box_depth - wall_thickness*4,
                       lid_lip + lid_height - wall_thickness + 5, corner_radius - wall_thickness*2);

        // Gasket groove on lip
        translate([0, 0, -lid_lip + 0.5])
            difference() {
                rounded_box(box_width - wall_thickness - 0.5 + gasket_groove_depth*2,
                           box_depth - wall_thickness - 0.5 + gasket_groove_depth*2,
                           gasket_groove_width, corner_radius - wall_thickness/2 + gasket_groove_depth);
                rounded_box(box_width - wall_thickness*2 - 2.5 - gasket_groove_depth*2,
                           box_depth - wall_thickness*2 - 2.5 - gasket_groove_depth*2,
                           gasket_groove_width + 1, corner_radius - wall_thickness - gasket_groove_depth);
            }

        // Screw holes for lid (countersunk)
        for (x = [-box_width/2 + 15, box_width/2 - 15]) {
            for (y = [-box_depth/2 + 15, 0, box_depth/2 - 15]) {
                translate([x, y, lid_height/2]) {
                    cylinder(d=3.2, h=lid_height, center=true, $fn=16);
                    translate([0, 0, lid_height/2 - 3])
                        cylinder(d1=3.2, d2=6, h=3, $fn=16);
                }
            }
        }

        // Ventilation on top (filtered in practice)
        for (x = [-box_width/4, box_width/4]) {
            for (i = [0:5]) {
                translate([x + i * 8 - 20, 0, lid_height - wall_thickness/2])
                    hull() {
                        cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                        translate([0, 30, 0])
                            cylinder(d=vent_slot_width, h=wall_thickness+1, $fn=16);
                    }
            }
        }
    }
}

// Fan mount (40mm)
module fan_mount() {
    fan_size = 40;
    fan_holes = 32;  // Hole spacing
    fan_screw = 3.5; // #4-40 or M3

    difference() {
        union() {
            // Mounting plate
            cube([fan_size + 10, fan_size + 10, 3], center=true);
            // Standoffs to wall
            for (x = [-fan_size/2, fan_size/2]) {
                translate([x, 0, 1.5])
                    cube([3, fan_size + 10, 15], center=true);
            }
        }
        // Fan opening
        cylinder(d=38, h=5, center=true, $fn=64);
        // Screw holes
        for (x = [-fan_holes/2, fan_holes/2]) {
            for (y = [-fan_holes/2, fan_holes/2]) {
                translate([x, y, 0])
                    cylinder(d=fan_screw, h=5, center=true, $fn=16);
            }
        }
    }
}

// Render parts
// Uncomment the part you want to export

// Full assembly preview
color("DarkSlateGray") box_base();
translate([0, 0, box_height - lid_height + 5])
    color("SlateGray") box_lid();

// Individual parts for printing:
// box_base();
// translate([0, 0, lid_height]) rotate([180, 0, 0]) box_lid();
// fan_mount();

/*
 * Post-Processing:
 *
 * 1. Install M3 brass heat-set inserts in lid screw holes (base side)
 * 2. Install PG13.5 cable glands in all cable holes
 * 3. Install panel mount USB-C and Ethernet connectors
 * 4. Install SMA bulkhead connectors for antennas
 * 5. Cut silicone gasket cord to fit lid groove
 * 6. Apply conformal coat to all electronics before installation
 * 7. Use 40mm IP68 fans with filtered intake
 *
 * Materials:
 * - 6x M3x12 stainless screws (lid)
 * - 16x M2.5x6 stainless screws (Pi mounting)
 * - 5x PG13.5 cable glands (Bud Industries)
 * - 4x USB-C panel mount (Adafruit 4218)
 * - 3x RJ45 panel mount (Amphenol)
 * - 4x SMA bulkhead (TE Connectivity)
 * - 1m silicone gasket cord 3mm (Amazon)
 * - 2x 40mm IP68 fans (Delta AFB0412)
 */

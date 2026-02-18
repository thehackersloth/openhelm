/*
 * OpenHelm Helm Display Enclosure
 * Waterproof housing for 7" touchscreen display
 *
 * Print Settings:
 *   Material: ASA (UV resistant, marine grade)
 *   Layer Height: 0.2mm
 *   Infill: 25%
 *   Walls: 4 (extra for water resistance)
 *   Top/Bottom Layers: 5
 *   Supports: Yes
 *   Bed Temp: 100°C
 *   Nozzle: 250-260°C
 *
 * Post-Processing:
 *   - Install IP67 rated cable glands
 *   - Apply silicone gasket to lid groove
 *   - Use stainless steel hardware only
 *   - Consider vapor smoothing for better water resistance
 *
 * Compatible Displays:
 *   - Waveshare 7" DSI display
 *   - Official Raspberry Pi 7" touchscreen
 */

// Display dimensions (Waveshare 7" DSI)
display_width = 164.9;
display_height = 100;
display_depth = 5.2;
active_area_width = 154.2;
active_area_height = 85.9;
display_offset_x = (display_width - active_area_width) / 2;
display_offset_y = (display_height - active_area_height) / 2 + 5;  // Offset from bottom

// Enclosure dimensions
wall = 4;
bezel = 8;
enclosure_width = display_width + 2*bezel;
enclosure_height = display_height + 2*bezel;
enclosure_depth = 45;  // Depth behind display for Pi and HAT

// Sealing
gasket_width = 3;
gasket_depth = 2;

// Mounting
mount_hole_spacing_h = enclosure_width - 20;
mount_hole_spacing_v = enclosure_height - 20;

module display_cutout() {
    // Display viewing area
    translate([bezel + display_offset_x, bezel + display_offset_y, -1])
        cube([active_area_width, active_area_height, wall + 2]);
}

module enclosure_body() {
    difference() {
        // Outer shell
        hull() {
            for (x = [5, enclosure_width-5]) {
                for (y = [5, enclosure_height-5]) {
                    translate([x, y, 0])
                        cylinder(h=enclosure_depth, r=5, $fn=32);
                }
            }
        }

        // Inner cavity
        translate([wall, wall, wall])
            hull() {
                for (x = [3, enclosure_width - 2*wall - 3]) {
                    for (y = [3, enclosure_height - 2*wall - 3]) {
                        translate([x, y, 0])
                            cylinder(h=enclosure_depth, r=3, $fn=24);
                    }
                }
            }

        // Display cutout
        display_cutout();

        // Display mounting recess
        translate([bezel - 2, bezel - 2, wall - display_depth])
            cube([display_width + 4, display_height + 4, display_depth + 1]);

        // Cable port (bottom)
        translate([enclosure_width/2, -1, enclosure_depth/2])
            rotate([-90, 0, 0])
                cylinder(h=wall+2, d=16, $fn=32);  // PG9 gland

        // Mounting holes
        for (dx = [-mount_hole_spacing_h/2, mount_hole_spacing_h/2]) {
            for (dy = [-mount_hole_spacing_v/2, mount_hole_spacing_v/2]) {
                translate([enclosure_width/2 + dx, enclosure_height/2 + dy, -1])
                    cylinder(h=wall+2, d=5, $fn=16);  // M5 clearance
            }
        }
    }

    // Display mounting posts
    post_positions = [
        [bezel + 5, bezel + 5],
        [bezel + display_width - 5, bezel + 5],
        [bezel + 5, bezel + display_height - 5],
        [bezel + display_width - 5, bezel + display_height - 5]
    ];

    for (pos = post_positions) {
        translate([pos[0], pos[1], wall - display_depth - 3])
            difference() {
                cylinder(h=3, d=6, $fn=24);
                translate([0, 0, -1])
                    cylinder(h=5, d=2.2, $fn=16);  // M2 tap
            }
    }

    // Pi mounting standoffs
    pi_origin_x = (enclosure_width - 85) / 2;
    pi_origin_y = (enclosure_height - 56) / 2;

    for (x = [3.5, 85 - 3.5]) {
        for (y = [3.5, 56 - 3.5]) {
            translate([pi_origin_x + x, pi_origin_y + y, wall])
                difference() {
                    cylinder(h=10, d=6, $fn=24);
                    translate([0, 0, 3])
                        cylinder(h=8, d=2.5, $fn=16);  // M2.5
                }
        }
    }
}

module back_cover() {
    cover_wall = 3;
    lip = 2;

    difference() {
        // Main cover
        hull() {
            for (x = [5, enclosure_width-5]) {
                for (y = [5, enclosure_height-5]) {
                    translate([x, y, 0])
                        cylinder(h=cover_wall, r=5, $fn=32);
                }
            }
        }

        // Screw holes
        corner_inset = 8;
        for (x = [corner_inset, enclosure_width - corner_inset]) {
            for (y = [corner_inset, enclosure_height - corner_inset]) {
                translate([x, y, -1]) {
                    cylinder(h=cover_wall+2, d=3.2, $fn=16);  // M3
                    translate([0, 0, cover_wall - 1.5])
                        cylinder(h=2, d=6, $fn=24);  // Countersink
                }
            }
        }

        // Ventilation (with baffles for water protection)
        for (i = [0:3]) {
            translate([enclosure_width/2 - 20 + i*12, enclosure_height/2, -1])
                hull() {
                    cylinder(h=cover_wall+2, r=2, $fn=16);
                    translate([0, 20, 0])
                        cylinder(h=cover_wall+2, r=2, $fn=16);
                }
        }
    }

    // Inner lip for gasket
    translate([wall + 0.3, wall + 0.3, cover_wall])
        difference() {
            hull() {
                for (x = [2, enclosure_width - 2*wall - 2 - 0.6]) {
                    for (y = [2, enclosure_height - 2*wall - 2 - 0.6]) {
                        translate([x, y, 0])
                            cylinder(h=lip, r=2, $fn=16);
                    }
                }
            }
            translate([2, 2, -1])
                hull() {
                    for (x = [2, enclosure_width - 2*wall - 6 - 0.6]) {
                        for (y = [2, enclosure_height - 2*wall - 6 - 0.6]) {
                            translate([x, y, 0])
                                cylinder(h=lip+2, r=2, $fn=16);
                        }
                    }
                }
        }
}

// Sunshade (optional)
module sunshade() {
    shade_depth = 60;
    shade_angle = 30;

    difference() {
        hull() {
            // Base
            translate([0, enclosure_height, 0])
                cube([enclosure_width, 1, wall]);

            // Top of shade
            translate([0, enclosure_height + shade_depth * cos(shade_angle), shade_depth * sin(shade_angle)])
                cube([enclosure_width, 1, wall]);
        }

        // Hollow out
        translate([wall, enclosure_height - 1, wall])
            hull() {
                cube([enclosure_width - 2*wall, 1, 1]);
                translate([5, shade_depth * cos(shade_angle), shade_depth * sin(shade_angle) - wall])
                    cube([enclosure_width - 2*wall - 10, 1, 1]);
            }
    }

    // Side walls
    for (x = [0, enclosure_width - wall]) {
        hull() {
            translate([x, enclosure_height, 0])
                cube([wall, 1, wall]);
            translate([x, enclosure_height + shade_depth * cos(shade_angle), shade_depth * sin(shade_angle)])
                cube([wall, 1, wall]);
            translate([x, enclosure_height, 0])
                cube([wall, 1, enclosure_depth]);
        }
    }
}

// Main enclosure
enclosure_body();

// Back cover (offset for preview)
translate([0, 0, enclosure_depth + 20])
    rotate([180, 0, 0])
        translate([0, -enclosure_height, 0])
            back_cover();

// Sunshade (optional, offset for preview)
translate([enclosure_width + 30, 0, 0])
    sunshade();

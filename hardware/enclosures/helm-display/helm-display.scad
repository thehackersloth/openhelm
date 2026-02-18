/*
 * OpenHelm Helm Display Enclosure
 * Waterproof mount for 7" display at helm station
 *
 * Fits: Waveshare 7" 1024x600 HDMI display
 * Features: IP67 rated, anti-glare hood, RAM ball mount
 *
 * Print settings:
 * - Material: ASA (UV resistant, mandatory for cockpit)
 * - Layer height: 0.2mm
 * - Infill: 30%
 * - Walls: 4 perimeters (strength)
 * - Color: Black (reduces glare)
 */

// Display dimensions (Waveshare 7" HDMI)
display_width = 165;
display_height = 100;
display_depth = 12;
active_width = 154;
active_height = 86;
display_offset_x = 5.5;
display_offset_y = 7;

// Enclosure parameters
wall = 4;
bezel = 8;
back_depth = 25;
hood_depth = 40;
hood_angle = 30;

// Gasket
gasket_width = 3;
gasket_depth = 2;

// RAM mount ball
ram_ball_dia = 25.4;  // 1" ball
ram_stud_dia = 8;
ram_stud_length = 12;

// Button cutouts (for capacitive buttons through bezel)
button_dia = 15;
button_spacing = 30;
num_buttons = 4;

// Cable exit
cable_slot_width = 12;
cable_slot_height = 8;

module display_frame() {
    difference() {
        union() {
            // Main bezel frame
            cube([display_width + bezel*2, display_height + bezel*2, wall + display_depth + 2], center=true);

            // Back enclosure
            translate([0, 0, -(display_depth + back_depth)/2])
                cube([display_width + wall*2, display_height + wall*2, back_depth], center=true);
        }

        // Display window (active area)
        translate([display_offset_x, display_offset_y, wall])
            cube([active_width, active_height, wall*2], center=true);

        // Display pocket (for panel)
        translate([0, 0, wall/2])
            cube([display_width + 0.5, display_height + 0.5, display_depth + 3], center=true);

        // Back cavity
        translate([0, 0, -(display_depth + back_depth)/2 + wall])
            cube([display_width - wall*2, display_height - wall*2, back_depth], center=true);

        // Gasket groove on front face
        translate([0, 0, (wall + display_depth)/2 + 0.5]) {
            difference() {
                cube([display_width + gasket_depth*2, display_height + gasket_depth*2, gasket_width], center=true);
                cube([display_width - gasket_depth*2, display_height - gasket_depth*2, gasket_width + 1], center=true);
            }
        }

        // Cable exit slot
        translate([0, -(display_height/2 + wall + bezel/2), -(display_depth + back_depth)/2])
            cube([cable_slot_width, bezel + wall*2, cable_slot_height], center=true);

        // Button cutouts
        for (i = [0:num_buttons-1]) {
            translate([display_width/2 - 20, (i - 1.5) * button_spacing, (wall + display_depth)/2])
                cylinder(d=button_dia, h=wall*2, center=true, $fn=32);
        }
    }
}

module sun_hood() {
    hood_front = hood_depth * tan(hood_angle * PI/180);

    difference() {
        // Hood shell
        hull() {
            // Base attaches to frame
            translate([0, 0, 0])
                cube([display_width + bezel*2, display_height + bezel*2, 2], center=true);

            // Top overhang
            translate([0, display_height/2 + bezel + hood_front/2, hood_depth/2])
                cube([display_width + bezel*4, hood_front, hood_depth], center=true);

            // Side overhangs
            translate([display_width/2 + bezel + hood_front/2, 0, hood_depth/2])
                cube([hood_front, display_height + bezel*2, hood_depth], center=true);
            translate([-(display_width/2 + bezel + hood_front/2), 0, hood_depth/2])
                cube([hood_front, display_height + bezel*2, hood_depth], center=true);
        }

        // Inner cutout (matches frame bezel)
        hull() {
            translate([0, 0, 1])
                cube([display_width + bezel*2 - wall*2, display_height + bezel*2 - wall*2, 2], center=true);

            translate([0, display_height/2 + bezel + hood_front/2 - wall, hood_depth/2])
                cube([display_width + bezel*4 - wall*2, hood_front, hood_depth + 1], center=true);

            translate([display_width/2 + bezel + hood_front/2 - wall, 0, hood_depth/2])
                cube([hood_front, display_height + bezel*2 - wall*2, hood_depth + 1], center=true);
            translate([-(display_width/2 + bezel + hood_front/2 - wall), 0, hood_depth/2])
                cube([hood_front, display_height + bezel*2 - wall*2, hood_depth + 1], center=true);
        }

        // Viewing window
        translate([0, 0, -1])
            cube([active_width + 10, active_height + 10, 4], center=true);
    }
}

module ram_mount_adapter() {
    // Ball stud for RAM mount
    difference() {
        union() {
            // Mounting plate
            cube([50, 40, 4], center=true);

            // Ball stud
            translate([0, 0, 2 + ram_stud_length/2])
                cylinder(d=ram_stud_dia, h=ram_stud_length, center=true, $fn=32);

            // Ball
            translate([0, 0, 2 + ram_stud_length + ram_ball_dia/2 - 2])
                sphere(d=ram_ball_dia, $fn=64);
        }

        // Mounting holes (match back of frame)
        for (x = [-18, 18]) {
            for (y = [-12, 12]) {
                translate([x, y, 0])
                    cylinder(d=4, h=10, center=true, $fn=16);
            }
        }
    }
}

module back_cover() {
    difference() {
        // Cover plate
        cube([display_width - wall*2 + 10, display_height - wall*2 + 10, wall], center=true);

        // RAM mount holes
        for (x = [-18, 18]) {
            for (y = [-12, 12]) {
                translate([x, y, 0])
                    cylinder(d=4, h=wall*2, center=true, $fn=16);
            }
        }

        // Ventilation (small holes for pressure equalization)
        for (x = [-30, 0, 30]) {
            translate([x, -35, 0])
                cylinder(d=3, h=wall*2, center=true, $fn=16);
        }
    }

    // Screw posts to frame
    for (x = [-(display_width/2 - wall - 5), display_width/2 - wall - 5]) {
        for (y = [-(display_height/2 - wall - 5), display_height/2 - wall - 5]) {
            translate([x, y, wall/2])
                difference() {
                    cylinder(d=10, h=back_depth - wall, $fn=16);
                    cylinder(d=3, h=back_depth - wall + 1, $fn=16);
                }
        }
    }
}

// Assembly preview
module assembly() {
    color("DarkSlateGray") display_frame();

    translate([0, 0, (wall + display_depth)/2 + 1])
        color("Gray", 0.5) sun_hood();

    translate([0, 0, -(display_depth + back_depth + 5)])
        color("DimGray") back_cover();

    translate([0, 0, -(display_depth + back_depth + 10 + ram_ball_dia/2)])
        color("Black") ram_mount_adapter();
}

// Render
assembly();

// For printing (uncomment one at a time):
// display_frame();
// sun_hood();
// back_cover();
// ram_mount_adapter();

/*
 * Assembly Instructions:
 *
 * 1. Install display in frame with silicone gasket
 * 2. Connect HDMI and USB cables before closing
 * 3. Attach back cover with M3x16 stainless screws
 * 4. Apply silicone sealant around cable exit
 * 5. Attach RAM mount adapter to back
 * 6. Mount with RAM arm to helm pedestal
 *
 * Optional:
 * - Polarizing filter over display window
 * - Capacitive buttons with waterproof overlays
 * - Brightness sensor in bezel
 *
 * Parts:
 * - M3x16 stainless screws x4
 * - 3mm silicone gasket cord
 * - RAM B-ball adapter
 * - PG7 cable gland for cable exit
 */

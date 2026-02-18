/*
 * OpenHelm Engine Panel Enclosure
 * Waterproof panel-mount display for engine bay or cockpit
 *
 * Features:
 * - 2.8" TFT display (ST7789 or ILI9341)
 * - 4 LED indicator lights
 * - Audible alarm buzzer
 * - Panel cutout: 100x80mm
 *
 * Print settings:
 * - Material: PETG (heat resistant for engine bay)
 * - Layer height: 0.2mm
 * - Infill: 25%
 */

// Display parameters (2.8" TFT)
display_width = 50;
display_height = 70;
active_width = 43;
active_height = 57;

// Panel dimensions
panel_width = 100;
panel_height = 80;
panel_depth = 35;
wall = 3;

// LED positions
led_dia = 5;
led_positions = [
    [-30, 28, "green"],   // Power/Running
    [-10, 28, "yellow"],  // Warning
    [10, 28, "red"],      // Alarm
    [30, 28, "blue"],     // Charging
];

// Buzzer
buzzer_dia = 12;
buzzer_pos = [35, -25];

// Mounting flanges
flange_width = 15;
flange_hole_dia = 4;

module led_bezel() {
    // Recessed LED holder
    difference() {
        cylinder(d=led_dia + 4, h=wall + 2, $fn=24);
        cylinder(d=led_dia + 0.5, h=wall + 3, $fn=24);
        translate([0, 0, wall])
            cylinder(d=led_dia + 2, h=3, $fn=24);
    }
}

module panel_front() {
    difference() {
        union() {
            // Main panel face
            cube([panel_width, panel_height, wall], center=true);

            // Mounting flanges
            for (x = [-panel_width/2 - flange_width/2, panel_width/2 + flange_width/2]) {
                translate([x, 0, 0])
                    difference() {
                        cube([flange_width, panel_height - 20, wall], center=true);
                        for (y = [-20, 20]) {
                            translate([0, y, 0])
                                cylinder(d=flange_hole_dia, h=wall + 1, center=true, $fn=16);
                        }
                    }
            }
        }

        // Display window
        translate([0, -5, 0])
            cube([active_width, active_height, wall + 1], center=true);

        // LED holes
        for (led = led_positions) {
            translate([led[0], led[1], 0])
                cylinder(d=led_dia + 1, h=wall + 1, center=true, $fn=24);
        }

        // Buzzer holes (sound grid)
        translate([buzzer_pos[0], buzzer_pos[1], 0]) {
            for (x = [-4, 0, 4]) {
                for (y = [-4, 0, 4]) {
                    translate([x, y, 0])
                        cylinder(d=2, h=wall + 1, center=true, $fn=12);
                }
            }
        }
    }

    // LED bezels
    for (led = led_positions) {
        translate([led[0], led[1], -wall/2])
            led_bezel();
    }
}

module panel_body() {
    difference() {
        // Outer shell
        cube([panel_width - 2, panel_height - 2, panel_depth], center=true);

        // Inner cavity
        translate([0, 0, wall])
            cube([panel_width - wall*2 - 2, panel_height - wall*2 - 2, panel_depth], center=true);

        // Display pocket
        translate([0, -5, -panel_depth/2 + wall])
            cube([display_width + 1, display_height + 1, 5], center=true);

        // Cable exit
        translate([0, -panel_height/2, 0])
            rotate([90, 0, 0])
                cylinder(d=15, h=wall*2, center=true, $fn=32);
    }

    // Display mounting posts
    for (x = [-display_width/2 - 2, display_width/2 + 2]) {
        for (y = [-(display_height/2 + 5) - 2, (display_height/2 + 5) - 2 - 10]) {
            translate([x, y, -panel_depth/2 + wall + 2])
                difference() {
                    cylinder(d=6, h=4, $fn=16);
                    cylinder(d=2, h=5, $fn=16);
                }
        }
    }

    // PCB mounting posts
    for (x = [-35, 35]) {
        for (y = [-25, 20]) {
            translate([x, y, -panel_depth/2 + wall + 2])
                difference() {
                    cylinder(d=6, h=15, $fn=16);
                    cylinder(d=2.5, h=16, $fn=16);
                }
        }
    }
}

module panel_back_cover() {
    difference() {
        cube([panel_width - wall - 2, panel_height - wall - 2, wall], center=true);

        // Vent holes
        for (x = [-25, 0, 25]) {
            for (y = [-15, 15]) {
                translate([x, y, 0])
                    cylinder(d=3, h=wall + 1, center=true, $fn=16);
            }
        }

        // Screw holes
        for (x = [-40, 40]) {
            for (y = [-30, 30]) {
                translate([x, y, 0])
                    cylinder(d=3, h=wall + 1, center=true, $fn=16);
            }
        }
    }
}

module gasket() {
    // Silicone gasket profile
    difference() {
        cube([panel_width + 4, panel_height + 4, 2], center=true);
        cube([panel_width - 6, panel_height - 6, 3], center=true);
    }
}

// Assembly preview
module assembly() {
    color("DarkOrange") translate([0, 0, panel_depth/2 + wall/2]) panel_front();
    color("DarkSlateGray") panel_body();
    color("Gray") translate([0, 0, -panel_depth/2 - wall/2 - 2]) panel_back_cover();

    // Gasket preview
    %translate([0, 0, panel_depth/2 + wall + 1])
        color("Red", 0.5) gasket();
}

// Render
assembly();

// For printing (uncomment one at a time):
// panel_front();
// panel_body();
// panel_back_cover();
// gasket();  // Use as template for cutting silicone sheet

/*
 * Electronics:
 *
 * - 2.8" SPI TFT (ILI9341 or ST7789)
 * - 4x 5mm LEDs with current limiting resistors
 * - Piezo buzzer 12mm
 * - ESP32 or small Pi Zero for standalone operation
 * - I2C connection to main engine monitor HAT
 *
 * Wiring (6-conductor cable):
 * - VCC (5V)
 * - GND
 * - SDA (I2C data)
 * - SCL (I2C clock)
 * - /INT (alarm interrupt)
 * - Shield (drain wire)
 *
 * Display shows:
 * - RPM (large, center)
 * - Coolant temp (bar graph)
 * - Oil pressure (bar graph)
 * - Voltage
 * - Engine hours
 * - Active alarms (flashing)
 */

/*
 * OpenHelm Wind Sensor (Windex) Enclosure
 * Ultrasonic anemometer housing for masthead mount
 *
 * Print Settings:
 *   Material: ASA (UV/weather resistant required)
 *   Layer Height: 0.15mm (smooth finish)
 *   Infill: 30%
 *   Walls: 4
 *   Top/Bottom Layers: 5
 *   Supports: Yes (for transducer arms)
 *   Bed Temp: 100°C
 *   Nozzle: 255°C
 *
 * Post-Processing:
 *   - Vapor smooth for water resistance
 *   - UV protective clear coat
 *   - Install stainless hardware only
 *   - Use marine-grade silicone on all joints
 *
 * Assembly Notes:
 *   - Transducer arms are separate prints
 *   - Use M3 stainless hardware
 *   - Seal cable entry with epoxy
 */

// Dimensions (mm)
body_diameter = 50;
body_height = 40;
dome_height = 20;
base_flange_diameter = 60;
base_flange_height = 8;

// Transducer arm specs
arm_length = 50;
arm_diameter = 8;
arm_angle = 30;  // Angle from horizontal
transducer_diameter = 16;
transducer_height = 15;

// Mount
mount_pole_diameter = 25;
mount_pole_height = 100;

$fn = 64;

module main_body() {
    difference() {
        union() {
            // Main cylinder
            cylinder(h=body_height, d=body_diameter);

            // Dome top
            translate([0, 0, body_height])
                scale([1, 1, dome_height/(body_diameter/2)])
                    sphere(d=body_diameter);

            // Base flange
            translate([0, 0, -base_flange_height])
                cylinder(h=base_flange_height, d=base_flange_diameter);
        }

        // Hollow interior
        translate([0, 0, 3])
            cylinder(h=body_height + dome_height, d=body_diameter - 6);

        // Cable hole
        translate([0, 0, -base_flange_height - 1])
            cylinder(h=base_flange_height + 4, d=12);

        // Mounting holes in flange
        for (i = [0:3]) {
            rotate([0, 0, i * 90 + 45])
                translate([base_flange_diameter/2 - 8, 0, -base_flange_height - 1])
                    cylinder(h=base_flange_height + 2, d=4);
        }

        // Transducer arm mounting holes
        for (i = [0:3]) {
            rotate([0, 0, i * 90 + 45])
                translate([body_diameter/2 - 3, 0, body_height/2])
                    rotate([0, 90, 0])
                        cylinder(h=10, d=4, $fn=24);
        }
    }
}

module transducer_arm() {
    // Arm structure
    difference() {
        union() {
            // Main arm
            rotate([0, -arm_angle, 0])
                cylinder(h=arm_length, d=arm_diameter);

            // Transducer housing
            rotate([0, -arm_angle, 0])
                translate([0, 0, arm_length])
                    cylinder(h=transducer_height, d=transducer_diameter);

            // Base mounting block
            cube([15, 10, 10], center=true);
        }

        // Mounting hole
        rotate([90, 0, 0])
            cylinder(h=20, d=3.2, center=true, $fn=24);

        // Transducer cavity
        rotate([0, -arm_angle, 0])
            translate([0, 0, arm_length + 3])
                cylinder(h=transducer_height, d=transducer_diameter - 4);

        // Wire channel
        rotate([0, -arm_angle, 0])
            cylinder(h=arm_length + 5, d=3);
    }
}

module mount_pole() {
    difference() {
        union() {
            // Main pole
            cylinder(h=mount_pole_height, d=mount_pole_diameter);

            // Top flange
            translate([0, 0, mount_pole_height - 5])
                cylinder(h=5, d=base_flange_diameter);

            // Bottom mounting bracket
            translate([-20, -mount_pole_diameter/2 - 5, 0])
                cube([40, 5, 30]);
        }

        // Hollow
        translate([0, 0, -1])
            cylinder(h=mount_pole_height - 3, d=mount_pole_diameter - 6);

        // Top mounting holes
        for (i = [0:3]) {
            rotate([0, 0, i * 90 + 45])
                translate([base_flange_diameter/2 - 8, 0, mount_pole_height - 6])
                    cylinder(h=7, d=4.2, $fn=24);
        }

        // Bracket mounting holes
        for (x = [-12, 12]) {
            for (z = [8, 22]) {
                translate([x, -mount_pole_diameter/2 - 6, z])
                    rotate([90, 0, 0])
                        cylinder(h=10, d=5, $fn=24);
            }
        }
    }
}

module pcb_mount() {
    pcb_diameter = body_diameter - 10;

    difference() {
        cylinder(h=3, d=pcb_diameter);

        // Center hole
        translate([0, 0, -1])
            cylinder(h=5, d=10);

        // Mounting holes
        for (i = [0:2]) {
            rotate([0, 0, i * 120])
                translate([pcb_diameter/2 - 5, 0, -1])
                    cylinder(h=5, d=2.5, $fn=16);
        }
    }

    // Standoffs
    for (i = [0:2]) {
        rotate([0, 0, i * 120])
            translate([pcb_diameter/2 - 5, 0, 3])
                difference() {
                    cylinder(h=5, d=5, $fn=24);
                    cylinder(h=6, d=2, $fn=16);
                }
    }
}

// Main body
main_body();

// Transducer arms (positioned for preview)
for (i = [0:3]) {
    rotate([0, 0, i * 90 + 45])
        translate([body_diameter/2 + 5, 0, body_height/2])
            rotate([0, 0, -i * 90 - 45])
                transducer_arm();
}

// Mount pole (offset for preview)
translate([100, 0, 0])
    mount_pole();

// PCB mount (offset for preview)
translate([0, 100, 0])
    pcb_mount();

#!/usr/bin/env python3
"""
OpenHelm PyPilot Autopilot Controller Render
Creates a 3D render of the autopilot motor controller
Run with: blender --background --python render_pypilot_controller.py
"""

import bpy
import math
import os

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 64
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.film_transparent = True

def create_material(name, color, metallic=0.0, roughness=0.5, emission=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if emission > 0:
        bsdf.inputs['Emission Strength'].default_value = emission
        bsdf.inputs['Emission Color'].default_value = (*color, 1.0)
    return mat

mat_enclosure = create_material("Enclosure", (0.08, 0.08, 0.1), metallic=0.0, roughness=0.35)
mat_heatsink = create_material("Heatsink", (0.15, 0.15, 0.18), metallic=0.85, roughness=0.35)
mat_pcb = create_material("PCB", (0.02, 0.02, 0.02), metallic=0.0, roughness=0.7)
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_mosfet = create_material("MOSFET", (0.1, 0.1, 0.12), metallic=0.5, roughness=0.3)
mat_capacitor = create_material("Capacitor", (0.1, 0.1, 0.12), metallic=0.0, roughness=0.3)
mat_connector_blue = create_material("ConnectorBlue", (0.1, 0.2, 0.5), metallic=0.0, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_inductor = create_material("Inductor", (0.2, 0.2, 0.22), metallic=0.6, roughness=0.5)

# Enclosure with integrated heatsink
def create_enclosure():
    # Base enclosure
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.08, 0.06, 0.025)
    box.data.materials.append(mat_enclosure)

    # Heatsink fins on top
    for i in range(12):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.055 + i*0.01, 0, 0.032))
        fin = bpy.context.active_object
        fin.name = f"Heatsink_Fin_{i}"
        fin.scale = (0.002, 0.05, 0.008)
        fin.data.materials.append(mat_heatsink)

# H-bridge motor driver section
def create_motor_driver():
    # Power MOSFETs (4 for H-bridge)
    mosfet_positions = [(-0.04, 0.02), (-0.04, -0.02), (-0.02, 0.02), (-0.02, -0.02)]
    for i, (x, y) in enumerate(mosfet_positions):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.015))
        mosfet = bpy.context.active_object
        mosfet.name = f"MOSFET_{i}"
        mosfet.scale = (0.005, 0.008, 0.003)
        mosfet.data.materials.append(mat_mosfet)

    # Gate driver IC
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, 0, 0.01))
    driver = bpy.context.active_object
    driver.name = "Gate_Driver"
    driver.scale = (0.004, 0.004, 0.001)
    driver.data.materials.append(mat_ic)

# High current motor connectors
def create_motor_connectors():
    # Motor output (high current screw terminals)
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.065, 0.02 - i*0.04, 0.01))
        term = bpy.context.active_object
        term.name = f"Motor_Terminal_{i}"
        term.scale = (0.012, 0.012, 0.01)
        term.data.materials.append(mat_connector_blue)

    # Power input
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.065, 0, 0.01))
    pwr = bpy.context.active_object
    pwr.name = "Power_Input"
    pwr.scale = (0.012, 0.02, 0.01)
    pwr.data.materials.append(mat_connector_blue)

# Bulk capacitors
def create_capacitors():
    for i in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.02, location=(0.02 + i*0.02, 0, 0.02))
        cap = bpy.context.active_object
        cap.name = f"Bulk_Cap_{i}"
        cap.data.materials.append(mat_capacitor)

# Current sense and feedback
def create_current_sense():
    # Shunt resistors
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.015 - i*0.03, 0.008))
        shunt = bpy.context.active_object
        shunt.name = f"Shunt_{i}"
        shunt.scale = (0.004, 0.001, 0.001)
        shunt.data.materials.append(mat_copper)

    # Current sense IC
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, 0, 0.008))
    sense = bpy.context.active_object
    sense.name = "Current_Sense_IC"
    sense.scale = (0.003, 0.003, 0.001)
    sense.data.materials.append(mat_ic)

# Communication connectors
def create_comm_connectors():
    # CAN bus
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.04, 0.062, 0))
    can = bpy.context.active_object
    can.name = "CAN_Connector"
    can.scale = (0.008, 0.004, 0.006)
    can.data.materials.append(mat_connector)

    # NMEA 2000
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.02, 0.062, 0))
    nmea = bpy.context.active_object
    nmea.name = "NMEA_Connector"
    nmea.scale = (0.008, 0.004, 0.006)
    nmea.data.materials.append(mat_connector)

    # Rudder feedback input
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02, 0.062, 0))
    rudder = bpy.context.active_object
    rudder.name = "Rudder_Feedback"
    rudder.scale = (0.006, 0.004, 0.005)
    rudder.data.materials.append(mat_connector)

# Status LEDs
def create_leds():
    led_data = [
        (0.05, 0.04, 0.027, mat_led_green, "PWR"),
        (0.06, 0.04, 0.027, mat_led_green, "CAN"),
        (0.07, 0.04, 0.027, mat_led_red, "FAULT"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

# Filter inductors
def create_inductors():
    for i in range(2):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.006, minor_radius=0.003, location=(0.05, 0.015 - i*0.03, 0.012))
        ind = bpy.context.active_object
        ind.name = f"Inductor_{i}"
        ind.data.materials.append(mat_inductor)

create_enclosure()
create_motor_driver()
create_motor_connectors()
create_capacitors()
create_current_sense()
create_comm_connectors()
create_leds()
create_inductors()

bpy.ops.object.camera_add(location=(0.15, 0.12, 0.1))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(55), 0, math.radians(130))
scene.camera = camera

bpy.ops.object.light_add(type='AREA', location=(0.2, 0.15, 0.2))
key_light = bpy.context.active_object
key_light.data.energy = 35
key_light.data.size = 0.25

bpy.ops.object.light_add(type='AREA', location=(-0.15, -0.1, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 18
fill_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.25))
top_light = bpy.context.active_object
top_light.data.energy = 12
top_light.data.size = 0.2

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "pypilot_controller_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

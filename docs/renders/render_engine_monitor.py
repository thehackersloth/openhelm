#!/usr/bin/env python3
"""
OpenHelm Engine Monitor Module Render
Creates a 3D render of the engine monitoring interface
Run with: blender --background --python render_engine_monitor.py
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

mat_enclosure = create_material("Enclosure", (0.1, 0.1, 0.12), metallic=0.0, roughness=0.4)
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb = create_material("PCB", (0.0, 0.3, 0.1), metallic=0.0, roughness=0.7)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_connector_green = create_material("ConnectorGreen", (0.0, 0.5, 0.2), metallic=0.0, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_yellow = create_material("LEDYellow", (1.0, 0.8, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_relay = create_material("Relay", (0.15, 0.2, 0.35), metallic=0.0, roughness=0.4)
mat_fuse = create_material("Fuse", (0.8, 0.4, 0.1), metallic=0.0, roughness=0.3)

# Enclosure - DIN rail mountable
def create_enclosure():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.09, 0.06, 0.03)
    box.data.materials.append(mat_enclosure)

    # DIN rail clip
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.065, 0))
    clip = bpy.context.active_object
    clip.name = "DIN_Clip"
    clip.scale = (0.04, 0.008, 0.015)
    clip.data.materials.append(mat_aluminum)

# Screw terminals for sensors
def create_terminals():
    # Input terminals (temperature, pressure, RPM sensors)
    for i in range(8):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.07 + i*0.018, 0.062, 0.01))
        term = bpy.context.active_object
        term.name = f"Terminal_In_{i}"
        term.scale = (0.006, 0.004, 0.008)
        term.data.materials.append(mat_connector_green)

    # Output terminals (alarms, relays)
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.03 + i*0.018, 0.062, -0.01))
        term = bpy.context.active_object
        term.name = f"Terminal_Out_{i}"
        term.scale = (0.006, 0.004, 0.008)
        term.data.materials.append(mat_connector_green)

# Internal components visible
def create_internal():
    # Main PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.01))
    pcb = bpy.context.active_object
    pcb.name = "Main_PCB"
    pcb.scale = (0.08, 0.05, 0.001)
    pcb.data.materials.append(mat_pcb)

    # Microcontroller
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.04, 0, 0.005))
    mcu = bpy.context.active_object
    mcu.name = "MCU"
    mcu.scale = (0.006, 0.006, 0.001)
    mcu.data.materials.append(mat_ic)

    # ADC chips for sensor inputs
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.02 + i*0.025, 0.02, 0.003))
        adc = bpy.context.active_object
        adc.name = f"ADC_{i}"
        adc.scale = (0.004, 0.004, 0.001)
        adc.data.materials.append(mat_ic)

    # Relay modules
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.04, -0.015 + i*0.025, 0.01))
        relay = bpy.context.active_object
        relay.name = f"Relay_{i}"
        relay.scale = (0.008, 0.01, 0.008)
        relay.data.materials.append(mat_relay)

    # Fuses
    for i in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.02, location=(0.05, 0.025 - i*0.015, 0.008))
        fuse = bpy.context.active_object
        fuse.name = f"Fuse_{i}"
        fuse.rotation_euler = (0, math.radians(90), 0)
        fuse.data.materials.append(mat_fuse)

# Status LEDs
def create_leds():
    led_data = [
        (-0.06, 0.04, 0.032, mat_led_green, "PWR"),
        (-0.045, 0.04, 0.032, mat_led_green, "TEMP"),
        (-0.03, 0.04, 0.032, mat_led_green, "OIL"),
        (-0.015, 0.04, 0.032, mat_led_yellow, "COOL"),
        (0.0, 0.04, 0.032, mat_led_yellow, "RPM"),
        (0.015, 0.04, 0.032, mat_led_red, "ALM1"),
        (0.03, 0.04, 0.032, mat_led_red, "ALM2"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0025, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

# CAN bus connector
def create_can_connector():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.06, -0.062, 0))
    can = bpy.context.active_object
    can.name = "CAN_Connector"
    can.scale = (0.008, 0.004, 0.006)
    can.data.materials.append(mat_connector)

    # Power connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.06, -0.062, 0))
    pwr = bpy.context.active_object
    pwr.name = "Power_Connector"
    pwr.scale = (0.008, 0.004, 0.006)
    pwr.data.materials.append(mat_connector)

create_enclosure()
create_terminals()
create_internal()
create_leds()
create_can_connector()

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
scene.render.filepath = os.path.join(output_path, "engine_monitor_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

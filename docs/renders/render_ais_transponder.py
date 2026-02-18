#!/usr/bin/env python3
"""
OpenHelm AIS Transponder Module Render
Creates a 3D render of the AIS Class B transponder unit
Run with: blender --background --python render_ais_transponder.py
"""

import bpy
import math
import os

# Clear existing objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set render settings
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 64
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.film_transparent = True

# Create materials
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

# Materials
mat_enclosure = create_material("Enclosure", (0.15, 0.15, 0.17), metallic=0.0, roughness=0.4)  # Dark gray plastic
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb = create_material("PCB", (0.02, 0.02, 0.02), metallic=0.0, roughness=0.7)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_sma = create_material("SMA", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.2)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=3.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=3.0)
mat_led_blue = create_material("LEDBlue", (0.0, 0.5, 1.0), metallic=0.0, roughness=0.2, emission=3.0)
mat_display = create_material("Display", (0.0, 0.1, 0.15), metallic=0.0, roughness=0.1, emission=0.5)
mat_label = create_material("Label", (0.9, 0.9, 0.9), metallic=0.0, roughness=0.8)
mat_rf_shield = create_material("RFShield", (0.7, 0.7, 0.72), metallic=0.95, roughness=0.25)

# Main enclosure
def create_enclosure():
    # Main box - typical marine electronics size
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.08, 0.055, 0.02)
    box.data.materials.append(mat_enclosure)

    # Front panel (slightly recessed)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.0555, 0))
    panel = bpy.context.active_object
    panel.name = "Front_Panel"
    panel.scale = (0.075, 0.001, 0.018)
    panel.data.materials.append(mat_aluminum)

    # Mounting flanges
    for x in [-0.075, 0.075]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0))
        flange = bpy.context.active_object
        flange.name = f"Flange_{x}"
        flange.scale = (0.012, 0.04, 0.015)
        flange.data.materials.append(mat_enclosure)

        # Mounting hole
        bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.004, location=(x, 0, 0))
        hole = bpy.context.active_object
        hole.rotation_euler = (math.radians(90), 0, 0)
        hole.data.materials.append(mat_silver)

    return box

# Front panel LEDs and display
def create_front_panel():
    # Status LEDs
    led_data = [
        (-0.05, 0.057, 0.01, mat_led_green, "PWR"),
        (-0.04, 0.057, 0.01, mat_led_green, "GPS"),
        (-0.03, 0.057, 0.01, mat_led_blue, "TX"),
        (-0.02, 0.057, 0.01, mat_led_green, "RX"),
        (-0.01, 0.057, 0.01, mat_led_red, "ALM"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

    # Small OLED display
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.03, 0.057, 0.005))
    display = bpy.context.active_object
    display.name = "OLED_Display"
    display.scale = (0.02, 0.001, 0.01)
    display.data.materials.append(mat_display)

    # Label area
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.057, -0.012))
    label = bpy.context.active_object
    label.name = "Label"
    label.scale = (0.035, 0.0005, 0.004)
    label.data.materials.append(mat_label)

# Rear connectors
def create_connectors():
    # VHF antenna SMA connectors (2x for TX/RX split)
    for i, x in enumerate([-0.05, -0.035]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(x, -0.055, 0.005))
        sma = bpy.context.active_object
        sma.name = f"SMA_VHF_{i}"
        sma.rotation_euler = (math.radians(90), 0, 0)
        sma.data.materials.append(mat_sma)

    # GPS antenna SMA
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(-0.02, -0.055, 0.005))
    sma_gps = bpy.context.active_object
    sma_gps.name = "SMA_GPS"
    sma_gps.rotation_euler = (math.radians(90), 0, 0)
    sma_gps.data.materials.append(mat_sma)

    # NMEA/Data connector (8-pin)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02, -0.058, 0))
    nmea = bpy.context.active_object
    nmea.name = "NMEA_Connector"
    nmea.scale = (0.012, 0.006, 0.008)
    nmea.data.materials.append(mat_connector)

    # Power connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.05, -0.058, 0))
    power = bpy.context.active_object
    power.name = "Power_Connector"
    power.scale = (0.008, 0.005, 0.006)
    power.data.materials.append(mat_connector)

    # USB connector (for programming)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.065, -0.055, 0))
    usb = bpy.context.active_object
    usb.name = "USB_Connector"
    usb.scale = (0.006, 0.004, 0.003)
    usb.data.materials.append(mat_connector)

# Internal view - RF section visible through cutaway concept
def create_internal_rf():
    # Main PCB (slightly visible)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.005))
    pcb = bpy.context.active_object
    pcb.name = "Main_PCB"
    pcb.scale = (0.07, 0.045, 0.001)
    pcb.data.materials.append(mat_pcb)

    # RF shield can (transmitter section)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, 0, 0.005))
    rf_shield = bpy.context.active_object
    rf_shield.name = "RF_Shield_TX"
    rf_shield.scale = (0.018, 0.025, 0.008)
    rf_shield.data.materials.append(mat_rf_shield)

    # RF shield can (receiver section)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02, 0, 0.005))
    rf_shield2 = bpy.context.active_object
    rf_shield2.name = "RF_Shield_RX"
    rf_shield2.scale = (0.015, 0.02, 0.008)
    rf_shield2.data.materials.append(mat_rf_shield)

    # Main processor
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.05, 0.015, 0.002))
    cpu = bpy.context.active_object
    cpu.name = "Main_CPU"
    cpu.scale = (0.006, 0.006, 0.001)
    cpu.data.materials.append(mat_ic)

# Heatsink on top
def create_heatsink():
    # Base
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.022))
    base = bpy.context.active_object
    base.name = "Heatsink_Base"
    base.scale = (0.04, 0.03, 0.002)
    base.data.materials.append(mat_aluminum)

    # Fins
    for i in range(8):
        x = -0.035 + i * 0.01
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0.028))
        fin = bpy.context.active_object
        fin.name = f"Heatsink_Fin_{i}"
        fin.scale = (0.001, 0.025, 0.006)
        fin.data.materials.append(mat_aluminum)

# Build the scene
create_enclosure()
create_front_panel()
create_connectors()
create_internal_rf()
create_heatsink()

# Add camera
bpy.ops.object.camera_add(location=(0.15, 0.12, 0.08))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(55), 0, math.radians(130))
scene.camera = camera

# Add lighting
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

# Set background
world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

# Render
output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "ais_transponder_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

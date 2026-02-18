#!/usr/bin/env python3
"""
OpenHelm Radar Interface Module Render
Creates a 3D render of the radar interface/processor unit
Run with: blender --background --python render_radar_interface.py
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
mat_enclosure = create_material("Enclosure", (0.08, 0.08, 0.1), metallic=0.0, roughness=0.35)
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb = create_material("PCB", (0.0, 0.25, 0.08), metallic=0.0, roughness=0.7)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_ethernet = create_material("Ethernet", (0.6, 0.6, 0.62), metallic=0.5, roughness=0.3)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.5)
mat_led_orange = create_material("LEDOrange", (1.0, 0.5, 0.0), metallic=0.0, roughness=0.2, emission=2.5)
mat_heatsink = create_material("Heatsink", (0.15, 0.15, 0.17), metallic=0.8, roughness=0.4)

# Main enclosure - rack-mount style
def create_enclosure():
    # Main box
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.1, 0.07, 0.025)
    box.data.materials.append(mat_enclosure)

    # Front panel
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.071, 0))
    panel = bpy.context.active_object
    panel.name = "Front_Panel"
    panel.scale = (0.098, 0.001, 0.024)
    panel.data.materials.append(mat_aluminum)

    # Ventilation grille on top
    for i in range(10):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.06 + i*0.012, 0, 0.026))
        vent = bpy.context.active_object
        vent.name = f"Vent_{i}"
        vent.scale = (0.004, 0.04, 0.001)
        vent.data.materials.append(mat_enclosure)

# Front panel elements
def create_front_panel():
    # Status LEDs
    led_data = [
        (-0.07, 0.073, 0.015, mat_led_green, "PWR"),
        (-0.06, 0.073, 0.015, mat_led_green, "LINK"),
        (-0.05, 0.073, 0.015, mat_led_orange, "ACT"),
        (-0.04, 0.073, 0.015, mat_led_green, "RADAR"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0025, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

    # Ethernet port (front access)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.06, 0.073, 0))
    eth = bpy.context.active_object
    eth.name = "Ethernet_Front"
    eth.scale = (0.008, 0.003, 0.006)
    eth.data.materials.append(mat_ethernet)

# Rear connectors
def create_connectors():
    # Radar data connector (large circular)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.015, location=(-0.06, -0.072, 0))
    radar_conn = bpy.context.active_object
    radar_conn.name = "Radar_Connector"
    radar_conn.rotation_euler = (math.radians(90), 0, 0)
    radar_conn.data.materials.append(mat_connector)

    # Multiple ethernet ports
    for i in range(3):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.02 + i*0.02, -0.073, 0))
        eth = bpy.context.active_object
        eth.name = f"Ethernet_{i}"
        eth.scale = (0.008, 0.004, 0.006)
        eth.data.materials.append(mat_ethernet)

    # Power connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.07, -0.073, -0.01))
    power = bpy.context.active_object
    power.name = "Power_Connector"
    power.scale = (0.008, 0.004, 0.006)
    power.data.materials.append(mat_connector)

    # NMEA connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.07, -0.073, 0.01))
    nmea = bpy.context.active_object
    nmea.name = "NMEA_Connector"
    nmea.scale = (0.006, 0.004, 0.005)
    nmea.data.materials.append(mat_connector)

# Internal PCB with FPGA
def create_internal():
    # Main PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.008))
    pcb = bpy.context.active_object
    pcb.name = "Main_PCB"
    pcb.scale = (0.09, 0.06, 0.001)
    pcb.data.materials.append(mat_pcb)

    # FPGA chip with heatsink
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, 0, 0.005))
    fpga = bpy.context.active_object
    fpga.name = "FPGA"
    fpga.scale = (0.012, 0.012, 0.003)
    fpga.data.materials.append(mat_ic)

    # FPGA heatsink
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, 0, 0.012))
    sink = bpy.context.active_object
    sink.name = "FPGA_Heatsink"
    sink.scale = (0.015, 0.015, 0.005)
    sink.data.materials.append(mat_heatsink)

    # DDR memory chips
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02 + i*0.012, 0.02, 0.002))
        ddr = bpy.context.active_object
        ddr.name = f"DDR_{i}"
        ddr.scale = (0.004, 0.008, 0.001)
        ddr.data.materials.append(mat_ic)

    # Ethernet PHY chips
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.04 + i*0.015, -0.02, 0.002))
        phy = bpy.context.active_object
        phy.name = f"ETH_PHY_{i}"
        phy.scale = (0.004, 0.004, 0.001)
        phy.data.materials.append(mat_ic)

# Build the scene
create_enclosure()
create_front_panel()
create_connectors()
create_internal()

# Add camera
bpy.ops.object.camera_add(location=(0.18, 0.12, 0.1))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(60), 0, math.radians(125))
scene.camera = camera

# Add lighting
bpy.ops.object.light_add(type='AREA', location=(0.2, 0.15, 0.2))
key_light = bpy.context.active_object
key_light.data.energy = 40
key_light.data.size = 0.3

bpy.ops.object.light_add(type='AREA', location=(-0.15, -0.1, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 20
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
scene.render.filepath = os.path.join(output_path, "radar_interface_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

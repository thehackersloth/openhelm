#!/usr/bin/env python3
"""
OpenHelm Marine HAT PCB Render
Creates a detailed 3D render of the Marine HAT
Run with: blender --background --python render_marine_hat.py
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
mat_pcb = create_material("PCB", (0.02, 0.02, 0.02), metallic=0.0, roughness=0.8)
mat_solder_mask = create_material("SolderMask", (0.0, 0.0, 0.0), metallic=0.0, roughness=0.6)
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)
mat_ic = create_material("IC", (0.15, 0.15, 0.15), metallic=0.3, roughness=0.4)
mat_ceramic = create_material("Ceramic", (0.6, 0.55, 0.45), metallic=0.0, roughness=0.6)
mat_connector_black = create_material("ConnectorBlack", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.4)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_silkscreen = create_material("Silkscreen", (0.95, 0.95, 0.95), metallic=0.0, roughness=0.9)

# Main PCB
def create_pcb():
    # Board - standard HAT size 65mm x 56.5mm
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    pcb = bpy.context.active_object
    pcb.name = "PCB_Board"
    pcb.scale = (0.065/2, 0.0565/2, 0.0016/2)
    pcb.data.materials.append(mat_pcb)

    # Mounting holes
    for pos in [(-0.0285, -0.0245), (0.0285, -0.0245), (-0.0285, 0.0245), (0.0285, 0.0245)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0015, depth=0.002, location=(pos[0], pos[1], 0))
        hole = bpy.context.active_object
        hole.data.materials.append(mat_gold)

    return pcb

# GPIO Header (40-pin)
def create_gpio_header():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.024, 0, 0.004))
    header = bpy.context.active_object
    header.name = "GPIO_Header"
    header.scale = (0.0255, 0.0025, 0.003)
    header.data.materials.append(mat_connector_black)

    # Gold pins
    for i in range(20):
        for j in range(2):
            x = -0.024 - 0.0235 + i * 0.00254
            y = -0.00127 + j * 0.00254
            bpy.ops.mesh.primitive_cylinder_add(radius=0.0003, depth=0.012, location=(x, y, 0.002))
            pin = bpy.context.active_object
            pin.data.materials.append(mat_gold)

# GPS Module
def create_gps_module():
    # GPS chip (u-blox style)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.015, 0.015, 0.003))
    gps = bpy.context.active_object
    gps.name = "GPS_Module"
    gps.scale = (0.008, 0.008, 0.002)
    gps.data.materials.append(mat_silver)

    # Ceramic antenna
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.015, -0.01, 0.004))
    antenna = bpy.context.active_object
    antenna.name = "GPS_Antenna"
    antenna.scale = (0.0125, 0.0125, 0.002)
    antenna.data.materials.append(mat_ceramic)

# NMEA Interface chips
def create_interface_chips():
    # RS-422 transceiver
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.005, 0.02, 0.002))
    chip1 = bpy.context.active_object
    chip1.name = "RS422_Transceiver"
    chip1.scale = (0.004, 0.002, 0.001)
    chip1.data.materials.append(mat_ic)

    # CAN transceiver (for NMEA 2000)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.005, 0.02, 0.002))
    chip2 = bpy.context.active_object
    chip2.name = "CAN_Transceiver"
    chip2.scale = (0.004, 0.002, 0.001)
    chip2.data.materials.append(mat_ic)

    # Isolation chips
    for i in range(3):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.01 + i*0.01, 0.01, 0.002))
        iso = bpy.context.active_object
        iso.name = f"ISO_Chip_{i}"
        iso.scale = (0.003, 0.003, 0.001)
        iso.data.materials.append(mat_ic)

# Connectors
def create_connectors():
    # NMEA 0183 connector (DB9 style)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.03, -0.02, 0.005))
    conn1 = bpy.context.active_object
    conn1.name = "NMEA0183_Connector"
    conn1.scale = (0.008, 0.012, 0.004)
    conn1.data.materials.append(mat_connector_black)

    # NMEA 2000 connector (Micro-C style)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.008, location=(0.025, 0.022, 0.004))
    conn2 = bpy.context.active_object
    conn2.name = "N2K_Connector"
    conn2.rotation_euler = (math.radians(90), 0, 0)
    conn2.data.materials.append(mat_connector_black)

    # SMA connector for GPS antenna
    bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.008, location=(-0.02, -0.02, 0.004))
    sma = bpy.context.active_object
    sma.name = "SMA_Connector"
    sma.data.materials.append(mat_gold)

# LEDs
def create_leds():
    led_positions = [
        (0.028, 0.02, mat_led_green, "PWR"),
        (0.028, 0.015, mat_led_green, "GPS"),
        (0.028, 0.01, mat_led_green, "N2K"),
        (0.028, 0.005, mat_led_red, "ERR"),
    ]
    for x, y, mat, name in led_positions:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.002))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.scale = (0.001, 0.0015, 0.0008)
        led.data.materials.append(mat)

# Capacitors and resistors
def create_passive_components():
    # SMD capacitors (0805)
    for i in range(8):
        x = -0.015 + (i % 4) * 0.005
        y = -0.015 + (i // 4) * 0.005
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.0015))
        cap = bpy.context.active_object
        cap.name = f"Cap_{i}"
        cap.scale = (0.001, 0.0006, 0.0005)
        cap.data.materials.append(mat_ceramic)

    # SMD resistors (0402)
    for i in range(12):
        x = 0.01 + (i % 4) * 0.003
        y = -0.01 + (i // 4) * 0.003
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.0012))
        res = bpy.context.active_object
        res.name = f"Res_{i}"
        res.scale = (0.0005, 0.00025, 0.0003)
        res.data.materials.append(mat_ic)

# Copper traces (decorative)
def create_traces():
    trace_paths = [
        [(-0.024, 0, 0.00085), (0.01, 0, 0.00085)],
        [(0.01, 0, 0.00085), (0.015, 0.015, 0.00085)],
        [(-0.005, 0.02, 0.00085), (0.005, 0.02, 0.00085)],
    ]
    for i, (start, end) in enumerate(trace_paths):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((start[0]+end[0])/2, (start[1]+end[1])/2, 0.00085))
        trace = bpy.context.active_object
        trace.name = f"Trace_{i}"
        dx = abs(end[0] - start[0])
        dy = abs(end[1] - start[1])
        trace.scale = (max(dx/2, 0.0003), max(dy/2, 0.0003), 0.00005)
        trace.data.materials.append(mat_copper)

# Build the scene
create_pcb()
create_gpio_header()
create_gps_module()
create_interface_chips()
create_connectors()
create_leds()
create_passive_components()
create_traces()

# Add camera
bpy.ops.object.camera_add(location=(0.08, -0.08, 0.06))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(65), 0, math.radians(45))
scene.camera = camera

# Add lighting
bpy.ops.object.light_add(type='AREA', location=(0.1, -0.1, 0.15))
key_light = bpy.context.active_object
key_light.data.energy = 30
key_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(-0.08, 0.08, 0.1))
fill_light = bpy.context.active_object
fill_light.data.energy = 15
fill_light.data.size = 0.15

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.12))
top_light = bpy.context.active_object
top_light.data.energy = 10
top_light.data.size = 0.15

# Set background
world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

# Render
output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "marine_hat_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

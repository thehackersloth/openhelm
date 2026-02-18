#!/usr/bin/env python3
"""
OpenHelm Hardware Render Script for Blender
Creates 3D renders of the cluster box and HATs
Run with: blender --background --python render_cluster.py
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
def create_material(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return mat

# Materials
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb_black = create_material("PCB_Black", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.7)
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.9, roughness=0.4)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.2)
mat_led_blue = create_material("LED_Blue", (0.0, 0.5, 1.0), metallic=0.0, roughness=0.1)
mat_connector = create_material("Connector", (0.1, 0.1, 0.1), metallic=0.0, roughness=0.3)

# Create enclosure box
def create_enclosure():
    # Main box
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.2, 0.15, 0.08)
    box.data.materials.append(mat_aluminum)

    # Ventilation slots
    for i in range(5):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.08 + i*0.04, 0.076, 0.02))
        slot = bpy.context.active_object
        slot.scale = (0.015, 0.002, 0.02)
        slot.data.materials.append(mat_aluminum)

    return box

# Create Raspberry Pi
def create_raspberry_pi(location, name="RaspberryPi"):
    # PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    pcb = bpy.context.active_object
    pcb.name = name
    pcb.scale = (0.085/2, 0.056/2, 0.002)
    pcb.data.materials.append(mat_pcb_black)

    # CPU (silver square)
    cpu_loc = (location[0], location[1], location[2] + 0.004)
    bpy.ops.mesh.primitive_cube_add(size=1, location=cpu_loc)
    cpu = bpy.context.active_object
    cpu.name = f"{name}_CPU"
    cpu.scale = (0.012, 0.012, 0.002)
    cpu.data.materials.append(mat_aluminum)

    # GPIO header (gold pins)
    gpio_loc = (location[0] - 0.03, location[1], location[2] + 0.006)
    bpy.ops.mesh.primitive_cube_add(size=1, location=gpio_loc)
    gpio = bpy.context.active_object
    gpio.name = f"{name}_GPIO"
    gpio.scale = (0.025, 0.003, 0.004)
    gpio.data.materials.append(mat_gold)

    # USB ports
    for i in range(2):
        usb_loc = (location[0] + 0.04, location[1] - 0.015 + i*0.015, location[2] + 0.005)
        bpy.ops.mesh.primitive_cube_add(size=1, location=usb_loc)
        usb = bpy.context.active_object
        usb.name = f"{name}_USB_{i}"
        usb.scale = (0.008, 0.007, 0.004)
        usb.data.materials.append(mat_connector)

    # Ethernet
    eth_loc = (location[0] + 0.04, location[1] + 0.02, location[2] + 0.006)
    bpy.ops.mesh.primitive_cube_add(size=1, location=eth_loc)
    eth = bpy.context.active_object
    eth.name = f"{name}_Ethernet"
    eth.scale = (0.008, 0.008, 0.005)
    eth.data.materials.append(mat_connector)

    return pcb

# Create HAT
def create_hat(location, name="HAT", led_color=mat_led_blue):
    # HAT PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    hat = bpy.context.active_object
    hat.name = name
    hat.scale = (0.065/2, 0.056/2, 0.0015)
    hat.data.materials.append(mat_pcb_black)

    # Copper traces (decorative)
    trace_loc = (location[0], location[1], location[2] + 0.002)
    bpy.ops.mesh.primitive_cube_add(size=1, location=trace_loc)
    trace = bpy.context.active_object
    trace.name = f"{name}_Traces"
    trace.scale = (0.025, 0.02, 0.0005)
    trace.data.materials.append(mat_copper)

    # Status LED
    led_loc = (location[0] + 0.025, location[1] - 0.02, location[2] + 0.003)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=led_loc)
    led = bpy.context.active_object
    led.name = f"{name}_LED"
    led.data.materials.append(led_color)

    # Connector
    conn_loc = (location[0] - 0.025, location[1], location[2] + 0.005)
    bpy.ops.mesh.primitive_cube_add(size=1, location=conn_loc)
    conn = bpy.context.active_object
    conn.name = f"{name}_Connector"
    conn.scale = (0.006, 0.015, 0.004)
    conn.data.materials.append(mat_connector)

    return hat

# Build the scene
enclosure = create_enclosure()

# Stack of 4 Raspberry Pis with HATs
for i in range(4):
    z_offset = -0.035 + i * 0.02
    pi = create_raspberry_pi((0, 0, z_offset), f"Pi_{i+1}")
    hat = create_hat((0, 0, z_offset + 0.005), f"HAT_{i+1}")

# Add camera
bpy.ops.object.camera_add(location=(0.35, -0.25, 0.15))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(70), 0, math.radians(55))
scene.camera = camera

# Add lighting
bpy.ops.object.light_add(type='AREA', location=(0.3, -0.3, 0.3))
key_light = bpy.context.active_object
key_light.data.energy = 50
key_light.data.size = 0.5

bpy.ops.object.light_add(type='AREA', location=(-0.2, 0.3, 0.2))
fill_light = bpy.context.active_object
fill_light.data.energy = 25
fill_light.data.size = 0.3

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.4))
top_light = bpy.context.active_object
top_light.data.energy = 15
top_light.data.size = 0.4

# Set background
world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.02, 0.02, 0.025, 1)

# Render
output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "openhelm_cluster_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

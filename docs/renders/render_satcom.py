#!/usr/bin/env python3
"""
OpenHelm Satellite Communication Interface Render
Run with: blender --background --python render_satcom.py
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

mat_dome = create_material("Dome", (0.95, 0.95, 0.92), metallic=0.0, roughness=0.2)
mat_base = create_material("Base", (0.15, 0.15, 0.17), metallic=0.0, roughness=0.4)
mat_antenna = create_material("Antenna", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb = create_material("PCB", (0.0, 0.3, 0.1), metallic=0.0, roughness=0.7)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.5)
mat_led_blue = create_material("LEDBlue", (0.0, 0.5, 1.0), metallic=0.0, roughness=0.2, emission=2.5)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_cable = create_material("Cable", (0.1, 0.1, 0.1), metallic=0.0, roughness=0.6)

# Radome (protective dome)
def create_radome():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(0, 0, 0.06))
    dome = bpy.context.active_object
    dome.name = "Radome"
    dome.scale = (1, 1, 0.6)
    dome.data.materials.append(mat_dome)

# Base unit
def create_base():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=0.03, location=(0, 0, 0))
    base = bpy.context.active_object
    base.name = "Base"
    base.data.materials.append(mat_base)

    # Mounting flange
    bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.008, location=(0, 0, -0.02))
    flange = bpy.context.active_object
    flange.name = "Flange"
    flange.data.materials.append(mat_base)

    # Mounting holes
    for i in range(4):
        angle = math.radians(i * 90 + 45)
        x = math.cos(angle) * 0.065
        y = math.sin(angle) * 0.065
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.01, location=(x, y, -0.02))
        hole = bpy.context.active_object
        hole.name = f"Mount_Hole_{i}"
        hole.data.materials.append(mat_antenna)

# Internal antenna (visible concept)
def create_antenna():
    # Patch antenna array
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.05))
    patch = bpy.context.active_object
    patch.name = "Patch_Antenna"
    patch.scale = (0.04, 0.04, 0.002)
    patch.data.materials.append(mat_antenna)

    # Feed network
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.04))
    feed = bpy.context.active_object
    feed.name = "Feed_Network"
    feed.scale = (0.025, 0.025, 0.001)
    feed.data.materials.append(mat_pcb)

# Status LEDs on base
def create_leds():
    led_data = [
        (0.05, 0, 0.02, mat_led_green, "PWR"),
        (0.035, 0.035, 0.02, mat_led_blue, "SAT"),
        (0, 0.05, 0.02, mat_led_green, "MSG"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.003, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

# Cable exit
def create_cable():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.02, location=(0, -0.06, -0.01))
    gland = bpy.context.active_object
    gland.name = "Cable_Gland"
    gland.rotation_euler = (math.radians(90), 0, 0)
    gland.data.materials.append(mat_connector)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.08, location=(0, -0.11, -0.01))
    cable = bpy.context.active_object
    cable.name = "Cable"
    cable.rotation_euler = (math.radians(90), 0, 0)
    cable.data.materials.append(mat_cable)

create_radome()
create_base()
create_antenna()
create_leds()
create_cable()

bpy.ops.object.camera_add(location=(0.15, -0.15, 0.12))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(55), 0, math.radians(45))
scene.camera = camera

bpy.ops.object.light_add(type='AREA', location=(0.2, -0.2, 0.25))
key_light = bpy.context.active_object
key_light.data.energy = 40
key_light.data.size = 0.3

bpy.ops.object.light_add(type='AREA', location=(-0.15, 0.15, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 20
fill_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.3))
top_light = bpy.context.active_object
top_light.data.energy = 15
top_light.data.size = 0.25

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.15, 0.2, 0.3, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "satcom_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

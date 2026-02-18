#!/usr/bin/env python3
"""
OpenHelm Wind Sensor (Windex) Render
Creates a 3D render of the ultrasonic wind sensor unit
Run with: blender --background --python render_wind_sensor.py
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
mat_housing = create_material("Housing", (0.85, 0.85, 0.82), metallic=0.0, roughness=0.4)  # White plastic
mat_sensor = create_material("Sensor", (0.2, 0.2, 0.22), metallic=0.3, roughness=0.3)  # Dark sensor heads
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_stainless = create_material("Stainless", (0.75, 0.75, 0.78), metallic=0.95, roughness=0.2)
mat_pcb = create_material("PCB", (0.0, 0.3, 0.1), metallic=0.0, roughness=0.7)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_cable = create_material("Cable", (0.1, 0.1, 0.1), metallic=0.0, roughness=0.6)

# Main housing body
def create_housing():
    # Central body - cylindrical housing
    bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.04, location=(0, 0, 0.02))
    body = bpy.context.active_object
    body.name = "Housing_Body"
    body.data.materials.append(mat_housing)

    # Top dome
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, location=(0, 0, 0.04))
    dome = bpy.context.active_object
    dome.name = "Housing_Dome"
    dome.scale = (1, 1, 0.4)
    dome.data.materials.append(mat_housing)

    # Base flange
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.008, location=(0, 0, -0.004))
    flange = bpy.context.active_object
    flange.name = "Base_Flange"
    flange.data.materials.append(mat_aluminum)

    return body

# Ultrasonic transducers (4 arms)
def create_transducers():
    for i in range(4):
        angle = math.radians(i * 90 + 45)
        x = math.cos(angle) * 0.05
        y = math.sin(angle) * 0.05

        # Arm
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.06, location=(x/2, y/2, 0.035))
        arm = bpy.context.active_object
        arm.name = f"Arm_{i}"
        arm.rotation_euler = (0, math.radians(90-30), angle)
        arm.data.materials.append(mat_stainless)

        # Transducer head
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.015, location=(x, y, 0.055))
        head = bpy.context.active_object
        head.name = f"Transducer_{i}"
        head.data.materials.append(mat_sensor)

        # Transducer mesh/grill
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.002, location=(x, y, 0.063))
        grill = bpy.context.active_object
        grill.name = f"Grill_{i}"
        grill.data.materials.append(mat_aluminum)

# Internal PCB (visible through housing concept)
def create_internal_pcb():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.002, location=(0, 0, 0.015))
    pcb = bpy.context.active_object
    pcb.name = "Internal_PCB"
    pcb.data.materials.append(mat_pcb)

    # Processor chip
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.018))
    chip = bpy.context.active_object
    chip.name = "Processor"
    chip.scale = (0.005, 0.005, 0.001)
    chip.data.materials.append(mat_sensor)

# Cable connection
def create_cable():
    # Cable gland
    bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.015, location=(0, 0, -0.015))
    gland = bpy.context.active_object
    gland.name = "Cable_Gland"
    gland.data.materials.append(mat_stainless)

    # Cable
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.05, location=(0, 0, -0.045))
    cable = bpy.context.active_object
    cable.name = "Cable"
    cable.data.materials.append(mat_cable)

# Status LED
def create_led():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.003, location=(0.02, 0, 0.01))
    led = bpy.context.active_object
    led.name = "Status_LED"
    led.data.materials.append(mat_led_green)

# Mounting bracket
def create_mount():
    # Vertical mount pole
    bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.15, location=(0, 0, -0.1))
    pole = bpy.context.active_object
    pole.name = "Mount_Pole"
    pole.data.materials.append(mat_stainless)

    # Mounting clamp
    bpy.ops.mesh.primitive_torus_add(major_radius=0.015, minor_radius=0.003, location=(0, 0, -0.15))
    clamp = bpy.context.active_object
    clamp.name = "Mount_Clamp"
    clamp.data.materials.append(mat_stainless)

# Build the scene
create_housing()
create_transducers()
create_internal_pcb()
create_cable()
create_led()
create_mount()

# Add camera - positioned to show the wind sensor from a good angle
bpy.ops.object.camera_add(location=(0.15, -0.15, 0.1))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(60), 0, math.radians(45))
scene.camera = camera

# Add lighting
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

# Set background - sky blue gradient feel
world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.1, 0.15, 0.25, 1)

# Render
output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "wind_sensor_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

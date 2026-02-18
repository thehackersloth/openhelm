#!/usr/bin/env python3
"""
OpenHelm VHF Radio Interface Render
Creates a 3D render of the VHF marine radio module
Run with: blender --background --python render_vhf_radio.py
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
mat_body = create_material("Body", (0.12, 0.12, 0.14), metallic=0.0, roughness=0.35)
mat_rubber = create_material("Rubber", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.8)
mat_display = create_material("Display", (0.0, 0.15, 0.1), metallic=0.0, roughness=0.1, emission=1.0)
mat_button = create_material("Button", (0.3, 0.3, 0.32), metallic=0.0, roughness=0.4)
mat_speaker = create_material("Speaker", (0.2, 0.2, 0.22), metallic=0.3, roughness=0.5)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.0, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_antenna = create_material("Antenna", (0.1, 0.1, 0.1), metallic=0.0, roughness=0.6)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)

# Main radio body
def create_body():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    body = bpy.context.active_object
    body.name = "Radio_Body"
    body.scale = (0.03, 0.055, 0.12)
    body.data.materials.append(mat_body)

    # Rubber grip sides
    for x in [-0.032, 0.032]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, -0.02))
        grip = bpy.context.active_object
        grip.name = f"Grip_{x}"
        grip.scale = (0.003, 0.04, 0.06)
        grip.data.materials.append(mat_rubber)

# Display
def create_display():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.056, 0.04))
    display = bpy.context.active_object
    display.name = "Display"
    display.scale = (0.022, 0.001, 0.015)
    display.data.materials.append(mat_display)

# Buttons
def create_buttons():
    # Channel buttons
    for i in range(4):
        for j in range(4):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.015 + i*0.01, 0.056, 0.01 - j*0.015))
            btn = bpy.context.active_object
            btn.name = f"Button_{i}_{j}"
            btn.scale = (0.004, 0.002, 0.005)
            btn.data.materials.append(mat_button)

    # PTT button (side)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.032, 0.01, 0.02))
    ptt = bpy.context.active_object
    ptt.name = "PTT_Button"
    ptt.scale = (0.004, 0.015, 0.02)
    ptt.data.materials.append(mat_rubber)

# Speaker grille
def create_speaker():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.003, location=(0, 0.056, 0.08))
    speaker = bpy.context.active_object
    speaker.name = "Speaker"
    speaker.rotation_euler = (math.radians(90), 0, 0)
    speaker.data.materials.append(mat_speaker)

# LEDs
def create_leds():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=(-0.02, 0.056, 0.06))
    led_tx = bpy.context.active_object
    led_tx.name = "LED_TX"
    led_tx.data.materials.append(mat_led_red)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=(0.02, 0.056, 0.06))
    led_rx = bpy.context.active_object
    led_rx.name = "LED_RX"
    led_rx.data.materials.append(mat_led_green)

# Antenna
def create_antenna():
    # Antenna base
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.015, location=(0, 0, 0.128))
    base = bpy.context.active_object
    base.name = "Antenna_Base"
    base.data.materials.append(mat_connector)

    # Antenna body
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.12, location=(0, 0, 0.195))
    ant = bpy.context.active_object
    ant.name = "Antenna"
    ant.data.materials.append(mat_antenna)

    # Antenna tip
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.005, location=(0, 0, 0.258))
    tip = bpy.context.active_object
    tip.name = "Antenna_Tip"
    tip.data.materials.append(mat_antenna)

# Connectors at bottom
def create_connectors():
    # Charging contacts
    for i in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.003, location=(-0.01 + i*0.01, 0.03, -0.122))
        contact = bpy.context.active_object
        contact.name = f"Charge_Contact_{i}"
        contact.data.materials.append(mat_gold)

    # External mic/speaker jack
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.005, location=(0, -0.03, -0.11))
    jack = bpy.context.active_object
    jack.name = "Audio_Jack"
    jack.rotation_euler = (math.radians(90), 0, 0)
    jack.data.materials.append(mat_connector)

# Build scene
create_body()
create_display()
create_buttons()
create_speaker()
create_leds()
create_antenna()
create_connectors()

# Camera
bpy.ops.object.camera_add(location=(0.15, 0.15, 0.12))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(55), 0, math.radians(135))
scene.camera = camera

# Lighting
bpy.ops.object.light_add(type='AREA', location=(0.2, 0.15, 0.25))
key_light = bpy.context.active_object
key_light.data.energy = 35
key_light.data.size = 0.25

bpy.ops.object.light_add(type='AREA', location=(-0.12, -0.1, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 18
fill_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.35))
top_light = bpy.context.active_object
top_light.data.energy = 12
top_light.data.size = 0.2

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "vhf_radio_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

#!/usr/bin/env python3
"""
OpenHelm Radio Interface HAT Render
SSB/HF Radio digital modes interface (Winlink, FT8, etc.)
Run with: blender --background --python render_radio_interface.py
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

mat_pcb = create_material("PCB", (0.02, 0.02, 0.02), metallic=0.0, roughness=0.8)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_audio = create_material("Audio", (0.1, 0.3, 0.1), metallic=0.0, roughness=0.4)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_transformer = create_material("Transformer", (0.6, 0.55, 0.45), metallic=0.0, roughness=0.6)
mat_relay = create_material("Relay", (0.15, 0.2, 0.35), metallic=0.0, roughness=0.4)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)

# Main PCB (HAT size)
def create_pcb():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    pcb = bpy.context.active_object
    pcb.name = "PCB_Board"
    pcb.scale = (0.065/2, 0.0565/2, 0.0016/2)
    pcb.data.materials.append(mat_pcb)

    for pos in [(-0.0285, -0.0245), (0.0285, -0.0245), (-0.0285, 0.0245), (0.0285, 0.0245)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0015, depth=0.002, location=(pos[0], pos[1], 0))
        hole = bpy.context.active_object
        hole.data.materials.append(mat_gold)

# GPIO header
def create_gpio():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.024, 0, 0.004))
    header = bpy.context.active_object
    header.name = "GPIO_Header"
    header.scale = (0.0255, 0.0025, 0.003)
    header.data.materials.append(mat_connector)

    for i in range(20):
        for j in range(2):
            x = -0.024 - 0.0235 + i * 0.00254
            y = -0.00127 + j * 0.00254
            bpy.ops.mesh.primitive_cylinder_add(radius=0.0003, depth=0.012, location=(x, y, 0.002))
            pin = bpy.context.active_object
            pin.data.materials.append(mat_gold)

# Audio codec chip
def create_audio_codec():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.015, 0.003))
    codec = bpy.context.active_object
    codec.name = "Audio_Codec"
    codec.scale = (0.005, 0.005, 0.001)
    codec.data.materials.append(mat_ic)

# Audio isolation transformers
def create_transformers():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.015, 0.01 - i*0.02, 0.004))
        xfmr = bpy.context.active_object
        xfmr.name = f"Audio_Transformer_{i}"
        xfmr.scale = (0.004, 0.004, 0.003)
        xfmr.data.materials.append(mat_transformer)

# PTT relay
def create_ptt_relay():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.01, -0.015, 0.005))
    relay = bpy.context.active_object
    relay.name = "PTT_Relay"
    relay.scale = (0.005, 0.006, 0.004)
    relay.data.materials.append(mat_relay)

# Audio connectors (3.5mm jacks)
def create_audio_connectors():
    # Radio interface (to transceiver)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(0.028, 0.02, 0.005))
    jack1 = bpy.context.active_object
    jack1.name = "Radio_Jack"
    jack1.rotation_euler = (0, math.radians(90), 0)
    jack1.data.materials.append(mat_audio)

    # Audio out
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(0.028, 0, 0.005))
    jack2 = bpy.context.active_object
    jack2.name = "Audio_Out_Jack"
    jack2.rotation_euler = (0, math.radians(90), 0)
    jack2.data.materials.append(mat_audio)

    # Mic in
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(0.028, -0.02, 0.005))
    jack3 = bpy.context.active_object
    jack3.name = "Mic_In_Jack"
    jack3.rotation_euler = (0, math.radians(90), 0)
    jack3.data.materials.append(mat_audio)

# CAT control connector (for radio frequency control)
def create_cat_connector():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.028, -0.015, -0.003))
    cat = bpy.context.active_object
    cat.name = "CAT_Connector"
    cat.scale = (0.004, 0.006, 0.003)
    cat.data.materials.append(mat_connector)

# USB sound card chip
def create_usb_audio():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.015, 0.01, 0.003))
    usb = bpy.context.active_object
    usb.name = "USB_Audio_Chip"
    usb.scale = (0.004, 0.004, 0.001)
    usb.data.materials.append(mat_ic)

# Level adjustment pots
def create_pots():
    for i in range(2):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.004, location=(0.01, -0.02 + i*0.015, 0.003))
        pot = bpy.context.active_object
        pot.name = f"Level_Pot_{i}"
        pot.data.materials.append(mat_silver)

# Status LEDs
def create_leds():
    led_data = [
        (0.025, 0.022, mat_led_green, "PWR"),
        (0.025, 0.017, mat_led_green, "RX"),
        (0.025, 0.012, mat_led_red, "TX"),
    ]
    for x, y, mat, name in led_data:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.002))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.scale = (0.001, 0.0015, 0.0008)
        led.data.materials.append(mat)

# Copper traces
def create_traces():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.005, 0.00085))
    trace = bpy.context.active_object
    trace.name = "Audio_Traces"
    trace.scale = (0.02, 0.02, 0.00005)
    trace.data.materials.append(mat_copper)

create_pcb()
create_gpio()
create_audio_codec()
create_transformers()
create_ptt_relay()
create_audio_connectors()
create_cat_connector()
create_usb_audio()
create_pots()
create_leds()
create_traces()

bpy.ops.object.camera_add(location=(0.08, -0.08, 0.06))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(65), 0, math.radians(45))
scene.camera = camera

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

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "radio_interface_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

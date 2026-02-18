#!/usr/bin/env python3
"""
OpenHelm Weather Receiver Module Render
NOAA Weather Radio / Weatherfax receiver
Run with: blender --background --python render_weather_receiver.py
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

mat_enclosure = create_material("Enclosure", (0.12, 0.12, 0.14), metallic=0.0, roughness=0.35)
mat_aluminum = create_material("Aluminum", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_pcb = create_material("PCB", (0.0, 0.3, 0.1), metallic=0.0, roughness=0.7)
mat_display = create_material("Display", (0.0, 0.2, 0.1), metallic=0.0, roughness=0.1, emission=0.8)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_sma = create_material("SMA", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.2)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.5)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.5)
mat_led_amber = create_material("LEDAmber", (1.0, 0.6, 0.0), metallic=0.0, roughness=0.2, emission=2.5)
mat_speaker = create_material("Speaker", (0.2, 0.2, 0.22), metallic=0.3, roughness=0.5)

# Main enclosure
def create_enclosure():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = "Enclosure"
    box.scale = (0.09, 0.065, 0.025)
    box.data.materials.append(mat_enclosure)

    # Front panel
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.066, 0))
    panel = bpy.context.active_object
    panel.name = "Front_Panel"
    panel.scale = (0.088, 0.001, 0.024)
    panel.data.materials.append(mat_aluminum)

# Display section
def create_display():
    # LCD display for frequency/status
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, 0.068, 0.005))
    display = bpy.context.active_object
    display.name = "LCD_Display"
    display.scale = (0.025, 0.001, 0.012)
    display.data.materials.append(mat_display)

# Speaker grille
def create_speaker():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.003, location=(0.045, 0.068, 0))
    speaker = bpy.context.active_object
    speaker.name = "Speaker_Grille"
    speaker.rotation_euler = (math.radians(90), 0, 0)
    speaker.data.materials.append(mat_speaker)

    # Speaker holes
    for i in range(3):
        for j in range(3):
            if (i-1)**2 + (j-1)**2 <= 1:
                bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.005,
                    location=(0.045 + (i-1)*0.006, 0.068, (j-1)*0.006))
                hole = bpy.context.active_object
                hole.rotation_euler = (math.radians(90), 0, 0)
                hole.data.materials.append(mat_enclosure)

# Control buttons
def create_controls():
    button_positions = [
        (-0.06, 0.068, -0.015, "CH_UP"),
        (-0.045, 0.068, -0.015, "CH_DN"),
        (-0.03, 0.068, -0.015, "VOL"),
        (-0.015, 0.068, -0.015, "ALERT"),
    ]
    for x, y, z, name in button_positions:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.003, location=(x, y, z))
        btn = bpy.context.active_object
        btn.name = f"Button_{name}"
        btn.rotation_euler = (math.radians(90), 0, 0)
        btn.data.materials.append(mat_connector)

# Status LEDs
def create_leds():
    led_data = [
        (0.02, 0.068, 0.018, mat_led_green, "PWR"),
        (0.03, 0.068, 0.018, mat_led_green, "RX"),
        (0.04, 0.068, 0.018, mat_led_amber, "WX"),
        (0.05, 0.068, 0.018, mat_led_red, "ALERT"),
    ]
    for x, y, z, mat, name in led_data:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0025, location=(x, y, z))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.data.materials.append(mat)

# Antenna connector
def create_antenna():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.012, location=(-0.07, -0.067, 0.01))
    sma = bpy.context.active_object
    sma.name = "SMA_Antenna"
    sma.rotation_euler = (math.radians(90), 0, 0)
    sma.data.materials.append(mat_sma)

# Rear connectors
def create_connectors():
    # Audio output
    bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.008, location=(-0.04, -0.067, 0))
    audio = bpy.context.active_object
    audio.name = "Audio_Out"
    audio.rotation_euler = (math.radians(90), 0, 0)
    audio.data.materials.append(mat_connector)

    # Data/NMEA
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02, -0.068, 0))
    nmea = bpy.context.active_object
    nmea.name = "NMEA_Connector"
    nmea.scale = (0.008, 0.003, 0.006)
    nmea.data.materials.append(mat_connector)

    # Power
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.06, -0.068, 0))
    power = bpy.context.active_object
    power.name = "Power_Connector"
    power.scale = (0.006, 0.003, 0.005)
    power.data.materials.append(mat_connector)

# Internal PCB
def create_internal():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.008))
    pcb = bpy.context.active_object
    pcb.name = "Main_PCB"
    pcb.scale = (0.08, 0.055, 0.001)
    pcb.data.materials.append(mat_pcb)

    # SDR chip
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03, -0.02, 0.003))
    sdr = bpy.context.active_object
    sdr.name = "SDR_Chip"
    sdr.scale = (0.006, 0.006, 0.001)
    sdr.data.materials.append(mat_ic)

    # DSP
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.02, 0, 0.003))
    dsp = bpy.context.active_object
    dsp.name = "DSP"
    dsp.scale = (0.005, 0.005, 0.001)
    dsp.data.materials.append(mat_ic)

create_enclosure()
create_display()
create_speaker()
create_controls()
create_leds()
create_antenna()
create_connectors()
create_internal()

bpy.ops.object.camera_add(location=(0.15, 0.12, 0.08))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(60), 0, math.radians(130))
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
scene.render.filepath = os.path.join(output_path, "weather_receiver_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

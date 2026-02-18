#!/usr/bin/env python3
"""
OpenHelm AI Carrier Board Render
Creates a detailed 3D render of the AI Carrier Board for Coral TPU
Run with: blender --background --python render_ai_carrier.py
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
mat_pcb = create_material("PCB", (0.02, 0.02, 0.02), metallic=0.0, roughness=0.8)  # Black PCB
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)
mat_ic = create_material("IC", (0.15, 0.15, 0.15), metallic=0.3, roughness=0.4)
mat_connector_black = create_material("ConnectorBlack", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.4)
mat_connector_white = create_material("ConnectorWhite", (0.9, 0.9, 0.88), metallic=0.0, roughness=0.4)
mat_led_white = create_material("LEDWhite", (1.0, 1.0, 1.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_blue = create_material("LEDBlue", (0.0, 0.5, 1.0), metallic=0.0, roughness=0.2, emission=2.5)
mat_heatsink = create_material("Heatsink", (0.7, 0.7, 0.72), metallic=0.9, roughness=0.3)
mat_coral = create_material("Coral", (0.2, 0.6, 0.5), metallic=0.0, roughness=0.3)  # Teal Coral color
mat_usb = create_material("USB", (0.15, 0.15, 0.18), metallic=0.6, roughness=0.3)

# Main PCB - mini-ITX style carrier
def create_pcb():
    # Board - larger carrier board 100mm x 80mm
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    pcb = bpy.context.active_object
    pcb.name = "PCB_Board"
    pcb.scale = (0.1/2, 0.08/2, 0.0016/2)
    pcb.data.materials.append(mat_pcb)

    # Mounting holes
    for pos in [(-0.045, -0.035), (0.045, -0.035), (-0.045, 0.035), (0.045, 0.035)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.002, location=(pos[0], pos[1], 0))
        hole = bpy.context.active_object
        hole.data.materials.append(mat_gold)

    return pcb

# Coral TPU M.2 Module
def create_coral_tpu():
    # M.2 slot
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.02, 0.003))
    slot = bpy.context.active_object
    slot.name = "M2_Slot"
    slot.scale = (0.011, 0.002, 0.002)
    slot.data.materials.append(mat_connector_black)

    # Coral M.2 Accelerator module
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.005, 0.004))
    coral = bpy.context.active_object
    coral.name = "Coral_TPU"
    coral.scale = (0.011, 0.015, 0.002)
    coral.data.materials.append(mat_coral)

    # TPU chip on module
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.005, 0.007))
    tpu_chip = bpy.context.active_object
    tpu_chip.name = "Edge_TPU"
    tpu_chip.scale = (0.005, 0.005, 0.001)
    tpu_chip.data.materials.append(mat_ic)

    # Heatsink on TPU
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.005, 0.01))
    heatsink = bpy.context.active_object
    heatsink.name = "TPU_Heatsink"
    heatsink.scale = (0.008, 0.008, 0.003)
    heatsink.data.materials.append(mat_heatsink)

    # Heatsink fins
    for i in range(5):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.005 - 0.006 + i*0.003, 0.014))
        fin = bpy.context.active_object
        fin.name = f"Heatsink_Fin_{i}"
        fin.scale = (0.007, 0.0003, 0.002)
        fin.data.materials.append(mat_heatsink)

# CM4 Connector
def create_cm4_connector():
    # Dual 100-pin connectors for CM4
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.03 + i*0.06, -0.02, 0.003))
        conn = bpy.context.active_object
        conn.name = f"CM4_Connector_{i}"
        conn.scale = (0.015, 0.003, 0.002)
        conn.data.materials.append(mat_connector_white)

# USB 3.0 Ports
def create_usb_ports():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.042, -0.02 + i*0.015, 0.006))
        usb = bpy.context.active_object
        usb.name = f"USB3_{i}"
        usb.scale = (0.007, 0.007, 0.005)
        usb.data.materials.append(mat_usb)

        # USB-A inner (blue for USB 3.0)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.045, -0.02 + i*0.015, 0.006))
        inner = bpy.context.active_object
        inner.name = f"USB3_Inner_{i}"
        inner.scale = (0.003, 0.005, 0.003)
        inner.data.materials.append(mat_led_blue)

# Ethernet port
def create_ethernet():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.042, 0.025, 0.007))
    eth = bpy.context.active_object
    eth.name = "Ethernet"
    eth.scale = (0.008, 0.008, 0.006)
    eth.data.materials.append(mat_connector_black)

    # Activity LEDs
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.038, 0.031, 0.01))
    led1 = bpy.context.active_object
    led1.name = "ETH_LED_1"
    led1.scale = (0.001, 0.001, 0.001)
    led1.data.materials.append(mat_led_green)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.046, 0.031, 0.01))
    led2 = bpy.context.active_object
    led2.name = "ETH_LED_2"
    led2.scale = (0.001, 0.001, 0.001)
    led2.data.materials.append(mat_led_green)

# HDMI port
def create_hdmi():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.042, -0.02, 0.005))
    hdmi = bpy.context.active_object
    hdmi.name = "HDMI"
    hdmi.scale = (0.008, 0.006, 0.003)
    hdmi.data.materials.append(mat_connector_black)

# CSI Camera connectors
def create_csi_connectors():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.02 + i*0.015, 0.032, 0.003))
        csi = bpy.context.active_object
        csi.name = f"CSI_{i}"
        csi.scale = (0.006, 0.002, 0.002)
        csi.data.materials.append(mat_connector_black)

# Power management IC
def create_power_management():
    # PMIC
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.035, 0.01, 0.002))
    pmic = bpy.context.active_object
    pmic.name = "PMIC"
    pmic.scale = (0.003, 0.003, 0.001)
    pmic.data.materials.append(mat_ic)

    # Inductors
    for i in range(2):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.002, location=(-0.03 + i*0.008, 0.015, 0.002))
        ind = bpy.context.active_object
        ind.name = f"Inductor_{i}"
        ind.data.materials.append(mat_silver)

# Status LEDs
def create_leds():
    led_positions = [
        (-0.04, 0.03, mat_led_green, "PWR"),
        (-0.04, 0.025, mat_led_green, "ACT"),
        (-0.04, 0.02, mat_led_blue, "TPU"),
        (-0.04, 0.015, mat_led_white, "NET"),
    ]
    for x, y, mat, name in led_positions:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.002))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.scale = (0.001, 0.0015, 0.0008)
        led.data.materials.append(mat)

# Passive components
def create_passives():
    # SMD capacitors
    for i in range(12):
        x = -0.015 + (i % 4) * 0.006
        y = -0.03 + (i // 4) * 0.006
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.0015))
        cap = bpy.context.active_object
        cap.name = f"Cap_{i}"
        cap.scale = (0.001, 0.0006, 0.0005)
        cap.data.materials.append(mat_silver)

    # SMD resistors
    for i in range(8):
        x = 0.015 + (i % 4) * 0.004
        y = -0.03 + (i // 4) * 0.004
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.0012))
        res = bpy.context.active_object
        res.name = f"Res_{i}"
        res.scale = (0.0005, 0.00025, 0.0003)
        res.data.materials.append(mat_ic)

# Fan header
def create_fan_header():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.035, 0.032, 0.003))
    fan = bpy.context.active_object
    fan.name = "Fan_Header"
    fan.scale = (0.005, 0.002, 0.002)
    fan.data.materials.append(mat_connector_white)

# Copper traces (decorative)
def create_traces():
    # Main bus
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.00085))
    trace = bpy.context.active_object
    trace.name = "Power_Plane"
    trace.scale = (0.035, 0.03, 0.00005)
    trace.data.materials.append(mat_copper)

# Build the scene
create_pcb()
create_coral_tpu()
create_cm4_connector()
create_usb_ports()
create_ethernet()
create_hdmi()
create_csi_connectors()
create_power_management()
create_leds()
create_passives()
create_fan_header()
create_traces()

# Add camera
bpy.ops.object.camera_add(location=(0.1, -0.1, 0.08))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(65), 0, math.radians(45))
scene.camera = camera

# Add lighting
bpy.ops.object.light_add(type='AREA', location=(0.12, -0.12, 0.18))
key_light = bpy.context.active_object
key_light.data.energy = 35
key_light.data.size = 0.25

bpy.ops.object.light_add(type='AREA', location=(-0.1, 0.1, 0.12))
fill_light = bpy.context.active_object
fill_light.data.energy = 18
fill_light.data.size = 0.18

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.15))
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
scene.render.filepath = os.path.join(output_path, "ai_carrier_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

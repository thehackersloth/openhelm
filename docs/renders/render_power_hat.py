#!/usr/bin/env python3
"""
OpenHelm Power HAT PCB Render
Creates a detailed 3D render of the Power HAT
Run with: blender --background --python render_power_hat.py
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
mat_pcb = create_material("PCB", (0.0, 0.15, 0.05), metallic=0.0, roughness=0.7)  # Green PCB
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)
mat_ic = create_material("IC", (0.15, 0.15, 0.15), metallic=0.3, roughness=0.4)
mat_inductor = create_material("Inductor", (0.2, 0.2, 0.22), metallic=0.6, roughness=0.5)
mat_capacitor = create_material("Capacitor", (0.1, 0.1, 0.12), metallic=0.0, roughness=0.3)
mat_connector_black = create_material("ConnectorBlack", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.4)
mat_connector_green = create_material("ConnectorGreen", (0.0, 0.4, 0.1), metallic=0.0, roughness=0.4)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_red = create_material("LEDRed", (1.0, 0.1, 0.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_yellow = create_material("LEDYellow", (1.0, 0.8, 0.0), metallic=0.0, roughness=0.2, emission=1.5)
mat_silkscreen = create_material("Silkscreen", (0.95, 0.95, 0.95), metallic=0.0, roughness=0.9)
mat_heatsink = create_material("Heatsink", (0.1, 0.1, 0.12), metallic=0.8, roughness=0.4)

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

# Buck converters (main power regulation)
def create_buck_converters():
    # Large inductor for 5V rail
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.004, location=(0.015, 0.015, 0.003))
    inductor1 = bpy.context.active_object
    inductor1.name = "Inductor_5V"
    inductor1.data.materials.append(mat_inductor)

    # Large inductor for 12V rail
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.004, location=(0.015, -0.01, 0.003))
    inductor2 = bpy.context.active_object
    inductor2.name = "Inductor_12V"
    inductor2.data.materials.append(mat_inductor)

    # Buck controller ICs
    for i, y in enumerate([0.015, -0.01]):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, y, 0.002))
        ic = bpy.context.active_object
        ic.name = f"Buck_Controller_{i}"
        ic.scale = (0.004, 0.003, 0.001)
        ic.data.materials.append(mat_ic)

# Large electrolytic capacitors
def create_capacitors():
    # Input capacitors
    for i in range(2):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.008, location=(-0.015 + i*0.012, 0.018, 0.005))
        cap = bpy.context.active_object
        cap.name = f"Cap_Input_{i}"
        cap.data.materials.append(mat_capacitor)

    # Output capacitors
    for i in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.006, location=(0.025, -0.015 + i*0.012, 0.004))
        cap = bpy.context.active_object
        cap.name = f"Cap_Output_{i}"
        cap.data.materials.append(mat_capacitor)

# Power MOSFETs with heatsinks
def create_mosfets():
    for i in range(2):
        y = 0.01 - i * 0.025
        # MOSFET package
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.005, y, 0.002))
        mosfet = bpy.context.active_object
        mosfet.name = f"MOSFET_{i}"
        mosfet.scale = (0.003, 0.005, 0.0015)
        mosfet.data.materials.append(mat_ic)

        # Heatsink
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.005, y, 0.005))
        sink = bpy.context.active_object
        sink.name = f"Heatsink_{i}"
        sink.scale = (0.005, 0.008, 0.003)
        sink.data.materials.append(mat_heatsink)

# Power connectors
def create_connectors():
    # Main power input (screw terminal)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.028, 0.02, 0.006))
    power_in = bpy.context.active_object
    power_in.name = "Power_Input"
    power_in.scale = (0.004, 0.008, 0.005)
    power_in.data.materials.append(mat_connector_green)

    # Power outputs (screw terminals)
    for i in range(3):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.028, -0.005 - i*0.012, 0.006))
        power_out = bpy.context.active_object
        power_out.name = f"Power_Output_{i}"
        power_out.scale = (0.004, 0.005, 0.005)
        power_out.data.materials.append(mat_connector_green)

# Current sense resistors
def create_current_sense():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.008, 0.005 - i*0.015, 0.0015))
        resistor = bpy.context.active_object
        resistor.name = f"Shunt_{i}"
        resistor.scale = (0.003, 0.001, 0.0006)
        resistor.data.materials.append(mat_silver)

# INA219 current monitors
def create_current_monitors():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.012, 0.005 - i*0.015, 0.002))
        ic = bpy.context.active_object
        ic.name = f"INA219_{i}"
        ic.scale = (0.002, 0.002, 0.001)
        ic.data.materials.append(mat_ic)

# Status LEDs
def create_leds():
    led_positions = [
        (0.028, 0.012, mat_led_green, "PWR_OK"),
        (0.028, 0.008, mat_led_green, "5V_OK"),
        (0.028, 0.004, mat_led_green, "12V_OK"),
        (0.028, 0.0, mat_led_yellow, "CHRG"),
        (0.028, -0.004, mat_led_red, "FAULT"),
    ]
    for x, y, mat, name in led_positions:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.002))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.scale = (0.001, 0.0015, 0.0008)
        led.data.materials.append(mat)

# Copper pour areas
def create_copper_pour():
    # Ground plane indication
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, 0, 0.00085))
    pour = bpy.context.active_object
    pour.name = "Ground_Pour"
    pour.scale = (0.02, 0.025, 0.00005)
    pour.data.materials.append(mat_copper)

# Build the scene
create_pcb()
create_gpio_header()
create_buck_converters()
create_capacitors()
create_mosfets()
create_connectors()
create_current_sense()
create_current_monitors()
create_leds()
create_copper_pour()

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
scene.render.filepath = os.path.join(output_path, "power_hat_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

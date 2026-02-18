#!/usr/bin/env python3
"""
OpenHelm Storage HAT (NVMe/SSD) Render
Run with: blender --background --python render_storage_hat.py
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
mat_nvme = create_material("NVMe", (0.1, 0.1, 0.12), metallic=0.0, roughness=0.3)
mat_nvme_label = create_material("NVMeLabel", (0.15, 0.4, 0.2), metallic=0.0, roughness=0.4)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_led_green = create_material("LEDGreen", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_led_blue = create_material("LEDBlue", (0.0, 0.5, 1.0), metallic=0.0, roughness=0.2, emission=2.0)
mat_heatsink = create_material("Heatsink", (0.15, 0.15, 0.17), metallic=0.8, roughness=0.35)

# Main PCB (HAT size)
def create_pcb():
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

# M.2 NVMe slot and drive
def create_nvme():
    # M.2 connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, 0.018, 0.003))
    m2_slot = bpy.context.active_object
    m2_slot.name = "M2_Slot"
    m2_slot.scale = (0.011, 0.002, 0.002)
    m2_slot.data.materials.append(mat_connector)

    # NVMe drive (2280 form factor)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, -0.005, 0.004))
    nvme = bpy.context.active_object
    nvme.name = "NVMe_Drive"
    nvme.scale = (0.011, 0.04, 0.0015)
    nvme.data.materials.append(mat_nvme)

    # NVMe label/sticker
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, -0.01, 0.006))
    label = bpy.context.active_object
    label.name = "NVMe_Label"
    label.scale = (0.01, 0.025, 0.0003)
    label.data.materials.append(mat_nvme_label)

    # NVMe heatsink
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, -0.005, 0.009))
    heatsink = bpy.context.active_object
    heatsink.name = "NVMe_Heatsink"
    heatsink.scale = (0.01, 0.035, 0.003)
    heatsink.data.materials.append(mat_heatsink)

    # Heatsink fins
    for i in range(8):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, -0.03 + i*0.008, 0.014))
        fin = bpy.context.active_object
        fin.name = f"Heatsink_Fin_{i}"
        fin.scale = (0.009, 0.001, 0.002)
        fin.data.materials.append(mat_heatsink)

    # Standoff/mount screw
    bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=0.004, location=(0.01, -0.04, 0.004))
    standoff = bpy.context.active_object
    standoff.name = "NVMe_Standoff"
    standoff.data.materials.append(mat_copper)

# USB 3.0 to PCIe bridge chip
def create_bridge_chip():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.015, 0, 0.003))
    chip = bpy.context.active_object
    chip.name = "USB_PCIe_Bridge"
    chip.scale = (0.006, 0.006, 0.001)
    chip.data.materials.append(mat_ic)

# Voltage regulators
def create_power():
    for i in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.015, 0.015 - i*0.015, 0.003))
        vreg = bpy.context.active_object
        vreg.name = f"VReg_{i}"
        vreg.scale = (0.003, 0.003, 0.001)
        vreg.data.materials.append(mat_ic)

# Status LEDs
def create_leds():
    led_data = [
        (0.028, 0.02, mat_led_green, "PWR"),
        (0.028, 0.015, mat_led_blue, "ACT"),
    ]
    for x, y, mat, name in led_data:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.002))
        led = bpy.context.active_object
        led.name = f"LED_{name}"
        led.scale = (0.001, 0.0015, 0.0008)
        led.data.materials.append(mat)

# Copper traces
def create_traces():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.01, 0.00085))
    trace = bpy.context.active_object
    trace.name = "PCIe_Traces"
    trace.scale = (0.02, 0.015, 0.00005)
    trace.data.materials.append(mat_copper)

create_pcb()
create_gpio()
create_nvme()
create_bridge_chip()
create_power()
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
scene.render.filepath = os.path.join(output_path, "storage_hat_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

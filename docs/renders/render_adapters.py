#!/usr/bin/env python3
"""
OpenHelm Adapter Cables/Boards Render
NMEA 0183/2000 adapters and breakout boards
Run with: blender --background --python render_adapters.py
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

mat_pcb = create_material("PCB", (0.0, 0.25, 0.08), metallic=0.0, roughness=0.7)
mat_gold = create_material("Gold", (0.83, 0.69, 0.22), metallic=1.0, roughness=0.15)
mat_copper = create_material("Copper", (0.72, 0.45, 0.2), metallic=0.95, roughness=0.3)
mat_connector_blue = create_material("ConnectorBlue", (0.1, 0.2, 0.5), metallic=0.0, roughness=0.4)
mat_connector_black = create_material("ConnectorBlack", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_connector_white = create_material("ConnectorWhite", (0.9, 0.9, 0.88), metallic=0.0, roughness=0.4)
mat_cable_black = create_material("CableBlack", (0.08, 0.08, 0.1), metallic=0.0, roughness=0.6)
mat_cable_blue = create_material("CableBlue", (0.1, 0.2, 0.4), metallic=0.0, roughness=0.6)
mat_n2k = create_material("N2K", (0.9, 0.9, 0.85), metallic=0.3, roughness=0.4)
mat_led = create_material("LED", (0.0, 1.0, 0.2), metallic=0.0, roughness=0.2, emission=2.0)
mat_ic = create_material("IC", (0.12, 0.12, 0.12), metallic=0.3, roughness=0.4)
mat_silver = create_material("Silver", (0.78, 0.78, 0.8), metallic=0.95, roughness=0.25)

# NMEA 0183 to USB Adapter
def create_nmea_usb_adapter():
    base_x = -0.08

    # Small PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, 0.04, 0))
    pcb = bpy.context.active_object
    pcb.name = "NMEA_USB_PCB"
    pcb.scale = (0.02, 0.015, 0.001)
    pcb.data.materials.append(mat_pcb)

    # USB connector
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x - 0.022, 0.04, 0.003))
    usb = bpy.context.active_object
    usb.name = "USB_Connector"
    usb.scale = (0.006, 0.004, 0.003)
    usb.data.materials.append(mat_silver)

    # Screw terminals
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x + 0.015, 0.035 + i*0.004, 0.004))
        term = bpy.context.active_object
        term.name = f"NMEA_Term_{i}"
        term.scale = (0.003, 0.0015, 0.003)
        term.data.materials.append(mat_connector_blue)

    # RS422 chip
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, 0.04, 0.002))
    chip = bpy.context.active_object
    chip.name = "RS422_Chip"
    chip.scale = (0.003, 0.003, 0.001)
    chip.data.materials.append(mat_ic)

    # LED
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0015, location=(base_x + 0.01, 0.05, 0.003))
    led = bpy.context.active_object
    led.name = "USB_LED"
    led.data.materials.append(mat_led)

# NMEA 2000 T-Connector
def create_n2k_tee():
    base_x = 0

    # Main body
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, 0.04, 0))
    body = bpy.context.active_object
    body.name = "N2K_Tee_Body"
    body.scale = (0.025, 0.012, 0.012)
    body.data.materials.append(mat_n2k)

    # Connectors (Micro-C style)
    connector_positions = [
        (base_x - 0.03, 0.04, 0, 0),
        (base_x + 0.03, 0.04, 0, 0),
        (base_x, 0.055, 0, math.radians(90)),
    ]
    for x, y, z, rot in connector_positions:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.015, location=(x, y, z))
        conn = bpy.context.active_object
        conn.name = "N2K_Connector"
        conn.rotation_euler = (math.radians(90), 0, rot)
        conn.data.materials.append(mat_connector_black)

# NMEA 2000 Backbone Cable
def create_n2k_cable():
    base_x = 0.08

    # Cable
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.08, location=(base_x, 0.04, 0))
    cable = bpy.context.active_object
    cable.name = "N2K_Cable"
    cable.rotation_euler = (0, math.radians(90), 0)
    cable.data.materials.append(mat_cable_blue)

    # Connectors on ends
    for dx in [-0.045, 0.045]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.015, location=(base_x + dx, 0.04, 0))
        conn = bpy.context.active_object
        conn.name = "N2K_Cable_Conn"
        conn.rotation_euler = (0, math.radians(90), 0)
        conn.data.materials.append(mat_connector_black)

# Multi-port NMEA Multiplexer
def create_nmea_mux():
    base_y = -0.04

    # PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, base_y, 0))
    pcb = bpy.context.active_object
    pcb.name = "NMEA_Mux_PCB"
    pcb.scale = (0.045, 0.025, 0.001)
    pcb.data.materials.append(mat_pcb)

    # Input ports (4x NMEA 0183)
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.035, base_y - 0.015 + i*0.01, 0.004))
        port = bpy.context.active_object
        port.name = f"NMEA_In_{i}"
        port.scale = (0.006, 0.003, 0.003)
        port.data.materials.append(mat_connector_blue)

    # Output port (NMEA 2000)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.01, location=(0.04, base_y, 0.005))
    n2k_out = bpy.context.active_object
    n2k_out.name = "N2K_Output"
    n2k_out.rotation_euler = (0, math.radians(90), 0)
    n2k_out.data.materials.append(mat_connector_black)

    # USB port
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.04, base_y + 0.015, 0.003))
    usb = bpy.context.active_object
    usb.name = "Mux_USB"
    usb.scale = (0.005, 0.004, 0.003)
    usb.data.materials.append(mat_silver)

    # Microcontroller
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, base_y, 0.002))
    mcu = bpy.context.active_object
    mcu.name = "Mux_MCU"
    mcu.scale = (0.005, 0.005, 0.001)
    mcu.data.materials.append(mat_ic)

    # Power LED
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.002, location=(0.02, base_y + 0.02, 0.003))
    led = bpy.context.active_object
    led.name = "Mux_LED"
    led.data.materials.append(mat_led)

    # Status LEDs for each port
    for i in range(4):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0015, location=(-0.025, base_y - 0.015 + i*0.01, 0.003))
        led = bpy.context.active_object
        led.name = f"Port_LED_{i}"
        led.data.materials.append(mat_led)

# SeaTalk to NMEA adapter
def create_seatalk_adapter():
    base_x = -0.08
    base_y = -0.04

    # Small PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, base_y, 0))
    pcb = bpy.context.active_object
    pcb.name = "SeaTalk_PCB"
    pcb.scale = (0.015, 0.012, 0.001)
    pcb.data.materials.append(mat_pcb)

    # SeaTalk connector (3-pin)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x - 0.012, base_y, 0.003))
    st = bpy.context.active_object
    st.name = "SeaTalk_Conn"
    st.scale = (0.004, 0.006, 0.003)
    st.data.materials.append(mat_connector_white)

    # NMEA output
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x + 0.012, base_y, 0.003))
    nmea = bpy.context.active_object
    nmea.name = "SeaTalk_NMEA"
    nmea.scale = (0.004, 0.006, 0.003)
    nmea.data.materials.append(mat_connector_blue)

# Power/Ground distribution
def create_power_dist():
    base_x = 0.08
    base_y = -0.04

    # PCB
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, base_y, 0))
    pcb = bpy.context.active_object
    pcb.name = "Power_Dist_PCB"
    pcb.scale = (0.02, 0.02, 0.001)
    pcb.data.materials.append(mat_pcb)

    # Power input
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base_x, base_y + 0.018, 0.004))
    pwr_in = bpy.context.active_object
    pwr_in.name = "Power_Input"
    pwr_in.scale = (0.006, 0.004, 0.003)
    pwr_in.data.materials.append(mat_connector_blue)

    # Distribution terminals
    for i in range(6):
        x = base_x - 0.012 + (i % 3) * 0.012
        y = base_y - 0.01 + (i // 3) * 0.012
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.003))
        term = bpy.context.active_object
        term.name = f"Dist_Term_{i}"
        term.scale = (0.003, 0.003, 0.002)
        term.data.materials.append(mat_connector_blue)

    # Fuse
    bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.015, location=(base_x + 0.01, base_y, 0.005))
    fuse = bpy.context.active_object
    fuse.name = "Fuse"
    fuse.rotation_euler = (0, math.radians(90), 0)
    fuse.data.materials.append(mat_connector_white)

# Create all adapters
create_nmea_usb_adapter()
create_n2k_tee()
create_n2k_cable()
create_nmea_mux()
create_seatalk_adapter()
create_power_dist()

bpy.ops.object.camera_add(location=(0.15, 0.15, 0.12))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(50), 0, math.radians(135))
scene.camera = camera

bpy.ops.object.light_add(type='AREA', location=(0.2, 0.15, 0.2))
key_light = bpy.context.active_object
key_light.data.energy = 40
key_light.data.size = 0.3

bpy.ops.object.light_add(type='AREA', location=(-0.15, -0.1, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 20
fill_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(0, 0, 0.25))
top_light = bpy.context.active_object
top_light.data.energy = 15
top_light.data.size = 0.25

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.03, 0.03, 0.035, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "adapters_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

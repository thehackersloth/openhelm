#!/usr/bin/env python3
"""
OpenHelm Sonar/Depth Transducer Interface Render
Run with: blender --background --python render_sonar.py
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

mat_housing = create_material("Housing", (0.02, 0.02, 0.03), metallic=0.0, roughness=0.4)
mat_bronze = create_material("Bronze", (0.55, 0.35, 0.15), metallic=0.9, roughness=0.35)
mat_transducer = create_material("Transducer", (0.15, 0.15, 0.17), metallic=0.3, roughness=0.3)
mat_pcb = create_material("PCB", (0.0, 0.25, 0.08), metallic=0.0, roughness=0.7)
mat_connector = create_material("Connector", (0.05, 0.05, 0.05), metallic=0.0, roughness=0.3)
mat_cable = create_material("Cable", (0.08, 0.08, 0.1), metallic=0.0, roughness=0.6)
mat_led = create_material("LED", (0.0, 0.8, 1.0), metallic=0.0, roughness=0.2, emission=2.0)

# Thru-hull transducer
def create_transducer():
    # Main housing (bronze thru-hull)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.08, location=(0, 0, 0))
    housing = bpy.context.active_object
    housing.name = "Transducer_Housing"
    housing.data.materials.append(mat_bronze)

    # Transducer face
    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.005, location=(0, 0, -0.0425))
    face = bpy.context.active_object
    face.name = "Transducer_Face"
    face.data.materials.append(mat_transducer)

    # Mounting flange
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=0.008, location=(0, 0, 0.025))
    flange = bpy.context.active_object
    flange.name = "Mounting_Flange"
    flange.data.materials.append(mat_bronze)

    # Lock nut
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.03, depth=0.012, location=(0, 0, 0.045))
    nut = bpy.context.active_object
    nut.name = "Lock_Nut"
    nut.data.materials.append(mat_bronze)

# Interface module (electronics box)
def create_interface_module():
    # Box
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1, 0, 0.03))
    box = bpy.context.active_object
    box.name = "Interface_Module"
    box.scale = (0.04, 0.06, 0.02)
    box.data.materials.append(mat_housing)

    # PCB visible
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1, 0, 0.025))
    pcb = bpy.context.active_object
    pcb.name = "PCB"
    pcb.scale = (0.035, 0.05, 0.001)
    pcb.data.materials.append(mat_pcb)

    # Status LED
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.003, location=(0.12, 0.04, 0.042))
    led = bpy.context.active_object
    led.name = "Status_LED"
    led.data.materials.append(mat_led)

# Cables
def create_cables():
    # Transducer cable
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.06, location=(0.04, 0, 0.05))
    cable1 = bpy.context.active_object
    cable1.name = "Transducer_Cable"
    cable1.rotation_euler = (0, math.radians(90), 0)
    cable1.data.materials.append(mat_cable)

    # Data output cable
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.05, location=(0.1, -0.085, 0.03))
    cable2 = bpy.context.active_object
    cable2.name = "Data_Cable"
    cable2.rotation_euler = (math.radians(90), 0, 0)
    cable2.data.materials.append(mat_cable)

# Connectors on interface box
def create_connectors():
    # Transducer input
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.008, location=(0.06, 0, 0.03))
    conn1 = bpy.context.active_object
    conn1.name = "Transducer_Connector"
    conn1.rotation_euler = (0, math.radians(90), 0)
    conn1.data.materials.append(mat_connector)

    # NMEA output
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1, -0.062, 0.03))
    conn2 = bpy.context.active_object
    conn2.name = "NMEA_Connector"
    conn2.scale = (0.006, 0.003, 0.005)
    conn2.data.materials.append(mat_connector)

create_transducer()
create_interface_module()
create_cables()
create_connectors()

bpy.ops.object.camera_add(location=(0.2, -0.15, 0.12))
camera = bpy.context.active_object
camera.rotation_euler = (math.radians(55), 0, math.radians(55))
scene.camera = camera

bpy.ops.object.light_add(type='AREA', location=(0.25, -0.2, 0.2))
key_light = bpy.context.active_object
key_light.data.energy = 35
key_light.data.size = 0.25

bpy.ops.object.light_add(type='AREA', location=(-0.1, 0.15, 0.15))
fill_light = bpy.context.active_object
fill_light.data.energy = 18
fill_light.data.size = 0.2

bpy.ops.object.light_add(type='AREA', location=(0.05, 0, 0.25))
top_light = bpy.context.active_object
top_light.data.energy = 12
top_light.data.size = 0.2

world = bpy.data.worlds['World']
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.02, 0.05, 0.1, 1)

output_path = os.path.dirname(os.path.abspath(__file__))
scene.render.filepath = os.path.join(output_path, "sonar_render.png")
bpy.ops.render.render(write_still=True)

print(f"Render saved to: {scene.render.filepath}")

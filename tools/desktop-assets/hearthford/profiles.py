"""Render the exported GLBs in solid ink at a single orthographic scale (Blender 5.3)."""
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
world = bpy.data.worlds.new('Paper')
scene.world = world
world.use_nodes = True
world.node_tree.nodes.get('Background').inputs[0].default_value = (.936, .88, .763, 1.)
scene.view_settings.view_transform = 'Standard'
ink = bpy.data.materials.new('Ink')
ink.use_nodes = True
shader = ink.node_tree.nodes.new('ShaderNodeEmission')
shader.inputs[0].default_value = (.024, .032, .036, 1)
ink.node_tree.links.new(shader.outputs[0],ink.node_tree.nodes.get('Material Output').inputs[0])

# Camera west of the bridge, looking down the lane. The next two bays
# show the short and long elevations, as in the scene.
eye = Vector((-1,-1,1.24)).normalized()
rot = (-eye).to_track_quat('-Z','Y')
right = rot @ Vector((1,0,0))
up = rot @ Vector((0,1,0))
camera = bpy.data.cameras.new('Review')
camera.type = 'ORTHO'
camera.ortho_scale = 22.6
cam = bpy.data.objects.new('Review',camera)
scene.collection.objects.link(cam)
cam.rotation_euler = rot.to_euler()
cam.location = eye * 40 + up * 1.40
scene.camera = cam
for role,x,turn in [
    ('town_center_west_europe_castle',-7.52,1), ('market_west_europe',-2.40,0),
    ('house_west_europe',1.65,0), ('house_west_europe_v3',4.98,0),
    ('house_west_europe_v2',8.41,1)
]:
    path = ROOT/'tmp/saint/p0/keel/building-atlases'/f'v2_{role}.glb'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=False)
    model, = (o for o in bpy.context.selected_objects if o.type=='MESH')
    model.data.materials[0] = ink
    model.location = right*x
    model.rotation_euler.z -= turn*1.5707963
scene.render.engine = 'CYCLES'
scene.cycles.samples = 5
scene.cycles.use_denoising = False
scene.render.resolution_x,scene.render.resolution_y = 1420,474
scene.render.resolution_percentage = 100
scene.render.filepath = str(ROOT/'dist/hearthford/Profiles.png')
bpy.ops.render.render(write_still=True)

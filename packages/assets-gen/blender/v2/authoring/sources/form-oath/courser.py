"""Publish only the courser collection and a matching studio as an independent master."""

import sys
from pathlib import Path

import bpy

folder = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(str(folder / "Knight.blend")) as (src, dst):
    dst.collections = ["02 • Courser"]
    dst.objects = ["Day", "Fill", "Bounce", "Study"]
    dst.worlds = src.worlds
scene.collection.children.link(dst.collections[0])
for o in dst.objects:
    scene.collection.objects.link(o)
scene.camera = bpy.data.objects["Study"]
scene.camera.data.ortho_scale = 3.26
scene.world = dst.worlds[0]
scene.render.engine = "CYCLES"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 1500
scene.cycles.samples = 24
scene.cycles.use_denoising = True
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.overlay.show_overlays = False
        r = area.spaces.active.region_3d
        r.view_location = (0, -0.2, 1.1)
        r.view_distance = 4.0
        r.view_rotation = scene.camera.rotation_euler.to_quaternion()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Courser.blend"), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(folder / "Courser.blend"))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
assert len(meshes) == 6 and all("Destrier" in o.name for o in meshes)
print("CHECK Courser", sum(len(o.data.loop_triangles) for o in meshes))

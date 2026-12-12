"""Orthographic, matched-scale front/rear comparisons of two packed atlases."""
import bpy
import numpy as np
from mathutils import Matrix, Vector

from review_building_atlas import collect, pbr_studio, team_paint


def comparison(ids, before, after, target):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = bpy.context.scene
    blue = team_paint("Team palette", "#2e61aa")
    tint = tuple(blue.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)
    # Each row: old front, new front, old rear, new rear.
    for row, key in enumerate(ids):
        sides = [collect(folder / (key + ".glb"), stage, True, tint) for folder in (before, after)]
        for aspect, pair in enumerate(zip(*sides, strict=True)):
            samples = np.concatenate([side[2] for side in pair])
            lo, hi = samples.min(axis=0), samples.max(axis=0)
            fit = .92 / max((hi - lo)[:2])
            for col, (axes, clones, _) in enumerate(pair):
                anchor = (aspect * 2 + col + .5, len(ids) - row - .5, 0)
                frame = Matrix.Translation(anchor) @ Matrix.Scale(fit, 4)
                frame = frame @ Matrix.Translation(-Vector((lo + hi) / 2)) @ axes.to_4x4()
                for mesh, world in clones:
                    obj = bpy.data.objects.new(key, mesh)
                    stage.collection.objects.link(obj)
                    obj.matrix_world = frame @ world
    pbr_studio(stage)
    cam = bpy.data.objects.new("Matched lens", bpy.data.cameras.new("Matched lens"))
    stage.collection.objects.link(cam)
    cam.location = (2, len(ids) * .5, 12)
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(4, len(ids))
    stage.camera = cam
    stage.render.engine = "CYCLES"
    stage.cycles.samples, stage.cycles.max_bounces = 4, 2
    stage.cycles.use_denoising = True
    stage.render.threads_mode = "FIXED"
    stage.render.threads = 2
    stage.render.resolution_x, stage.render.resolution_y = 1440, 360 * len(ids)
    stage.render.resolution_percentage = 100
    stage.render.image_settings.file_format = "PNG"
    stage.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)

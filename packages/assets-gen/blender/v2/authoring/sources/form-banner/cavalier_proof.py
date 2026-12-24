"""Blender -P cavalier_proof.py -- <stage>. Illustrate decoded VAT, not high-poly proxies."""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cavalier_audit import read

stage = Path(sys.argv[-1])
p, g, f, q, clips = read(stage)
low = np.load(stage / "Cavalier.npz")
team = np.load(stage / "CavalierMap.npz")["team"]
scene = bpy.context.scene
for ob in list(scene.objects):
    if ob.type == "MESH":
        bpy.data.objects.remove(ob, do_unlink=True)
mesh = bpy.data.meshes.new("Field")
mesh.from_pydata(p.tolist(), [], f.tolist())
uv = low["uv"].copy()
uv[:, 1] = 1 - uv[:, 1]
mesh.uv_layers.new().data.foreach_set("uv", uv[f].astype("f").ravel())
mesh.polygons.foreach_set("material_index", team[f[:, 0]].astype("i"))
mesh.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
ob = bpy.data.objects.new("Field", mesh)
scene.collection.objects.link(ob)
for field in [False, True]:
    mat = bpy.data.materials.new("Dye")
    mesh.materials.append(mat)
    mat.use_nodes = True
    graph = mat.node_tree
    link = graph.links.new
    bs = graph.nodes.get("Principled BSDF")
    if field:
        bs.inputs["Base Color"].default_value = (0.024, 0.061, 0.227, 1)
    else:
        tx = graph.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(stage / "Cavalier-color.png"))
        link(tx.outputs[0], bs.inputs["Base Color"])
    geom = graph.nodes.new("ShaderNodeNewGeometry")
    mask = graph.nodes.new("ShaderNodeMixShader")
    trans = graph.nodes.new("ShaderNodeBsdfTransparent")
    link(geom.outputs["Backfacing"], mask.inputs[0])
    link(bs.outputs[0], mask.inputs[1])
    link(trans.outputs[0], mask.inputs[2])
    link(mask.outputs[0], graph.nodes.get("Material Output").inputs[0])
mesh.polygons.foreach_set("material_index", team[f[:, 0]].astype("i"))
scene.cycles.device = "CPU"
scene.cycles.samples = 4
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100
scene.render.resolution_x = 656
scene.render.resolution_y = 632
scene.render.use_persistent_data = True
for name, i, direction, focus, scale in [
    ("idle", 0, (4, -2.5, 1), (0, -0.085, 2.1), 4.69),
    ("walk", 2, (2, -4, 1.5), (0, -0.1, 2.0), 4.8),
    ("run", 6, (4, 1, 1.6), (0, -0.08, 1.88), 4.49),
    ("charge", 12, (-5, 0.1, 2), (-0.2, -0.55, 1.31), 4.79),
    ("attack", 25, (4, -2, 2), (0, -0.55, 1.35), 4.73),
    ("recoil", 10, (4, -0.15, 1), (0, -0.31, 1.92), 4.59),
    ("pole", 0, (-3, -4, 1.3), (-0.47, -0.18, 2.09), 0.86),
    ("bit", 0, (4, -0.15, 1.4), (0.1, -0.67, 1.84), 1.88),
    ("death", 46, (2, -2, 5), (0.26, -0.58, 0.37), 4.91),
]:
    clip = "idle" if name in ("pole", "bit") else name
    mesh.vertices.foreach_set("co", q[clips[clip]][i].astype("f").ravel())
    mesh.update()
    scene.camera.location = Vector(focus) + Vector(direction)
    scene.camera.data.ortho_scale = scale
    scene.camera.rotation_euler = (
        (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    )
    scene.render.filepath = str(stage / (name + ".png"))
    bpy.ops.render.render(write_still=True)

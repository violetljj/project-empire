"""Blender -P shuo_proof.py -- <stage>. CPU proof of the decoded atlas, with backface culling."""

import os
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ["banner", "oath", "guard"]]
from forge import view
from shuo_audit import read


def proof(stage):
    p, _, t, q, clips = read(stage)
    root = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
    bpy.ops.wm.open_mainfile(filepath=str(root / "Shuo.blend"))
    scene = bpy.context.scene
    for ob in list(scene.objects):
        if ob.type == "MESH":
            ob.hide_render = True
    mesh = bpy.data.meshes.new("Shuo · issued")
    mesh.from_pydata(p.tolist(), [], t.tolist())
    uv = np.load(stage / "Knight.npz")["uv"]
    uv[:, 1] = 1 - uv[:, 1]
    mesh.uv_layers.new().data.foreach_set("uv", uv[t].astype("f").ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    scene.collection.objects.link(bpy.data.objects.new("Knight", mesh))
    col = mesh.color_attributes.new(name="Team", domain="POINT", type="FLOAT_COLOR")
    colors = np.ones((len(p), 4), "f")
    colors[np.load(stage / "KnightMap.npz")["team"].astype(bool), :3] = [0.284, 0.714, 2.43]
    col.data.foreach_set("color", colors.ravel())
    mat = bpy.data.materials.new("Jade")
    mesh.materials.append(mat)
    mat.use_nodes = True
    graph = mat.node_tree
    node = graph.nodes.new
    link = graph.links.new
    bs = graph.nodes.get("Principled BSDF")
    tex = node("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(stage / "Knight-color.png"))
    tint = node("ShaderNodeVertexColor")
    tint.layer_name = "Team"
    mul = node("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1
    link(tex.outputs[0], mul.inputs[1])
    link(tint.outputs[0], mul.inputs[2])
    link(mul.outputs[0], bs.inputs["Base Color"])
    orm = node("ShaderNodeTexImage")
    orm.image = bpy.data.images.load(str(stage / "Knight-surface.png"))
    orm.image.colorspace_settings.name = "Non-Color"
    channels = node("ShaderNodeSeparateXYZ")
    link(orm.outputs[0], channels.inputs[0])
    link(channels.outputs[1], bs.inputs["Roughness"])
    link(channels.outputs[2], bs.inputs["Metallic"])
    mix = node("ShaderNodeMixShader")
    link(node("ShaderNodeNewGeometry").outputs["Backfacing"], mix.inputs[0])
    link(bs.outputs[0], mix.inputs[1])
    link(node("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
    link(mix.outputs[0], graph.nodes.get("Material Output").inputs[0])
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    for clip, frame, yaw, pitch, focus, scale, w, h in [
        ("charge", 10, -83, 8, (-0.2, -0.535, 1.31), 4.93, 1030, 634),
        ("idle", 0, 51, 9, (0, -0.19, 2.07), 4.46, 730, 900),
        ("attack", 25, -41, 41, (0, -0.55, 1.31), 4.78, 810, 722),
    ]:
        mesh.vertices.foreach_set("co", q[clips[clip]][frame].astype("f").ravel())
        mesh.update()
        view(scene, focus, yaw, pitch, scale, w, h)
        scene.render.filepath = str(root / ("ShuoVAT_" + clip + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    proof(Path(sys.argv[-1]).resolve())

"""CPU contact strip: indexed issue model and 2048² paint, decoded VAT, not master pose."""

import os
import sys
from pathlib import Path

import bpy
import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from forge import view


def review(stage):
    master = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Jade" / "Nu.blend"
    bpy.ops.wm.open_mainfile(filepath=str(master))
    sc = bpy.context.scene
    for obj in list(sc.objects):
        if obj.type == "MESH":
            obj.hide_render = True
    sc.cycles.device = "CPU"
    sc.cycles.samples = 4
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.render.use_persistent_data = True
    poses = np.load(stage / "shots.npy")
    src = np.load(stage / "Arbalest.npz")
    points = poses[0]
    mesh = bpy.data.meshes.new("Arbalest • LOD0")
    mesh.from_pydata(points.tolist(), [], src["f"].tolist())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    geom = bpy.data.objects.new("Arbalest", mesh)
    sc.collection.objects.link(geom)
    uv = src["uv"]
    uv[:, 1] = 1 - uv[:, 1]
    mesh.uv_layers.new()
    mesh.uv_layers.active.data.foreach_set("uv", uv[src["f"].ravel()].ravel())
    blue = mesh.color_attributes.new(name="Company", domain="POINT", type="FLOAT_COLOR")
    cols = np.ones((len(points), 4), "f")
    cols[np.load(stage / "ArbalestMap.npz")["team"].astype(bool), :3] = [
        0.236,
        0.57,
        1.88,
    ]
    blue.data.foreach_set("color", cols.ravel())
    mat = bpy.data.materials.new("Issue")
    mesh.materials.append(mat)
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes["Principled BSDF"]
    color = tree.nodes.new("ShaderNodeTexImage")
    color.image = bpy.data.images.load(str(stage / "Arbalest-color.png"))
    tint = tree.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Company"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    tree.links.new(color.outputs[0], mix.inputs[1])
    tree.links.new(tint.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], bs.inputs["Base Color"])
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(stage / "Arbalest-surface.png"))
    texture.image.colorspace_settings.name = "Non-Color"
    channels = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(texture.outputs[0], channels.inputs[0])
    for i, k in [(1, "Roughness"), (2, "Metallic")]:
        tree.links.new(channels.outputs[i], bs.inputs[k])
    for i in [0, 37, 40, 60]:
        mesh.vertices.foreach_set("co", poses[i].ravel())
        mesh.update()
        yaw = -69 if i in (37, 40) else -24
        focus = (0, -0.49, 1.303) if i in (37, 40) else (0.05, -0.23, 1.32)
        if i == 60:
            focus = (0.196, -0.31, 1.27)
        view(sc, focus, yaw, 17, 2.04, 660, 520)
        sc.render.filepath = str(stage / f"NuPose{i}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    review(Path(sys.argv[-1]).resolve())

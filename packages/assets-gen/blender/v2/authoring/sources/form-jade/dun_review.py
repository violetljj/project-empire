"""Visual contact check using the indexed field mesh and its 16 bit poses."""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from dun_check import decode
from forge import view


def proof(root, stage):
    poses, clips = decode(stage)
    src = np.load(stage / "Warden.npz")
    mask = np.load(stage / "WardenMap.npz")["team"]
    bpy.ops.wm.open_mainfile(filepath=str(root / "Dun.blend"))
    sc = bpy.context.scene
    for obj in sc.objects:
        if obj.type == "MESH":
            obj.hide_render = True
    sc.render.use_persistent_data = True
    sc.cycles.device = "CPU"
    sc.cycles.samples = 3
    sc.cycles.max_bounces = 2
    sc.cycles.use_denoising = True
    sc.render.resolution_percentage = 100
    mat = bpy.data.materials.new("Dun field")
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get("Principled BSDF")

    def texture(name):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(stage / f"Warden-{name}.png"))
        if name != "color":
            node.image.colorspace_settings.name = "Non-Color"
        return node.outputs[0]

    tint = tree.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Silk"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    link = tree.links.new
    link(texture("color"), mix.inputs[1])
    link(tint.outputs[0], mix.inputs[2])
    link(mix.outputs[0], bs.inputs["Base Color"])
    channels = tree.nodes.new("ShaderNodeSeparateXYZ")
    link(texture("surface"), channels.inputs[0])
    for k, key in [(1, "Roughness"), (2, "Metallic")]:
        link(channels.outputs[k], bs.inputs[key])
    n = tree.nodes.new("ShaderNodeNormalMap")
    link(texture("normal"), n.inputs["Color"])
    link(n.outputs[0], bs.inputs["Normal"])
    uv = src["uv"]
    uv[:, 1] = 1 - uv[:, 1]

    def build(t):
        mesh = bpy.data.meshes.new("Dun")
        mesh.from_pydata(src["p"].tolist(), [], t.tolist())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
        layer = mesh.uv_layers.new()
        layer.data.foreach_set("uv", uv[t.ravel()].ravel())
        attr = mesh.color_attributes.new(name="Silk", domain="POINT", type="FLOAT_COLOR")
        rgba = np.ones((len(mask), 4), "f")
        rgba[mask, :3] = [0.2, 0.86, 2.68]
        attr.data.foreach_set("color", rgba.ravel())
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("Dun", mesh)
        sc.collection.objects.link(obj)
        return obj

    obj = build(src["f"])
    attack = next(c["firstFrame"] for c in clips if c["name"] == "attack")
    for key, i, yaw, tilt, scale, target in [
        ("Idle", 0, -36, 8, 2.11, (0, -0.17, 0.948)),
        ("Guard", attack + 10, -22, 12, 2.4, (0, -0.31, 0.98)),
        ("Cut", attack + 24, -58, 22, 2.23, (0, -0.59, 0.94)),
        ("Grip", 0, 126, 11, 0.38, (0.411, -0.31, 1.10)),
        ("Right", 0, -103, 6, 0.369, (-0.325, -0.14, 0.856)),
        ("Far", 0, -36, 8, 2.11, (0, -0.17, 0.948)),
    ]:
        if key == "Far":
            obj.hide_render = True
            obj = build(np.load(stage / "WardenRanks.npz")["lod3"].reshape(-1, 3))
        obj.data.vertices.foreach_set("co", poses[i].astype("f").ravel())
        obj.data.update()
        view(sc, target, yaw, tilt, scale, 570, 570)
        sc.render.filepath = str(stage / f"{key}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    proof(*map(Path, sys.argv[-2:]))

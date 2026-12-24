"""Visual contact check using the indexed field mesh and its 16 bit poses."""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from di_audit import decode
from forge import view


def proof(root, stage):
    poses, clips = decode(stage)
    src = np.load(stage / "Regent.npz")
    mask = np.load(stage / "RegentMap.npz")["team"]
    bpy.ops.wm.open_mainfile(filepath=str(root / "Di.blend"))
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
    mat = bpy.data.materials.new("Di field")
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get("Principled BSDF")

    def texture(name):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(stage / f"Regent-{name}.png"))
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
        mesh = bpy.data.meshes.new("Di")
        mesh.from_pydata(src["p"].tolist(), [], t.tolist())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
        layer = mesh.uv_layers.new()
        layer.data.foreach_set("uv", uv[t.ravel()].ravel())
        attr = mesh.color_attributes.new(name="Silk", domain="POINT", type="FLOAT_COLOR")
        rgba = np.ones((len(mask), 4), "f")
        rgba[mask, :3] = [0.2, 0.86, 2.68]
        attr.data.foreach_set("color", rgba.ravel())
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("Di", mesh)
        sc.collection.objects.link(obj)
        return obj

    obj = build(src["f"])
    start = {c["name"]: c["firstFrame"] for c in clips}
    for key, i, yaw, tilt, scale, target in [
        ("Idle", 0, 13, 5, 2.08, (0, -0.15, 0.94)),
        ("Bow", start["attack"] + 27, -57, 17, 2.13, (0, -0.28, 0.91)),
        ("Walk", start["walk"] + 2, 78, 7, 2.13, (0, -0.28, 0.89)),
        ("Run", start["run"] + 7, -32, 7, 2.13, (0, -0.23, 0.89)),
        ("Turn", start["attack"] + 22, 26, 7, 2.13, (0, -0.28, 0.91)),
        ("Far", 0, 13, 5, 2.08, (0, -0.15, 0.94)),
    ]:
        if key == "Far":
            obj.hide_render = True
            obj = build(np.load(stage / "RegentRanks.npz")["lod3"].reshape(-1, 3))
        obj.data.vertices.foreach_set("co", poses[i].astype("f").ravel())
        obj.data.update()
        view(sc, target, yaw, tilt, scale, 430, 614)
        sc.render.filepath = str(stage / f"{key}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    proof(*map(Path, sys.argv[-2:]))

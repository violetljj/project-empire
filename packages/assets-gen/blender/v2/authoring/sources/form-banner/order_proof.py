"""Inspect the disk-decoded VAT against the issued UV atlas under the studio lights."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here.parent / "form-guard"), str(here.parents[4] / "vat")]
from codec import decode_normals, decode_positions, frame_from_atlas, read_png
from forge import view

out, stage = map(Path, sys.argv[sys.argv.index("--") + 1 :])
bpy.ops.wm.open_mainfile(filepath=str(out / "Order.blend"))
scene = bpy.context.scene
for obj in scene.objects:
    if obj.type == "MESH":
        obj.hide_render = True
folder = stage / "issued/desktop/vat/v2_hospitaller_standard_west_europe"
meta = json.loads((folder / "vat.json").read_text())
bounds = meta["bounds"]
lo, hi = map(np.array, [bounds["min"], bounds["max"]])
atlas = meta["atlas"]


def load(key, n):
    return read_png(folder / (key + ".png")).reshape(
        atlas["vertexLanes"], meta["frames"], atlas["width"], n
    )


position, normal = load("positions", 3), load("normals", 2)
mesh = np.load(stage / "Order.npz")
uv = mesh["uv"].copy()
uv[:, 1] = 1 - uv[:, 1]
tri = mesh["f"]
team = np.load(stage / "OrderMap.npz")["team"]
mat = bpy.data.materials.new("Campaign studio")

nodes = mat.node_tree.nodes
dye = nodes.new("ShaderNodeTexImage")
dye.image = bpy.data.images.load(str(stage / "Order-color.png"))
mat.node_tree.links.new(dye.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
blue = bpy.data.materials.new("Kingdom dye")
blue.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.025, 0.136, 0.38, 1)

for i, (frame, angle) in enumerate([(21, 18), (102, 146), (120, 44), (159, 3)]):

    def local(v):
        return v[:, [0, 2, 1]] * [1, -1, 1]

    p = local(decode_positions(frame_from_atlas(position, frame, len(uv)), lo, hi - lo)) * 2
    n = local(decode_normals(frame_from_atlas(normal, frame, len(uv))))
    geo = bpy.data.meshes.new("Atlas " + str(frame))
    geo.from_pydata(p.tolist(), [], tri.tolist())
    geo.update()
    geo.materials.append(mat)
    geo.materials.append(blue)
    geo.polygons.foreach_set("material_index", team[tri[:, 0]].astype("i"))
    geo.polygons.foreach_set("use_smooth", np.ones(len(tri), bool))
    geo.normals_split_custom_set_from_vertices(n.tolist())
    geo.uv_layers.new().data.foreach_set("uv", uv[tri].astype("f").ravel())
    ob = bpy.data.objects.new("Pose", geo)
    scene.collection.objects.link(ob)
    ob.rotation_euler[2] = np.deg2rad(-angle)
    x = p[:, 0] * np.cos(np.deg2rad(angle)) + p[:, 1] * np.sin(np.deg2rad(angle))
    ob.location.x = (i - 1.5) * 1.565 - (x.min() + x.max()) / 2
view(scene, (0, 0, 1.30), 0, 4, 6.6, 1820, 847)
scene.cycles.device = "CPU"
scene.cycles.samples = 4
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100
scene.render.filepath = str(out / "OrderMotion.png")
bpy.ops.render.render(write_still=True)

"""Blender: -- STAGE BANNER. Studio review from decoded production VAT, not the master."""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-guard"),
    str(here.parents[4] / "vat"),
]
from codec import decode_normals, read_png
from forge import view
from heraldpike_check import ASSET, ROLE, read

stage, out = map(Path, sys.argv[-2:])
bpy.ops.wm.open_mainfile(filepath=str(out / (ROLE + ".blend")))
scene = bpy.context.scene
for ob in scene.objects:
    if ob.type == "MESH":
        ob.hide_render = True
meta, pos = read(stage)
file = stage / "issued" / "desktop" / "vat" / ASSET / "normals.png"
raw = read_png(file).reshape(-1, len(pos), meta["atlas"]["width"], 2)
raw = raw.transpose(1, 0, 2, 3).reshape(len(pos), -1, 2)[:, : pos.shape[1]]
mesh = np.load(stage / (ROLE + ".npz"))
ranks = np.load(stage / (ROLE + "Ranks.npz"))
cloth = np.load(stage / (ROLE + "Map.npz"))["team"]
uv = mesh["uv"].copy()
uv[:, 1] = 1 - uv[:, 1]
skin = bpy.data.materials.new("Atlas")
tex = skin.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(stage / (ROLE + "-color.png")))
skin.node_tree.links.new(
    tex.outputs["Color"], skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
)
dye = bpy.data.materials.new("Guard blue")
dye.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
    0.032,
    0.095,
    0.304,
    1,
)
clips = {r["name"]: r["firstFrame"] for r in meta["clips"]}


def sheet(name, poses, scale, focus, width, height):
    objs = []
    for x, clip, frame, angle, tier in poses:
        i = clips[clip] + frame
        xyz = pos[i]
        normal = decode_normals(raw[i])[:, [0, 2, 1]] * [1, -1, 1]
        f = mesh["f"] if not tier else ranks[f"lod{tier}"].reshape(-1, 3)
        geo = bpy.data.meshes.new(clip)
        geo.from_pydata(xyz.tolist(), [], f.tolist())
        geo.update()
        geo.materials.append(skin)
        geo.materials.append(dye)
        geo.polygons.foreach_set("material_index", cloth[f[:, 0]].astype("i"))
        geo.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        geo.normals_split_custom_set_from_vertices(normal.tolist())
        geo.uv_layers.new().data.foreach_set("uv", uv[f].astype("f").ravel())
        item = bpy.data.objects.new(clip, geo)
        scene.collection.objects.link(item)
        item.rotation_euler.z = -np.deg2rad(angle)
        span = xyz[:, 0] * np.cos(np.deg2rad(angle)) + xyz[:, 1] * np.sin(
            np.deg2rad(angle)
        )
        item.location.x = x - (span.min() + span.max()) / 2
        objs.append(item)
    view(scene, focus, 0, 4, scale, width, height)
    scene.cycles.device = "CPU"
    scene.cycles.samples = 3
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out / (ROLE + name + ".png"))
    bpy.ops.render.render(write_still=True)
    for item in objs:
        item.hide_render = True


sheet(
    "Motion",
    [
        (-3.12, "idle", 23, 1, 0),
        (-1.44, "run", 5, -34, 0),
        (0.85, "attack", 22, 71, 0),
        (3.13, "brace", 28, 32, 0),
    ],
    8.05,
    (0, 0, 1.356),
    2200,
    843,
)
sheet(
    "Ranks",
    [(x, "idle", 26, 9, i) for i, x in enumerate((-2.25, -0.75, 0.75, 2.25))],
    6.1,
    (0, 0, 1.356),
    1440,
    708,
)

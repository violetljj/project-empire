"""Review decoded VAT frames against actual issue atlas; output proof panels only in Stage."""

import json
import os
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
    str(here.parent / "form-oath"),
]
from codec import read_png
from contacts import transfer
from forge import view
from heraldbow_issue import ID, ROLE
from motion_arms import GRIP
from motion_math import limbs


def decode(stage):
    location = stage / "issued/desktop/vat" / ID
    meta = json.loads((location / "vat.json").read_text())
    count, width = meta["frames"], meta["atlas"]["width"]
    atlas = read_png(location / "positions.png").reshape(-1, count, width, 3)
    packed = atlas.transpose(1, 0, 2, 3).reshape(count, -1, 3)[:, : meta["vertices"]]
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    poses = lo + (hi - lo) * packed / 65535
    return meta, poses[:, :, [0, 2, 1]] * [2, -2, 2]


def audit(stage, p, g, meta, poses):
    stats = {}
    for clip in meta["clips"]:
        k = clip["name"]
        first = clip["firstFrame"]
        take = poses[first : first + clip["frameCount"]]
        stats[k] = {}
        if k == "death":
            continue
        if k in ("walk", "run"):
            for side, sign in [("l", 1), ("r", -1)]:
                idx = g == "foot_" + side
                ankle = limbs(sign, False)[1][2]
                phase = (np.linspace(0, 1, len(take))[:-1] + (0.5 if sign < 0 else 0)) % 1
                station = 0.354 if k == "walk" else 0.325
                speeds = []
                for toe in [True, False]:
                    stance = (phase < station) & ((phase >= 0.4 * station) == toe)
                    contact = ankle + np.array([0, -0.199 if toe else 0.047, -ankle[2]])
                    support = transfer(p[idx], take[np.flatnonzero(stance)][:, idx], contact)
                    speeds.extend(np.diff(support[:, 1]) * 15)
                stats[k][side] = [min(speeds), max(speeds)]
                assert max(abs(np.array(speeds) - 1.92)) < 0.001
        idx = np.linalg.norm(p - GRIP, axis=1) < 0.053

        def grip(key, idx=idx, take=take):
            ids = idx & (g == key)
            return transfer(p[ids], take[:, ids], GRIP)

        stats[k]["grip_mm"] = float(np.linalg.norm(grip("hand_l") - grip("prop_l"), axis=1).max() * 1000)
        assert stats[k]["grip_mm"] < 0.1
        if k == "attack":

            def ring(key, index, value, take=take):
                subset = np.flatnonzero((g == key) & (abs(p[:, index] - value) < 1e-5))
                subset = subset[np.unique(p[subset], axis=0, return_index=True)[1]]
                return take[:, subset].mean(1)

            nock = ring("arrow", 1, 0)
            latch = ring("string", 2, 1.04)
            stats[k]["nock_mm"] = float(np.linalg.norm(nock - latch, axis=1).max() * 1000)
            assert stats[k]["nock_mm"] < 0.1
            flight = ring("arrow", 1, -0.783) - nock
            aim = flight[24:28]
            direction = aim / np.linalg.norm(aim, axis=1, keepdims=True)
            stats[k]["aim_degrees"] = float(np.degrees(np.arccos(-direction[:, 1])).max())
            fingers = take[:, g == "hand_r"]
            gap = np.linalg.norm(fingers - latch[:, None, :], axis=2).min(1)
            stats[k]["nearest_draw_finger_mm"] = float(gap[12:28].max() * 1000)
            stats[k]["loose_clearance_mm"] = float(gap[28] * 1000)
            assert gap[12:28].max() < 0.011 and gap[28] > 0.1
            assert stats[k]["aim_degrees"] < 3
    print(stats, flush=True)
    (stage / "decoded.json").write_text(json.dumps(stats, indent=2))


def panels(stage):
    master = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Banner" / (ROLE + ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.hide_render = True
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    low = np.load(stage / (ROLE + ".npz"))
    p, g, f, uv = [low[k] for k in ("p", "groups", "f", "uv")]
    meta, poses = decode(stage)
    audit(stage, p.astype(float), g, meta, poses)
    if "--audit" in sys.argv:
        return
    mesh = bpy.data.meshes.new(ROLE)
    mesh.from_pydata(p.tolist(), [], f.tolist())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    scene.collection.objects.link(bpy.data.objects.new(ROLE, mesh))
    uv[:, 1] = 1 - uv[:, 1]
    mesh.uv_layers.new()
    mesh.uv_layers.active.data.foreach_set("uv", uv[f.ravel()].ravel())
    material = bpy.data.materials.new("White Chevron")
    mesh.materials.append(material)
    material.use_nodes = True
    tree = material.node_tree
    bs = tree.nodes["Principled BSDF"]
    team = mesh.color_attributes.new(name="Field", domain="POINT", type="FLOAT_COLOR")
    colors = np.ones((len(p), 4), "f")
    colors[np.load(stage / (ROLE + "Map.npz"))["team"].astype(bool), :3] = [0.198, 0.61, 2.24]
    team.data.foreach_set("color", colors.ravel())
    ink = tree.nodes.new("ShaderNodeVertexColor")
    ink.layer_name = team.name
    atlas = tree.nodes.new("ShaderNodeTexImage")
    atlas.image = bpy.data.images.load(str(stage / (ROLE + "-color.png")))
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    tree.links.new(ink.outputs[0], mix.inputs[1])
    tree.links.new(atlas.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], bs.inputs["Base Color"])
    start = next(k["firstFrame"] for k in meta["clips"] if k["name"] == "attack")
    for i in [0, 14, 26, 28, 31, 39]:
        mesh.vertices.foreach_set("co", poses[start + i].astype("f").ravel())
        mesh.update()
        view(scene, (-0.144, -0.244, 1.342), -61 if i else -24, 8, 1.681, 630, 532)
        scene.render.filepath = str(stage / f"shot{i}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    panels(Path(sys.argv[-1]))

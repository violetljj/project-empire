"""Reopen saved masters and inspect the evaluated body, pose and garment drivers."""

import hashlib
import json
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def coords(mesh):
    vertices = np.empty((len(mesh.vertices), 3), dtype="f")
    mesh.vertices.foreach_get("co", vertices.ravel())
    assert np.isfinite(vertices).all()
    return vertices


def wrist_spin(rig, side):
    def rotation(name):
        b = rig.pose.bones[name + side]
        return b.matrix.to_quaternion() @ b.bone.matrix_local.to_quaternion().inverted()

    a, p = rotation("lowerarm"), rotation("hand")
    axis = rig.data.bones["middle_01" + side].head_local - rig.data.bones["hand" + side].head_local
    straight = (a @ axis).rotation_difference(p @ axis) @ a
    delta = p @ straight.inverted()
    return round(float(np.degrees(2 * np.arccos(np.clip(abs(delta.w), 0, 1)))), 2)


def hand_overlaps(tree, skin):
    groups = {
        g.index
        for g in skin.vertex_groups
        if g.name.startswith(("hand_", "index_", "middle_", "pinky_", "ring_", "thumb_"))
    }
    data = skin.data

    def involved(i):
        return any(
            g.group in groups and g.weight > 0.4
            for v in data.polygons[i].vertices
            for g in data.vertices[v].groups
        )

    return sum(1 for a, b in tree.overlap(tree) if a < b and (involved(a) or involved(b)))


def validate(out, sex):
    bpy.ops.wm.open_mainfile(filepath=str(out / (sex + ".blend")))
    body = bpy.data.objects[sex + ".Body"]
    clothing = bpy.data.objects[sex + ".Tailoring"]
    rig = bpy.data.objects[sex + ".Rig"]
    scene = bpy.context.scene
    finish = bpy.data.objects.get(sex + ".Finish")
    if finish:
        assert bpy.data.images["Patina / skin"].packed_file is not None
        assert body.data.uv_layers.get("Portrait") is not None
    mesh = body.data
    names = [b.name for b in rig.data.bones]
    sockets = ["prop_l", "prop_r", "pack", "crown", "belt"]
    for name in sockets:
        assert not rig.data.bones[name].use_deform
    assert len(names) == 58
    assert len(mesh.vertices) == 13380 and len(mesh.polygons) == 13378
    assert len(mesh.loops) == 4 * len(mesh.polygons)
    assert all(len(f.vertices) == 4 for f in mesh.polygons)
    assert len(mesh.uv_layers.active.data) == len(mesh.loops)
    ids = np.empty(len(mesh.loops), "i")
    mesh.loops.foreach_get("vertex_index", ids)
    weighted = {g.index for g in body.vertex_groups if g.name in names}
    assert all(
        abs(sum(w.weight for w in v.groups if w.group in weighted) - 1.0) < 0.0001 for v in mesh.vertices
    )
    p = coords(mesh)
    height = float(p[:, 2].max())
    chin = p[
        (abs(p[:, 0]) < 0.013)
        & (p[:, 1] < (-0.123 if sex == "M" else -0.113))
        & (p[:, 2] > height - 0.265),
        2,
    ].min()
    ratio = round(float(height / (height - chin)), 2)
    assert 6.8 <= ratio <= 7.4, ratio
    stature = rig["Height_cm"]
    rig["Height_cm"] = stature + 6.0
    rig.update_tag()
    scene.frame_set(1)
    assert abs(rig.matrix_world.to_scale()[0] - (stature + 6.0) / stature) < 1.0e-5
    rig["Height_cm"] = stature
    rig.update_tag()
    keys = body.data.shape_keys.key_blocks
    assert all(abs(k.value) < 1e-6 for k in keys[1:])
    result = []
    for block in keys:
        name = block.name
        for key in keys[1:]:
            key.value = float(key.name == name)
        for frame in (1, 31, 61, 91):
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            skin = body.evaluated_get(graph)
            dress = clothing.evaluated_get(graph)
            a = coords(skin.data)
            b = coords(dress.data)
            live = dress.data.shape_keys.key_blocks
            for key in keys[1:]:
                assert abs(live[key.name].value - key.value) < 1.0e-6
            assert np.max(abs(a)) < 2.4 and abs(a[:, 2].min()) < 0.004
            assert b[:, 2].max() > 1.1
            assert len(a) > 8000
            tree = BVHTree.FromObject(body, graph)
            contacts = tree.overlap(BVHTree.FromObject(clothing, graph))
            spin = max(wrist_spin(rig, s) for s in ("_l", "_r"))
            if finish:
                assert spin < 33
                extra = finish.evaluated_get(graph)
                coords(extra.data)
                for key in keys[1:]:
                    assert abs(extra.data.shape_keys.key_blocks[key.name].value - key.value) < 1e-6
            result.append(
                {
                    "shape": name,
                    "frame": frame,
                    "wristSpinDeg": spin,
                    "handOverlaps": hand_overlaps(tree, skin),
                    "soleMm": round(float(a[:, 2].min() * 1000), 3),
                    "intersectingTrianglePairs": len(contacts),
                    "width": round(float(np.ptp(a[:, 0])), 4),
                }
            )
            if frame == 1 and name == "Basis":
                tri_view = len(skin.data.loop_triangles)
                high = skin.modifiers[-1].render_levels
                print(sex, "height", height, "ratio", ratio, "tri viewport", tri_view, "level", high)
    for key in keys[1:]:
        key.value = 0.0
    scene.frame_set(1)
    loc = np.array([b.head[:] for b in rig.pose.bones])
    scene.frame_set(121)
    assert np.max(abs(np.array([b.head[:] for b in rig.pose.bones]) - loc)) < 1.0e-5
    return {
        "heightCm": stature,
        "headRatio": ratio,
        "vertices": len(p),
        "quads": len(mesh.polygons),
        "connectivity": hashlib.sha256(ids.tobytes()).hexdigest(),
        "bones": names,
        "clothVertices": len(clothing.data.vertices),
        "clothFaces": len(clothing.data.polygons),
        "samples": result,
    }


out = Path(os.environ["FORM_OUT"])
report = {s: validate(out, s) for s in "MF"}
for field in ("bones", "connectivity", "clothVertices", "clothFaces"):
    assert report["M"][field] == report["F"][field], field
(out / "Validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
print("Passed: 2 rigs, 40 body / garment pairs; seams measured, not collision certified.")

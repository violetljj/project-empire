"""Check the saved files against the two original V2 cages; export a static inspection copy."""

import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path

import bpy
import numpy as np


def read(seq, key, n, dtype="f"):
    arr = np.empty(len(seq) * n, dtype)
    seq.foreach_get(key, arr)
    return arr.reshape((-1, n))


def fingerprint(sex, bone_count=58):
    body = bpy.data.objects[sex + ".Body"]
    mesh = body.data
    rig = bpy.data.objects[sex + ".Rig"]
    bones = [
        (b.name, b.parent.name if b.parent else None, [list(row) for row in b.matrix_local])
        for b in rig.data.bones
    ]
    sha = hashlib.sha256(json.dumps(bones).encode())
    sha.update(read(mesh.loops, "vertex_index", 1, "i").tobytes())
    for layer in mesh.uv_layers:
        sha.update(read(layer.data, "uv", 2).tobytes())
    for shape in mesh.shape_keys.key_blocks:
        sha.update(shape.name.encode())
        sha.update(read(shape.data, "co", 3).tobytes())
    for v in mesh.vertices:
        skin = [(g.group, g.weight) for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones]
        sha.update(str(skin).encode())
    assert len(mesh.vertices) == 13380 and len(mesh.polygons) == 13378 and len(bones) == bone_count
    return {
        "vertices": len(mesh.vertices),
        "quads": len(mesh.polygons),
        "bones": len(bones),
        "uv_layers": len(mesh.uv_layers),
        "shape_keys": list(mesh.shape_keys.key_blocks.keys()),
        "sha256": sha.hexdigest(),
    }


def capture(o, g):
    ev = o.evaluated_get(g)
    mesh = ev.data
    assert len(mesh.vertices) and len(mesh.polygons) and len(mesh.materials), o.name
    verts = read(mesh.vertices, "co", 3)
    world = np.array(ev.matrix_world)
    p = verts @ world[:3, :3].T + world[:3, 3]
    t = read(mesh.loop_triangles, "vertices", 3, "i")
    mi = read(mesh.loop_triangles, "material_index", 1, "i").ravel()
    assert t.max() < len(p) and t.min() >= 0 and np.isfinite(p).all()
    palette = []
    for m in mesh.materials:
        metal = m.metallic
        if m.node_tree:
            bs = m.node_tree.nodes.get("Principled BSDF")
            if bs:
                metal = bs.inputs["Metallic"].default_value
        palette.append([*m.diffuse_color[:3], metal])
    c = np.zeros((len(p), 4), "f")
    c[t.ravel()] = np.repeat(np.array(palette)[mi], 3, axis=0)
    glaze = mesh.color_attributes.get("Glaze")
    if glaze:
        v = read(glaze.data, "color", 4)
        skin = np.unique(t[mi == 0])
        c[skin, :3] = v[skin, :3]
    return p, t, c


def pack(a, dtype):
    raw = np.ascontiguousarray(a, dtype).tobytes()
    return base64.b64encode(zlib.compress(raw, 4)).decode()


def check_string(meshes, graph):
    # Intersect each visible triangle surface, not only its bounding box.
    from mathutils import Vector

    bow = next(o for o in meshes if o.name.startswith("Longbow"))
    mesh = bow.data
    flax = mesh.materials.find("Bow · flax")
    assert flax >= 0
    pts = [
        bow.matrix_world @ mesh.vertices[i].co
        for f in mesh.polygons
        if f.material_index == flax
        for i in f.vertices
    ]
    a = sum(pts, Vector()) / len(pts)
    a.z = min(q.z for q in pts)
    h = max(q.z for q in pts) - a.z
    assert h > 1.65
    for o in meshes:
        if o == bow:
            continue
        inv = o.matrix_world.inverted()
        for x in (-0.003, 0, 0.003):
            for y in (-0.003, 0, 0.003):
                start = inv @ (a + Vector((x, y, 0)))
                delta = inv.to_3x3() @ Vector((0, 0, h))
                hit, pt, *_ = o.ray_cast(start, delta.normalized(), distance=delta.length, depsgraph=graph)
                assert not hit, (o.name, pt)
    return {"length": h, "origin": list(a), "clear_rays": 9}


def inspect(src, out, role, sex):
    bpy.ops.wm.open_mainfile(filepath=str(src / (sex + ".blend")))
    base = fingerprint(sex)
    bpy.ops.wm.open_mainfile(filepath=str(out / (role + ".blend")))
    assert base == fingerprint(sex)
    scene = bpy.context.scene
    assert bpy.data.objects[sex + ".Body"].modifiers["Tailoring · lining"].vertex_group.startswith("Field")
    rig = bpy.data.objects[sex + ".Rig"]
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    graph = bpy.context.evaluated_depsgraph_get()
    points, indices, colors = [], [], []
    report = {}
    n = 0
    for o in meshes:
        assert o.visible_get(), o.name
        p, t, c = capture(o, graph)
        if o.parent_type == "BONE":
            assert o.parent == rig and o.parent_bone in rig.pose.bones
        points.append(p)
        indices.append(t + n)
        colors.append(c)
        n += len(p)
        report[o.name] = {"mount": o.parent_bone, "triangles": len(t)}
    p = np.concatenate(points)
    t = np.concatenate(indices)
    c = np.concatenate(colors)
    print(role, len(p), len(t), p.min(axis=0), p.max(axis=0), flush=True)
    assert abs(p[:, 2].min()) < 0.015 and np.max(abs(p)) < 3 and p[:, 2].max() > 1.79
    c[:, :3] = np.clip(c[:, :3], 0, 1) ** (1 / 2.2)
    payload = {"p": pack(np.rint(p * 10000), "<i2"), "t": pack(t, "<u4"), "c": pack(np.rint(c * 255), "u1")}
    (out / (role + ".js")).write_text(
        "window.parts." + role + "=" + json.dumps(payload) + ";", encoding="ascii"
    )
    return {
        "v2": base,
        "string": check_string(meshes, graph) if role == "Archer" else None,
        "points": len(p),
        "triangles": len(t),
        "bounds_m": [p.min(axis=0).tolist(), p.max(axis=0).tolist()],
        "pose_time": json.loads((out / (role + "_time.json")).read_text()),
        "parts": report,
    }


if __name__ == "__main__":
    src, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    checks = {role: inspect(src, out, role, sex) for role, sex in [("Spear", "M"), ("Archer", "F")]}
    (out / "Validation.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf8")

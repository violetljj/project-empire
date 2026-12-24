"""Check evaluated geometry, rig fingerprint, hand closure and weapon clearance after reopen."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from inspect_guard import capture, fingerprint, pack, read

BARS = {
    "Warden": {"r": ("Sword • peened", 14.1), "l": ("Escutcheon • edge", 14.8)},
    "Knight": {"r": ("Lance • ash", 15.8), "l": ("Bridle •", 12.3)},
    "Levy": {"r": ("Woodcutter", 12.3)},
}


def measure(role, graph, rig, meshes):
    body = bpy.data.objects["M.Body"].evaluated_get(graph)
    results = {}
    for side, (key, radius) in BARS[role].items():
        h = V(rig["Grip." + side])
        axis = V(rig["Axis." + side])
        tool = next(o for o in meshes if key in o.name)
        tree = BVHTree.FromObject(tool, graph)
        relative = tool.matrix_world.inverted() @ body.matrix_world
        digit_names = ["thumb", "index", "middle", "ring", "pinky"]
        probe = {k: [] for k in digit_names}
        for vertex in body.data.vertices:
            p = vertex.co
            if (p - h).length > 0.085:
                continue
            weights = {}
            for group in vertex.groups:
                bone = body.vertex_groups[group.group].name
                digit = bone.split("_")[0]
                if digit in probe and bone.endswith("_" + side):
                    weights[digit] = weights.get(digit, 0) + group.weight
            if weights and max(weights.values()) > 0.48:
                digit = max(weights, key=weights.get)
                gap = tree.find_nearest(relative @ p)[-1]
                probe[digit].append(((p - h).cross(axis).length * 1000 - radius, gap * 1000))
        rounded = {k: np.min(v, axis=0).round(3).tolist() for k, v in probe.items()}
        print("GRIP", role, side, rounded, flush=True)
        results[side] = {"bar": tool.name, "nominal_radius_mm": radius, "digits": rounded}
    return results


def clearance(graph, meshes):
    """Test actual triangle pairs in world space. Excludes contact surfaces by design."""
    from mathutils.bvhtree import BVHTree

    groups = [
        (
            "Lance • ash",
            (
                "Sabatons",
                "Stirrups",
                "Saddle",
                "Skirts",
                "Greave",
                "Barding",
                "Poleyn",
                "Destrier • Anatomy",
            ),
        ),
        ("Bridle", ("Gauntlet", "Forearm")),
        ("Stirrups", ("Poleyn", "Greave", "Cuisse", "Destrier • Anatomy")),
    ]
    trees = {}

    def tree(obj):
        if obj.name not in trees:
            ev = obj.evaluated_get(graph)
            mesh = ev.data
            trees[obj.name] = BVHTree.FromPolygons(
                [ev.matrix_world @ v.co for v in mesh.vertices], [list(f.vertices) for f in mesh.polygons]
            )
        return trees[obj.name]

    checks = {}
    for name, others in groups:
        sources = [o for o in meshes if name in o.name]
        assert sources, name
        count = 0
        for target in others:
            parts = [o for o in meshes if target in o.name]
            assert parts, target
            for source in sources:
                for other in parts:
                    assert not tree(source).overlap(tree(other)), (source.name, other.name)
                    count += 1
        checks[name] = count
    return checks


def emit(out, role, base):
    bpy.ops.wm.open_mainfile(filepath=str(out / (role + ".blend")))
    assert base == fingerprint("M", 62)
    rig = bpy.data.objects["M.Rig"]
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = sorted(
        [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render],
        key=lambda x: x.name,
    )
    pts, tri, col = [], [], []
    count = 0
    parts = {}
    grip = measure(role, graph, rig, meshes)
    checks = clearance(graph, meshes) if role == "Knight" else {}
    for o in meshes:
        assert o.visible_get(), o.name
        if o.parent_type == "BONE":
            assert o.parent == rig and o.parent_bone in rig.data.bones
        p, t, c = capture(o, graph)
        attr = o.evaluated_get(graph).data.color_attributes.get("Pigment")
        if attr and attr.domain == "POINT":
            c[:, :3] = read(attr.data, "color", 4)[:, :3]
        pts.append(p)
        tri.append(t + count)
        col.append(c)
        count += len(p)
        parts[o.name] = len(t)
    p = np.concatenate(pts)
    t = np.concatenate(tri)
    c = np.concatenate(col)
    bounds = [p.min(0).tolist(), p.max(0).tolist()]
    assert abs(bounds[0][2]) < 0.016 and np.abs(p).max() < 3.276 and np.isfinite(c).all(), bounds
    assert bounds[1][2] > (2.97 if role == "Knight" else 1.7)
    c[:, :3] = np.clip(c[:, :3], 0, 1) ** (1 / 2.2)
    payload = {
        "p": pack(np.rint(p * 10000), "<i2"),
        "t": pack(t, "<u4"),
        "c": pack(np.rint(c * 255), "u1"),
    }
    (out / (role + ".js")).write_text(
        "window.parts." + role + "=" + json.dumps(payload) + ";", encoding="ascii"
    )
    print("CHECK", role, len(t), bounds, flush=True)
    return {
        "triangles": len(t),
        "vertices": count,
        "bounds": bounds,
        "parts": parts,
        "grips": grip,
        "clearance_pairs": checks,
        "seconds": json.loads((out / (role + "_time.json")).read_text()),
    }


if __name__ == "__main__":
    src, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    bpy.ops.wm.open_mainfile(filepath=str(src / "M.blend"))
    base = fingerprint("M", 62)
    result = {role: emit(out, role, base) for role in BARS}
    result["base"] = base
    result["metrics"] = (
        "mm: minimum digit surface radius less nominal shaft radius; nearest sampled digit vertex to evaluated prop triangles (unsigned). Not a dynamic collision test."
    )
    (out / "Validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf8")
    for role in BARS:
        for side, g in result[role]["grips"].items():
            assert all(abs(x) < 1.0 and y < 0.8 for x, y in g["digits"].values()), (role, side)

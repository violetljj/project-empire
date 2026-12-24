"""Reopen the high sculpt and audit rig lineage and five digit surfaces against the actual grip."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from inspect_guard import fingerprint

source, out, stage = map(Path, sys.argv[sys.argv.index("--") + 1 :])
bpy.ops.wm.open_mainfile(filepath=str(source / "M.blend"))
base = fingerprint("M", 58)
bpy.ops.wm.open_mainfile(filepath=str(out / "Order.blend"))
assert base == fingerprint("M", 58)
graph = bpy.context.evaluated_depsgraph_get()
body = bpy.data.objects["M.Body"].evaluated_get(graph)
bar = bpy.data.objects["Watch / Leather"]
matrix = bar.matrix_world.inverted() @ body.matrix_world
tree = BVHTree.FromObject(bar, graph)
probe = {k: [] for k in ["thumb", "index", "middle", "ring", "pinky"]}
for vert in body.data.vertices:
    p = matrix @ vert.co
    if (p - V((-0.347, -0.3452, 1.1538))).length > 0.095:
        continue
    w = {}
    for g in vert.groups:
        bone = body.vertex_groups[g.group].name
        d = bone.split("_")[0]
        if d in probe and bone.endswith("_r"):
            w[d] = w.get(d, 0) + g.weight
    if w and max(w.values()) > 0.48:
        key = max(w, key=w.get)
        probe[key].append(
            [1000 * np.hypot(p.x + 0.347, p.y + 0.3452) - 14.3, tree.find_nearest(p)[3] * 1000]
        )
digits = {k: np.min(v, axis=0).round(3).tolist() for k, v in probe.items()}
tri = sum(
    len(o.evaluated_get(graph).data.loop_triangles)
    for o in bpy.context.scene.objects
    if o.type == "MESH" and not o.hide_render
)
print("AUDIT", base, tri, digits)
(stage / "fingers.json").write_text(json.dumps({"base": base, "high": tri, "digits": digits}, indent=2))
assert all(abs(radius) < 0.8 and gap < 0.5 for radius, gap in digits.values()), digits

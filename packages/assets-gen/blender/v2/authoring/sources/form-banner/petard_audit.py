"""Reopen the saved Blender master. Prove source identity, then measure both sets of finger pads."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from inspect_guard import fingerprint
from petard import root

stage = Path(sys.argv[-1])
bpy.ops.wm.open_mainfile(filepath=str(root.parent / "Form2/M.blend"))
base = fingerprint("M")
bpy.ops.wm.open_mainfile(filepath=str(root / "Petard.blend"))
assert base == fingerprint("M")
graph = bpy.context.evaluated_depsgraph_get()
body = bpy.data.objects["M.Body"].evaluated_get(graph)
rig = bpy.data.objects["M.Rig"]
checks = {}
for side, suffix in [("r", ""), ("l", ".001")]:
    grip = Vector(rig["Grip." + side])
    target = bpy.data.objects["Sword • bail" + suffix]
    transform = target.matrix_world.inverted() @ body.matrix_world
    tree = BVHTree.FromObject(target, graph)
    fingers = {key: [] for key in ("thumb", "index", "middle", "ring", "pinky")}
    for v in body.data.vertices:
        p = transform @ v.co
        if (p - grip).length > 0.092:
            continue
        weight = {}
        for w in v.groups:
            name = body.vertex_groups[w.group].name
            digit = name.split("_")[0]
            if digit in fingers and name.endswith("_" + side):
                weight[digit] = weight.get(digit, 0) + w.weight
        if weight and max(weight.values()) > 0.5:
            q, normal, _, distance = tree.find_nearest(p)
            fingers[max(weight, key=weight.get)].append(
                (-1 if normal.dot(p - q) < 0 else 1) * 1000 * distance
            )
    checks[side] = {key: round(min(values), 2) for key, values in fingers.items()}
high = sum(
    len(o.evaluated_get(graph).data.loop_triangles)
    for o in bpy.context.scene.objects
    if o.type == "MESH" and not o.hide_render
)
print(base, high, checks)
(stage / "fingers.json").write_text(
    json.dumps(dict(base=base, triangles=high, padMm=checks), indent=2)
)
assert all(abs(mm) < 0.25 for hand in checks.values() for mm in hand.values())

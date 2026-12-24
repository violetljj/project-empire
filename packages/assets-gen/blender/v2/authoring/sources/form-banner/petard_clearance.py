"""Blender -P petard_clearance.py -- <stage>. Run after petard_check.py."""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

d = Path(sys.argv[-1])
f = np.load(d / "Petard.npz")
p, g, t = [f[k] for k in ["p", "groups", "f"]]
sample = np.load(d / "decoded.npy", mmap_mode="r")


def subset(mask):
    ids = t[mask[t[:, 0]]]
    v, ix = np.unique(ids.ravel(), return_inverse=True)
    return v, ix.reshape(-1, 3).tolist()


def tree(p, idx):
    v, ix = idx
    return BVHTree.FromPolygons(p[v].tolist(), ix, all_triangles=True)


hands = (g == "M.Body") & (p[:, 2] < 1.464)
prop = np.char.startswith(g, "Sword •")
grips = np.char.startswith(g, "Sword • bail")
shell = subset(prop & ~grips)
bail = subset(grips)
body = subset(~prop & ~hands)
fists = subset(hands)
tests = {"shell-body": [], "shell-hands": [], "bail-body": []}
for j, q in enumerate(sample):
    b = tree(q, body)
    tool = tree(q, shell)
    for label, pairs in (
        ("shell-body", tool.overlap(b)),
        ("shell-hands", tool.overlap(tree(q, fists))),
        ("bail-body", tree(q, bail).overlap(b)),
    ):
        if pairs:
            mask = body if label != "shell-hands" else fists
            names = {g[mask[0][mask[1][i][0]]] for _, i in pairs}
            tests[label].append([j, len(pairs), sorted(names)])
report = {"frames": len(sample), "intersections": tests}
(d / "clearance.json").write_text(json.dumps(report, indent=2))
for label, frames in tests.items():
    print(label, len(frames), frames[:4])
assert not any(tests.values())

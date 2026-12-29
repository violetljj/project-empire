from mathutils.bvhtree import BVHTree
from mathutils import Vector
import numpy as np, sys, math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import stage

src = stage / "orchard/man.npz"
d = np.load(src)
p, n, f = d["p"], d["n"], d["f"]
tree = BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True)
count = 48
rays = [
    Vector((math.cos(i * 2.4) * math.sin(t), math.sin(i * 2.4) * math.sin(t), math.cos(t)))
    for i in range(count)
    for t in [math.acos(1 - 2 * (i + 0.5) / count)]
]
shade = []
for x, v in zip(p, n):
    v = Vector(v)
    x = Vector(x) + 0.001 * v
    w = 0
    tot = 0
    for r in rays:
        hit = v.dot(r)
        if hit < 0.05:
            continue
        tot += hit
        d = tree.ray_cast(x, r, 0.09)[3]
        if d is not None:
            w += hit * (1 - d / 0.09) ** 1.3
    shade.append(1 - 0.86 * w / max(0.1, tot))
np.save(src.with_suffix(".ao.npy"), np.array(shade, dtype="f"))

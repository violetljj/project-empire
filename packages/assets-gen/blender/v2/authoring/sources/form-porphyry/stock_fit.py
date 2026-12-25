"""Blender diagnostic: map failed gun contact frames into the rest chest frame."""

from collections import Counter

import gunner_contacts
import numpy as np
from mathutils.bvhtree import BVHTree


def inspect(stage, asset):
    gunner_contacts.ASSET = asset
    meta, q = gunner_contacts.read(stage)
    with np.load(stage / "Gunner.npz") as a:
        p, g, t = [a[k] for k in ("p", "groups", "f")]

    def mask(*keys):
        return np.isin(g, [n for n in np.unique(g) if n.startswith(keys)])

    def section(tags):
        return t[tags[t[:, 0]]]

    body = section(
        mask(
            "M.Body", "Head", "Spangenhelm", "Upper arm", "Arm •", "Forearm", "Chest |"
        )
    )
    tool = section(mask("Sword •") & ~mask("Sword • trigger", "Sword • foregrip"))

    def tree(data, faces):
        v, f = np.unique(faces, return_inverse=True)
        return BVHTree.FromPolygons(
            data[v].tolist(), f.reshape(-1, 3).tolist(), all_triangles=True
        )

    bad = Counter()
    for i, row in enumerate(q):
        a, b = tree(row, body), tree(row, tool)
        for x, y in a.overlap(b):
            bad[g[body[x, 0]], g[tool[y, 0]]] += 1
    print("CROSSES", bad, flush=True)
    attack = next(c for c in meta["clips"] if c["name"] == "attack")
    aim = attack["firstFrame"] + 47
    heel = mask("Sword • heel")
    chest = mask("Chest |") & (p[:, 0] > 0.07)
    origin = p[chest].mean(0)
    for prefix in [
        "Head | Envoy",
        "Chest | Bright",
        "Chest | East",
        "Head •",
        "M.Body",
    ]:
        faces = section(mask(prefix))
        if len(faces):
            sample = tree(q[aim], faces)
            distance, half = min(
                (sample.find_nearest(x)[3], i) for i, x in enumerate(q[aim, heel])
            )
            print("TARGET", prefix, round(distance, 5), q[aim, heel][half], flush=True)
    for fr in (aim, aim + 4, aim + 7):
        k = q[fr, chest].mean(0)
        u, _, v = np.linalg.svd((q[fr, chest] - k).T @ (p[chest] - origin))
        proj = (q[fr, heel] - k) @ (u @ v) + origin
        print("STOCK", fr, proj.min(0), proj.mean(0), proj.max(0), flush=True)

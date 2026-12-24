"""Blender -P cavalier_clearance.py -- <stage>: actual VAT triangle intersection, not proxies."""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cavalier_audit import read


def check(stage):
    p, g, f, q, clips = read(stage)
    names = np.unique(g)

    def select(*args):
        return np.isin(g, [n for n in names if n.startswith(args)])

    masks = {
        "shaft": select("Lance • shaft"),
        "fly": select("Lance • ") & ~select("Lance • shaft"),
        "horse": select("Destrier", "Breast collar") & (p[:, 2] > 0.81),
        "helm": select("Armet", "Panache"),
        "irons": select(
            "Greave", "Stirrups", "Poleyn", "Sabatons", "Cuisse", "Skirts", "Saddle"
        ),
        "arm": select("Forearm", "Elbow", "Arm •", "Upper arm"),
        "rein": select("Bridle • Lead"),
        "fist": select("M.Body", "Gauntlet") & (p[:, 0] > 0),
        "armour": select("Chest |"),
        "mane": select("Destrier • Mane"),
        "neck": select("Destrier • Anatomy", "Breast collar"),
    }
    pairs = [
        (x, y)
        for x in ["shaft", "fly"]
        for y in ["horse", "helm", "irons", "arm", "rein", "armour"]
    ]
    pairs.extend(
        [
            ("rein", "mane"),
            ("rein", "neck"),
            ("fist", "mane"),
            ("fist", "neck"),
            ("arm", "neck"),
        ]
    )
    chunks = {}
    for name, m in masks.items():
        v, t = np.unique(f[m[f[:, 0]]], return_inverse=True)
        chunks[name] = (v, t.reshape(-1, 3).tolist())
    report = {}
    for clip, sl in clips.items():
        count = {}
        for i, a in enumerate(q[sl]):
            box = {}
            cache = {}

            def tree(k, a=a, cache=cache):
                if k not in cache:
                    ids, t = chunks[k]
                    cache[k] = BVHTree.FromPolygons(
                        a[ids].tolist(), t, all_triangles=True
                    )
                return cache[k]

            for k, (v, t) in chunks.items():
                z = a[v]
                box[k] = z.min(0), z.max(0)
            for l, r in pairs:
                if np.any(box[l][1] < box[r][0]) or np.any(box[l][0] > box[r][1]):
                    continue
                hits = tree(l).overlap(tree(r))
                if hits:
                    key = l + "/" + r
                    v, t = chunks[l]
                    indices = v[np.array([t[j] for j, _ in hits])]
                    count.setdefault(key, []).append(
                        (i, len(hits), p[indices].mean(axis=(0, 1)).round(3).tolist())
                    )
        print(
            clip,
            {k: (len(v), max(v, key=lambda row: row[1])) for k, v in count.items()},
            flush=True,
        )
        report[clip] = count
    (stage / "clearance.json").write_text(json.dumps(report, indent=2))
    assert not any(report.values()), "Inspect clearance.json for contact locations"


if __name__ == "__main__":
    check(Path(sys.argv[-1]))

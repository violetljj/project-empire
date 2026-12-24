"""Blender -b -t 2 --factory-startup -P heraldbow_check.py -- Stage"""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import heraldbow_motion as animation
from arm_review import review
from heraldbow_issue import ROLE


def test(stage):
    low = np.load(stage / (ROLE + ".npz"))
    ranks = np.load(stage / (ROLE + "Ranks.npz"))
    p, n, g, t = (low[k] for k in ("p", "n", "groups", "f"))
    stats = {}
    for i in range(4):
        tri = t if not i else ranks["lod" + str(i)].reshape(-1, 3)
        counts = {str(k): int((g[tri[:, 0]] == k).sum()) for k in set(g)}
        print("LOD", i, len(tri), counts, flush=True)
        assert min(counts.values()) > 0
        stats[str(i)] = counts
    lookup = {}
    for k in set(g):
        v, idx = np.unique(t[g[t[:, 0]] == k], return_inverse=True)
        lookup[k] = v, idx.reshape(-1, 3).tolist()
    latch = (g == "string") & (abs(p[:, 2] - 1.04) < 0.0001)
    notch = (g == "arrow") & (abs(p[:, 1]) < 0.0001)

    def center(pts):
        return np.unique(pts, axis=0).mean(0)

    pairs = {
        "staff": ["head", "hand_l", "hand_r", "string", "prop_l", "arrow", "lowerarm_r", "lowerarm_l"],
        "fly": ["head", "hand_l", "hand_r", "string", "prop_l", "arrow"],
        "pack": ["head", "hand_l", "hand_r", "string", "prop_l", "arrow"],
        "string": ["head", "lowerarm_l", "lowerarm_r", "hand_l", "mantle", "skirt", "thigh_l"],
        "prop_l": ["head", "lowerarm_l", "lowerarm_r", "hand_r", "mantle", "skirt", "thigh_l"],
        "hand_r": ["head", "mantle", "skirt", "pelvis", "thigh_r", "spine_02"],
    }
    for clip, dur in animation.seconds[ROLE].items():
        count = round(dur * 30) + 1
        trace = {"_l": [], "_r": []}
        hits = {}
        drift = []
        for i, time in enumerate(np.linspace(0, 1, count)):
            xyz, _ = animation.pose(p, n, g, ROLE, clip, time, trace)
            if clip == "attack":
                drift.append(float(np.linalg.norm(center(xyz[notch]) - center(xyz[latch]))))
            meshes = {k: xyz[v[0]] for k, v in lookup.items()}
            bounds = {k: (x.min(0), x.max(0)) for k, x in meshes.items()}
            trees = {}

            def tree(key, trees=trees, meshes=meshes):
                if key not in trees:
                    trees[key] = BVHTree.FromPolygons(
                        meshes[key].tolist(), lookup[key][1], all_triangles=True
                    )
                return trees[key]

            for one, targets in pairs.items():
                for other in targets:
                    a, b = bounds[one]
                    c, d = bounds[other]
                    if not ((a > d) | (c > b)).any():
                        contacts = len(tree(one).overlap(tree(other)))
                        if contacts:
                            hits.setdefault(one + "/" + other, []).append((i, contacts))
        print(clip, "BVH", {k: (len(v), v[:8]) for k, v in hits.items()}, flush=True)
        stats[clip] = {"hits": hits, "samples": count}
        if drift:
            stats[clip]["error"] = max(drift)
            print("nock", max(drift))
            assert max(drift) < 0.0003
        for k, points in trace.items():
            if not points:
                continue
            r = review(*np.asarray(points).transpose(1, 0, 2), held=[k == "_l"] * count)
            stats[clip][k] = r["overall"]["peaks"]
            print(
                k,
                {
                    a: (round(v["value"], 1), v["frame"])
                    for a, v in stats[clip][k].items()
                    if "speed" not in a
                },
                flush=True,
            )
            (stage / f"{clip}{k}.json").write_text(json.dumps(r))
    (stage / "check.json").write_text(json.dumps(stats, indent=2))
    assert not any(item.get("hits") for item in stats.values())


if __name__ == "__main__":
    test(Path(sys.argv[-1]))

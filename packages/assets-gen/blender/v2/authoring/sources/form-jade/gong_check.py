"""Blender -b -t 2 --factory-startup -P gong_check.py -- <stage>."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from mathutils.bvhtree import BVHTree

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-banner")]
import gong_motion
import heraldbow_proof as proof
from arm_review import review
from gong_issue import ID, ROLE


def inspect(stage):
    low = np.load(stage / "Archer.npz")
    p, n, g, t = (low[k] for k in ("p", "n", "groups", "f"))
    ranks = np.load(stage / "ArcherRanks.npz")
    stats = {}
    for i in range(4):
        tri = t if not i else ranks["lod" + str(i)].reshape(-1, 3)
        counts = {str(k): int((g[tri[:, 0]] == k).sum()) for k in sorted(set(g))}
        print("LOD", i, len(tri), counts, flush=True)
        assert min(counts.values()) > 0
        stats[str(i)] = counts
    with patch.object(proof, "ID", ID):
        meta, poses = proof.decode(stage)
    proof.audit(stage, p.astype(float), g, meta, poses)
    lookup = {}
    for k in set(g):
        ids, tri = np.unique(t[g[t[:, 0]] == k], return_inverse=True)
        lookup[k] = ids, tri.reshape(-1, 3).tolist()
    pairs = {
        "pack": ["head", "hand_l", "hand_r", "string", "prop_l", "arrow"],
        "string": ["head", "lowerarm_l", "lowerarm_r", "hand_l", "spine_02", "skirt", "thigh_l"],
        "prop_l": ["head", "lowerarm_l", "lowerarm_r", "hand_r", "spine_02", "skirt", "thigh_l"],
        "hand_r": ["head", "skirt", "pelvis", "thigh_r", "spine_02"],
        "arrow": ["head", "lowerarm_l", "hand_l", "prop_l", "spine_02"],
    }
    for clip in meta["clips"]:
        key = clip["name"]
        count = clip["frameCount"]
        trace = {"_l": [], "_r": []}
        hits = {}
        jaw = []
        tips = []
        for z in (0.12987, 1.8828):
            ids = np.flatnonzero((g == "string") & (abs(p[:, 2] - z) < 0.0001))
            tips.append(ids[np.unique(p[ids], axis=0, return_index=True)[1]])
        notch = []
        for i, time in enumerate(np.linspace(0, 1, count)):
            xyz = poses[clip["firstFrame"] + i]
            source, _ = gong_motion.pose(p, n, g, ROLE, key, time, trace)
            assert abs(xyz - source).max() < 0.00006
            meshes = {k: xyz[v[0]] for k, v in lookup.items()}
            bounds = {k: (x.min(0), x.max(0)) for k, x in meshes.items()}
            trees = {}

            def tree(k, trees=trees, meshes=meshes):
                if k not in trees:
                    trees[k] = BVHTree.FromPolygons(meshes[k].tolist(), lookup[k][1], all_triangles=True)
                return trees[k]

            # Require both string endpoints to remain inside the stave, not
            # just near a point in the projected silhouette.
            for ids in tips:
                center = xyz[ids].mean(0)
                contact, normal, _, depth = tree("prop_l").find_nearest(center)
                assert np.dot(normal, center - np.asarray(contact)) < 0, (key, i)
                notch.append(1000 * depth)
            for a, targets in pairs.items():
                for b in targets:
                    lo, hi = bounds[a]
                    mn, mx = bounds[b]
                    if ((lo > mx) | (mn > hi)).any():
                        continue
                    intersections = len(tree(a).overlap(tree(b)))
                    if intersections:
                        hits.setdefault(a + "/" + b, []).append([i, intersections])
            if key == "attack" and 23 <= i <= 32:
                jaw.append(min(tree("head").find_nearest(point)[-1] for point in meshes["hand_r"]) * 1000)
        print(key, hits, "jaw_mm", jaw, flush=True)
        stats[key] = {"hits": hits, "samples": count, "jaw_mm": jaw}
        stats[key]["notch_embed_mm"] = [np.min(notch), np.max(notch)]
        assert 1 < np.min(notch) < np.max(notch) < 18
        print("notch", np.max(notch))
        if key == "attack":
            assert 1 < jaw[4] < 10 and jaw[5] < 12 and jaw[8] > 85
        for k, points in trace.items():
            if not points:
                continue
            held = [k == "_l" or (key == "attack" and 12 <= i <= 27) for i in range(count)]
            report = review(
                *np.asarray(points).transpose(1, 0, 2),
                held=held,
                limits={
                    "wrist_max": 25,
                    "elbow_min": 50,
                    "elbow_max": 175,
                    "step_max": 23,
                    "spike_max": 10,
                },
            )
            assert not report["violations"], report["violations"]
            stats[key][k] = peaks = report["overall"]["peaks"]
            print(k, {a: round(b["value"], 2) for a, b in peaks.items() if "speed" not in a}, flush=True)
    (stage / "check.json").write_text(json.dumps(stats, indent=2))
    assert not any(item.get("hits") for item in stats.values())


if __name__ == "__main__":
    inspect(Path(sys.argv[-1]).resolve())

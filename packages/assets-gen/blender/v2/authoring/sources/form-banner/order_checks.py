"""Measure the actual LOD0 rig tracks before packing, in 1:1 authoring space."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-crown")]
from arm_review import review
from motion_math import limbs
from order_motion import pose, seconds


def examine(stage):
    mesh = np.load(stage / "Order.npz")
    p, n, g, t = (mesh[k] for k in ("p", "n", "groups", "f"))
    tests = {
        "hand_l": ["pelvis", "skirt", "head", "prop_r", "thigh_l", "spine_03"],
        "hand_r": ["pelvis", "skirt", "head", "thigh_r", "spine_03"],
        "prop_r": [
            "pelvis",
            "skirt",
            "spine_03",
            "thigh_r",
            "calf_r",
            "foot_r",
            "head",
            "upperarm_r",
            "lowerarm_r",
        ],
    }

    for clip, duration in seconds["Order"].items():
        trace = {"_l": [], "_r": []}
        rows = []
        size = round(30 * duration) + 1
        for time in np.linspace(0, 1, size):
            xyz, _ = pose(p, n, g, "Order", clip, time, trace)
            rows.append(xyz)
        xyz = np.array(rows)
        print(
            clip,
            "max displacement/frame (m)",
            round(np.linalg.norm(np.diff(xyz, axis=0), axis=2).max(), 3),
        )
        # A twist about the staff may slide the wrapping, never the grip centre.
        handle = g == "hand_r"
        # Fit the cylinder centre to each leather socket ring. UV splits can
        # duplicate individual samples, so an arithmetic mean would be biased.
        names = json.loads((stage / "OrderSource.json").read_text("utf8"))
        barrel = mesh["obj"] == next(k for k, item in enumerate(names) if item[0] == "Watch / Leather")
        rings = []
        for mask in [barrel & (p[:, 2] < 1.15), barrel & (p[:, 2] > 1.15)]:
            xy = p[mask, :2].astype(float)
            base = np.column_stack((2 * xy, np.ones(len(xy))))
            center = np.linalg.lstsq(base, (xy**2).sum(1), rcond=None)[0][:2]
            weights = np.linalg.lstsq(base.T, [*2 * center, 1], rcond=None)[0]
            rings.append((xyz[:, mask] * weights[None, :, None]).sum(1))
        axis = rings[1] - rings[0]
        axis /= np.linalg.norm(axis, axis=1, keepdims=True)
        centre = np.array(trace["_r"])[:, 3]
        error = np.linalg.norm(np.cross(centre - rings[0], axis), axis=1)
        radial = np.linalg.norm(np.cross(xyz[:, handle] - centre[:, None], axis[:, None]), axis=2)
        radius = radial.min(1)
        print(
            "grip: axis offset / min radial / max radial (mm)",
            error.max() * 1000,
            radius.min() * 1000,
            radius.max() * 1000,
        )
        assert error.max() < 0.0001 and abs(radius - 0.0143).max() < 0.001
        for k, records in trace.items():
            tracks = np.array(records)
            r = review(
                *tracks.transpose(1, 0, 2),
                held=[k == "_r"] * size,
                limits={
                    "wrist_max": 30,
                    "elbow_min": 53,
                    "elbow_max": 160,
                    "step_max": 17,
                    "spike_max": 5,
                },
            )
            stats = r["overall"]["peaks"]
            print(
                k, {a: (round(v["value"], 1), v["frame"]) for a, v in stats.items() if "speed" not in a}
            )
            bind = limbs(1 if k == "_l" else -1, True)[0]
            deviation = np.linalg.norm(np.diff(tracks[:, :3], axis=1), axis=2) - np.linalg.norm(
                np.diff(bind, axis=0), axis=1
            )
            assert not r["violations"] and abs(deviation).max() < 1e-5, r["violations"]
            (stage / f"{clip}{k}.json").write_text(json.dumps(r))
        if "bpy" in sys.modules:
            from mathutils.bvhtree import BVHTree

            lookup = {}
            for key in set(g):
                ix, tri = np.unique(t[g[t[:, 0]] == key], return_inverse=True)
                lookup[key] = (ix, tri.reshape(-1, 3).tolist())
            hits = {}
            for frame, positions in enumerate(xyz):
                data = {k: positions[v[0]] for k, v in lookup.items()}
                boxes = {k: (a.min(0), a.max(0)) for k, a in data.items()}
                trees = {}

                def tree(key, data=data, trees=trees, lookup=lookup):
                    if key not in trees:
                        trees[key] = BVHTree.FromPolygons(
                            data[key].tolist(), lookup[key][1], all_triangles=True
                        )
                    return trees[key]

                for key, targets in tests.items():
                    for target in targets:
                        a, b = boxes[key]
                        c, d = boxes[target]
                        if not ((a > d) | (c > b)).any():
                            count = len(tree(key).overlap(tree(target)))
                            if count:
                                hits.setdefault(key + " x " + target, []).append((count, frame))
            print("BVH", {k: (len(v), max(v)) for k, v in hits.items()}, flush=True)
            assert not hits, hits


if __name__ == "__main__":
    examine(Path(sys.argv[-1]))

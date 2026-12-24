"""Blender -b -P min_check.py -- STAGE: decoded positions, contacts, both arms."""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE),
    str(HERE.parent / "form-guard"),
    str(HERE.parent / "form-oath"),
    str(HERE.parents[4] / "vat"),
]
from arm_review import review
from codec import read_png
from march_arms import POINTS, forward
from min_issue import ASSET, ROLE
from min_motion import FieldHand, pose


def decode(stage):
    vat = stage / "issued" / "desktop" / "vat" / ASSET
    meta = json.loads((vat / "vat.json").read_text())
    count, width = meta["frames"], meta["atlas"]["width"]
    atlas = read_png(vat / "positions.png").reshape(-1, count, width, 3)
    codes = atlas.transpose(1, 0, 2, 3).reshape(count, -1, 3)[:, : meta["vertices"]]
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    return meta, (lo + (hi - lo) * codes / 65535)[:, :, [0, 2, 1]] * [2, -2, 2]


def inspect(stage):
    meta, samples = decode(stage)
    low = np.load(stage / (ROLE + ".npz"))
    p, n, g, t = [low[k] for k in ("p", "n", "groups", "f")]
    tags = g.copy()
    tags[(g == "M.Body") & (p[:, 2] < 1.28) & (p[:, 0] > 0)] = "empty"
    tags[(g == "M.Body") & (p[:, 2] < 1.28) & (p[:, 0] < 0)] = "fist"
    tags[np.char.startswith(g, "Lower | prop_r")] = "tool"
    tags[np.char.endswith(g, "Hewing hook")] = "edge"
    lookup = {}
    for part in np.unique(tags):
        ids, indices = np.unique(t[tags[t[:, 0]] == part], return_inverse=True)
        lookup[part] = ids, indices.reshape(-1, 3).tolist()
    report = {}
    for clip in meta["clips"]:
        key = clip["name"]
        trajectories = {-1: [], 1: []}
        hits = {}
        for i, t in enumerate(np.linspace(0, 1, clip["frameCount"])):
            xyz = samples[clip["firstFrame"] + i]
            source, _ = pose(p, n, g, ROLE, key, t)
            assert abs(xyz - source).max() < 0.00006
            step = FieldHand(p, n, g, ROLE, key, t)
            for s in [1, -1]:
                a, b, c, d, _ = forward(False) if s < 0 else POINTS[False, s]
                upper, fore, hand = step.bones(s)
                trajectories[s].append([upper(a), upper(b), fore(c), hand(d)])
            parts = {k: xyz[ids] for k, (ids, _) in lookup.items()}
            bounds = {k: (pts.min(0), pts.max(0)) for k, pts in parts.items()}
            trees = {}

            def tree(k, trees=trees, parts=parts):
                if k not in trees:
                    trees[k] = BVHTree.FromPolygons(
                        parts[k].tolist(), lookup[k][1], all_triangles=True
                    )
                return trees[k]

            for a in ["edge", "tool", "empty", "fist"]:
                for b in parts:
                    if b in ("tool", "edge", a) or {a, b} == {"tool", "fist"}:
                        continue
                    if a in ("fist", "empty") and b.startswith("Arm"):
                        continue
                    lo, hi = bounds[a]
                    mn, mx = bounds[b]
                    if ((lo > mx) | (mn > hi)).any():
                        continue
                    if tree(a).overlap(tree(b)):
                        hits.setdefault(a + "/" + b, []).append(i)
        report[key] = {"hits": hits}
        print(key, ascii(hits), flush=True)
        for s, path in trajectories.items():
            arm = review(
                *np.asarray(path).transpose(1, 0, 2),
                limits={
                    "wrist_max": 36,
                    "elbow_min": 55,
                    "elbow_max": 175,
                    "step_max": 22,
                    "spike_max": 8,
                },
            )
            assert not arm["violations"], arm["violations"]
            peaks = arm["overall"]["peaks"]
            report[key][str(s)] = peaks
            print(
                s,
                {k: round(v["value"], 2) for k, v in peaks.items() if "speed" not in k},
                flush=True,
            )
    (stage / "contacts.json").write_text(json.dumps(report, indent=2))
    assert not any(row["hits"] for row in report.values())
    np.save(stage / "shots.npy", samples.astype("f"))


if __name__ == "__main__":
    inspect(Path(sys.argv[-1]))

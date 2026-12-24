"""Run in Blender. Recover shoulder, elbow, wrist and sockets from the delivered position texture."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import qiang_check
from arm_review import review
from di_issue import ID
from mathutils.bvhtree import BVHTree
from motion_arms import FREE, STAFF
from motion_math import limbs, unit
from qiang_check import register


def decode(stage):
    with patch.object(qiang_check, "ASSET", ID):
        return qiang_check.unpack(stage)


def audit(stage):
    frames, clips = decode(stage)
    low = np.load(stage / "Regent.npz")
    p, g, f = low["p"].astype(float), low["groups"], low["f"]
    ranks = np.load(stage / "RegentRanks.npz")
    stats = {}
    for level, tri in [("lod0", f), *ranks.items()]:
        t = tri.reshape(-1, 3)
        sizes = {k: int((g[t[:, 0]] == k).sum()) for k in np.unique(g).tolist()}
        stats[level] = {"triangles": len(t), "counts": sizes}
        assert min(sizes.values()) > 0
    parts = {}
    for k in np.unique(g):
        ids, t = np.unique(f[g[f[:, 0]] == k], return_inverse=True)
        parts[k] = (ids, t.reshape(-1, 3).tolist())

    def recover(mask, points):
        return np.array([register(p[mask], v[mask], points) for v in frames])

    rod = recover(g == "prop_r", [STAFF, STAFF + [0, 0, 0.4]])
    axis = unit(rod[:, 1] - rod[:, 0])
    for clip in clips:
        name = clip["name"]
        start = clip["firstFrame"]
        n = clip["frameCount"]
        take = slice(start, start + n)
        hits = {}
        row = stats[name] = {"frames": n, "intersections": hits}
        for j, xyz in enumerate(frames[take]):
            trees = {}

            def mesh(k, trees=trees, xyz=xyz):
                if k not in trees:
                    ids, tri = parts[k]
                    trees[k] = BVHTree.FromPolygons(xyz[ids].tolist(), tri, all_triangles=True)
                return trees[k]

            for target in ("head", "beads", "pelvis", "lowerarm_r", "hand_l", "spine_02", "spine_03"):
                count = len(mesh("prop_r").overlap(mesh(target)))
                if count:
                    hits.setdefault(target, []).append(j)
        print(name, "hits", hits)
        for s, k in [(-1, "_r"), (1, "_l")]:
            a, b, c = limbs(s, True)[0]
            up = recover(g == "upperarm" + k, [a, b])[take]
            hand = (g == "hand" + k) & ((p - c) @ unit(c - b) > 0.037)
            if s < 0:
                hand &= np.linalg.norm((p - STAFF)[:, :2], axis=1) > 0.024
            palm = recover(hand, [c, STAFF if s < 0 else FREE])[take]
            points = np.concatenate((up, palm), axis=1)
            report = review(
                *points.transpose(1, 0, 2),
                held=[s < 0] * n,
                limits={
                    "wrist_max": 36,
                    "elbow_min": 45,
                    "elbow_max": 172,
                    "step_max": 24,
                    "spike_max": 11,
                },
            )
            peaks = {key: round(value["value"], 3) for key, value in report["overall"]["peaks"].items()}
            row[k] = {"peaks": peaks, "violations": report["violations"]}
            print(k, peaks, len(report["violations"]))
            if s < 0:
                drift = 1000 * np.linalg.norm(palm[:, 1] - rod[take, 0], axis=1)
                radius = 1000 * np.linalg.norm(
                    np.cross(frames[take][:, g == "hand_r"] - rod[take, 0, None], axis[take, None]),
                    axis=2,
                )
                row.update(
                    socket_mm=float(drift.max()),
                    radius_mm=float(radius.min()),
                    contacts=int((radius < 18.5).sum(axis=1).min()),
                )
                print("grip", row["socket_mm"], row["radius_mm"], row["contacts"])
            if name in ("walk", "run"):
                phase = (np.linspace(0, 1, n)[:-1] + (0.5 if s < 0 else 0)) % 1
                stance = 0.354 if name == "walk" else 0.325
                ankle = limbs(s, True)[1][2]
                speed = []
                for toe in [True, False]:
                    mark = ankle + [0, -0.199 if toe else 0.047, -ankle[2]]
                    planted = (phase < stance) & ((phase >= 0.4 * stance) == toe)
                    support = recover(g == "foot" + k, [mark])[take][:-1][planted]
                    speed.extend(np.diff(support[:, 0, 1]) * 15)
                print("speed", speed)
                row[k]["speed"] = [min(speed), max(speed)]
    (stage / "review.json").write_text(json.dumps(stats, indent=2))
    for c in clips:
        row = stats[c["name"]]
        assert not row["intersections"], c["name"]
        assert row["socket_mm"] < 0.15 and row["radius_mm"] > 16.3 and row["contacts"] > 20
        for side in ("_l", "_r"):
            assert not row[side]["violations"], row[side]["violations"][:3]
            assert all(abs(v - 2.90) < 0.001 for v in row[side].get("speed", []))


if __name__ == "__main__":
    audit(Path(sys.argv[-1]))

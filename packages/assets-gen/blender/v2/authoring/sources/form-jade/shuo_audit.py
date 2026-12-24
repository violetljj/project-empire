"""Blender -P shuo_audit.py -- <stage>. Decode VAT before joint and triangle checks."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ["banner", "oath", "guard"]]
from arm_review import review
from cavalier_motion import ARMS, GRIP, REIN, SHAFT
from contacts import decoder, transfer
from shuo_stage import ID, ROLE

R = np.linalg.norm


def read(stage):
    src = np.load(stage / (ROLE + ".npz"))
    p, g, f = src["p"].astype(float), src["groups"], src["f"]
    folder = stage / "issued" / "desktop" / "vat" / ID
    meta = json.loads((folder / "vat.json").read_text())
    width = meta["atlas"]["width"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    frames = meta["frames"]
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    clips = {
        c["name"]: slice(c["firstFrame"], c["firstFrame"] + c["frameCount"]) for c in meta["clips"]
    }
    a = table.reshape(frames, -1, 3)[:, : len(p)]
    q = (lo + a * ((hi - lo) / 65535.0))[:, :, [0, 2, 1]] * [2, -2, 2]
    return p, g, f, q, clips


def clearance(p, f, q, clips, part):
    masks = {
        "shaft": part("Lance"),
        "horse": part("Destrier", "Breast collar", "Barding"),
        "helm": part("Armet", "Panache"),
        "irons": part("Greave", "Stirrups", "Sabatons", "Cuisse", "Skirts", "Saddle"),
        "arms": part("Forearm", "Arm •", "Upper arm"),
        "rein": part("Bridle • Lead"),
        "hand": part("M.Body") & (p[:, 0] > 0),
        "chest": part("Chest", "Lower"),
        "mane": part("Destrier • Mane"),
        "neck": part("Destrier • Anatomy", "Breast collar"),
        "legs": part("Sabatons", "Greave", "Cuisse"),
        "body": part("Destrier • Anatomy"),
        "boots": part("Sabatons"),
        "flank": part("Barding", "Breast collar"),
    }
    pairs = [("shaft", k) for k in ["horse", "helm", "irons", "arms", "rein", "chest"]]
    pairs += [(k, b) for k in ["rein", "hand", "arms", "chest", "helm"] for b in ["mane", "neck"]]
    pairs += [("legs", "body"), ("boots", "flank")]
    sets = {}
    for k, m in masks.items():
        ids, idx = np.unique(f[m[f[:, 0]]], return_inverse=True)
        sets[k] = (ids, idx.reshape(-1, 3).tolist())
    report = {}
    for key, sl in clips.items():
        count = {}
        for i, a in enumerate(q[sl]):
            boxes = {}
            cache = {}
            for name, (ids, _) in sets.items():
                xyz = a[ids]
                boxes[name] = xyz.min(0), xyz.max(0)

            def tree(k, a=a, cache=cache):
                if k not in cache:
                    ids, idx = sets[k]
                    cache[k] = BVHTree.FromPolygons(a[ids].tolist(), idx, all_triangles=True)
                return cache[k]

            for l, r in pairs:
                if np.any(boxes[l][1] < boxes[r][0]) or np.any(boxes[l][0] > boxes[r][1]):
                    continue
                hits = tree(l).overlap(tree(r))
                if hits:
                    v, t = sets[l]
                    pts = p[v[np.array([t[j] for j, _ in hits])]]
                    count.setdefault(l + "/" + r, []).append(
                        [i, len(hits), pts.mean((0, 1)).round(3).tolist()]
                    )
        print(key, {k: (len(v), max(v, key=lambda r: r[1])) for k, v in count.items()}, flush=True)
        report[key] = count
    return report


def audit(stage):
    p, g, f, q, clips = read(stage)
    names = np.unique(g)

    def part(*args):
        return np.isin(g, [n for n in names if n.startswith(args)])

    live = np.ones(len(q), bool)
    live[clips["death"]] = False
    ranks = np.load(stage / (ROLE + "Ranks.npz"))
    faces = [f] + [ranks[k].reshape(-1, 3) for k in ranks]
    report = {
        "frames": len(q),
        "live": int(live.sum()),
        "vertices": len(p),
        "triangles": [len(t) for t in faces],
        "parts": {},
        "irons": {},
    }
    for prefix in (
        "M.Body",
        "Arm •",
        "Upper arm",
        "Forearm",
        "Cuisse",
        "Greave",
        "Sabatons",
        "Stirrups",
        "Destrier • Anatomy",
        "Destrier • Hooves",
        "Bridle • Lead",
        "Saddle • tree",
        "Lance • shaft spearhead",
        "Lance • shaft of",
        "Armet • Face",
        "Barding • Silk drop",
    ):
        counts = []
        for t in faces:
            i = t[:, 0]
            ids = i[part(prefix)[i]]
            counts.append(len(ids))
            if prefix in (
                "M.Body",
                "Arm •",
                "Forearm",
                "Cuisse",
                "Greave",
                "Sabatons",
                "Stirrups",
                "Destrier • Hooves",
            ):
                assert all((p[ids, 0] * s > 0).sum() >= 16 for s in (1, -1)), prefix
        report["parts"][prefix] = counts
        assert min(counts) > 10, (prefix, counts)
    for s in (1, -1):
        side = p[:, 0] * s > 0
        c = np.array([s * 0.478, -0.17845, 0.892])
        foot = part("Sabatons") & side
        rail = part("Stirrups") & side & (p[:, 2] < 0.93)
        gap = p[foot, 2].min() - p[rail & (abs(p[:, 0] - c[0]) < 0.084), 2].max()
        drift = R(transfer(p[foot], q[:, foot], c) - transfer(p[rail], q[:, rail], c), axis=1)[
            live
        ].max()
        assert abs(gap) < 0.004 and drift < 0.0001
        report["irons"][str(s)] = {
            "gapMm": round(float(gap * 1000), 3),
            "driftMm": round(float(drift * 1000), 3),
        }
    for s, grip, axis, name, tool in [
        (-1, GRIP, SHAFT, "shuo", part("Lance • shaft of")),
        (1, REIN, np.array([0, 0, 1]), "rein", part("Bridle • Hand")),
    ]:
        side = p[:, 0] * s > 0
        hand = part("M.Body") & side
        a, b, c = ARMS[s]
        up = part("Arm •") & side
        arm = part("Forearm") & side
        chest = part("Chest | Lamellar")

        def fit(m, pt):
            return transfer(p[m], q[:, m], pt)

        shoulder = fit(up, a)
        elbow = fit(up, b)
        wrist = fit(arm, c)
        center = fit(hand, grip)
        along = (p - grip) @ axis
        radius = R(p - grip - along[:, None] * axis, axis=1)
        handle = tool & (abs(along) < 0.16) & (radius < 0.033)
        print(name, hand.sum(), handle.sum(), radius[hand].min(), flush=True)
        drifts = {
            "shoulder": shoulder - fit(chest, a),
            "elbow": elbow - fit(arm, b),
            "wrist": wrist - fit(hand, c),
            "grip": center - fit(handle, grip),
        }
        report[name] = {
            "liveDriftMm": {
                k: round(float(R(v, axis=1)[live].max() * 1000), 4) for k, v in drifts.items()
            }
        }
        report[name]["contactRadiusMm"] = round(float(radius[hand].min() * 1000), 3)
        assert max(report[name]["liveDriftMm"].values()) < 0.1
        assert abs(report[name]["contactRadiusMm"] - (15.8 if s < 0 else 13.0)) < 3.0
        for key, sl in clips.items():
            data = review(
                shoulder[sl],
                elbow[sl],
                wrist[sl],
                center[sl],
                limits={
                    "wrist_max": 25,
                    "elbow_min": 50,
                    "elbow_max": 163,
                    "step_max": 12,
                    "spike_max": 5,
                },
            )
            assert not data["violations"], (name, key, data["violations"][:3])
            report[name][key] = {
                k: round(v["value"], 2)
                for k, v in data["overall"]["peaks"].items()
                if "speed" not in k
            }
    spear = part("Lance • shaft spearhead")
    tip = q[:, spear][:, np.argmax(p[spear, 2])]
    horse = part("Destrier")
    for key in ("attack", "charge"):
        sl = clips[key]
        xyz = tip[sl][:, [0, 2, 1]] * [0.5, 0.5, -0.5]
        nose = -0.5 * q[sl][:, horse, 1].min(1)
        peak = int(np.argmax(xyz[:, 2]))
        report[key] = {
            "framesBeyond": int((xyz[:, 2] > nose).sum()),
            "peak": peak,
            "tip": xyz[peak].round(4).tolist(),
            "nose": round(float(nose[peak]), 4),
        }
    report["recoilSeamMm"] = round(float(R(q[clips["recoil"]][-1] - q[0], axis=1).max() * 500), 3)
    assert report["recoilSeamMm"] < 0.08
    assert report["charge"]["framesBeyond"] == len(q[clips["charge"]])
    assert report["attack"]["framesBeyond"] >= 12
    (stage / "contacts.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(
        {k: report[k] for k in ["triangles", "irons", "charge", "attack", "recoilSeamMm"]},
        report["shuo"]["liveDriftMm"],
        report["rein"]["liveDriftMm"],
        flush=True,
    )
    hits = clearance(p, f, q, clips, part)
    (stage / "clearance.json").write_text(json.dumps(hits, indent=2))
    assert not any(hits.values())


if __name__ == "__main__":
    audit(Path(sys.argv[-1]))

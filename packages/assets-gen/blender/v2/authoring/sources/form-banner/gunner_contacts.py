"""Blender -P gunner_contacts.py -- <stage>. Decode the actual VAT, not an IK preview."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
from arm_review import review
from contacts import decoder, transfer
from gunner_stations import ASSET, FRONT, GRIP, PIVOT, REST


def read(stage):
    folder = stage / "issued/desktop/vat" / ASSET
    meta = json.loads((folder / "vat.json").read_text())
    n, w = meta["frames"], meta["atlas"]["width"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    pixels = np.frombuffer(raw, dtype="<u2").reshape(-1, n, w, 3)
    table = pixels.transpose(1, 0, 2, 3).reshape(n, -1, 3)[:, : meta["vertices"]]
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    q = lo + table * ((hi - lo) / 65535.0)
    return meta, q[:, :, [0, 2, 1]] * [2.0, -2.0, 2.0]


def footsteps(meta, q, p, g):
    """Recover walking speed from the anchored heel and toe, not the clip duration."""
    from motion_math import limbs

    result = {}
    for clip in meta["clips"]:
        name = clip["name"]
        if name not in {"walk", "run"}:
            continue
        stance = 0.362 if name == "walk" else 0.339
        n = clip["frameCount"] - 1
        report = {}
        for side, sign in [("l", 1), ("r", -1)]:
            phase = (np.arange(n) / n + (0.5 if sign < 0 else 0.0)) % 1.0
            planted = phase < stance
            frames = np.flatnonzero(planted) + clip["firstFrame"]
            ankle = limbs(sign, True)[1][2]
            shoe = np.char.startswith(g, "Lower | foot_" + side)
            speed = []
            for toe in [False, True]:
                active = phase[planted] >= 0.4 * stance
                ids = frames[active == toe]
                if len(ids) < 2:
                    continue
                point = ankle + np.array([0, -0.216 if toe else 0.066, -ankle[2]])
                measured = transfer(p[shoe].astype(float), q[ids][:, shoe], point)
                speed.extend((np.diff(measured[:, 1]) * 15).tolist())
            assert len(speed) > 1 and np.max(np.abs(np.array(speed) - 1.92)) < 0.001, speed
            report[side] = np.round([min(speed), max(speed)], 5).tolist()
        result[name] = report
    return result


def audit(stage):
    meta, q = read(stage)
    a = np.load(stage / "Gunner.npz")
    p, g, t = [a[k] for k in ("p", "groups", "f")]
    ranks = np.load(stage / "GunnerRanks.npz")
    high = np.load(stage / "GunnerSource.npz")
    proof = {
        "asset": ASSET,
        "vertices": len(p),
        "frames": len(q),
        "fps": meta["fps"],
        "lod": [len(t)] + [ranks[f"lod{k}"].size // 3 for k in (1, 2, 3)],
        "sourceTriangles": sum(len(high[k]) for k in high.files if k.startswith("t")),
        "clips": meta["clips"],
        "sha": meta["sourceSha256"],
        "arms": {},
        "stanceTilesPerSecond": footsteps(meta, q, p, g),
    }
    assert np.isfinite(q).all() and meta["fps"] == 30
    attack = next(c for c in meta["clips"] if c["name"] == "attack")
    first = attack["firstFrame"]
    aim = first + 47
    assert attack["frameCount"] == 85
    peak = first + 51
    shot = q[first : first + 85]
    np.save(stage / "shots.npy", shot.astype("f"))
    limbs = json.loads((stage / "Arms.json").read_text())

    def match(prefix):
        return np.char.startswith(g, prefix)

    def fitted(mask, anchor):
        assert mask.sum() > 10
        return transfer(p[mask].astype(float), q[:, mask], anchor)

    def mm(v):
        return round(float(1000 * np.linalg.norm(v, axis=-1).max()), 4)

    def closest(prefix, anchor):
        names = np.unique(g[match(prefix)])
        name = min(names, key=lambda k: np.linalg.norm(p[g == k].mean(0) - anchor))
        return g == name

    for j, (side, tool) in enumerate([("r", "trigger"), ("l", "foregrip")]):
        start, elbow, wrist = np.array(limbs[side])
        grip = GRIP - j * REST[:, 1] * FRONT
        sleeve = closest("Arm •", (start + elbow) * 0.5)
        cuff = closest("Forearm", (wrist + elbow) * 0.5)
        # Sample the proximal palm only: moving digits cannot be used as a rigid wrist.
        palm = (g == "M.Body") & (np.linalg.norm(p - wrist, axis=1) < 0.074)
        with np.load(stage / "Release.npz") as poses:
            palm[poses["idx"][np.linalg.norm(poses["delta"], axis=1) > 0.00002]] = False
        shoulder = fitted(sleeve, start)
        joint = fitted(cuff, elbow)
        end = fitted(palm, wrist)
        hand = fitted(palm, grip)
        anchor = fitted(g == "Sword • " + tool, grip)
        gap = max(mm(fitted(sleeve, elbow) - joint), mm(fitted(cuff, wrist) - end))
        held = np.ones(len(q), bool)
        if side == "r":
            held[first + 56 : first + 84] = False
        drift = mm((hand - anchor)[held])
        result = {
            "socketDriftMm": drift,
            "chainGapMm": gap,
            "held": int(held.sum()),
            "palmSamples": int(palm.sum()),
        }
        print(side, result, flush=True)
        assert max(gap, drift) < 0.2
        for clip in meta["clips"]:
            i = clip["firstFrame"]
            at = slice(i, i + clip["frameCount"])
            report = review(
                shoulder[at],
                joint[at],
                end[at],
                hand[at],
                held=held[at],
                limits={
                    "wrist_max": 40,
                    "elbow_min": 54,
                    "elbow_max": 162,
                    "step_max": 11,
                    "spike_max": 5,
                },
            )
            assert not report["violations"], report["violations"][:4]
            result[clip["name"]] = {
                k: round(v["value"], 3)
                for k, v in report["overall"]["peaks"].items()
                if "speed" not in k
            }
        proof["arms"][side] = result
    barrel = g == "Sword • barrel"
    forward = fitted(barrel, GRIP - REST[:, 1]) - fitted(barrel, GRIP)
    proof["aimXYZ"] = (forward[aim, [0, 2, 1]] * [1, 1, -1]).round(5).tolist()
    proof["riseDeg"] = round(float(np.degrees(np.arcsin(forward[peak, 2]))), 3)
    pivot = GRIP + REST @ PIVOT
    proof["serpentinePinDriftMm"] = mm(fitted(g == "Sword • serpentine", pivot) - fitted(barrel, pivot))
    assert proof["aimXYZ"][2] > 0.999 and proof["riseDeg"] > 5 and proof["serpentinePinDriftMm"] < 0.2

    # Test triangle contacts for body vs all non-grasp components through all takes.
    def subset(mask):
        v, ix = np.unique(t[mask[t[:, 0]]].ravel(), return_inverse=True)
        return v, ix.reshape(-1, 3).tolist()

    def surface(points, subset):
        v, ix = subset
        return BVHTree.FromPolygons(points[v].tolist(), ix, all_triangles=True)

    def closest_mm(tree, v):
        return round(min(tree.find_nearest(x)[3] for x in v) * 1000, 3)

    skin = g == "M.Body"
    heel = match("Sword • heel")
    cap = subset(match("Chest |"))
    head = subset((skin & (p[:, 2] > 1.464)) | match("Head •"))
    palm = subset(skin & (p[:, 2] < 1.464) & (p[:, 0] < -0.047))
    lock = match("Sword • pan") | match("Sword • serpentine")
    all_body = subset(
        skin
        | match("Head")
        | match("Spangenhelm")
        | match("Upper arm")
        | match("Arm •")
        | match("Forearm")
        | match("Chest |")
    )
    all_tool = subset(match("Sword •") & ~match("Sword • trigger") & ~match("Sword • foregrip"))
    crossings = []
    for i, row in enumerate(q):
        pairs = surface(row, all_body).overlap(surface(row, all_tool))
        if pairs:
            crossings.append([i, len(pairs)])
    proof["nonGripIntersections"] = crossings
    proof["headClearanceAtAimMm"] = closest_mm(surface(q[aim], head), q[aim, all_tool[0]])
    proof["shoulderPadGapMm"] = closest_mm(surface(q[aim], cap), q[aim, heel])
    proof["resetHandPanGapMm"] = min(
        closest_mm(surface(frame, palm), frame[lock]) for frame in shot[65:75]
    )
    print(
        crossings[:10],
        proof["headClearanceAtAimMm"],
        proof["shoulderPadGapMm"],
        proof["resetHandPanGapMm"],
        flush=True,
    )
    assert not crossings and proof["shoulderPadGapMm"] < 8 and proof["resetHandPanGapMm"] < 13
    return proof


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    result = audit(stage)
    (stage / "audit.json").write_text(json.dumps(result, indent=2))
    print(result["lod"], result["frames"], "verified")

"""Audit the decoded VAT independently of the FK that wrote it."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
from contacts import REIN, decoder, transfer
from scout_stations import ARMS, BLADE, CURVE, EDGE, GRIP, LENGTH, SHAFT, SWEEP


def audit(stage):
    folder = stage / "issued/desktop/vat/v2_scout_cavalry_west_europe"
    low = np.load(stage / "Scout.npz")
    p, g = low["p"].astype(float), low["groups"]
    meta = json.loads((folder / "vat.json").read_text())
    assert meta["vertices"] == len(p)
    width = meta["atlas"]["width"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    frames = meta["frames"]
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]

    def read(mask):
        ids = np.flatnonzero(mask)
        q = lo + table[:, ids // width, ids % width, :] * ((hi - lo) / 65535.0)
        return q[:, :, [0, 2, 1]] * [2, -2, 2]

    ranges = {
        c["name"]: slice(c["firstFrame"], c["firstFrame"] + c["frameCount"]) for c in meta["clips"]
    }
    live = np.ones(frames, bool)
    live[ranges["death"]] = False
    ranks = np.load(stage / "ScoutRanks.npz")
    report = {
        "frames": frames,
        "live": int(live.sum()),
        "vertices": len(p),
        "fps": meta["fps"],
        "triangles": [len(low["f"])] + [ranks[f"lod{k}"].size // 3 for k in [1, 2, 3]],
    }
    # A valid index stream can still have lost a rider when simplified
    # against horse-sized bounds. Check the articulated pieces per rank.
    anatomy = {
        "face": (g == "M.Body") & (p[:, 2] > 2.155),
        "leftHand": (g == "M.Body") & (p[:, 2] <= 2.155) & (p[:, 0] > 0),
        "rightHand": (g == "M.Body") & (p[:, 2] <= 2.155) & (p[:, 0] < 0),
        "helmet": g == "Armet • road skull",
        "saber": g == "Lance • shaft curved falchion",
        "mount": g == "Destrier • Anatomy & coat",
    }
    for arm in ("Arm • padded linen", "Forearm • field cuffs"):
        for suffix in ("", ".001"):
            anatomy[arm + suffix] = g == (arm + suffix)
    levels = [low["f"]] + [ranks[f"lod{k}"].reshape(-1, 3) for k in [1, 2, 3]]
    report["visibleTriangles"] = {}
    for part, mask in anatomy.items():
        counts = [int(mask[indices[:, 0]].sum()) for indices in levels]
        assert min(counts) >= 24, (part, counts)
        report["visibleTriangles"][part] = counts
    for name, c, axis, label in [
        ("saber", GRIP, SHAFT, "Lance • shaft and guard"),
        ("reins", REIN, np.array([0.0, 0.0, 1.0]), "Bridle"),
    ]:
        along = (p - c) @ axis
        radial = np.linalg.norm(p - c - axis * along[:, None], axis=1)
        hand = (g == "M.Body") & (abs(along) < 0.044) & (radial < 0.031)
        tool = np.char.startswith(g, label) & (abs(along) < 0.18) & (radial < 0.048)
        assert hand.sum() > 25 and tool.sum() >= 6, (name, hand.sum(), tool.sum())
        wrist = transfer(p[hand], read(hand), c)
        grip = transfer(p[tool], read(tool), c)
        drift = np.linalg.norm(wrist - grip, axis=1) * 1000
        report[name] = {
            "fist": int(hand.sum()),
            "handle": int(tool.sum()),
            "maxDriftMm": round(float(drift[live].max()), 4),
        }
        assert drift[live].max() < 0.5, report
    blade = read(g == "Lance • shaft curved falchion")
    horse = read(np.char.startswith(g, "Destrier"))
    distances = [cKDTree(h).query(b)[0].min() for b, h in zip(blade[live], horse[live])]
    report["nearestBladeHorseVertexMm"] = round(float(min(distances) * 1000), 3)
    assert min(distances) > 0.025, report
    strike = blade[ranges["attack"]]
    tip = strike[:, np.argmax(strike[0, :, 2]), :]
    report["saberTipStrokeM"] = np.round(np.ptp(tip, axis=0), 3).tolist()
    assert np.ptp(tip[:, 2]) > 1.0, report
    # Decode in game coordinates (+Z forward, +Y up); a correctly gripped
    # sword can still miss entirely if the snap precedes the rider's reach.
    tip_game = tip[:, [0, 2, 1]] * [0.5, 0.5, -0.5]
    nose = -0.5 * horse[ranges["attack"], :, 1].min(axis=1)
    peak = int(np.argmax(tip_game[:, 2]))
    report["peakAttack"] = {
        "index": peak,
        "tip": np.round(tip_game[peak], 4).tolist(),
        "noseZ": round(float(nose[peak]), 4),
        "framesInFront": int(np.sum(tip_game[:, 2] > nose)),
    }
    assert tip_game[peak, 2] >= 0.91 and tip_game[peak, 2] > nose[peak], report
    # Recover the blade's own rigid frame from VAT. The convex edge is
    # opposite the sweep of the spine; a centreline-only check would let a
    # backwards blade pass. Sample the cutting portion rather than recovery.
    edge = EDGE
    src = p[g == "Lance • shaft curved falchion"]
    u, _, v = np.linalg.svd((src - src.mean(0)).T @ (strike - strike.mean(1, keepdims=True)))
    basis = u @ v
    report["edgeDotAtStrike"] = {}
    assert 3 <= peak <= len(strike) - 4, peak
    for t in (0.5, 0.8, 0.93):
        tangent = BLADE * LENGTH - edge * (2 * CURVE * t + 6 * SWEEP * t**5)
        tangent /= np.linalg.norm(tangent)
        normal = edge - (edge @ tangent) * tangent
        normal /= np.linalg.norm(normal)
        spot = GRIP + SHAFT * 0.078 + BLADE * (LENGTH * t) - edge * (CURVE * t**2 + SWEEP * t**6)
        path = (spot - src.mean(0)) @ basis + strike.mean(1)
        vel = np.diff(path, axis=0)
        vel /= np.maximum(1e-8, np.linalg.norm(vel, axis=-1, keepdims=True))
        score = (vel * (normal @ basis[:-1])).sum(axis=-1)[peak - 3 : peak + 3]
        report["edgeDotAtStrike"][str(t)] = np.round(score, 4).tolist()
        assert score.min() > 0.55, (t, score)

    # Recover joint centres from each separate rigid part. A shared
    # attachment can pass the drift test with a completely broken wrist.
    def closest(prefix, anchor):
        names = np.unique(g[np.char.startswith(g, prefix)])
        label = min(names, key=lambda k: np.linalg.norm(p[g == k].mean(0) - anchor))
        return g == label

    def degrees(u, v):
        dot = (u * v).sum(1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1))
        return np.degrees(np.arccos(np.clip(dot, -1, 1)))

    report["limbs"] = {}
    for name, grip, s in [("r", GRIP, -1), ("l", REIN, 1)]:
        a, e, wrist = np.array(ARMS[s])
        skin = (g == "M.Body") & (np.linalg.norm(p - grip, axis=1) < 0.075)
        arm = closest("Arm ", (a + e) * 0.5)
        fore = closest("Forearm ", (e + wrist) * 0.5)
        palm, sleeve, cuff = read(skin), read(arm), read(fore)
        shoulder = transfer(p[arm], sleeve, a)
        joint = transfer(p[fore], cuff, e)
        end = transfer(p[skin], palm, wrist)
        centre = transfer(p[skin], palm, grip)
        elbow = degrees(shoulder - joint, end - joint)
        wrist_angle = degrees(end - joint, centre - end)
        gap = max(
            np.linalg.norm(transfer(p[arm], sleeve, e) - joint, axis=1).max(),
            np.linalg.norm(transfer(p[fore], cuff, wrist) - end, axis=1).max(),
        )
        assert gap < 0.0005 and wrist_angle.max() < 45 and elbow.min() > 40 and elbow.max() < 162, (
            name,
            gap,
            wrist_angle.max(),
            elbow.min(),
            elbow.max(),
        )
        report["limbs"][name] = {"gapMm": round(float(gap) * 1000, 4)}
        for clip in meta["clips"]:
            i = clip["firstFrame"]
            sl = slice(i, i + clip["frameCount"])
            report["limbs"][name][clip["name"]] = {
                label: np.round([arr[sl].min(), arr[sl].max()], 2).tolist()
                for label, arr in [("wristDeg", wrist_angle), ("elbowDeg", elbow)]
            }
    return report


if __name__ == "__main__":
    output = json.dumps(audit(Path(sys.argv[1])), indent=2)
    print(output)
    Path(sys.argv[2]).write_text(output + "\n")

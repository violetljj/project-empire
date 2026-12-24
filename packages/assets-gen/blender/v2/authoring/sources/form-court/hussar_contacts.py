"""Audit the decoded VAT independently of the FK that wrote it."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
from contacts import decoder, transfer
from hussar_stations import ARMS, EDGE, GRIP, REIN
from hussar_stations import AXIS as SHAFT


def audit(stage):
    folder = stage / "issued/desktop/vat/v2_hussar_raider_west_europe"
    low = np.load(stage / "Hussar.npz")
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

    ranges = {c["name"]: slice(c["firstFrame"], c["firstFrame"] + c["frameCount"]) for c in meta["clips"]}
    live = np.ones(frames, bool)
    live[ranges["death"]] = False
    ranks = np.load(stage / "HussarRanks.npz")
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
        "leftHand": np.char.startswith(g, "Gauntlet") & (p[:, 0] > 0),
        "rightHand": np.char.startswith(g, "Gauntlet") & (p[:, 0] < 0),
        "helmet": g == "Armet • Busby",
        "saber": g == "Lance • shaft eagle saber",
        "torso": g == "Chest | Dolman",
        "collar": g == "Chest | Stock",
        "plate": g == "Chest | Mirror",
        "wing": g == "Saddle • Falcon wing",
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
        ("reins", REIN, np.array([0.0, 0.0, 1.0]), "Bridle • curb"),
    ]:
        along = (p - c) @ axis
        radial = np.linalg.norm(p - c - axis * along[:, None], axis=1)
        hand = np.char.startswith(g, "Gauntlet") & (abs(along) < 0.044) & (radial < 0.031)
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
    # Check every retained rank reaches the two actual anchor points, not
    # merely the curb's rigid knot inside the glove.
    report["traces"] = {}
    for side, name in ((-1, "Off"), (1, "Near")):
        label = "Bridle • " + name + " trace"
        trace = g == label
        paths = read(trace)
        anchors = np.char.startswith(g, "Bridle • curb")
        mount_start = np.array([side * 0.09181, -1.33113, 1.63645])
        fist_end = REIN + np.array([0.0, 0.0, side * 0.052])
        ends = []
        for k, pt in enumerate((mount_start, fist_end)):
            fit = anchors & (np.linalg.norm(p - pt, axis=1) < (0.09 if not k else 0.043))
            assert fit.sum() >= 6
            origin = transfer(p[fit], read(fit), pt)
            gaps = []
            for indices in levels:
                active = np.zeros(len(p), bool)
                active[indices] = True
                dist = np.linalg.norm(paths[:, active[trace]] - origin[:, None], axis=-1).min(axis=1)
                gaps.append(round(float(dist[live].max() * 1000), 2))
            ends.append(gaps)
        rail = trace & (p[:, 1] > -1.05) & (p[:, 1] < -0.492)
        head = np.char.startswith(g, "Destrier") & (p[:, 2] > 1.32) & (p[:, 1] < -0.31)
        space = min(
            cKDTree(x).query(y)[0].min() for x, y in zip(read(head)[live], read(rail)[live], strict=True)
        )
        assert np.max(ends) < 15.0 and space > 0.010, (name, ends, space)
        report["traces"][name] = {
            "bitMaxGapMm": ends[0],
            "knotMaxGapMm": ends[1],
            "neckVertexMinMm": round(float(space * 1000), 2),
        }
    blade = read(g == "Lance • shaft eagle saber")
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
    # Fit the edge shoulder independently using the actual encoded vertices.
    mask = g == "Lance • shaft eagle saber"
    w = GRIP + 0.85 * SHAFT - 0.081 * EDGE
    centre = transfer(p[mask], strike, w)
    edge = transfer(p[mask], strike, w + EDGE) - centre
    speed = np.gradient(centre, axis=0)
    edge_dot = np.sum(speed * edge, axis=1) / np.maximum(1e-9, np.linalg.norm(speed, axis=1))
    active = tip_game[:, 2] > nose
    report["peakAttack"].update(
        lead=float((tip_game[:, 2] - nose).max()), minEdgeCosine=float(edge_dot[active].min())
    )

    assert np.all(edge_dot[active] > 0.8)

    # Recover the arm chain from the actual quantised transforms. A good
    # handle fit alone cannot detect a raised or inverted elbow.
    def locate(mask, point):
        return transfer(p[mask], read(mask)[ranges["attack"]], point)

    def direction(x):
        return x / np.linalg.norm(x, axis=1, keepdims=True)

    def angle(u, v):
        return np.degrees(np.arccos(np.clip((u * v).sum(1), -1, 1)))

    shoulder0, elbow0, wrist0 = ARMS[-1]
    fore = np.char.startswith(g, "Forearm") & (p[:, 0] < 0)
    shoulder = locate(anatomy["torso"], shoulder0)
    elbow = locate(fore, elbow0)
    wrist = locate(fore, wrist0)
    grip = locate(anatomy["rightHand"], GRIP)
    upper = direction(elbow - shoulder)
    forearm = direction(wrist - elbow)
    fist = direction(grip - wrist)
    chain = [upper, forearm, fist]
    # Include the seam where the attack blends into the guard.
    step = [angle(np.roll(x, 1, axis=0), x).max() for x in chain]
    opening = angle(-upper, forearm)
    deviation = angle(forearm, fist)

    def delta(curve):
        return float(np.abs(curve - np.roll(curve, 1)).max())

    report["arm"] = {
        "maxDirectionStepDeg": np.round(step, 3).tolist(),
        "maxElbowDeltaDeg": round(delta(opening), 3),
        "maxWristDeltaDeg": round(delta(deviation), 3),
        "maxWristBendDeg": round(float(deviation.max()), 3),
        "frames": {
            str(i): {
                "elbowOpening": round(float(opening[i]), 2),
                "wristBend": round(float(deviation[i]), 2),
                "elbowBelowShoulder": round(float(shoulder[i, 2] - elbow[i, 2]), 3),
            }
            for i in (13, 25, 29, 38)
        },
    }
    assert np.all(np.array(step) < [10, 14, 18]) and deviation.max() < 27, report["arm"]
    assert opening[25] > 150 and elbow[25, 2] < shoulder[25, 2] - 0.08, report["arm"]
    collar = read(g == "Chest | Stock")
    neck = read(anatomy["face"])
    shoulder = read(np.char.startswith(g, "Arm • padded"))
    chest = read(anatomy["torso"])
    for label, x, y in [("neckToCollar", neck, collar), ("sleeveToTorso", shoulder, chest)]:
        ds = [cKDTree(u).query(v)[0].min() for u, v in zip(x[live], y[live], strict=True)]
        report[label + "MaxGapMm"] = round(float(max(ds)) * 1000, 2)
    crest = read(g == "Armet • Aigrette")
    wing = read(g == "Saddle • Falcon wing")
    report["wingToAigretteMm"] = round(
        float(min(cKDTree(u).query(v)[0].min() for u, v in zip(crest[live], wing[live], strict=True)))
        * 1000,
        2,
    )
    return report


if __name__ == "__main__":
    output = json.dumps(audit(Path(sys.argv[1])), indent=2)
    print(output)
    Path(sys.argv[2]).write_text(output + "\n")

"""Decode the issued 16-bit atlas. Check both arm chains, bit, fist and lance on every take."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(here / "form-guard"), str(here / "form-oath")]
from arm_review import review
from cavalier_motion import ARMS, GRIP, REIN, SHAFT
from cavalier_stage import ID, ROLE
from contacts import decoder, transfer


def read(stage):
    src = np.load(stage / (ROLE + ".npz"))
    p, g, f = src["p"].astype(float), src["groups"], src["f"]
    folder = stage / "issued" / "desktop" / "vat" / ID
    meta = json.loads((folder / "vat.json").read_text())
    width = meta["atlas"]["width"]
    raw = subprocess.check_output(
        ["node", "-e", decoder, str(folder / "positions.png")]
    )
    frames = meta["frames"]
    table = (
        np.frombuffer(raw, dtype="<u2")
        .reshape(-1, frames, width, 3)
        .transpose(1, 0, 2, 3)
    )
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    clips = {
        c["name"]: slice(c["firstFrame"], c["firstFrame"] + c["frameCount"])
        for c in meta["clips"]
    }
    a = table.reshape(frames, -1, 3)[:, : len(p)]
    q = (lo + a * ((hi - lo) / 65535.0))[:, :, [0, 2, 1]] * [2, -2, 2]
    return p, g, f, q, clips


def audit(stage):
    p, g, f, q, clips = read(stage)
    names = np.unique(g)

    def part(*args):
        return np.isin(g, [k for k in names if k.startswith(args)])

    live = np.ones(len(q), bool)
    live[clips["death"]] = False
    levels = np.load(stage / (ROLE + "Ranks.npz"))
    report = {
        "frames": len(q),
        "live": int(live.sum()),
        "vertices": len(p),
        "triangles": [len(f)] + [levels[k].size // 3 for k in levels],
    }
    from motion_math import unit

    R = np.linalg.norm
    indices = [f] + [levels[k].reshape(-1, 3) for k in levels]
    report["parts"] = {}
    for prefix in [
        "M.Body",
        "Forearm | fluted",
        "Arm •",
        "Upper arm | overlapping",
        "Cuisse",
        "Greave",
        "Sabatons",
        "Stirrups",
        "Saddle • tree",
        "Destrier • Anatomy",
        "Destrier • Hooves",
        "Armet • Kestrel",
        "Bridle • Lead",
        "Barding • Falds",
        "Lance • shaft",
        "Lance • Solar",
        "Lance • swallowtail",
    ]:
        counts = [int(part(prefix)[t[:, 0]].sum()) for t in indices]
        report["parts"][prefix] = counts
        assert min(counts) > 20, (prefix, counts)
    # Fit the stirrup tread and the boot separately back to the same ball
    # joint. Ground compression in the fall is not a foot placement test.
    report["stirrups"] = {}
    for side in [-1, 1]:
        center = np.array([0.478 * side, -0.17845, 0.892])
        near = p[:, 0] * side > 0
        shoe = part("Sabatons") & near
        rail = part("Stirrups") & near & (p[:, 2] < 0.93)
        shoe_fit = transfer(p[shoe], q[:, shoe], center)
        rail_fit = transfer(p[rail], q[:, rail], center)
        gap = p[shoe, 2].min() - p[rail & (abs(p[:, 0] - center[0]) < 0.084), 2].max()
        drift = R(shoe_fit - rail_fit, axis=1)[live].max()
        report["stirrups"][str(side)] = {
            "gapMm": round(1000 * float(gap), 3),
            "driftMm": round(1000 * float(drift), 3),
        }
        assert abs(gap) < 0.014 and drift < 0.0001
    report["recoilSeamMm"] = float(R(q[clips["recoil"]][-1] - q[0], axis=1).max() * 500)
    assert report["recoilSeamMm"] <= 0.08
    for s, grip, axis, name, mask in [
        (-1, GRIP, SHAFT, "lance", part("Lance • shaft of")),
        (1, REIN, np.array([0, 0, 1]), "reins", part("Bridle • Hand")),
    ]:
        hand = part("M.Body") & (p[:, 0] * s > 0)
        center = transfer(p[hand], q[:, hand], grip)
        along = (p - grip) @ axis
        radial = R(p - grip - along[:, None] * axis, axis=1)
        near = mask & (abs(along) < 0.151) & (radial < 0.039)
        print(name, hand.sum(), near.sum(), R(p[hand] - grip, axis=1).min())
        attach = transfer(p[near], q[:, near], grip)
        drift = R(center - attach, axis=1) * 1000
        a, b, c = ARMS[s]
        upper = part("Arm •") & (p[:, 0] * s > 0)
        fore = part("Forearm | fluted") & (p[:, 0] * s > 0)
        shoulder = transfer(p[upper], q[:, upper], a)
        elbow = transfer(p[upper], q[:, upper], b)
        wrist = transfer(p[fore], q[:, fore], c)
        report[name] = {
            "peakDriftMm": round(float(drift.max()), 4),
            "liveDriftMm": round(float(drift[live].max()), 4),
            "elbowDriftMm": round(
                float(
                    R(elbow - transfer(p[fore], q[:, fore], b), axis=1)[live].max()
                    * 1000
                ),
                4,
            ),
            "wristDriftMm": round(
                float(
                    R(wrist - transfer(p[hand], q[:, hand], c), axis=1)[live].max()
                    * 1000
                ),
                4,
            ),
        }
        assert drift.max() < 0.1 and min(near.sum(), hand.sum()) > 20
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
            assert not data["violations"], (name, key, data["violations"][:2])
            report[name][key] = {
                k: round(v["value"], 2)
                for k, v in data["overall"]["peaks"].items()
                if "speed" not in k
            }
    spear = part("Lance • shaft spearhead")
    tip = q[:, spear][:, np.argmax(p[spear, 2])]
    horse = part("Destrier")
    # Signed direction: the spearhead, never the butt, exits by the index.
    index = unit(
        q[:, part("Gauntlet • index_01_r")].mean(1)
        - q[:, part("Gauntlet • pinky_01_r")].mean(1)
    )
    axis = unit(tip - q[:, part("Lance • shaft of")].mean(1))
    cosine = (axis * index).sum(1)
    assert cosine.min() > 0.9
    report["indexToTipCosMin"] = round(float(cosine.min()), 5)
    for clip in ["attack", "charge"]:
        sl = clips[clip]
        peak = np.argmin(tip[sl, 1])
        nose = -0.5 * q[sl][:, horse, 1].min(axis=1)
        game = tip[sl][:, [0, 2, 1]] * [0.5, 0.5, -0.5]
        report[clip] = {
            "peak": int(peak),
            "gameTip": np.round(game[peak], 4).tolist(),
            "nose": round(float(nose[peak]), 4),
            "framesBeyond": int((game[:, 2] > nose).sum()),
        }
    assert report["attack"]["framesBeyond"] >= 12 and report["charge"][
        "framesBeyond"
    ] == len(q[clips["charge"]])
    print(json.dumps(report, ensure_ascii=False), flush=True)
    (stage / "contacts.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    audit(Path(sys.argv[-1]))

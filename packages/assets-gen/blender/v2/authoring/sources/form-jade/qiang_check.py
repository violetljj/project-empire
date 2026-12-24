"""Read back the emitted VAT. Recover hand sockets from fitted palm vertices,
not the moving shaft; recover the long bones from the inner sleeve.
Run with Blender -b -P qiang_check.py -- stage.
"""

from pathlib import Path
import json
import sys

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parents[4] / "vat")]
from arm_review import review
from motion_math import unit, limbs, smooth
from motion_arms import STAFF, FREE
from codec import read_png
from qiang_field import ASSET


def unpack(stage):
    folder = stage / "issued" / "desktop" / "vat" / ASSET
    meta = json.loads((folder / "vat.json").read_text())
    atlas = read_png(folder / "positions.png")
    f, v = meta["frames"], meta["vertices"]
    a = atlas.reshape((-1, f, 4096, 3)).transpose(1, 0, 2, 3).reshape(f, -1, 3)[:, :v]
    lo, hi = map(np.array, (meta["bounds"]["min"], meta["bounds"]["max"]))
    p = lo + a * (hi - lo) / 65535
    return p[:, :, [0, 2, 1]] * [2, -2, 2], meta["clips"]


def register(source, dest, targets):
    a, b = source.mean(0), dest.mean(0)
    left, _, right = np.linalg.svd((source - a).T @ (dest - b))
    return (np.array(targets) - a) @ left @ right + b


def check(stage):
    with np.load(stage / "Spear.npz") as model, np.load(stage / "Hand.npz") as hand:
        p, g = model["p"], model["groups"]
        left = dict(hand)
    v, clips = unpack(stage)
    pole = g == "prop_r"
    shaft = np.array([register(p[pole], pose[pole], [STAFF, STAFF + [0, 0, 1.3962]]) for pose in v])
    direction = unit(shaft[:, 1] - shaft[:, 0])
    results = {}
    for clip in clips:
        label = clip["name"]
        start = clip["firstFrame"]
        end = start + clip["frameCount"]
        details = {}
        for side, s in [("_r", -1), ("_l", 1)]:
            arm, _ = limbs(s, True)
            shoulder, elbow, wrist = arm
            up = g == "upperarm" + side
            along = (p - elbow) @ unit(shoulder - elbow)
            upper = up & (along > 0.016) & (along < 0.158)
            m = g == "hand" + side
            palm = (p[m] - wrist) @ unit(wrist - elbow) > 0.044
            bind = left["xyz"] if s > 0 else p[m] - STAFF
            palm &= np.linalg.norm(bind[:, :2], axis=1) > 0.023
            poses = []
            held = []
            for t, i in zip(np.linspace(0, 1, end - start), range(start, end), strict=True):
                a, b = register(p[upper], v[i, upper], [shoulder, elbow])
                if s > 0:
                    u = (
                        smooth(0.169, 0.317, t) * smooth(0.878, 0.747, t)
                        if label == "attack"
                        else float(label == "brace")
                    )
                    mat = left["orientation"]
                    source = (p[m] - wrist) * (1 - u) + (left["xyz"] - left["wrist"]) @ mat * u
                    socket = (FREE - wrist) * (1 - u) - left["wrist"] @ mat * u
                    c, d = register(source[palm], v[i, m][palm], [[0, 0, 0], socket])
                    held.append(label == "brace" or label == "attack" and 0.317 <= t <= 0.742)
                else:
                    c, d = register(p[m][palm], v[i, m][palm], [wrist, STAFF])
                    held.append(label != "death")
                poses.append([a, b, c, d])
            pts = np.array(poses)
            report = review(
                *pts.transpose(1, 0, 2),
                held=held,
                limits={"wrist_max": 45, "elbow_min": 39, "elbow_max": 165, "step_max": 25, "spike_max": 10},
            )
            offset = np.linalg.norm(np.cross(pts[:, 3] - shaft[start:end, 0], direction[start:end]), axis=1)
            drift = offset[held].max(initial=0) * 1000
            report["held_axis_mm"] = (offset[held] * 1000).tolist()
            assert drift < 0.15 and not report["violations"], (label, side, drift, report["violations"][:1])
            clearance = (
                np.linalg.norm(
                    np.cross(v[start:end, m] - shaft[start:end, 0, None], direction[start:end, None]), axis=2
                )
                * 1000
            )
            report["all_frame_radius_mm"] = clearance.min(axis=1).tolist()
            assert clearance.min() > 16.3, (label, side, clearance.min())
            if any(held):
                glove = v[start:end, m][held]
                distance = (
                    np.linalg.norm(
                        np.cross(glove - shaft[start:end, 0][held, None], direction[start:end][held, None]),
                        axis=2,
                    )
                    * 1000
                )
                report["glove_min_radius_mm"] = distance.min(axis=1).tolist()
                report["glove_contact_vertices"] = (distance < 18.5).sum(axis=1).tolist()
                print("Contact", label, side, float(distance.min()), int((distance < 18.5).sum(axis=1).min()))
                assert distance.min() > 16.3 and (distance < 18.5).sum(axis=1).min() > 20
            details[side] = report
            peaks = report["overall"]["peaks"]
            print(
                label,
                side,
                "palm error mm",
                round(drift, 3),
                {k: round(a["value"], 1) for k, a in peaks.items() if "speed" not in k},
            )
        results[label] = details
        if label in ("attack", "brace"):
            tip = direction[start:end]
            print("Tip forward", label, tip[len(tip) // 2 + 2], "maximum forward", (-tip[:, 1]).max())
            details["point"] = tip.tolist()
            if label == "attack":
                assert -tip[22, 1] > 0.97 and abs(tip[22, 2]) < 0.035
            else:
                assert (-tip[:, 1]).min() > 0.76 and tip[:, 2].min() > 0.39
    (stage / "arms.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    check(Path(sys.argv[-1]))

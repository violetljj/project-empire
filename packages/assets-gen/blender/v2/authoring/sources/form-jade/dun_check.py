"""Recover the entire arm chain and blade normal from on-disk VAT vertices."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parents[4] / "vat"),
    str(here.parent / "form-guard"),
    str(here.parent / "form-oath"),
]
from arm_review import review
from codec import read_png
from contacts import transfer
from dun_issue import ASSET
from march_arms import POINTS, forward, frame
from motion_math import unit


def decode(stage):
    out = stage / "issued" / "desktop" / "vat" / ASSET
    meta = json.loads((out / "vat.json").read_text())
    f, w, v = meta["frames"], meta["atlas"]["width"], meta["vertices"]
    image = read_png(out / "positions.png")
    a = image.reshape(-1, f, w, 3).transpose(1, 0, 2, 3).reshape(f, -1, 3)[:, :v]
    lo, hi = [np.asarray(meta["bounds"][k]) for k in ("min", "max")]
    return (lo + a * (hi - lo) / 65535)[:, :, [0, 2, 1]] * [2, -2, 2], meta["clips"]


def check(stage):
    poses, clips = decode(stage)
    model = np.load(stage / "Warden.npz")
    p, g = model["p"].astype(float), model["groups"]
    results = {}
    for s, tool in [(-1, "Sword"), (1, "Escutcheon")]:
        shoulder, elbow, wrist, grip, axis = forward(True) if s < 0 else POINTS[True, s]

        def fit(mask, point):
            assert mask.sum() > 12
            return transfer(p[mask], poses[:, mask], point)

        upper = np.char.startswith(g, "Arm •") & (p[:, 0] * s > 0.1)
        fore = np.char.startswith(g, "Forearm") & (p[:, 0] * s > 0.1)
        station = (p - grip) @ axis
        radius = np.linalg.norm(np.cross(p - grip, axis), axis=1)
        hand = (g == "M.Body") & (abs(station) < 0.044) & (radius < 0.031)
        bar = np.char.startswith(g, tool) & (abs(station) < 0.115) & (radius < 0.022)
        a, b, c, d = fit(upper, shoulder), fit(upper, elbow), fit(fore, wrist), fit(hand, grip)
        drift = np.linalg.norm(d - fit(bar, grip), axis=1) * 1000
        height = poses[:, np.char.startswith(g, tool), 2].min()
        contact = np.count_nonzero(radius[hand] < 0.0175)
        print(
            tool,
            "palm drift mm",
            round(drift.max(), 4),
            "min clearance mm",
            round(height * 1000, 1),
            "inner vertices",
            contact,
        )
        assert drift.max() < 0.15 and height > 0 and contact > 10
        details = {}
        for clip in clips:
            start = clip["firstFrame"]
            sl = slice(start, start + clip["frameCount"])
            label = clip["name"]
            report = review(
                a[sl],
                b[sl],
                c[sl],
                d[sl],
                held=np.ones(len(a[sl]), bool),
                limits={"wrist_max": 36, "elbow_min": 55, "elbow_max": 175, "step_max": 22, "spike_max": 8},
            )
            print(
                tool,
                label,
                {
                    k: round(row["value"], 2)
                    for k, row in report["overall"]["peaks"].items()
                    if "speed" not in k
                },
            )
            assert not report["violations"], report["violations"][:2]
            if label == "attack" and s < 0:
                blade = np.char.startswith(g, "Sword • hollow")
                edge = frame(axis, grip - wrist)[:, 1]
                assert ((p[blade] - grip) @ edge).max() > 0.03
                span = grip + 0.74 * axis
                tip = fit(blade, span)[sl]
                velocity = np.gradient(tip, axis=0)
                along = fit(blade, span + axis)[sl] - tip
                outward = fit(blade, span + edge)[sl] - tip
                tangent = unit(velocity - along * np.sum(velocity * along, axis=1)[:, None])
                hit = (outward * tangent).sum(1)[21:27]
                print("edge vs cut", hit.round(4))
                assert hit.min() > 0.90
                report["edge"] = hit.tolist()
            details[label] = report
        results[tool] = {"clips": details, "drift_mm": drift.tolist()}
    (stage / "arms.json").write_text(json.dumps(results, indent=2))
    return poses


if __name__ == "__main__":
    check(Path(sys.argv[-1]))

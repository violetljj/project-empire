"""Measure actual VAT sceptre and staff placement independently of the rig sampling path."""

import json
import subprocess

import numpy as np
from arm_review import review
from contacts import decoder, transfer
from motion_arms import STAFF
from motion_math import limbs


def audit(r, stage):
    folder = stage / "issued/desktop/vat" / r.asset
    meta = json.loads((folder / "vat.json").read_bytes())
    raw = subprocess.check_output(
        ["node", "-e", decoder, str(folder / "positions.png")]
    )
    n, width = meta["frames"], meta["atlas"]["width"]
    arr = np.frombuffer(raw, "<u2").reshape(-1, n, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.asarray(meta["bounds"][k]) for k in ("min", "max")]
    with np.load(stage / (r.node + ".npz")) as mesh:
        p, g = mesh["p"].astype(float), mesh["groups"]

    def locate(mask, c):
        ids = np.flatnonzero(mask)
        assert len(ids) >= 5
        xyz = lo + arr[:, ids // width, ids % width] * ((hi - lo) / 65535)
        return transfer(p[ids], xyz[:, :, [0, 2, 1]] * [2, -2, 2], c)

    hand = (g == "hand_r") & (np.linalg.norm(p - STAFF, axis=1) < 0.059)
    bar = (g == "prop_r") & (abs(p[:, 2] - STAFF[2]) < 0.32)
    if bar.sum() < 6:
        bar = g == "prop_r"
    center = locate(hand, STAFF)
    offset = np.linalg.norm(center - locate(bar, STAFF), axis=1) * 1000
    (a, b, c), _ = limbs(-1, True)
    A, B, C = (
        locate(g == "upperarm_r", a),
        locate(g == "upperarm_r", b),
        locate(g == "lowerarm_r", c),
    )
    q = {}
    for clip in meta["clips"]:
        i = clip["firstFrame"]
        sl = slice(i, i + clip["frameCount"])
        peaks = review(A[sl], B[sl], C[sl], center[sl])["overall"]["peaks"]
        q[clip["name"]] = {
            "peakDriftMm": round(float(offset[sl].max()), 4),
            **{
                k: round(v["value"], 2)
                for k, v in peaks.items()
                if k in ("wrist_max", "elbow_max", "elbow_min", "step_max")
            },
        }
    print("STAFF", q, flush=True)
    (stage / "Fit.json").write_text(json.dumps(q, indent=2))
    assert max(x["peakDriftMm"] for k, x in q.items() if k != "death") < 1.8

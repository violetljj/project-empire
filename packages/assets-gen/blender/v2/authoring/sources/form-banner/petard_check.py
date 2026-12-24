"""Measure the whole articulated chain on deployed 16-bit samples, including recovery."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
from arm_review import review
from contacts import decoder, transfer
from petard_motion import CENTRE


def check(stage):
    folder = stage / "issued/desktop/vat/v2_petard_west_europe"
    a = np.load(stage / "Petard.npz")
    p, g = a["p"].astype(float), a["groups"]
    ranks = np.load(stage / "PetardRanks.npz")
    meta = json.loads((folder / "vat.json").read_text())
    w, frames = meta["atlas"]["width"], meta["frames"]
    raw = subprocess.check_output(
        ["node", "-e", decoder, str(folder / "positions.png")]
    )
    samples = (
        np.frombuffer(raw, dtype="<u2").reshape(-1, frames, w, 3).transpose(1, 0, 2, 3)
    )
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    q = lo + samples.reshape(frames, -1, 3)[:, : len(p)] * ((hi - lo) / 65535.0)
    q = q[:, :, [0, 2, 1]] * [2, -2, 2]
    np.save(stage / "decoded.npy", q.astype("f"))
    report = {
        "frames": frames,
        "vertices": len(p),
        "triangles": [len(a["f"])]
        + [ranks["lod" + str(i)].size // 3 for i in [1, 2, 3]],
        "arms": {},
    }
    src = np.load(stage / "PetardSource.npz")
    report["sourceTriangles"] = sum(len(src[k]) for k in src.files if k.startswith("t"))
    arms = json.loads((stage / "Arms.json").read_text())
    for side, s in (("r", -1), ("l", 1)):
        a, e, w = map(np.array, arms[side])
        grip = CENTRE + [0.286 * s, 0, 0]

        def fit(mask, point):
            assert mask.sum() > 25
            return transfer(p[mask], q[:, mask], point)

        palm = (g == "M.Body") & (np.linalg.norm(p - grip, axis=1) < 0.078)
        tool = np.char.startswith(g, "Sword • bail") & (p[:, 0] * s > 0)
        arm = np.char.startswith(g, "Arm •") & (p[:, 0] * s > 0)
        cuff = np.char.startswith(g, "Forearm") & (p[:, 0] * s > 0)
        shoulder = fit(arm, a)
        elbow = fit(arm, e)
        wrist = fit(cuff, w)
        hand = fit(palm, grip)
        check = {}
        report["arms"][side] = check
        for key, dist in [
            ("elbow", fit(cuff, e) - elbow),
            ("wrist", fit(palm, w) - wrist),
            ("grip", fit(tool, grip) - hand),
        ]:
            check[key + "GapMm"] = round(1000 * np.linalg.norm(dist, axis=1).max(), 4)
            assert check[key + "GapMm"] < 0.2
        for clip in meta["clips"]:
            name, start, count = [clip[k] for k in ("name", "firstFrame", "frameCount")]
            idx = slice(start, start + count)
            item = review(
                shoulder[idx],
                elbow[idx],
                wrist[idx],
                hand[idx],
                limits=dict(
                    wrist_max=36, elbow_min=55, elbow_max=165, step_max=22, spike_max=8
                ),
            )
            peaks = item["overall"]["peaks"]
            check[name] = {
                k: round(v["value"], 2) for k, v in peaks.items() if "speed" not in k
            }
            check[name]["violations"] = len(item["violations"])
            if item["violations"]:
                print(side, name, item["violations"][:2])
        # Decode a stable heel-world station through the first half of each support.
        ankle = np.array([s * 0.1359, -0.0234, 0.0727])
        heel = ankle + [0.0, 0.066, -ankle[2]]
        foot = np.char.startswith(g, "Lower | foot_" + side)
        trajectory = fit(foot, heel)
        for name in ["walk", "run"]:
            clip = next(c for c in meta["clips"] if c["name"] == name)
            n = clip["frameCount"] - 1
            i = clip["firstFrame"] + (n // 2 if s < 0 else 0)
            world = trajectory[i : i + 3].copy()
            world[:, 1] -= np.arange(3) * 4.48 / 30
            check[name]["heelSlideMm"] = round(
                float(np.linalg.norm(world - world[0], axis=1).max()) * 1000, 3
            )
            assert check[name]["heelSlideMm"] < 0.1, check
    attack = next(c for c in meta["clips"] if c["name"] == "attack")
    first = attack["firstFrame"]
    last = first + attack["frameCount"]
    vessel = g == "Sword • wine staves"
    centre = transfer(p[vessel], q[first:last, vessel], CENTRE)
    report["forwardCm"] = np.round((centre[0, 1] - centre[:, 1]) * 100, 1).tolist()
    (stage / "checks.json").write_text(json.dumps(report, indent=2))
    assert not any(
        item[clip["name"]]["violations"]
        for clip in meta["clips"]
        for item in report["arms"].values()
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))

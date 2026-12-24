"""Read back both hand sockets and the aim line from the actual 16-bit take."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
from arbalest_stations import FRONT, GRIP, REST
from contacts import decoder, transfer


def audit(d):
    folder = d / "issued/desktop/vat/v2_heavy_crossbowman_west_europe"
    a = np.load(d / "Arbalest.npz")
    p, g = a["p"].astype(float), a["groups"]
    ranks = np.load(d / "ArbalestRanks.npz")
    meta = json.loads((folder / "vat.json").read_text())
    w = meta["atlas"]["width"]
    frames = meta["frames"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, w, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]

    def read(mask):
        ids = np.flatnonzero(mask)
        q = lo + table[:, ids // w, ids % w, :] * ((hi - lo) / 65535.0)
        return q[:, :, [0, 2, 1]] * [2, -2, 2]

    report = {
        "frames": frames,
        "vertices": len(p),
        "triangles": [len(a["f"])] + [ranks["lod" + str(i)].size // 3 for i in [1, 2, 3]],
    }
    clip = next(c for c in meta["clips"] if c["name"] == "attack")
    np.save(
        d / "shots.npy",
        read(np.ones(len(p), dtype=bool))[
            clip["firstFrame"] : clip["firstFrame"] + clip["frameCount"]
        ],
    )
    for name, t in [("trigger", 0), ("foregrip", FRONT)]:
        c = GRIP - t * REST[:, 1]
        x, y, z = ((p - c) @ REST).T
        hand = (g == "M.Body") & (abs(z) < 0.048) & (np.hypot(x, y) < 0.036)
        tool = g == "Sword • " + name
        assert hand.sum() > 48 and tool.sum() > 24
        wrist = transfer(p[hand], read(hand), c)
        shaft = transfer(p[tool], read(tool), c)
        drift = np.linalg.norm(wrist - shaft, axis=1) * 1000
        report[name] = {
            "hand": int(hand.sum()),
            "tool": int(tool.sum()),
            "maxDriftMm": float(drift.max()),
        }
        assert drift.max() < 0.2
    clip = next(c for c in meta["clips"] if c["name"] == "attack")
    start = clip["firstFrame"]
    aim = start + 37
    bow = g == "Sword • walnut stock"
    stock = read(bow)
    origin = transfer(p[bow], stock, GRIP)
    forward = transfer(p[bow], stock, GRIP - REST[:, 1]) - origin
    bolt = g == "Sword • quarrel"
    quarrel = read(bolt)
    x, y, z = ((p[bolt] - GRIP) @ REST).T
    tip = np.argmin(y)
    nock = np.argmax(y)
    direction = quarrel[aim, tip] - quarrel[aim, nock]
    direction /= np.linalg.norm(direction)
    report["aimXYZ"] = (direction[[0, 2, 1]] * [1, 1, -1]).round(4).tolist()
    report["flightM"] = float(
        (quarrel[aim + 3, tip] - origin[aim + 3]) @ forward[aim + 3]
        - (quarrel[aim, tip] - origin[aim]) @ forward[aim]
    )
    report["boltRailDot"] = float(direction @ forward[aim])
    report["shoulderGapM"] = float(
        cKDTree(read(np.char.startswith(g, "Upper arm"))[aim]).query(stock[aim])[0].min()
    )
    report["headGapM"] = float(
        cKDTree(read((g == "M.Body") & (p[:, 2] > 1.48))[aim]).query(stock[aim])[0].min()
    )
    string = np.char.startswith(g, "Sword • bowstring")
    report["cordTriangles"] = [
        int(string[ranks["lod" + str(i)].reshape(-1, 3)[:, 0]].sum()) for i in [1, 2, 3]
    ]
    assert report["boltRailDot"] > 0.99 and report["aimXYZ"][2] > 0.99 and report["flightM"] > 0.38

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
    arms = json.loads((d / "Arms.json").read_text())
    for name, grip in [("r", GRIP), ("l", GRIP - FRONT * REST[:, 1])]:
        a, e, wrist = np.array(arms[name])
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
    report = json.dumps(audit(Path(sys.argv[1])), indent=2)
    print(report)
    Path(sys.argv[2]).write_text(report)

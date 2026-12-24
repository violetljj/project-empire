"""Measure independent parts in the decoded field take; capture attack poses for review."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
from arm_review import review
from contacts import decoder, transfer

sys.path.insert(0, str(here.parent / "form-court"))
from arbalest_stations import CATCH, FRONT, GRIP, REST, STRING
from lian_contacts import clearance, support
from nu_stations import DRAW, TIP, WIDTH


def audit(stage):
    folder = stage / "issued/desktop/vat/v2_heavy_crossbowman_east_asia"
    meta = json.loads((folder / "vat.json").read_text())
    low = np.load(stage / "Arbalest.npz")
    p, g = low["p"].astype(float), low["groups"]
    ranks = np.load(stage / "ArbalestRanks.npz")
    ts = [low["f"]] + [ranks[k].reshape(-1, 3) for k in ("lod1", "lod2", "lod3")]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    frames, width = meta["frames"], meta["atlas"]["width"]
    samples = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    samples = samples.reshape(frames, -1, 3)[:, : len(p)]
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    take = (lo + samples * ((hi - lo) / 65535.0))[:, :, [0, 2, 1]] * [2, -2, 2]
    report = {
        "frames": frames,
        "vertices": len(p),
        "triangles": [len(t) for t in ts],
        "preserved": {},
    }
    for clip in meta["clips"]:
        start = clip["firstFrame"]
        poses = take[start : start + clip["frameCount"]]
        frame, vertex = np.unravel_index(poses[:, :, 2].argmin(), poses[:, :, 2].shape)
        print("floor", clip["name"], frame, ascii(g[vertex]), poses[frame, vertex, 2])
        if clip["name"] == "attack":
            shot = start + round((len(poses) - 1) * 0.56)
            np.save(stage / "shots.npy", poses.astype("f"))
            attack = poses.astype("f")
            report["support"] = support(attack, g)
            weapon = np.char.startswith(g, "Sword •")
            helmet = np.char.startswith(g, "Head •")
            face = (g == "M.Body") & (p[:, 2] > 1.47)
            report["headIntersections"] = clearance(attack, ts[0], weapon, face | helmet)

    def keep(name, mask):
        counts = [int(mask[t[:, 0]].sum()) for t in ts]
        report["preserved"][name] = counts
        assert min(counts) > 3, (name, counts)

    for name in ["calf_l", "calf_r", "foot_l", "foot_r", "thigh_l", "thigh_r"]:
        keep(name, np.char.startswith(g, "Lower | " + name))
    for name in [
        "bowstring",
        "bowstring.001",
        "swallow",
        "swallow.001",
        "foregrip",
        "trigger",
        "tooth",
        "quarrel",
        "foot loop",
    ]:
        keep(name, g == "Sword • " + name)
    arms = json.loads((stage / "Arms.json").read_text())
    for name, grip, tool in [
        ("r", GRIP, "trigger"),
        ("l", GRIP - REST[:, 1] * FRONT, "foregrip"),
    ]:
        a, e, w = map(np.array, arms[name])
        palm = (g == "M.Body") & (np.linalg.norm(p - grip, axis=1) < 0.082)
        keep("glove_" + name, palm)
        handle = g == "Sword • " + tool
        suffix = ".001" if name == "r" else ""
        upper = g == "Arm • silk" + suffix
        lower = g == "Forearm | bamboo splints" + suffix

        def joint(mask, anchor):
            return transfer(p[mask], take[:, mask], anchor)

        keep("upper_" + name, upper)
        keep("forearm_" + name, lower)
        shoulder = joint(upper, a)
        elbow = joint(lower, e)
        wrist = joint(palm, w)
        socket = joint(palm, grip)

        def gap(u, v):
            return round(float(np.linalg.norm(u - v, axis=1).max()) * 1000, 4)

        side = report[name] = {
            "shoulderGapMm": gap(shoulder, joint(g == "Chest | jerkin", a)),
            "palmDriftMm": gap(socket, joint(handle, grip)),
            "elbowGapMm": gap(elbow, joint(upper, e)),
            "wristGapMm": gap(wrist, joint(lower, w)),
        }
        assert max(side.values()) < 0.25
        for clip in meta["clips"]:
            start = clip["firstFrame"]
            sl = slice(start, start + clip["frameCount"])
            data = review(
                shoulder[sl],
                elbow[sl],
                wrist[sl],
                socket[sl],
                fps=meta["fps"],
                limits=dict(wrist_max=36, elbow_min=55, elbow_max=162, step_max=18, spike_max=8),
            )
            assert not data["violations"], (name, clip["name"], data["violations"][:3])
            side[clip["name"]] = {
                k: round(v["value"], 2)
                for k, v in data["overall"]["peaks"].items()
                if "speed" not in k
            }
    stock = g == "Sword • mulberry"
    o = transfer(p[stock], take[:, stock], GRIP)
    direction = transfer(p[stock], take[:, stock], GRIP - REST[:, 1]) - o
    report["aimXYZ"] = (direction[shot, [0, 2, 1]] * [1, 1, -1]).round(5).tolist()
    for name, mask in [
        ("face", (g == "M.Body") & (p[:, 2] > 1.47)),
        ("shoulderPlate", np.char.startswith(g, "Upper arm")),
        ("collar", np.char.startswith(g, "Head |")),
        ("helmet", np.char.startswith(g, "Head •")),
    ]:
        report[name + "GapMm"] = round(
            float(cKDTree(take[shot, mask]).query(take[shot, stock])[0].min() * 1000), 2
        )

    def station(mask):
        return ((take[:, mask].mean(1) - o) * direction).sum(1)

    report["sledStrokeM"] = float(np.ptp(station(g == "Sword • foregrip")))
    bolt = g == "Sword • quarrel"
    q = (p[bolt] - GRIP) @ REST
    tip, nock = np.argmin(q[:, 1]), np.argmax(q[:, 1])
    arrow = take[:, bolt]
    axis = arrow[shot, tip] - arrow[shot, nock]
    report["boltRailDot"] = float(axis @ direction[shot] / np.linalg.norm(axis))
    report["flightM"] = float(station(bolt)[shot] - station(bolt)[shot - 4])
    report["cord"] = []
    for suffix in ("", ".001"):
        mask = g == "Sword • bowstring" + suffix
        x = ((p[mask] - GRIP) @ REST)[:, 0]
        base = abs(x) < 0.007
        end = abs(x) > WIDTH - 0.007
        a = transfer(
            p[mask][base],
            take[:, mask][:, base],
            GRIP + REST @ np.array([0, -CATCH, STRING]),
        )
        b = transfer(
            p[mask][end],
            take[:, mask][:, end],
            GRIP + REST @ np.array([np.sign(x.mean()) * WIDTH, -TIP, STRING]),
        )
        cord = np.linalg.norm(a - b, axis=1)
        strike = ((a - o) * direction).sum(1)
        held = np.arange(frames) <= shot
        nock_loc = transfer(p[bolt], arrow[held], GRIP + REST @ np.array([0, -CATCH, STRING]))
        report["cord"].append(
            dict(
                lengthRangeMm=np.round([cord.min() * 1000, cord.max() * 1000], 3).tolist(),
                drawM=round(float(np.ptp(strike)), 5),
                nockGapMm=round(
                    float(np.max(np.linalg.norm(nock_loc - a[held], axis=1)) * 1000), 3
                ),
            )
        )
    loaded = attack[-1, bolt] - attack[0, bolt]
    report["reloadGapMm"] = float(np.linalg.norm(loaded, axis=1).max() * 1000)
    assert report["headIntersections"] == 0, report["headIntersections"]
    assert report["aimXYZ"][2] > 0.998 and report["boltRailDot"] > 0.999
    assert abs(report["flightM"] - DRAW) < 0.002
    assert report["reloadGapMm"] < 0.2 and report["sledStrokeM"] > 0.06
    for cord in report["cord"]:
        assert cord["nockGapMm"] < 1 and abs(cord["drawM"] - DRAW) < 0.002
        assert np.ptp(cord["lengthRangeMm"]) < 1.5
    return report


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    data = audit(stage)
    print(json.dumps(data, indent=2))
    (stage / "Contacts.json").write_text(json.dumps(data, indent=2))

"""Measure independent parts in the decoded field take; capture attack poses for review."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull, cKDTree
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
from arm_review import review
from contacts import decoder, transfer
from lian_stations import FRONT, GRIP, REST


def clearance(take, tri, box, brim):
    """Cast both sets of triangle edges; never infer clearance from vertex distances."""
    hits = 0
    for moving, target in [(box, brim), (brim, box)]:
        t = tri[moving[tri[:, 0]]]
        edges = np.unique(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=0)
        for points in take:
            scene = EmbreeScene()
            geo = TriangleMesh(scene, points, tri[target[tri[:, 0]]])
            a, b = points[edges].transpose(1, 0, 2)
            dist = scene.run(np.ascontiguousarray(a), np.ascontiguousarray(b - a), query="DISTANCE")
            hits += int(np.count_nonzero(dist < 1))
            assert geo is not None
    return hits


def support(poses, groups):
    # Segment-weighted centroid proxy only, not a dynamics simulation.
    # During the release, press and early return the shooter should be
    # statically supported. Exclude the actual weight-transferring steps.
    masses = [
        ("Head ", 7),
        ("Chest |", 42),
        ("Lower | pelvis", 14),
        ("Arm ", 6),
        ("Forearm", 5),
        ("Lower | thigh", 16),
        ("Lower | calf", 8),
        ("Lower | foot", 2),
        ("Sword ", 5),
    ]
    centre = sum(
        poses[:, np.char.startswith(groups, label)].mean(1) * m for label, m in masses
    ) / sum(m for _, m in masses)
    feet = np.char.startswith(groups, "Lower | foot")
    margins = []
    for i, points in enumerate(poses):
        if 0.47 <= i / (len(poses) - 1) <= 0.879:
            floor = points[feet & (points[:, 2] < 0.012), :2]
            hull = ConvexHull(floor).equations
            margins.append(-(hull[:, :2] @ centre[i, :2] + hull[:, 2]).max())
    assert min(margins) > 0.025
    return {"samples": len(margins), "minProxyMarginMm": round(float(min(margins)) * 1000, 1)}


def audit(stage):
    folder = stage / "issued/desktop/vat/v2_repeater_crossbowman_east_asia"
    meta = json.loads((folder / "vat.json").read_text())
    low = np.load(stage / "Repeater.npz")
    p, g = low["p"].astype(float), low["groups"]
    ranks = np.load(stage / "RepeaterRanks.npz")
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
            rocker = np.char.startswith(g, "Sword • rocker")
            hopper = g == "Sword • hopper"
            brim = g == "Head • flying brim"
            report["brimHits"] = clearance(attack, ts[0], hopper | rocker, brim)
            report["leverHits"] = clearance(attack, ts[0], hopper, rocker)
            assert report["brimHits"] == report["leverHits"] == 0

    def keep(name, mask):
        counts = [int(mask[t[:, 0]].sum()) for t in ts]
        report["preserved"][name] = counts
        assert min(counts) > 3, (name, counts)

    for name in ["calf_l", "calf_r", "foot_l", "foot_r", "thigh_l", "thigh_r"]:
        keep(name, np.char.startswith(g, "Lower | " + name))
    for name in ["cord", "cord.001", "rocker", "hopper", "saddle", "cradle", "rocker grip"]:
        keep(name, g == "Sword • " + name)
    arms = json.loads((stage / "Arms.json").read_text())
    for name, grip, tool in [
        ("r", GRIP, "rocker grip"),
        ("l", GRIP - REST[:, 1] * FRONT, "cradle"),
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
            assert not data["violations"], data["violations"]
            side[clip["name"]] = {
                k: round(v["value"], 2)
                for k, v in data["overall"]["peaks"].items()
                if "speed" not in k
            }
    stock = g == "Sword • elm"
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

    for key in ["bolt", "bolt.001", "bolt.002"]:
        mask = g == "Sword • " + key
        keep(key, mask)
        report[key + "TravelM"] = round(float(station(mask)[shot] - station(mask)[shot - 4]), 4)
    report["boxStrokeM"] = round(float(np.ptp(station(g == "Sword • hopper"))), 4)
    report["stringStrokeM"] = round(float(np.ptp(station(g == "Sword • saddle"))), 4)
    assert all(report[key + "TravelM"] > 0.38 for key in ["bolt", "bolt.001", "bolt.002"])
    assert report["boxStrokeM"] > 0.07 and report["stringStrokeM"] > 0.38
    assert report["aimXYZ"][2] > 0.999 and report["faceGapMm"] < 12
    return report


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    data = audit(stage)
    text = json.dumps(data, indent=2)
    print(text)
    (stage / "Contacts.json").write_text(text)

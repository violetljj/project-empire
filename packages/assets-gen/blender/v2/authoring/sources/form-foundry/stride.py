"""Motion witnesses: body centroid, ground and worst weapon/wrist relation for every live frame."""

import subprocess

import numpy as np
from contacts import decoder, transfer
from foundry import low, mounted


def chamber(tag, p, g, xyz, clips):
    from arm_review import review
    from motion_arms import STAFF
    from motion_math import limbs

    base = p
    if low(tag) == "Friar":
        from halberd_motion import unbind

        base, _ = unbind(p, np.zeros_like(p), g)

    def point(mask, origin):
        assert mask.sum() > 4
        return transfer(base[mask], xyz(mask), origin)

    result = {}
    for s, k in [(1, "_l"), (-1, "_r")]:
        (a, b, c), _ = limbs(s, True)
        d = STAFF if s < 0 else c + np.array([0.016, -0.028, -0.095])
        upper = g == "upperarm" + k
        lower = g == "lowerarm" + k
        hand = g == "hand" + k
        if s < 0:
            hand &= np.linalg.norm(base - d, axis=1) < 0.059
        else:
            hand &= base[:, 2] > 0.822
        A, B, C, D = point(upper, a), point(upper, b), point(lower, c), point(hand, d)
        if s < 0:
            grip = point(g == "prop_r", d)
        report = {}
        for clip in clips:
            if clip["name"] == "death":
                continue
            i = clip["firstFrame"]
            part = slice(i, i + clip["frameCount"])
            stats = review(A[part], B[part], C[part], D[part])["overall"]["peaks"]
            row = {
                name: round(x["value"], 3)
                for name, x in stats.items()
                if name in ("elbow_min", "elbow_max", "wrist_max", "step_max")
            }
            if s < 0:
                row["peakDriftMm"] = round(
                    float(np.linalg.norm(D[part] - grip[part], axis=1).max()) * 1000, 3
                )
                assert row["peakDriftMm"] < 0.45, (tag, k, clip, row)
            report[clip["name"]] = row
        result["left" if s > 0 else "right"] = report
    return result


def examine(tag, stage, vat, meta):
    buf = subprocess.check_output(["node", "-e", decoder, str(vat / "positions.png")])
    frames, width = meta["frames"], meta["atlas"]["width"]
    grid = np.frombuffer(buf, "<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    lo, hi = (np.array(meta["bounds"][k]) for k in ("min", "max"))
    with np.load(stage / (low(tag) + ".npz")) as s:
        p, g = s["p"].astype(float), s["groups"]

    def xyz(mask):
        ids = np.flatnonzero(mask)
        res = lo + grid[:, ids // width, ids % width, :] * ((hi - lo) / 65535.0)
        return res[:, :, [0, 2, 1]] * [2, -2, 2]

    rider = tag in mounted
    foot = xyz(p[:, 2] < 0.027)
    # Guide landmark follows the belt / saddle. This is a geometric proxy, not mass.
    waist = (abs(p[:, 2] - (1.881 if rider else 1.052)) < 0.056) & (
        np.linalg.norm(p[:, :2], axis=1) < 0.242
    )
    if not waist.any():
        waist = (abs(p[:, 2] - (1.838 if rider else 1.04)) < 0.085) & (
            np.linalg.norm(p[:, :2], axis=1) < 0.39
        )
    assert waist.any() and foot.size
    core = xyz(waist).mean(1)
    report = {}
    for c in meta["clips"]:
        a, qty = c["firstFrame"], c["frameCount"]
        b = a + qty
        belt = core[a:b]
        sample = foot[a:b]
        floor = sample[:, :, 2].min(1)
        travel = np.linalg.norm(np.diff(belt, axis=0), axis=1)
        gap = np.linalg.norm(sample[-1] - sample[0], axis=1)
        report[c["name"]] = {
            "groundMm": (1000 * np.array([floor.min(), floor.max()])).round(2).tolist(),
            "pelvisSpanMm": (np.ptp(belt, axis=0) * 1000).round(2).tolist(),
            "peakFrameStepMm": round(1000 * float(travel.max()), 3),
            "soleLoopMm": round(float(gap.max() * 1000), 3),
        }
        if c["name"] != "death":
            assert np.isfinite(belt).all() and floor.min() > -0.15 and travel.max() < 0.42, (
                tag,
                c,
                report[c["name"]],
            )
        if c["loopByDefault"]:
            assert gap.max() < 0.04, (tag, c, report[c["name"]])
    result = {"gait": report}
    if rider:
        result.update(horse(tag, p, g, xyz, meta["clips"]))
    if low(tag) in ("Regent", "Friar"):
        result.update(chamber(tag, p, g, xyz, meta["clips"]))
    with np.load(stage / (low(tag) + "Map.npz")) as mask:
        count = int(mask["team"].sum())
        assert count > 32, (tag, count)
        result["tintedVertices"] = count
    if tag in ("Match", "Crucible"):
        from gunner_stations import GRIP, REST

        gun = np.char.startswith(g, "Sword • barrel")
        stock = xyz(gun)
        axis = -REST[:, 1]
        direction = transfer(p[gun], stock, GRIP + axis) - transfer(p[gun], stock, GRIP)
        clip = next(c for c in meta["clips"] if c["name"] == "attack")
        fire = clip["firstFrame"] + round(0.56 * (clip["frameCount"] - 1))
        result["boreAtRelease"] = direction[fire].round(4).tolist()
        assert direction[fire, 1] < -0.98
        from gunner_stations import BORE
        from scipy.spatial import cKDTree

        sight = transfer(p[gun], stock, GRIP + REST @ np.array([0.018, 0, BORE + 0.048]))[fire]
        eye = xyz((g == "Iris") & (p[:, 0] < 0))[fire]
        centroid = (eye.min(0) + eye.max(0)) * 0.5
        offset = sight - centroid
        axis = direction[fire]
        result["sightLineErrorMm"] = round(
            float(np.linalg.norm(offset - axis * (axis @ offset)) * 1000), 2
        )
        heel = xyz(np.char.startswith(g, "Sword • heel"))[fire]
        armor = xyz(
            np.logical_or.reduce(
                [
                    np.char.startswith(g, prefix)
                    for prefix in ("Chest | East", "Head | Envoy", "Arm", "Upper")
                ]
            )
        )[fire]
        result["heelToCoatSampleMm"] = round(float(cKDTree(armor).query(heel)[0].min() * 1000), 2)
        print("FIRE", tag, result["sightLineErrorMm"], result["heelToCoatSampleMm"], flush=True)
        assert result["sightLineErrorMm"] < 6
        assert result["heelToCoatSampleMm"] < 16
        reset = fire + 22
        result["boreReset"] = direction[reset].round(4).tolist()
    print("GAIT", tag, report, flush=True)
    from strip import review

    def at(frame):
        points = grid[frame].reshape(-1, 3)[: len(p)]
        return (lo + points * ((hi - lo) / 65535.0))[:, [0, 2, 1]] * [2, -2, 2]

    review(tag, stage, meta, at)
    from broadcloth import audit
    from ledger import out, uid

    model = stage / "issued" / "desktop" / (uid(tag) + ".glb")
    result.update(audit(tag, stage, low(tag), model.read_bytes(), (at(0), out / (tag + "Fabric.jpg"))))
    return result


def horse(tag, p, g, xyz, clips):
    from cavalier_motion import GRIP, SHAFT
    from motion_math import unit
    from scipy.spatial import cKDTree

    report = {}
    for s, side in [(-1, "right"), (1, "left")]:
        foot = np.char.startswith(g, "Sabatons") & (p[:, 0] * s > 0)
        iron = np.char.startswith(g, "Stirrups") & (p[:, 0] * s > 0)
        if iron.any() and foot.any():
            live = np.concatenate(
                [
                    np.arange(clip["firstFrame"], clip["firstFrame"] + clip["frameCount"])
                    for clip in clips
                    if clip["name"] != "death"
                ]
            )
            contact = np.array(
                [
                    cKDTree(heel).query(tread)[0].min()
                    for heel, tread in zip(xyz(foot), xyz(iron), strict=True)
                ]
            )
            report[side + "TreadSampleMm"] = np.round(
                1000 * np.array([contact[live].min(), contact[live].max()]), 2
            ).tolist()
    take = next(c for c in clips if c["name"] == "attack")
    start, n = take["firstFrame"], take["frameCount"]
    shots = slice(start, start + n)
    if tag in ("Swift", "Porter"):
        sword = np.char.startswith(g, "Lance • shaft Swallow")
        tip = GRIP + SHAFT * (0.83 if tag == "Swift" else 0.62)
        front = unit(np.cross(np.cross(SHAFT, np.array([0.0, -1.0, 0.0])), SHAFT))
        a = transfer(p[sword], xyz(sword)[shots], tip)
        b = transfer(p[sword], xyz(sword)[shots], tip + front)
        speed = np.gradient(a, axis=0)
        edge = unit(b - a)
        i = np.arange(n)
        idx = np.argmax(np.linalg.norm(speed, axis=1) * ((i / n > 0.28) & (i / n < 0.63)))
        report["cutEdgeDot"] = round(float(edge[idx] @ unit(speed[idx])), 3)
        report["cutEdgeFrame"] = start + int(idx)
        report["tipStepDeg"] = round(
            float(np.degrees(np.arccos(np.clip((edge[:-1] * edge[1:]).sum(1), -1, 1))).max()), 3
        )
    if tag == "Gable":
        pole = np.char.startswith(g, "Lance • shaft of ash")
        a = transfer(p[pole], xyz(pole)[shots], GRIP)
        b = transfer(p[pole], xyz(pole)[shots], GRIP + SHAFT)
        report["maxThrust"] = round(float(-(b - a)[:, 1].min()), 5)
    print("SEAT", tag, report, flush=True)
    return report

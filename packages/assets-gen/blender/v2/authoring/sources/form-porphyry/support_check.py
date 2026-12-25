"""Decode attack vectors and bearing points from this issue's files, not its rig animation curves."""

import json
import subprocess

import numpy as np
from contacts import decoder, transfer


def mattock(stage, r):
    from pioneer_motion import REST, Y, Z, frame, unit

    folder = stage / "issued/desktop/vat" / r.asset
    meta = json.loads((folder / "vat.json").read_bytes())
    width, count = meta["atlas"]["width"], meta["frames"]
    raw = subprocess.check_output(
        ["node", "-e", decoder, str(folder / "positions.png")]
    )
    data = np.frombuffer(raw, "<u2").reshape(-1, count, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.asarray(meta["bounds"][k]) for k in ("min", "max")]
    clip = next(c for c in meta["clips"] if c["name"] == "attack")
    start = clip["firstFrame"]
    sample = data[start : start + clip["frameCount"]]
    with np.load(stage / "Pioneer.npz") as src:
        p, g = src["p"].astype(float), src["groups"]

    def path(prefix, center):
        ids = np.flatnonzero(np.char.startswith(g, prefix))
        xyz = lo + sample[:, ids // width, ids % width] * ((hi - lo) / 65535)
        return transfer(p[ids], xyz[:, :, [0, 2, 1]] * [2, -2, 2], center)

    _, d, z = frame(REST[3:6], -Y - 1.43 * Z).T
    end = REST[:3] + 0.635 * z
    point = path("Sword • driving", end)
    direction = path("Sword • driving", end + d) - point
    pole = path("Sword • ash", REST[:3] + z) - path("Sword • ash", REST[:3])
    delta = np.gradient(point, axis=0)
    cosine = (unit(delta - pole * (pole * delta).sum(1)[:, None]) * direction).sum(1)
    tip = point[24] + 0.255 * direction[24] - 0.067 * pole[24]
    result = {"edge": cosine[22:31].round(5).tolist(), "strike": tip.round(5).tolist()}
    (stage / "Edge.json").write_text(json.dumps(result))
    assert (
        cosine[22:31].min() > 0.93
        and abs(tip[0]) < 0.05
        and tip[1] < -1.05
        and tip[2] < 1.13
    ), result


def measure(stage, r, stats):
    if r.node == "Pioneer":
        mattock(stage, r)
        for hand in ("right", "left"):
            assert stats[hand]["peakLateralDriftMm"] < 0.5
    elif r.node == "Pavise":
        import pavise_checks

        pavise_checks.check(stage, r.node, r.asset)
    elif r.node == "Gunner":
        import gunner_contacts

        gunner_contacts.ASSET = r.asset
        try:
            check = gunner_contacts.audit(stage)
        except AssertionError:
            from stock_fit import inspect

            inspect(stage, r.asset)
            raise
        (stage / "Trigger.json").write_text(json.dumps(check, indent=2))
    elif r.node == "Petard":
        import petard_check

        class Source:
            def __truediv__(self, path):
                if path == "issued/desktop/vat/v2_petard_west_europe":
                    return stage / "issued/desktop/vat" / r.asset
                return stage / path

        petard_check.check(Source())
    else:
        for hand in ("right", "left"):
            assert stats[hand]["peakDriftMm"] < 0.5

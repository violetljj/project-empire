"""Decoded VAT tests for tower guard and the throwing arm."""

import json
import subprocess

import contacts
import numpy as np
from arm_review import review
from march_arms import POINTS


def articulation(p, groups, xyz, grip, *, phase, held, limits):
    # Recover each landmark from the deployed piece, never from the weapon
    # (it vanishes at release) or the source animation used to bake it.
    shoulder, elbow, wrist = POINTS[True, -1][:3]
    upper = np.char.startswith(groups, "Arm •") & np.char.endswith(groups, ".001")
    fore = np.char.startswith(groups, "Forearm") & np.char.endswith(groups, ".001")
    fist = (groups == "M.Body") & (np.linalg.norm(p - grip, axis=1) < 0.065)

    def track(mask, point):
        assert mask.sum() > 20
        return contacts.transfer(p[mask], xyz[:, mask], point)

    report = review(
        track(upper, shoulder),
        track(upper, elbow),
        track(fore, wrist),
        track(fist, grip),
        fps=30,
        phase=phase,
        held=held,
        limits=limits,
    )
    for state, stats in report["by_state"].items():
        peaks = stats["peaks"]
        print(
            state,
            stats["count"],
            "frames, value@frame",
            *(
                f"{name}={item['value']:.2f}@{item['frame']}"
                for name, item in peaks.items()
                if "_speed" not in name
            ),
        )
    if report["violations"]:
        raise AssertionError(report["violations"])
    return report


def check(path, role, asset):
    from pavise_socket import AXIS, GRIP

    low = np.load(path / (role + ".npz"))
    p, g = low["p"].astype(float), low["groups"]
    folder = path / "issued/desktop/vat" / asset
    meta = json.loads((folder / "vat.json").read_text())
    size, frames = meta["atlas"]["width"], meta["frames"]
    raw = subprocess.check_output(
        ["node", "-e", contacts.decoder, str(folder / "positions.png")]
    )
    q = np.frombuffer(raw, "<u2").reshape(-1, frames, size, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ["min", "max"]]
    xyz = (lo + q.reshape(frames, -1, 3)[:, : len(p)] * ((hi - lo) / 65535.0))[
        :, :, [0, 2, 1]
    ] * [2, -2, 2]
    start, end = [c["firstFrame"] for c in meta["clips"][3:5]]
    frame = np.arange(end - start)
    phase = np.select([frame < 17, frame <= 27], ["windup", "strike"], default="return")
    articulation(
        p,
        g,
        xyz[start:end],
        GRIP,
        phase=phase,
        held=np.ones(len(frame), bool),
        limits={"wrist_max": 36, "elbow_min": 55, "elbow_max": 175, "step_max": 22},
    )
    assert np.min(xyz[:, :, 2]) > -0.002
    for name, c, d in [("Sword", GRIP, AXIS), ("Escutcheon", *POINTS[True, 1][-2:])]:
        along = (p - c) @ d
        radius = np.linalg.norm(p - c - d * along[:, None], axis=1)
        fist = (g == "M.Body") & (abs(along) < 0.044) & (radius < 0.031)
        handle = np.char.startswith(g, name) & (abs(along) < 0.18) & (radius < 0.048)
        palm = contacts.transfer(p[fist], xyz[:end, fist], c)
        tool = contacts.transfer(p[handle], xyz[:end, handle], c)
        drift = np.linalg.norm(palm - tool, axis=1) * 1000
        print(name, end, "frames; peak drift mm", drift.max())
        assert drift.max() < 0.5
    # Invert the moving shield frame, then test against its curved face
    # and crowned top, rather than a box around the boss and crossbar.
    shield = np.char.startswith(g, "Escutcheon")
    other = (
        np.char.startswith(g, ("Sword"))
        | np.char.startswith(g, "Lower")
        | np.char.startswith(g, "Field")
        | np.char.startswith(g, "Chest")
    )
    a = p[shield].mean(0)
    for i, pose in enumerate(xyz[:end]):
        c = pose[shield].mean(0)
        u, _, v = np.linalg.svd((pose[shield] - c).T @ (p[shield] - a))
        x, y, z = ((pose[other] - c) @ (u @ v) + a).T
        h = z - 0.064
        u = (x - 0.38875) / 0.338
        crown = 1.515 - 0.34 * (1 - np.sqrt(np.maximum(0, 1 - u * u))) - 0.061 * abs(u)
        yf = (
            -0.31620
            - 0.144
            + 0.084 * u * u
            + 0.019 * u
            - 0.058 * (h - 1.04)
            - 0.032 * np.exp(-((u / 0.107) ** 2))
        )
        hit = (abs(u) < 1) & (h < crown) & (h > 0) & (y - yf < 0.022) & (y - yf > 0)
        assert not np.any(hit), (i, g[other][hit][0])

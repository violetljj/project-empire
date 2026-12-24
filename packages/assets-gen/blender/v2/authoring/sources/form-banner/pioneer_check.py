"""Decode the field atlas. Track both arms and both sliding contacts independently."""

import json
import subprocess

import contacts
import numpy as np
from arm_review import review
from pioneer_motion import REST, Y, Z, arms, frame, unit


def check(path, asset):
    low = np.load(path / "Pioneer.npz")
    p, g = low["p"].astype(float), low["groups"]
    folder = path / "issued/desktop/vat" / asset
    meta = json.loads((folder / "vat.json").read_text())
    width, frames = meta["atlas"]["width"], meta["frames"]
    raw = subprocess.check_output(
        ["node", "-e", contacts.decoder, str(folder / "positions.png")]
    )
    table = (
        np.frombuffer(raw, "<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    )
    lo, hi = map(np.array, [meta["bounds"][k] for k in ("min", "max")])
    xyz = (lo + table.reshape(frames, -1, 3)[:, : len(p)] * ((hi - lo) / 65535.0))[
        :, :, [0, 2, 1]
    ] * [2, -2, 2]
    assert xyz[:, :, 2].min() > -0.002

    def track(mask, c):
        assert mask.sum() > 20
        return contacts.transfer(p[mask], xyz[:, mask], c)

    body = g == "M.Body"
    helve = np.char.startswith(g, "Sword • ash")
    blade = np.char.startswith(g, "Sword • driving")
    _, d, z = frame(REST[3:6], -Y - 1.43 * Z).T
    root = REST[:3]
    origin = track(helve, root)
    axis = track(helve, root + z) - origin
    eye = track(blade, root + 0.635 * z)
    edge = track(blade, root + 0.635 * z + d) - eye
    first, end = [clip["firstFrame"] for clip in meta["clips"][3:5]]
    cut = eye[first:end]
    length = axis[first:end]
    speed = np.gradient(cut, axis=0)
    tangent = unit(speed - length * (length * speed).sum(1, keepdims=True))
    faces = (tangent * edge[first:end]).sum(1)
    print("attack edge vs tangent 19-31", faces[19:32].round(3))
    tooth = cut + 0.255 * edge[first:end] - 0.067 * length
    print("attack tooth 19-31", tooth[19:32].round(3))
    assert faces[22:31].min() > 0.93
    assert abs(tooth[24, 0]) < 0.05 and tooth[24, 1] < -1.05 and tooth[24, 2] < 1.13

    for sign in [-1, 1]:
        a, b, c, e, u = arms[sign]
        side = np.char.endswith(g, ".001") == (sign < 0)
        upper = np.char.startswith(g, "Arm •") & side
        fore = np.char.startswith(g, "Forearm") & side
        radial = np.linalg.norm(np.cross(p - e, u), axis=1)
        hand = body & (abs((p - e) @ u) < 0.044) & (radial < 0.033)
        palm = track(hand, e)
        delta = palm - origin
        along = (delta * axis).sum(1)
        drift = np.linalg.norm(delta - axis * along[:, None], axis=1) * 1000
        print(
            "grasp",
            sign,
            hand.sum(),
            "points, slide",
            along.min(),
            along.max(),
            "drift mm",
            drift.max(),
        )
        assert np.all(along * sign > 0.105) and drift.max() < 0.5
        arm = np.array([track(upper, a), track(upper, b), track(fore, c), palm])
        for clip in meta["clips"]:
            i = clip["firstFrame"]
            j = i + clip["frameCount"]
            report = review(
                *arm[:, i:j],
                limits=dict(
                    wrist_max=36, elbow_min=55, elbow_max=175, step_max=22, spike_max=6
                ),
            )
            print(
                sign,
                clip["name"],
                {
                    k: round(v["value"], 2)
                    for k, v in report["overall"]["peaks"].items()
                    if "speed" not in k
                },
            )
            assert not report["violations"], report["violations"]

    # The helve clears the body and rack even when the wrists approach the hip.
    mask = (
        np.char.startswith(g, "Chest")
        | np.char.startswith(g, "Head")
        | np.char.startswith(g, "Lower")
    )
    clearance = []
    for row, a, b in zip(xyz, origin, axis, strict=True):
        delta = row[mask] - a
        dist = delta - b * np.clip(delta @ b, -0.337, 0.695)[:, None]
        clearance.append(np.linalg.norm(dist, axis=1).min())
    print("minimum haft/body radius", min(clearance), np.argmin(clearance))
    assert min(clearance) > 0.027

    from scipy.spatial import cKDTree

    steel = blade | np.char.startswith(g, "Sword • trench")
    human = ~np.char.startswith(g, "Sword")
    clear = [cKDTree(row[steel]).query(row[human])[0].min() for row in xyz]
    print("pick/human nearest vertices m", min(clear), np.argmin(clear))
    assert min(clear) > 0.03
    with np.load(path / "PioneerRanks.npz") as ranks:
        for lod in [1, 2, 3]:
            ix = ranks[f"lod{lod}"].reshape(-1, 3)[:, 0]
            for key in (
                "Spangenhelm • digger",
                "Arm • rerebrace",
                "Forearm | bunched",
                "Chest | work coat",
                "Chest | pack split",
                "M.Body",
                "Sword • ash",
                "Sword • driving",
                "Sword • trench",
                "Lower | thigh",
                "Lower | calf",
                "Lower | foot",
            ):
                pieces = np.unique(g[np.char.startswith(g, key)])
                assert all(np.sum(g[ix] == k) > 12 for k in pieces), (lod, key)
            print("LOD", lod, len(ix), "tris")
    from dart_checks import proof

    proof(
        path,
        p,
        g,
        low["f"],
        [(i, xyz[first + i]) for i in (0, 11, 17, 21, 24, 27, 31, 38)],
        "Pioneer",
    )

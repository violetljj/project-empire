"""In-hand checks from the shipping position atlas; run at repository root."""

import json
import subprocess

import contacts
import numpy as np
from motion_math import smooth

from dart_socket import AXIS, GRIP, LEFT, SPARES


def proof(path, p, g, faces, takes, name):
    from PIL import Image, ImageDraw

    # Far to near painter with flat-shaded triangles; no re-posing.
    dst = Image.new("RGB", (1440, 800), "#f3eee3")
    keys, idx = np.unique(g, return_inverse=True)
    colors = {
        "Chest": (146, 86, 43),
        "Head |": (44, 73, 152),
        "M.Body": (206, 139, 89),
        "Sword": (246, 183, 57),
        "Escutcheon": (41, 81, 167),
        "Lower": (81, 61, 57),
        "Upper": (136, 85, 44),
        "Arm": (62, 49, 45),
        "Forearm": (117, 79, 48),
    }
    color = np.array(
        [
            next((v for k, v in colors.items() if key.startswith(k)), (159, 161, 166))
            for key in keys
        ]
    )
    for i, (t, a) in enumerate(takes):
        tile = Image.new("RGB", (360, 400), "#f3eee3")
        draw = ImageDraw.Draw(tile)
        x, y, z = a.T
        uv = np.row_stack((185 - y * 141, 347 - z * 141)).T
        tri = uv[faces]
        light = 0.68 + 0.33 * np.clip(
            np.abs(
                np.cross(
                    a[faces[:, 1]] - a[faces[:, 0]], a[faces[:, 2]] - a[faces[:, 0]]
                )[:, 0]
            )
            * 15000,
            0,
            1,
        )
        shades = np.minimum(255, color[idx[faces[:, 0]]] * light[:, None]).astype(
            "uint8"
        )
        for j in np.argsort(x[faces].sum(1))[::-1]:
            draw.polygon(tri[j].ravel().tolist(), tuple(shades[j]))
        draw.text((18, 15), str(t), fill="#122749")
        dst.paste(tile, (i % 4 * 360, i // 4 * 400))
    dst.save(path / (name + "Proof.png"))


def check(path, role, asset):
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
    start = meta["clips"][3]["firstFrame"]
    end = meta["clips"][4]["firstFrame"]
    from pavise_checks import articulation

    # The returning hand has the shaft again at frame 40, but slides
    # along it until frame 47. Do not mistake that motion for lost grip.
    frame = np.arange(end - start)
    phase = np.select(
        [frame < 25, frame <= 28, frame < 40, frame < 47],
        ["draw", "release", "empty", "slide"],
        default="ready",
    )
    articulation(
        p,
        g,
        xyz[start:end],
        GRIP,
        phase=phase,
        held=phase != "empty",
        limits={
            "wrist_max": 36,
            "elbow_min": 55,
            "elbow_max": 175,
            "step_max": 22,
            "spike_max": 6,
        },
    )
    shield = np.char.startswith(g, "Escutcheon")
    shaft = np.char.startswith(g, "Sword")
    other = shaft | np.char.startswith(g, "Chest") | np.char.startswith(g, "Lower")
    collisions = 0
    a = p[shield].mean(0)
    for b in xyz[:end]:
        c = b[shield].mean(0)
        u, _, v = np.linalg.svd((b[shield] - c).T @ (p[shield] - a))
        x, y, z = ((b[other] - c) @ (u @ v) + a - LEFT).T
        r = x * x + z * z
        d = y + 0.164 - 0.87 * r - 0.082 * x
        collisions += int(np.any((r < 0.248**2) & (d > -0.018) & (d < 0.023)))
    print("Shield conflicts", collisions)
    assert collisions == 0
    assert np.min(xyz[:, :, 2]) > -0.002
    for name, c, d, prop in [
        ("shield", LEFT, np.array([0, 0, 1]), shield),
        ("dart", GRIP, AXIS, shaft),
    ]:
        along = (p - c) @ d
        rad = np.linalg.norm(p - c - d * along[:, None], axis=1)
        hand = (g == "M.Body") & (abs(along) < 0.044) & (rad < 0.031)
        handle = prop & (abs(along) < 0.18) & (rad < 0.048)
        palm = contacts.transfer(p[hand], xyz[:, hand], c)
        tool = contacts.transfer(p[handle], xyz[:, handle], c)
        live = np.arange(frames) < end
        if name == "dart":
            live[start + 29 : start + 40] = False
            tip = contacts.transfer(p[handle], xyz[:, handle], c + d)
            axes = tip - tool
            direction = axes[start + 28]
            print("release xyz", direction)
            assert direction[1] < -0.98 and 0.05 < direction[2] < 0.22
            # Include the seven sliding contacts. Test the whole shaft, not
            # only the grip ring: a collapsed projectile is not a held dart.
            reach = np.einsum("fij,fj->fi", xyz[live][:, prop], axes[live])
            assert np.ptp(reach, axis=1).min() > 1.45
            pickup = start + 40
            slide = slice(pickup, start + 47)
            tool[slide] += (
                0.26 * smooth(0.93, 0.80, np.arange(40, 47) / 50)[:, None] * axes[slide]
            )
            spare = g == "Chest | reserve darts"
            c0, d0 = SPARES[0]
            rail = contacts.transfer(p[spare], xyz[[pickup]][:, spare], c0 + 0.26 * d0)[
                0
            ]
            error = np.linalg.norm(rail - palm[pickup]) * 1000
            print("Pickup alignment mm", error)
            assert error < 0.5
            # Empty hand while the native renderer owns the missile.
            assert np.ptp(xyz[start + 29 : start + 40, prop], axis=1).max() < 0.0002
        drift = np.linalg.norm(tool - palm, axis=1) * 1000
        print(name, hand.sum(), handle.sum(), live.sum(), drift[live].max())
        assert hand.sum() > 25 and handle.sum() > 6
        assert drift[live].max() < 0.5
    proof(
        path,
        p,
        g,
        low["f"],
        [(i, xyz[start + i]) for i in (0, 12, 18, 24, 28, 32, 40, 44)],
        role,
    )

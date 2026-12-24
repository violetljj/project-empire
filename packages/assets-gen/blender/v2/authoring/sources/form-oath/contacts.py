"""Measure palm / prop drift on the decoded, deployed 16-bit takes, not the source rig."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from march_arms import POINTS
from canter_rider import GRIP, REIN, SHAFT

# Reuse the same 16-bit PNG reader as vat-bounds.mjs.
decoder = """
const sharp=require('./tools/desktop-assets/node_modules/sharp');
sharp(process.argv[1]).toColourspace('rgb16').raw({depth:'ushort'}).toBuffer()
    .then(data=>process.stdout.write(data))
"""


def transfer(src, dst, center):
    # The points span a small volume around the grip. Using separate fits on
    # the fist and handle catches a shaft slipping lengthwise through a hand.
    a = src.mean(0)
    b = dst.mean(1, keepdims=True)
    u, _, vt = np.linalg.svd((src - a).T @ (dst - b))
    u[:, :, -1] *= np.sign(np.linalg.det(u @ vt))[:, None]
    return ((center - a) @ (u @ vt)) + b[:, 0]


def audit(stage, folder, role):
    low = np.load(stage / (role + ".npz"))
    p, g = low["p"].astype(float), low["groups"]
    meta = json.loads((folder / "vat.json").read_text())
    assert meta["vertices"] == len(p)
    width = meta["atlas"]["width"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    frames = meta["frames"]
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]

    def read(mask):
        ids = np.flatnonzero(mask)
        q = lo + table[:, ids // width, ids % width, :] * ((hi - lo) / 65535.0)
        return q[:, :, [0, 2, 1]] * [2, -2, 2]

    def measure(name, c, axis, group):
        along = (p - c) @ axis
        radial = np.linalg.norm(p - c - axis * along[:, None], axis=1)
        hand = (g == "M.Body") & (abs(along) < 0.044) & (radial < 0.031)
        tool = np.char.startswith(g, group) & (abs(along) < 0.18) & (radial < 0.048)
        assert hand.sum() > 25 and tool.sum() >= 6, (name, hand.sum(), tool.sum())
        wrist = transfer(p[hand], read(hand), c)
        grip = transfer(p[tool], read(tool), c)
        drift = np.linalg.norm(wrist - grip, axis=1) * 1000
        # A dead rider settles against the ground; there is no striking grip then.
        live = np.ones(frames, bool)
        for clip in meta["clips"]:
            if clip["name"] == "death":
                i = clip["firstFrame"]
                live[i : i + clip["frameCount"]] = False
        print(
            name,
            int(hand.sum()),
            int(tool.sum()),
            int(live.sum()),
            "frames; max drift mm",
            round(drift[live].max(), 4),
        )
        assert drift[live].max() < 0.5

    if role == "Knight":
        measure("lance", GRIP, SHAFT, "Lance • ash")
        measure("reins", REIN, np.array([0, 0, 1]), "Bridle")
    else:
        heavy = role == "Warden"
        measure(
            "sword" if heavy else "axe", *POINTS[heavy, -1][-2:], "Sword" if heavy else "Lower | prop_r"
        )
        if heavy:
            measure("shield", *POINTS[True, 1][-2:], "Escutcheon")


if __name__ == "__main__":
    for role, kind in [("Warden", "shield_swordsman"), ("Levy", "militia"), ("Knight", "knight")]:
        audit(Path(sys.argv[1]), Path(sys.argv[2]) / f"v2_{kind}_west_europe", role)

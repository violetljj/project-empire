"""Measure palm / prop drift on the decoded, deployed 16-bit takes, not the source rig."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from march_arms import POINTS, forward, frame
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


def check_arm(low, role, count):
    """Watch the full chain, not just the position of the grip."""
    from march import Step
    from march_arms import arms
    from arm_review import review

    p, n, g = (low[key] for key in ("p", "n", "groups"))
    shoulder, elbow, wrist, center, _ = forward(role == "Warden")
    vectors = []
    for t in np.linspace(0, 1, count):
        step = Step(p, n, g, role, "attack", t)
        upper, fore, hand = arms(step, -1)
        vectors.append([upper(shoulder), upper(elbow), fore(wrist), hand(center)])

    checks = review(
        *np.asarray(vectors).transpose(1, 0, 2),
        limits=dict(wrist_max=36, elbow_min=55, elbow_max=175, step_max=22, spike_max=8),
    )
    peaks = checks["overall"]["peaks"]
    print(role, "attack", {key: round(row["value"], 2) for key, row in peaks.items()})
    assert not checks["violations"], checks["violations"]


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
            "sword" if heavy else "axe", *forward(heavy)[-2:], "Sword" if heavy else "Lower | prop_r"
        )
        # Sample the actual cutting side, not the wrist transform. The axe
        # has a broad single edge; the sword has two symmetric bevels.
        _, _, wrist, center, axis = forward(heavy)
        edge = frame(axis, center - wrist)[:, 1]
        blade = np.char.startswith(g, "Sword • hollow" if heavy else "Lower | prop_r | Hewing")
        distance = (p - center) @ axis
        side = (p - center) @ edge
        assert distance[blade].min() > 0.08 and side[blade].max() > (0.028 if heavy else 0.14)
        if not heavy:
            assert side[blade].min() > -0.02
        clip = next(c for c in meta["clips"] if c["name"] == "attack")
        first, n = clip["firstFrame"], clip["frameCount"]
        check_arm(low, role, n)
        sample = read(blade)[first : first + n]
        span = center + axis * (0.74 if heavy else 0.35)
        cut = transfer(p[blade], sample, span)
        outward = transfer(p[blade], sample, span + edge) - cut
        length = transfer(p[blade], sample, span + axis) - cut
        velocity = np.gradient(cut, axis=0)
        velocity -= length * (length * velocity).sum(1, keepdims=True)
        impact = (velocity * outward).sum(1) / np.maximum(1e-8, np.linalg.norm(velocity, axis=1))
        contact = impact[round(0.47 * (n - 1)) : round(0.59 * (n - 1)) + 1]
        print(role, "edge vs sweep", contact.round(3))
        assert contact.min() > 0.90
        if heavy:
            measure("shield", *POINTS[True, 1][-2:], "Escutcheon")


if __name__ == "__main__":
    for role, kind in [("Warden", "shield_swordsman"), ("Levy", "militia"), ("Knight", "knight")]:
        if len(sys.argv) > 3 and role not in sys.argv[3:]:
            continue
        audit(Path(sys.argv[1]), Path(sys.argv[2]) / f"v2_{kind}_west_europe", role)

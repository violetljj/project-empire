"""Blender -b -P ji_review.py -- <stage>. Check the decoded production texture."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import qiang_check
from ji_motion import ASSET
from motion_math import unit


def inspect(stage):
    # Shared V2 dual-hand fit: wrists, shoulders, elbow interior angles,
    # palm-axis error, contact vertices and finger-vs-shaft clearance.
    qiang_check.ASSET = ASSET
    qiang_check.check(stage)
    v, clips = qiang_check.unpack(stage)
    parts = json.loads((stage / "SpearSource.json").read_text(encoding="utf8"))
    with np.load(stage / "Spear.npz") as mesh:
        p, obj = mesh["p"], mesh["obj"]

    def mask(name):
        return obj == next(i for i, (label, _, _) in enumerate(parts) if name in label)

    shaft = mask("Shaft")
    east, west = mask("East crescent"), mask("West crescent")
    spine = mask("Willow spine")
    tip = np.argmax(p[:, 2])
    assert spine[tip]
    # Measure the wing line from the actual two blades, not from the staff
    # transform. Projection removes any slight left/right decimator bias.
    heel = np.argmin(np.where(shaft, p[:, 2], np.inf))
    pole = unit(v[:, tip] - v[:, heel])
    line = v[:, east].mean(1) - v[:, west].mean(1)
    axis = unit(line - (line * pole).sum(1, keepdims=True) * pole)
    edge = np.cross(axis, pole)
    assert np.ptp(np.linalg.norm(v[:, tip] - v[:, heel], axis=1)) < 0.00018
    wings = {}
    for c in clips:
        label = c["name"]
        i = c["firstFrame"]
        sl = slice(i, i + c["frameCount"])
        angles = np.degrees(
            np.arccos(np.clip((axis[sl][:-1] * axis[sl][1:]).sum(1), -1, 1))
        )
        z = v[sl][:, east | west | spine, 2]
        assert z.min() > 0.001 and angles.max() < 22
        if label == "attack":
            assert -pole[i + 22, 1] > 0.98 and axis[i + 22, 2] > 0.94
        if label == "brace":
            assert (-pole[sl, 1]).min() > 0.78 and axis[sl, 2].min() > 0.8
        if label in ("walk", "run"):
            assert axis[sl, 0].min() > 0.9 and (-pole[sl, 1]).min() > 0.3
        if label == "death":
            assert abs(axis[sl][-1, 2]) < 0.01
        print(
            label,
            "east blade",
            axis[sl][22 if label == "attack" else -1].round(3),
            "min height",
            round(float(z.min()), 4),
            "peak step",
            round(float(angles.max()), 2),
        )
        wings[label] = {
            "forward": pole[sl].tolist(),
            "east": axis[sl].tolist(),
            "normal": edge[sl].tolist(),
            "step": angles.tolist(),
            "height": z.min(1).tolist(),
        }
    (stage / "edges.json").write_text(json.dumps(wings, indent=2))


if __name__ == "__main__":
    inspect(Path(sys.argv[-1]))

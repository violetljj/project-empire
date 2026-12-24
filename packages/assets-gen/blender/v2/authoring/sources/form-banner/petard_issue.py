"""Blender -P petard_issue.py -- <stage>. Use the same live correction index under both hands."""

import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]

import issue
import petard_motion as motion
from field import bake


def joints(mesh, role):
    links = issue.joints(mesh, "Warden")
    p, g = mesh["p"], mesh["groups"]
    links[(g == "M.Body") & (p[:, 2] < 1.464)] = [255, 0]
    for s in ("Forearm", "Arm •"):
        links[np.char.startswith(g, s)] = [255, 0]
    return links


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    motion.Carrier.limbs = {
        k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()
    }
    groups = np.load(stage / "Petard.npz")["groups"]
    motion.Carrier.ember = np.flatnonzero(groups == "Sword • ember")
    bake(
        stage,
        stage / "issued",
        "Petard",
        animation=motion,
        roster={"Petard": "v2_petard_west_europe"},
        joints=joints,
    )

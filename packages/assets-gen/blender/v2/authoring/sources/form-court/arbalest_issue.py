"""Blender -P arbalest_issue.py -- <stage>"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
import arbalest_motion as motion
import issue
from field import bake


def joints(mesh, role):
    links = issue.joints(mesh, "Warden")
    p, g = mesh["p"], mesh["groups"]
    # Treat the cocking hand, supporting hand and stock as one corrective
    # palette entry, preserving their three-way contact at all ranges.
    links[(g == "M.Body") & (p[:, 2] < 1.464)] = [255, 0]
    for s in ("Forearm", "Arm •"):
        links[np.char.startswith(g, s)] = [255, 0]
    return links


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    motion.Marksman.limbs = {
        k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()
    }
    groups = np.load(stage / "Arbalest.npz")["groups"]
    motion.Marksman.mechanism = {
        key: np.flatnonzero(np.char.startswith(groups, tuple_prefix))
        for key, tuple_prefix in {
            "string": "Sword • bowstring",
            "limb": "Sword • laminated",
            "wheel": "Sword • crank",
            "catch": "Sword • catch",
            "bolt": "Sword • quarrel",
        }.items()
    }
    motion.Marksman.mechanism["limb"] = np.union1d(
        motion.Marksman.mechanism["limb"],
        np.flatnonzero(np.char.startswith(groups, "Sword • prod bands")),
    )
    bake(
        stage,
        stage / "issued",
        "Arbalest",
        animation=motion,
        roster={"Arbalest": "v2_heavy_crossbowman_west_europe"},
        joints=joints,
    )

"""Blender -P gunner_issue.py -- <stage>"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
import gunner_motion as motion
import issue
import numpy as np
from field import bake
from gunner_stations import ASSET, ROLE


def joints(mesh, role):
    links = issue.joints(mesh, "Warden")
    p, g = mesh["p"], mesh["groups"]
    links[(g == "M.Body") & (p[:, 2] < 1.464)] = [255, 0]
    for prefix in ("Arm •", "Forearm"):
        links[np.char.startswith(g, prefix)] = [255, 0]
    return links


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    motion.setup(stage)
    bake(stage, stage / "issued", ROLE, animation=motion, roster={ROLE: ASSET}, joints=joints)

"""Blender -P lian_issue.py -- <stage>. Link the rig and bake 30 Hz, no publication."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
import lian_motion as motion

from lian_stations import GRIP, REST, FRONT


def joints(mesh, role):
    import issue

    links = issue.joints(mesh, "Warden")
    g, p = mesh["groups"], mesh["p"]
    for k in ("Forearm", "Arm •"):
        links[np.char.startswith(g, k)] = [255, 0]
    links[(g == "M.Body") & (p[:, 2] < 1.464)] = [255, 0]
    return links


def bind(stage):
    motion.Lian.limbs = {
        k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()
    }
    with np.load(stage / "Repeater.npz") as mesh:
        g, p = mesh["groups"], mesh["p"]
    motion.Lian.parts = parts = {}
    for key, names in {
        "lever": ["rocker"],
        "limb": ["horn"],
        "bolt": ["bolt"],
        "cord": ["cord"],
        "hopper": ["hopper", "lid grooves", "slide"],
        "saddle": ["saddle"],
    }.items():
        parts[key] = np.flatnonzero(
            np.logical_or.reduce([np.char.startswith(g, "Sword • " + name) for name in names])
        )
        assert len(parts[key]), key
    parts["plume"] = np.flatnonzero(g == "Head • crimson swell")
    skin = g == "M.Body"
    front = (p - GRIP) @ (-REST[:, 1]) > FRONT * 0.5
    parts["face"] = np.flatnonzero(skin & (p[:, 2] > 1.464))
    parts["left"] = np.flatnonzero(skin & (p[:, 2] <= 1.464) & front)
    parts["right"] = np.flatnonzero(skin & (p[:, 2] <= 1.464) & ~front)


if __name__ == "__main__":
    from field import bake

    stage = Path(sys.argv[-1])
    bind(stage)
    bake(
        stage,
        stage / "issued",
        "Repeater",
        animation=motion,
        roster={"Repeater": "v2_repeater_crossbowman_east_asia"},
        joints=joints,
    )

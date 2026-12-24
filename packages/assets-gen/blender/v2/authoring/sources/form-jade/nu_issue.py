"""Blender -P nu_issue.py -- <stage>. Authoring candidate only."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ("court", "guard", "oath")]
import nu_motion as motion
from arbalest_stations import FRONT, GRIP, REST


def bind(stage):
    motion.Nu.limbs = {
        k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()
    }
    with np.load(stage / "Arbalest.npz") as src:
        p, g = src["p"], src["groups"]
    parts = motion.Nu.parts = {}
    for key, names in {
        "string": ["bowstring"],
        "limb": ["swallow", "tendons"],
        "bolt": ["quarrel"],
        "catch": ["tooth"],
        "cradle": ["foregrip"],
    }.items():
        parts[key] = np.flatnonzero(
            np.logical_or.reduce([np.char.startswith(g, "Sword • " + k) for k in names])
        )
        assert len(parts[key]), key
    palm = (g == "M.Body") & (p[:, 2] < 1.464) & (((p - GRIP) @ (-REST[:, 1])) > FRONT * 0.5)
    parts["cradle"] = np.union1d(parts["cradle"], np.flatnonzero(palm))
    parts["crest"] = np.flatnonzero(g == "Head • tiger tail")


if __name__ == "__main__":
    from arbalest_issue import joints
    from field import bake

    stage = Path(sys.argv[-1])
    bind(stage)
    bake(
        stage,
        stage / "issued",
        "Arbalest",
        animation=motion,
        joints=joints,
        roster={"Arbalest": "v2_heavy_crossbowman_east_asia"},
    )

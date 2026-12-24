"""form-oath/issue.ps1 Python packages: python -B gong_issue.py Stage.
Follow with Blender -b -t 2 --factory-startup -P gong_issue.py -- Stage.
"""

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-banner")]
ROLE = "Archer"
ID = "v2_archer_east_asia"


def cut(name, bone, fallback):
    if name.startswith("Longbow"):
        return "prop_l", [1470]
    if name.endswith(".Body"):
        return "body", [5130, 990, 990]
    if not name.startswith("Yan / "):
        return fallback(name, bone)
    part = name[6:].split(".")[0]
    budgets = {
        "crown": [1130],
        "chignon": [456],
        "temple": [65] * 3,
        "hairpin": [136] * 5,
        "falls": [167, 167],
        "jacket": [1250, 317],
        "lapel": [306],
        "lacquer": [365],
        "sleeves": [748],
        "shoulder": [325],
        "bracer": [490],
        "wraps": [137, 137],
        "lining": [530],
        "riding skirts": [590],
        "flanks": [169],
        "belt": [307],
        "daystar": [96, 65],
        "case": [394, 100, 89, 82, 73, 64, 64, 64],
        "flights": [55, 21, 21, 21],
    }
    if part in ("lining", "riding skirts", "flanks"):
        bone = "skirt"
    elif part in ("belt", "daystar"):
        bone = "pelvis"
    elif part in ("case", "flights"):
        bone = "pack"
    return bone, budgets[part]


def tailor(files):
    def labels(data, tag, budgets):
        g = data["groups"]
        # Keep face, hands and shoes out of the generic body PRUNE branch.
        # Isolate narrow long shapes: a bow may never simplify into a finger.
        for name, targets in {
            "head": [2720, 974, 452],
            "skirt": [1440, 534, 263],
            "spine_02": [2110, 870, 411],
            "pack": [790, 349, 215],
            "pelvis": [231, 118, 68],
            "prop_l": [642, 287, 153],
            "string": [96] * 3,
            "arrow": [96] * 3,
        }.items():
            tag[g == name] = name
            budgets[name] = targets
        for stem, targets in {
            "hand": [475, 196, 102],
            "foot": [357, 162, 94],
            "calf": [433, 155, 88],
            "thigh": [253, 98, 54],
            "upperarm": [497, 214, 101],
            "lowerarm": [247, 116, 68],
        }.items():
            for side in ("_l", "_r"):
                k = stem + side
                tag[g == k] = k
                budgets[k] = targets
        assert "body" not in tag

    return labels


def uniform(name, mats, mat):
    return np.array(["Field blue" in m[0] for m in mats])[mat]


def make(stage):
    import heraldbow_issue as bow

    # Share the fitted bodkin and projection implementation, not the Western uniform.
    with patch.multiple(bow, ROLE=ROLE, cut=cut, tailor=tailor, uniform=uniform):
        bow.issue(stage)


if __name__ == "__main__":
    stage = Path(sys.argv[-1]).resolve()
    if "--" in sys.argv:
        import field
        import gong_motion

        field.bake(stage, stage / "issued", ROLE, animation=gong_motion, roster={ROLE: ID})
    else:
        make(stage)

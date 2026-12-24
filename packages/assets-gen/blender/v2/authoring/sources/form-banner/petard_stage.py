"""Retain the grip on each side of the barrel and the two colours of the living flame at distance."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
import cage
import livery


def tailor(data, labels, budgets):
    groups = data["groups"]
    labels[:] = "trim"
    budgets["trim"] = [750, 188, 26]
    for prefix, key, a, b, c in [
        ("M.Body", "skin", 1980, 722, 315),
        ("Spangenhelm • skull", "head", 451, 191, 82),
        ("Spangenhelm • nape", "nape", 116, 70, 39),
        ("Spangenhelm • ear", "ear", 205, 101, 48),
        ("Chest | slashed", "torso", 321, 152, 78),
        ("Chest | storm", "cape", 587, 311, 158),
        ("Head |", "neck", 311, 128, 69),
        ("Upper arm", "shoulder", 567, 242, 122),
        ("Arm •", "arm", 332, 162, 81),
        ("Forearm", "wrist", 722, 331, 156),
        ("Lower | thigh", "thigh", 529, 241, 112),
        ("Lower | calf", "calf", 480, 228, 116),
        ("Lower | foot", "foot", 360, 181, 92),
        ("Lower | pelvis | Parted", "skirt", 560, 283, 151),
        ("Lower | pelvis | Undercoat", "hem", 266, 129, 68),
        ("Lower | pelvis | Garrison", "belt", 164, 82, 41),
        ("Sword • wine", "oak", 530, 217, 104),
        ("Sword • bell", "bands", 740, 384, 183),
        ("Sword • bail", "grips", 443, 211, 119),
        ("Sword • sun", "sun", 278, 163, 89),
        ("Sword • votive", "lamp", 111, 71, 39),
        ("Sword • ember", "fire", 276, 137, 78),
    ]:
        labels[np.char.startswith(groups, prefix)] = key
        budgets[key] = [a, b, c]
    labels[data["fixed"]] = "heraldry"
    budgets["heraldry"] = [456, 224, 128]


def build(stage):
    cage.CUTS = {
        "quilting": [252, 60, 60] + [52] * 6,
        "nape": [186, 64],
        "ear folds": [141, 141, 58, 58, 51, 51],
        "slashed cuirass": [766],
        "storm cape": [1190, 151, 151],
        "folded hood": [331, 287],
        "wine staves": [1040],
        "bell girdle": [281, 322, 204, 74, 74, 74, 74],
        "bail": [178, 143, 143, 62, 62],
        "sun boss": [345, 248],
        "votive lamp": [138, 122],
        "ember": [276, 184, 174],
        **cage.CUTS,
    }
    cage.build(stage, "Petard")
    livery.ranks(stage, "Petard", tailor=tailor)
    livery.transfer(stage, "Petard", uniform=livery.uniform, treatment=livery.treatment)


if __name__ == "__main__":
    build(Path(sys.argv[1]))

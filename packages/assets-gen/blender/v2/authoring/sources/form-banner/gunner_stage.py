"""Restrict simplification to coherent parts; keep the peep, feather, pan and barrel alive."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
import cage
import livery

# Per mesh-island L0 allocation, then per part L1..3 budgets.
cuts = {
    "handlebar": [223] * 4,
    "pointed beard": [190],
    "nape": [262],
    "blocked felt": [592],
    "rolled brim": [526, 526, 224],
    "company pin": [232, 116, 116, 70],
    "swallow plume": [318, 318, 64],
    "buff jerkin": [925, 78, 78, 78, 78],
    "left half cloak": [1330, 193, 164],
    "silk collar": [298, 286, 218],
    "sling": [152, 74, 74, 42, 42],
    "charge": [111, 44, 42, 42, 25],
    "slashed silk": [656, 102, 84, 77],
    "fishtail stock": [230, 88, 88],
    "heel iron": [101, 56, 56],
    "barrel": [282, 54],
    "chased ferrule": [86, 30],
    "rammer": [68, 44, 22],
    "trigger": [197, 69, 69],
    "foregrip": [197, 69, 69],
    "scalloped guard": [112, 88, 56],
    "pan": [105, 89, 44],
    "serpentine": [193, 63, 46, 54, 44, 42],
}


def tailor(data, labels, budgets):
    groups = data["groups"]
    labels[:] = "trim"
    budgets["trim"] = [525, 162, 0]
    for prefix, key, a, b, c in [
        ("M.Body", "skin", 1900, 663, 304),
        ("Head •", "hair", 516, 179, 69),
        ("Spangenhelm • blocked", "hat", 278, 146, 80),
        ("Spangenhelm • rolled", "brim", 441, 237, 118),
        ("Spangenhelm • company", "pin", 93, 57, 34),
        ("Spangenhelm • swallow", "feathers", 417, 201, 98),
        ("Head |", "collar", 270, 102, 46),
        ("Chest | buff", "chest", 414, 196, 72),
        ("Chest | left", "halfcloak", 679, 312, 160),
        ("Chest | sling", "sling", 129, 76, 34),
        ("Chest | charge", "powder", 574, 288, 141),
        ("Upper arm", "shoulder", 542, 210, 110),
        ("Arm •", "sleeve", 566, 187, 92),
        ("Forearm", "wrist", 767, 313, 136),
        ("Lower | thigh", "thigh", 514, 202, 99),
        ("Lower | calf", "calf", 460, 204, 101),
        ("Lower | foot", "foot", 347, 183, 95),
        ("Lower | pelvis | Parted", "skirt", 589, 285, 156),
        ("Lower | pelvis | Undercoat", "hem", 265, 138, 72),
        ("Lower | pelvis | Garrison", "belt", 176, 93, 42),
        ("Sword • fishtail", "stock", 213, 128, 72),
        ("Sword • heel", "butt", 77, 54, 31),
        ("Sword • barrel", "barrel", 180, 113, 64),
        ("Sword • chased", "bands", 200, 123, 68),
        ("Sword • foregrip", "left", 103, 68, 41),
        ("Sword • trigger", "right", 103, 68, 41),
        ("Sword • pan", "pan", 80, 45, 29),
        ("Sword • serpentine", "lock", 156, 89, 52),
        ("Sword • scalloped", "guard", 142, 88, 45),
        ("Sword • rammer", "rammer", 75, 43, 23),
    ]:
        labels[np.char.startswith(groups, prefix)] = key
        budgets[key] = [a, b, c]
    labels[data["fixed"]] = "heraldry"
    budgets["heraldry"] = [302, 167, 97]


def build(folder):
    cage.CUTS = {**cuts, **cage.CUTS}
    cage.build(folder, "Gunner")
    livery.ranks(folder, "Gunner", tailor=tailor)
    livery.transfer(folder, "Gunner", uniform=livery.uniform, treatment=livery.treatment)


if __name__ == "__main__":
    build(Path(sys.argv[1]))

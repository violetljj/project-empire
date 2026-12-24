"""Measured retopology budgets and four separate field ranks, one VAT surface."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
import cage
import livery


def tailor(data, labels, budgets):
    groups = data["groups"]
    labels[:] = "trim"
    budgets["trim"] = [640, 172, 0]
    for prefix, key, a, b, c in [
        ("M.Body", "skin", 1910, 673, 300),
        ("Spangenhelm • skull", "head", 425, 179, 81),
        ("Spangenhelm • flared", "visor", 212, 101, 44),
        ("Chest | hide", "torso", 247, 131, 60),
        ("Chest | scalloped", "plate", 644, 301, 126),
        ("Chest | pointed", "bib", 418, 211, 93),
        ("Chest | cartridge", "case", 214, 110, 60),
        ("Chest | spare", "bolts", 196, 119, 54),
        ("Head |", "neck", 250, 114, 63),
        ("Upper arm", "shoulder", 514, 220, 103),
        ("Arm •", "arm", 344, 138, 72),
        ("Forearm", "wrist", 771, 303, 125),
        ("Lower | thigh", "thigh", 514, 202, 99),
        ("Lower | calf", "calf", 460, 204, 101),
        ("Lower | foot", "foot", 347, 183, 95),
        ("Lower | pelvis | Parted", "skirt", 589, 285, 156),
        ("Lower | pelvis | Undercoat", "hem", 265, 138, 72),
        ("Lower | pelvis | Garrison", "belt", 176, 93, 42),
        ("Sword • walnut", "bed", 285, 169, 88),
        ("Sword • laminated", "spring", 615, 260, 119),
        ("Sword • bowstring", "cord", 240, 150, 72),
        ("Sword • quarrel", "arrow", 120, 80, 57),
        ("Sword • crank", "wheel", 356, 159, 76),
        ("Sword • stirrup", "ring", 182, 95, 54),
        ("Sword • foregrip", "left", 117, 70, 44),
        ("Sword • trigger", "right", 117, 70, 44),
    ]:
        labels[np.char.startswith(groups, prefix)] = key
        budgets[key] = [a, b, c]
    labels[data["fixed"]] = "heraldry"
    budgets["heraldry"] = [344, 174, 105]


def build(stage):
    cage.CUTS = {
        "flared lip": [495, 136, 116],
        "cobalt tape": [174, 56, 56] + [43] * 7,
        "cheek guards": [148, 148, 56, 56, 56, 56],
        "hide lining": [440],
        "scalloped brigandine": [209, 81, 52],
        "oiled seam": [84, 84],
        "pointed plastron": [795, 120, 108],
        "wadded collar": [287, 226, 205],
        "cartridge": [395, 142] + [66] * 6,
        "spare fletching": [73, 8, 8, 8],
        "walnut stock": [279, 87, 87, 59, 59],
        "stirrup and lashing": [199, 62, 62] + [42] * 7,
        "trigger": [230, 82, 69, 54, 56],
        "foregrip": [230, 61, 61, 46],
        "crank wheel": [241, 119, 99, 72] + [40] * 9,
        "catch hooks": [66, 66],
        "laminated spring": [335, 192, 128],
        "prod bands": [113, 67, 58, 54, 54, 48],
        "bowstring": [196],
        "quarrel": [99, 46, 4, 4],
        **cage.CUTS,
    }
    cage.build(stage, "Arbalest")
    livery.ranks(stage, "Arbalest", tailor=tailor)
    livery.transfer(stage, "Arbalest", uniform=livery.uniform, treatment=livery.treatment)


if __name__ == "__main__":
    build(Path(sys.argv[1]))

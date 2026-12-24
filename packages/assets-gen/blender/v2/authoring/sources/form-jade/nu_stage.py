"""Fuhu's own islands and non-PRUNE budgets. Common garments use their issue cuts."""

import sys
from pathlib import Path

import numpy as np
from lian_stage import cage, cuts, livery
from lian_stage import tailor as issue_tailor

fitted = {
    "silk hairs": [],
    "whisker": [123],
    "chin tuft": [165],
    "iron peak": [514, 73],
    "temple band": [213, 79, 74, 64, 49],
    "long cheek": [165] * 4,
    "tiger tail": [349, 55, 55],
    "fish lamella": [224],
    "tiger heart": [158, 112, 75, 64],
    "case": [289, 96, 76, 75, 66, 58],
    "fletch": [76, 12, 12],
    "arm | wing": [175, 88, 71, 58],
    "braided": [104, 104],
    "mulberry": [238, 75, 75, 54, 54],
    "inlays": [50] * 6,
    "foot loop": [186, 94, 53],
    "trigger": [186, 64, 57, 48, 46],
    "foregrip": [176, 74, 63, 47, 44],
    "tooth": [68, 68],
    "cheeks": [64] * 4,
    "swallow": [358, 192],
    "tendons": [109, 109, 43],
    "bowstring": [152],
    "quarrel": [99, 42, 4, 4],
}


def tailor(data, labels, budgets):
    issue_tailor(data, labels, budgets)
    g = data["groups"]
    for prefix, key, a, b, c in [
        ("Head • iron", "dome", 262, 112, 51),
        ("Head • long", "nape", 260, 144, 72),
        ("Head • temple", "band", 170, 86, 42),
        ("Head • tiger", "plume", 205, 89, 43),
        ("Head • whisker", "whisker", 95, 51, 24),
        ("Head • chin", "beard", 76, 43, 29),
        ("Chest | fish", "armor", 690, 311, 146),
        ("Chest | tiger", "mirrors", 329, 168, 86),
        ("Chest | case", "quiver", 274, 153, 78),
        ("Chest | fletch", "arrows", 202, 119, 51),
        ("Sword • mulberry", "stock", 250, 142, 76),
        ("Sword • foot", "stirrup", 130, 81, 48),
        ("Sword • trigger", "rear", 140, 74, 45),
        ("Sword • foregrip", "fore", 148, 77, 47),
        ("Sword • tooth", "tooth", 74, 39, 21),
        ("Sword • swallow", "prod", 555, 224, 126),
        ("Sword • bowstring", "bowstring", 150, 96, 55),
        ("Sword • quarrel", "bolt", 102, 72, 42),
    ]:
        labels[np.char.startswith(g, prefix)] = key
        budgets[key] = [a, b, c]


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    cage.CUTS = {
        **fitted,
        **cuts,
        **{k: v for k, v in cage.CUTS.items() if k not in cuts},
    }
    cage.build(stage, "Arbalest")
    livery.ranks(stage, "Arbalest", tailor=tailor)
    livery.transfer(stage, "Arbalest", uniform=livery.uniform, treatment=livery.treatment)

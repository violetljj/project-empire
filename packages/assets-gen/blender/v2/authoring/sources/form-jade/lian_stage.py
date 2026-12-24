"""Keep each silhouette on its own VAT indices. Only hairline trims may prune."""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
import cage
import livery

# Per island on the high master; the remaining studs transfer to the atlas.
cuts = {
    "mountain dome": [550, 84],
    "flying brim": [238, 224, 128],
    "sun diadem": [208, 62, 62, 44, 44],
    "nape curtain": [172, 171, 167],
    "plume socket": [87],
    "crimson swell": [305, 48, 48],
    "jerkin": [315],
    "wave scales": [178],
    "sea collar": [188, 151, 124, 115],
    "crossed ribbons": [152, 152],
    "split silk": [542, 74, 54],
    "Arm • silk": [523, 74, 54],
    "rain guards": [152],
    "daystar": [39, 26],
    "bamboo splints": [426, 74, 63],
    "bindings": [85, 75],
    "under robe": [416],
    "flank scales": [118],
    "sun belt": [206, 78, 78, 43],
    "Leather shoe": [215, 209, 64, 53],
    "Campaign boot": [367, 72, 61],
    "Breeches": [483],
    "elm": [178, 54, 54],
    "rail clamps": [60] * 4,
    "hopper": [146, 55, 55, 54, 54, 32, 32],
    "lid grooves": [34] * 3,
    "slide": [27] * 4,
    "rocker grip": [168, 52, 51],
    "cradle": [168, 52, 51],
    "bronze pin": [130, 31, 31],
    "rocker": [143, 143, 66, 66, 45, 45],
    "horn limb": [272, 143, 92],
    "horn bindings": [97, 48, 43, 42, 42, 42],
    "cord": [124],
    "saddle": [72],
    "bolt": [70, 46, 21],
}


def tailor(data, labels, budgets):
    g = data["groups"]
    labels[:] = "trim"
    budgets["trim"] = [376, 105, 0]
    for prefix, key, levels in [
        ("M.Body", "skin", [1820, 667, 286]),
        ("Head • mountain", "dome", [262, 112, 51]),
        ("Head • flying", "brim", [268, 136, 72]),
        ("Head • nape", "nape", [222, 101, 51]),
        ("Head • plume", "socket", [48, 28, 17]),
        ("Head • crimson", "plume", [224, 95, 53]),
        ("Chest | jerkin", "lining", [159, 71, 40]),
        ("Chest | wave", "armor", [647, 303, 127]),
        ("Chest | crossed", "lapel", [161, 75, 37]),
        ("Head | sea", "scarf", [231, 102, 46]),
        ("Upper arm", "shoulder", [558, 250, 129]),
        ("Arm •", "sleeve", [532, 215, 106]),
        ("Forearm", "guard", [605, 265, 128]),
        ("Lower | thigh", "thigh", [442, 205, 94]),
        ("Lower | calf", "boot", [494, 226, 108]),
        ("Lower | foot", "foot", [478, 212, 104]),
        ("Lower | pelvis | under", "lining2", [167, 78, 41]),
        ("Lower | pelvis | split", "silk", [578, 276, 131]),
        ("Lower | pelvis | flank", "tassets", [413, 185, 94]),
        ("Lower | pelvis | sun", "belt", [148, 78, 43]),
        ("Sword • elm", "stock", [167, 101, 56]),
        ("Sword • hopper", "magazine", [215, 99, 57]),
        ("Sword • rocker", "lever", [243, 118, 58]),
        ("Sword • rocker grip", "rear", [116, 67, 38]),
        ("Sword • cradle", "fore", [116, 67, 38]),
        ("Sword • horn", "prod", [548, 227, 102]),
        ("Sword • cord", "bowstring", [130, 82, 52]),
        ("Sword • saddle", "nock", [45, 31, 18]),
        ("Sword • bolt", "volley", [176, 101, 63]),
        ("Sword • bronze", "pivot", [105, 59, 37]),
    ]:
        labels[np.char.startswith(g, prefix)] = key
        budgets[key] = levels


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    cage.CUTS = {**cuts, **{k: v for k, v in cage.CUTS.items() if k not in cuts}}
    cage.build(folder, "Repeater")
    livery.ranks(folder, "Repeater", tailor=tailor)
    livery.transfer(folder, "Repeater", uniform=livery.uniform, treatment=livery.treatment)

"""Scout retopology, ranks and atelier-to-field material transfer."""

import sys
from pathlib import Path

import meshoptimizer as mo
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-oath"))
import cage
import livery


def preserve_rider(data, labels, budgets):
    """Do not let the mount's much larger bounds prune the rider at LOD 3."""
    groups = data["groups"]
    p = data["p"]
    labels[:] = "trim"
    budgets["trim"] = [365, 0, 0]
    budgets["heraldry"] = [630, 385, 234]
    for name, prefix, budget in (
        ("hide", "Destrier • Anatomy", (4600, 2130, 1080)),
        ("hoof", "Destrier • Hooves", (377, 160, 86)),
        ("eyes", "Destrier • Eyes", (384, 105, 0)),
        ("mane", "Destrier • Mane", (365, 175, 74)),
        ("tail", "Destrier • Switch", (466, 215, 122)),
        ("cap", "Armet • road", (466, 177, 77)),
        ("linen", "Arm • padded", (636, 245, 111)),
        ("forearm", "Forearm", (599, 226, 94)),
        ("cloth", "Barding • chevron", (826, 343, 170)),
        ("coat", "Chest | gathered", (892, 380, 192)),
        ("breeches", "Cuisse", (388, 146, 88)),
        ("boots", "Greave", (346, 134, 71)),
        ("shoes", "Sabatons", (290, 126, 68)),
        ("blade", "Lance • shaft curved", (248, 127, 68)),
        ("grip", "Lance • shaft and", (247, 147, 67)),
        ("roll", "Saddle • bivouac", (488, 238, 103)),
        ("tack", "Saddle • skirt", (187, 100, 53)),
        ("reins", "Bridle", (669, 320, 126)),
        ("tape", "Panache", (590, 350, 172)),
        ("wrap", "Chest • wrapped", (392, 156, 82)),
        ("split", "Skirts", (337, 125, 69)),
        ("belt", "Lower", (393, 150, 80)),
        ("brow", "Armet • Brow", (98, 0, 0)),
        ("iris", "Armet • Iris", (208, 48, 0)),
        ("circlet", "Armet • circlet", (185, 76, 0)),
        ("neck", "Breast collar", (356, 152, 75)),
        ("seat", "Saddle • tree", (152, 71, 36)),
        ("irons", "Stirrups", (326, 127, 0)),
    ):
        labels[np.char.startswith(groups, prefix)] = name
        budgets[name] = budget
    skin = groups == "M.Body"
    labels[skin & (p[:, 2] > 2.155)] = "face"
    budgets["face"] = [1140, 425, 132]
    labels[skin & (p[:, 2] <= 2.155)] = "hands"
    budgets["hands"] = [679, 260, 111]
    labels[data["fixed"]] = "heraldry"


def rank(stage):
    livery.ranks(stage, "Scout", tailor=preserve_rider)
    # At distance, simplify disconnected stitching locally, never prune the
    # rider against the combined bounds of the cavalry unit.
    data = np.load(stage / "Scout.npz")
    pos = np.ascontiguousarray(data["p"], "f")
    groups = data["groups"]
    path = stage / "ScoutRanks.npz"
    with np.load(path) as ranks:
        levels = dict(ranks)
    for i in (2, 3):
        key = f"lod{i}"
        idx = levels[key].reshape(-1, 3)
        labels = groups[idx[:, 0]]
        faces = []
        for name in np.unique(labels):
            ix = idx[labels == name].astype("I").ravel()
            if name.startswith(
                (
                    "Destrier • Mane",
                    "Destrier • Switch",
                    "Sabatons",
                    "Saddle • bivouac",
                    "Bridle",
                    "Panache",
                    "Armet • circlet",
                    "Lance • shaft and",
                    "Lower |",
                    "Barding • chevron",
                    "Stirrups",
                    "Destrier • Eyes",
                    "Chest • wrapped",
                )
            ):
                out = np.empty_like(ix)
                target = int(len(ix) // 3 * (0.57 if i == 2 else 0.31))
                count = mo.simplify(
                    out,
                    ix,
                    pos,
                    target_index_count=target * 3,
                    target_error=0.16,
                    options=mo.SIMPLIFY_PRUNE | mo.SIMPLIFY_SPARSE,
                )
                if count >= target * 2 and np.all(
                    np.ptp(pos[out[:count]], axis=0) >= 0.68 * np.ptp(pos[ix], axis=0)
                ):
                    ix = out[:count]
            faces.append(ix)
        levels[key] = np.concatenate(faces)
        print(key, len(levels[key]) // 3)
    np.savez(path, **levels)


def build(stage):
    cage.CUTS = {
        "saddle seat": [280],
        "circlet": [198, 94, 94] + [38] * 6,
        "chinstrap": [60, 60, 60, 60],
        "wrapped cowl": [540, 420, 360, 60, 80],
        "scarf": [482, 78, 78],
        "field cuffs": [295, 209, 65, 65],
        "folded boots": [405, 102, 70, 70],
        "riding breeches": [429],
        "low heels": [308, 88, 74],
        "padded linen": [556, 82, 82],
        "shaft and guard": [259, 162, 84, 72, 72, 65, 65, 65],
        "curved falchion": [474],
        "chevron": [895, 124, 122, 92, 76],
        "ivory spurs": [88] * 5,
        "bivouac": [721, 155, 155, 121, 121, 75, 75],
        **cage.CUTS,
    }
    cage.build(stage, "Scout")
    rank(stage)
    livery.transfer(stage, "Scout", uniform=livery.uniform, treatment=livery.treatment)


if __name__ == "__main__":
    (rank if "--indices" in sys.argv else build)(Path(sys.argv[1]))

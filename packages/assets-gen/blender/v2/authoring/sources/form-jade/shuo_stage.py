"""Issue a Jade Knight with the existing Oath UV1/socket contract.
Run with the uv environment in ../form-oath/issue.ps1: shuo_stage.py <stage> atlas.
Use Blender for shuo_stage.py -- <stage> bake.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + k)) for k in ["banner", "oath", "guard"]]
import canter
import cavalier_motion

ID = "v2_knight_east_asia"
ROLE = "Knight"
seconds = canter.seconds


def levels(stage):
    from ranks import ranks

    def select(data, labels, budgets):
        # Do not use the PRUNE path: neither a boot under the horse-sized
        # bound nor a hand behind the shaft may be deleted as an island.
        groups = data["groups"]
        bands = {
            "hands": (["M.Body"], [1480, 734, 389]),
            "face": (["Iris", "Brow", "Armet • Face", "Armet • Sable"], [1540, 550, 215]),
            "sleeves": (["Arm •"], [276, 135, 92]),
            "arms": (["Upper arm", "Forearm"], [1254, 625, 310]),
            "thigh": (["Cuisse"], [258, 111, 66]),
            "legs": (["Greave", "Sabatons"], [1022, 532, 310]),
            "helm": (["Armet", "Panache"], [846, 423, 202]),
            "belt": (["Lower", "Skirts"], [678, 322, 156]),
            "chest": (["Chest"], [768, 389, 160]),
            "point": (["Lance • shaft spearhead"], [44, 31, 20]),
            "ash": (["Lance"], [715, 381, 187]),
            "knot": (["Bridle • Hand"], [124, 74, 43]),
            "lead": (["Bridle • Lead"], [495, 285, 160]),
            "bridle": (["Bridle", "Stirrups"], [962, 502, 249]),
            "cloth": (["Barding"], [1130, 558, 307]),
            "mount": (["Destrier • Anatomy", "Destrier • Hooves"], [3160, 1704, 991]),
            "mane": (["Destrier"], [940, 410, 234]),
            "seat": (["Saddle • tree"], [145, 86, 49]),
            "saddle": (["Saddle"], [961, 445, 188]),
            "guard": (["Breast collar"], [821, 381, 202]),
        }
        budgets.clear()
        for name in np.unique(groups):
            key = next(k for k, (names, _) in bands.items() if name.startswith(tuple(names)))
            labels[groups == name] = key
        budgets.update({k: v for k, (_, v) in bands.items()})

    ranks(stage, "Shuo", tailor=select)


def atlas(stage):
    import cage
    from finish import finish
    from livery import transfer, uniform

    path = stage / "ShuoSource.npz"
    files = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    with np.load(path) as data:
        src = dict(data)
    # Repair inner-facing flaps on the shared saddle tree. Only the
    # leather, not the border, needs its winding reversed.
    for i, (name, bone, mats) in enumerate(files):
        if name.startswith(("Saddle • skirt", "Saddle • sweat flap")):
            k = str(i)
            material = "Russet lining" if "sweat" in name else "Saddle leather"
            m = np.isin(
                src["m" + k], [j for j, row in enumerate(mats) if row[0].endswith(material)]
            )
            t = src["t" + k]
            if (src["n" + k][t[m], 0] * src["p" + k][t[m], 0]).mean() < 0:
                t[m] = t[m, ::-1]
                src["n" + k][np.unique(t[m])] *= -1
    np.savez(path, **src)
    cuts = {
        "Cloud brow": [588, 180, 149, 87, 76],
        "Cheek lames": [406, 96, 83, 61, 61],
        "Sable whiskers": [37] * 19,
        "Vermilion cascade": [77] * 19,
        "Daystar": [193, 98, 66, 37],
        "Morning star": [128, 86, 49],
        "Sun mirror": [201, 98, 70, 41],
        "Rear mirror": [177, 84, 67, 39],
        "Cross collar": [313, 61, 61],
        "Girdle": [243, 79, 79],
        "Clasp": [139, 72, 60],
        "Lamellar": [1018, 108, 108, 76],
        "Apron": [548, 72, 71, 62, 62],
        "Wing": [449, 79, 77, 72, 62],
        "Brocade": [378],
        "Splint": [329, 83, 74, 63],
        "Trousers": [268],
        "Bound gaiter": [362, 89, 68, 65],
        "Turned boot": [346, 77, 67, 56],
        "shaft of ash": [680, 145] + [65] * 9,
        "shaft spearhead": [48, 31],
        "shaft streamers": [41] * 18,
        "Rump": [478, 74, 74, 58, 58],
        "Flank": [513, 72, 72, 60, 60],
        "Silk drop": [585, 124, 122, 93, 81, 61, 61],
        "Front scales": [877, 116, 93, 79, 76],
        "Crinet": [685, 87, 78, 65, 65],
        "Sun boss": [201, 89, 62, 41],
        "Lead leather": [523, 104, 104],
        "Hand knot": [137, 65, 65],
        "Bronze brow": [379, 93, 93, 73, 73],
        "Sun curb": [218, 128, 98, 98] + [55] * 14,
        "Mane": [42] * 15,
        "Switch": [51] * 16,
    }
    cage.CUTS = {**cuts, **{k: v for k, v in cage.CUTS.items() if k not in cuts}}
    cage.build(stage, "Shuo")
    mesh = stage / "Shuo.npz"
    with np.load(mesh) as data:
        low = dict(data)
    g, p = low["groups"], low["p"]
    g[((g == "M.Body") & (p[:, 2] > 2.25)) | np.isin(g, ["Iris", "Brow"])] = "Armet • Face"
    np.savez(mesh, **low)
    levels(stage)
    transfer(stage, "Shuo", uniform=uniform, treatment=finish)


def pose(p, n, groups, role, clip, t):
    # The split reins, mounted arm frames and seated FK are cut from the
    # same measurements as Cavalier. No banner surface on the shuo.
    if role != ROLE:
        raise ValueError(role)
    return cavalier_motion.pose(p, n, groups, role, clip, t)


def bake(stage):
    from field import bake as emit
    from issue import joints

    for suffix in [".npz", "Map.npz", "Ranks.npz", "-normal.png", "-color.png", "-surface.png"]:
        (stage / (ROLE + suffix)).write_bytes((stage / ("Shuo" + suffix)).read_bytes())
    emit(
        stage,
        stage / "issued",
        ROLE,
        animation=sys.modules[__name__],
        roster={ROLE: ID},
        joints=joints,
    )


if __name__ == "__main__":
    stage, op = sys.argv[-2:]
    {"atlas": atlas, "levels": levels, "bake": bake}[op](Path(stage))

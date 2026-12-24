"""uv (pins: form-oath/issue.ps1) ... heraldpike_issue.py stage cage
Blender -b -t 2 --factory-startup -P heraldpike_issue.py -- stage bake
"""

import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path[:0] = [
    str(root),
    str(root.parent / "form-guard"),
    str(root.parent / "form-crown"),
]
ROLE = "HeraldPike"
ASSET = "v2_standard_bearer_spearman_west_europe"


def tiers(work, parts):
    from ranks import ranks

    def tailor(data, labels, cost):
        g = data["groups"]
        ids = data["obj"]
        labels[labels == "body"] = "profile"
        # Never use body/PRUNE for a disconnected sleeve, face, pennon or pole.
        for label, key, limits in [
            ("hand", "glove", [880, 398, 214]),
            ("foot", "shoe", [694, 284, 134]),
            ("calf", "boot", [752, 308, 167]),
            ("thigh", "thigh", [521, 236, 125]),
            ("upperarm", "arm", [553, 207, 130]),
            ("lowerarm", "bracer", [896, 392, 209]),
            ("pauldron", "pauldron", [712, 360, 182]),
            ("skirt", "hem", [723, 314, 158]),
            ("mast", "rack", [397, 169, 101]),
            ("silk", "banner", [733, 321, 195]),
            ("prop_r", "shaft", [327, 178, 96]),
        ]:
            labels[np.char.startswith(g, label) & ~data["fixed"]] = key
            cost[key] = limits
        for beginnings, key, limits in [
            (("M.Body",), "head", [1550, 540, 271]),
            (("Vigil / Helm", "Vigil / Cheek"), "helm", [555, 228, 114]),
            (("Vigil / Whisker", "Vigil / Fork"), "beard", [242, 98, 48]),
            (("Vigil / Doublet",), "coat", [467, 184, 104]),
            (("Vigil / Gorget", "Vigil / Lunette"), "neck", [418, 183, 77]),
            (("Head | padded",), "mail", [422, 197, 81]),
            (
                ("Vigil / Pectoral", "Vigil / Chevron", "Vigil / Blazon"),
                "heraldry",
                [411, 213, 123],
            ),
            (("Vigil / Orphrey", "Vigil / Diamond"), "trimcloth", [240, 136, 83]),
            (
                ("Vigil / Stave", "Vigil / Spar", "Vigil / Lozenge"),
                "wood",
                [196, 114, 76],
            ),
            (("Vigil / Wing", "Vigil / Point"), "edge", [295, 172, 88]),
            (
                (
                    "Vigil / Welt",
                    "Vigil / Ridge",
                    "Vigil / Knot",
                    "Vigil / Binding",
                    "Vigil / Clamp",
                ),
                "trim",
                [1794, 169, 0],
            ),
        ]:
            ix = np.isin(
                ids,
                [
                    i
                    for i, (name, _, _) in enumerate(parts)
                    if name.startswith(beginnings)
                ],
            )
            if key == "head":
                ix &= g == "head"
            if key == "mail":
                ix &= ~data["fixed"]
            labels[ix] = key
            cost[key] = limits
        cost.update(profile=[973, 475, 253], groom=[346, 73, 0])

    ranks(work, "Spear", tailor=tailor)


def fit(work):
    from halberd_field import plates
    from transfer import transfer

    parts = plates(work)
    tiers(work, parts)

    def uniform(name, mats, m):
        return (m == 0) & name.startswith(
            ("Vigil / Standard", "Vigil / Doublet", "Lower | pelvis | Parted")
        )

    transfer(work, "Spear", uniform=uniform)
    for ext in [
        ".npz",
        "Map.npz",
        "Ranks.npz",
        "-color.png",
        "-surface.png",
        "-normal.png",
    ]:
        (work / (ROLE + ext)).write_bytes((work / ("Spear" + ext)).read_bytes())


def emit(work):
    import heraldpike_motion
    from field import bake
    from halberd_grip import bind

    bind(work)
    heraldpike_motion.load(work)
    bake(work, work / "issued", ROLE, roster={ROLE: ASSET}, animation=heraldpike_motion)


if __name__ == "__main__":
    work, mode = sys.argv[-2:]
    (fit if mode == "cage" else emit)(Path(work))

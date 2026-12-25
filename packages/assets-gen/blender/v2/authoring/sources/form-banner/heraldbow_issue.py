"""With form-oath/issue.ps1 pins: python -B heraldbow_issue.py Stage.
Then Blender -b -t 2 --factory-startup -P heraldbow_issue.py -- Stage.
"""

import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
ROLE = "HeraldBow"
ID = "v2_standard_bearer_archer_west_europe"


def part(name):
    return name.removeprefix("Martin / ").split(".")[0]


def cut(name, bone, fallback):
    if name.startswith("Longbow"):
        return "prop_l", [1190]
    if name.endswith(".Body"):
        return "body", [5380, 916, 916]
    if "quiver" in name:
        return "pack", [512, 201, 95, 95, 95, 95]
    if not name.startswith("Martin / "):
        return fallback(name, bone)
    k = part(name)
    budgets = {
        "Cap": [980],
        "Fillet": [581, 190, 190],
        "Flights": [310] * 4 + [90] * 2,
        "Seal": [111] * 3,
        "Locks": [82] * 19,
        "Doublet": [1270],
        "Tab": [695],
        "Chevron": [117] * 5,
        "Yoke": [1380, 407],
        "Yoke trim": [237] * 3 + [161] * 4,
        "Clasp": [181, 131] + [79] * 8,
        "Silk": [679],
        "Cross": [77] * 5,
        "Galloon": [144] * 4 + [71] * 3,
        "Staff": [156],
        "Spearhead": [65] * 4,
        "Socket": [219] + [77] * 9,
        "Herringbone": [42] * 16,
        "Spats": [208, 84, 84],
    }
    if k in ["Yoke", "Yoke trim", "Clasp"]:
        bone = "mantle"
    if k in ["Silk", "Cross", "Galloon"]:
        bone = "fly"
    if k in ["Staff", "Spearhead", "Socket"]:
        bone = "staff"
    return bone, budgets[k]


def uniform(name, mats, mat):
    return np.array(["Martin / field" in m[0] for m in mats])[mat]


def tailor(parts):
    def divide(data, labels, budgets):
        g = data["groups"]
        for i, (name, _, _) in enumerate(parts):
            k = part(name)
            for tag, items in {
                "trim": ("Fillet", "Chevron", "Yoke trim", "Herringbone", "Spats"),
                "feathers": ("Flights", "Seal"),
                "groom": ("Locks",),
                "flag": ("Silk",),
                "border": ("Galloon",),
                "icon": ("Cross",),
                "clasp": ("Clasp",),
            }.items():
                if k in items:
                    labels[data["obj"] == i] = tag
        labels[g == "staff"] = "pole"
        labels[np.isin(g, ["hand_l", "hand_r", "foot_l", "foot_r", "lowerarm_l", "lowerarm_r"])] = (
            "reach"
        )
        labels[g == "arrow"] = "arrow"
        labels[g == "string"] = "string"
        labels[(g == "skirt") & (labels == "body")] = "coat"
        labels[(g == "pack") & (labels == "body")] = "rack"
        labels[labels == "body"] = "figure"
        budgets.update(
            figure=[6140, 2460, 1260],
            trim=[1240, 0, 0],
            groom=[720, 290, 100],
            reach=[2280, 804, 438],
            coat=[800, 340, 181],
            rack=[746, 238, 140],
            feathers=[347, 134, 70],
            clasp=[231, 102, 43],
            # Front and reverse panels are independent. Reducing both
            # again at map distance cut the swallowtail and rear cross in half.
            flag=[522, 260, 260],
            border=[311, 135, 135],
            icon=[212, 100, 100],
            pole=[389, 178, 178],
            weapon=[510, 232, 128],
            arrow=[112] * 3,
            string=[96] * 3,
        )

    return divide


def issue(stage):
    import ranks
    import retopo
    import transfer

    panels = retopo.panels
    tube = retopo.tube

    def bodkin(a, b, r, num, sides=5):
        if b[1] != -0.78:
            return tube(a, b, r, num, sides)
        _, norm, _ = tube(a, b, r, 1, sides)
        d = norm[:sides]
        stations = [(0, r), (-0.684, r), (-0.72, 0.007), (-0.726, 0.017), (-0.783, 0.0003)]
        points = np.vstack([d * k + [0, y, 0] for y, k in stations])
        normals = np.vstack([retopo.unit(d + [0, -0.31 if y < -0.725 else 0, 0]) for y, k in stations])
        return points, normals, tube(a, b, r, 4, sides)[2]

    try:
        retopo.panels = lambda n, b: cut(n, b, panels)
        retopo.tube = bodkin
        retopo.build(stage, ROLE)
    finally:
        retopo.panels = panels
        retopo.tube = tube
    files = json.loads((stage / (ROLE + "Source.json")).read_text(encoding="utf8"))
    ranks.ranks(stage, ROLE, tailor=tailor(files))

    def finish(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
        transfer.finish(files, srcid, paint, q, normal, high, tint, applique, ambient, role)
        paint[(srcid == -1) & (q[:, 1] < -0.71)] = [0.11, 0.13, 0.17, 0.305, 0.77]

    transfer.transfer(stage, ROLE, uniform=uniform, treatment=finish)


if __name__ == "__main__":
    stage = Path(sys.argv[-1]).resolve()
    if "--" in sys.argv:
        import field
        import heraldbow_motion as animation

        field.bake(stage, stage / "issued", ROLE, animation=animation, roster={ROLE: ID})
    else:
        issue(stage)

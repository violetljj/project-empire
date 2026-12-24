"""Field issue of the Regent. Bake with the Form Guard versions of the uv dependencies.

python -B king_issue.py stage
Blender -b -t 3 --factory-startup --python-exit-code 1 -P king_issue.py -- stage [--publish]
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
ID = "v2_king_west_europe"
ROLE = "Regent"


def budget(name, bone, original):
    if name.endswith(".Body"):
        return "body", [5790, 921, 921]
    if not name.startswith("Regent | "):
        return original(name, bone)
    key = name.split(" | ")[1]
    if key.startswith("Train"):
        bone = "train"
    if key.startswith("Lapel") or key == "Train cross":
        return bone, [92] * 5
    if key.startswith("Robe"):
        return bone, [1362, 732]
    if key.startswith("Braid"):
        return bone, [212, 168, 145, 106, 72, 72]
    return bone, {
        "Diadem": [392, 186, 86, 86],
        "Cap of maintenance": [503],
        "Lilies": [126] * 8 + [55] * 9,
        "Circlet jewels": [76] * 12,
        "Mane": [910],
        "Beard": [758],
        "Moustache": [65] * 9,
        "Waves": [47] * 25,
        "Grey temples": [61] * 18,
        "Ermine": [1422, 781, 216],
        "Ermine welt": [412, 192],
        "Miniver pile": [],
        "Sable": [23] * 30,
        "Clasps": [97] * 6,
        "Chain": [294, 252] + [44] * 12,
        "Chasing": [269] * 3 + [104] * 5,
        "Standing collar": [372, 114],
        "Cuirass": [1532],
        "Girdle": [348, 169, 140, 88, 82],
        "Order": [115] * 7,
        "Train": [1920, 1112],
        "Train braid": [265] * 4 + [98] * 4,
        "Baton": [470],
        "Ferrules": [76] * 9 + [41] * 5,
        "Orb": [323, 170] + [54] * 8,
        "Cross of office": [76] * 9,
    }[key]


def cage(path):
    import ranks
    import retopo
    import transfer

    original = retopo.panels
    try:
        retopo.panels = lambda name, bone: budget(name, bone, original)
        retopo.build(path, ROLE)
    finally:
        retopo.panels = original
    names = json.loads((path / "RegentSource.json").read_text(encoding="utf8"))

    def tailor(data, labels, budgets):
        g = data["groups"]
        labels[g == "prop_r"] = "weapon"
        labels[np.isin(g, ["hand_l", "hand_r", "lowerarm_l", "lowerarm_r"])] = "arms"
        labels[np.isin(g, ["foot_l", "foot_r", "thigh_l", "thigh_r", "calf_l", "calf_r"])] = "legs"
        for i, (name, _, _) in enumerate(names):
            label = None
            key = name.split(" | ")[-1]
            if key in [
                "Sable",
                "Waves",
                "Grey temples",
                "Circlet jewels",
                "Ferrules",
                "Chasing",
                "Ermine welt",
                "Train braid",
            ] or key.startswith("Braid"):
                label = "trim"
            if key in ["Lilies", "Diadem", "Cap of maintenance"]:
                label = "crown"
            if key in ["Order", "Train cross"] or key.startswith("Lapel"):
                label = "heraldry"
            if key == "Train":
                label = "train"
            if key.startswith("Robe"):
                label = "robe"
            if key in ["Beard", "Moustache", "Mane"]:
                label = "beard"
            if key == "Ermine":
                label = "fur"
            if label:
                labels[data["obj"] == i] = label
        budgets.update(
            body=[4830, 1970, 895],
            arms=[2140, 654, 355],
            legs=[1439, 570, 266],
            groom=[346, 0, 0],
            trim=[1572, 0, 0],
            weapon=[740, 308, 136],
            crown=[662, 207, 95],
            heraldry=[623, 210, 87],
            train=[675, 279, 129],
            robe=[707, 266, 145],
            beard=[462, 178, 90],
            fur=[546, 216, 131],
        )

    ranks.ranks(path, ROLE, tailor=tailor)

    def uniform(name, mats, idx):
        return np.array(["royal field" in m[0] for m in mats])[idx]

    transfer.transfer(path, ROLE, size=2048, uniform=uniform)


def issue(stage, publish):
    import shutil

    import field
    import king_motion

    data = np.load(stage / "Regent.npz")
    assert len(data["p"]) < 65536
    out = stage / "issued"
    field.bake(stage, out, ROLE, animation=king_motion, roster={ROLE: ID})
    if publish:
        for file in [
            Path("desktop") / (ID + ".glb"),
            Path("sources/form-guard/reference") / (ID + ".json"),
            *(Path("desktop/vat") / ID / name for name in ("vat.json", "positions.png", "normals.png")),
        ]:
            target = here.parents[1] / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out / file, target)
            print(target)


if __name__ == "__main__":
    if "--" in sys.argv:
        issue(Path(sys.argv[sys.argv.index("--") + 1]), "--publish" in sys.argv)
    else:
        cage(Path(sys.argv[1]))

"""Single-unit production from Templar.blend; share the guard's atlas pipeline.

Blender -P templar_stage.py -- extract <master-directory> <stage>
uv ... python -B templar_stage.py atlas <stage>
Blender -P templar_stage.py -- bake <stage>
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
ROLE = "Paladin"
ID = "v2_templar_paladin_west_europe"


def extract_one(master, stage):
    from extract import extract

    extract(master, stage, "Templar")
    source = stage / "TemplarSource.npz"
    parts = json.loads(source.with_suffix(".json").read_text(encoding="utf8"))
    with np.load(source) as src:
        batch = dict(src)
    # The inherited saddle flaps face inwards. Only turn the hide, not the
    # near-side studs and piping that are already correctly wound.
    for i, (name, bone, mats) in enumerate(parts.copy()):
        key = str(i)
        indices = batch["m" + key]
        faces = batch["t" + key]
        if name.startswith(("Saddle • skirt", "Saddle • sweat flap")):
            hide = "Russet lining" if "sweat" in name else "Saddle leather"
            selection = np.isin(indices, [n for n, m in enumerate(mats) if m[0].endswith(hide)])
            faces[selection] = faces[selection, ::-1]
            batch["n" + key][np.unique(faces[selection])] *= -1
        # Single-sided draw: add real linings only to the visible reverse of
        # the shoulder mantle, horse cloth and leather strips of the reins.
        if name == "Chest | Vesper":
            lining = "Chest | Alb lining"
            selection = np.ones(len(faces), bool)
        elif name.startswith("Bridle"):
            lining = "Bridle • Rein reverse"
            selection = np.isin(indices, [n for n, m in enumerate(mats) if m[0].endswith("Saddle leather")])
        elif name.startswith("Barding"):
            lining = "Barding • Underlay " + key
            selection = np.isin(indices, [n for n, m in enumerate(mats) if m[0].endswith("Field blue")])
        else:
            continue
        j = str(len(parts))
        parts.append([lining, bone, mats])
        v, local = np.unique(faces[selection, ::-1], return_inverse=True)
        batch["p" + j] = (
            batch["p" + key][v] - (0.002 if name.startswith("Bridle") else 0.005) * batch["n" + key][v]
        )
        batch["t" + j] = local.reshape(-1, 3).astype("i")
        batch["n" + j] = -batch["n" + key][v]
        batch["m" + j] = indices[selection]
    target = stage / (ROLE + "Source.npz")
    np.savez(target, **batch)
    target.with_suffix(".json").write_text(json.dumps(parts, ensure_ascii=False), encoding="utf8")


def atlas(stage):
    import cage
    from livery import ranks, tailor, transfer, treatment, uniform

    # Separate the sculpted silhouette and the gilded rails from tiny studs.
    policy = {
        "Cathedral shell": [680, 530, 281, 187, 117, 112, 72, 72] + [50] * 6,
        "Rein reverse": [178, 178, 107, 107, 73, 73, 62, 62, 41, 41, 41, 41],
        "Underlay": [286, 286, 155],
        "Matins": [251, 238, 162, 140, 100, 98, 85, 65, 65] + [35] * 3,
        "Seraph": [129] * 12 + [63] * 6 + [29] * 18,
        "Sanctum": [867, 185, 149, 121] + [48] * 5,
        "Cerulean": [92] * 5,
        "Reliquary": [93] * 4 + [37] * 5,
        "Vesper cross": [102] * 5,
        "Vesper": [1730, 138, 138, 125, 100],
        "Alb lining": [956],
        "Chanfron": [974] + [89] * 7 + [45] * 6,
        "Sun disc": [110, 75] + [24] * 5,
        "Crinet": [168] * 8 + [53] * 12,
        "Peytral": [244] * 4 + [76] * 8,
        "Pectoral seal": [171, 152, 118] + [43] * 5,
        "Comet shaft": [912, 174, 135, 117, 80] + [47] * 10,
        "Banner swallowtail": [942, 162, 132, 120, 74, 70],
        "Order double": [78] * 10,
        "Mane": [42] * 17,
        "Switch": [46] * 16,
        "Gauntlet": [51],
        "Orison": [129, 64, 64, 57, 57, 47, 47],
    }
    cage.CUTS = {**policy, **{k: v for k, v in cage.CUTS.items() if k not in policy}}
    cage.build(stage, ROLE)

    def arrange(data, labels, budgets):
        tailor(data, labels, budgets)
        g = data["groups"]
        for name in np.unique(g):
            if "Seraph" in name:
                labels[g == name] = "wings"
            elif any(k in name for k in ["Crinet", "Peytral", "Chanfron", "Pectoral seal"]):
                labels[g == name] = "barding"
            elif "Vesper cross" in name or "Cerulean" in name:
                labels[g == name] = "heraldry"
        budgets.update(wings=[884, 422, 192], barding=[1730, 685, 342], heraldry=[1076, 597, 332])

    ranks(stage, ROLE, tailor=arrange)
    transfer(stage, ROLE, uniform=uniform, treatment=treatment)


def bake_one(stage):
    import templar_motion
    from field import bake
    from issue import joints

    bake(
        stage,
        stage / "issued",
        ROLE,
        animation=templar_motion,
        roster={ROLE: ID},
        joints=lambda mesh, role: joints(mesh, "Knight"),
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    step, *folders = args
    {"extract": extract_one, "atlas": atlas, "bake": bake_one}[step](*(Path(v).resolve() for v in folders))

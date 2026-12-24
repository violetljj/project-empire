"""Authoring only. Blender: extract <Banner> <stage>, bake <stage>.
Between those use Oath's uv environment with atlas <stage>."""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
ROLE = "Cavalier"
ID = "v2_standard_bearer_heavy_cavalry_west_europe"


def extract_one(master, stage):
    from extract import extract

    extract(master, stage, ROLE)
    src = stage / (ROLE + "Source.npz")
    parts = json.loads(src.with_suffix(".json").read_text(encoding="utf8"))
    with np.load(src) as data:
        batch = dict(data)
    for i, (name, bone, mats) in enumerate(parts.copy()):
        k = str(i)
        if name == "M.Body":
            # The open neckline under the closed mail liner is a body
            # island, not skin on either fist. Do not bind it to a hand.
            faces = batch["t" + k]
            keep = (batch["p" + k][faces, 2] < 2.19).all(1)
            batch["t" + k] = faces[keep]
            batch["m" + k] = batch["m" + k][keep]
        if name.startswith(("Saddle • skirt", "Saddle • sweat flap")):
            material = "Russet lining" if "sweat" in name else "Saddle leather"
            m = np.isin(
                batch["m" + k],
                [j for j, row in enumerate(mats) if row[0].endswith(material)],
            )
            t = batch["t" + k]
            t[m] = t[m, ::-1]
            batch["n" + k][np.unique(t[m])] *= -1
        if name.startswith("Barding • Falds"):
            j = str(len(parts))
            parts.append(["Barding • Lining " + k, bone, mats])
            batch["p" + j] = batch["p" + k] - 0.006 * batch["n" + k]
            batch["n" + j] = -batch["n" + k]
            batch["t" + j] = batch["t" + k][:, ::-1]
            batch["m" + j] = batch["m" + k]
    src.with_suffix(".json").write_text(
        json.dumps(parts, ensure_ascii=False), encoding="utf8"
    )
    np.savez(src, **batch)


def colour(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    from livery import treatment

    treatment(files, srcid, paint, q, normal, high, tint, applique, ambient, role)
    from finish import mottling

    for i, (name, _, _) in enumerate(files):
        ix = srcid == i
        if name.startswith("Destrier • Anatomy"):
            x, y, z = q[ix].T
            dapples = (
                np.maximum(
                    0,
                    np.sin(51 * y + 7 * np.sin(z * 3)) * np.cos(56 * z - 12 * x)
                    + mottling(q[ix], 816),
                )
                ** 1.7
            )
            points = np.clip(2.55 * (z - 0.25), 0.15, 1) * np.clip(
                (y + 1.573) * 4.3, 0.15, 1
            )
            paint[ix, :3] = (
                (0.275 + 0.122 * dapples + 0.24 * mottling(q[ix], 117))[:, None]
                * points[:, None]
                * [1.07, 1, 0.998]
            )
        if "Lining" in name:
            paint[ix, :3] *= 0.50


def atlas(stage):
    import cage
    from livery import transfer, uniform

    cuts = {
        "Kestrel face": [925] + [99] * 5 + [41] * 5,
        "Six leaves": [217] * 6 + [69] * 6 + [41] * 12,
        "Chevron": [269] * 3 + [91] * 6,
        "Escarbuncle": [127, 117, 92],
        "Kestrel": [742, 449, 327, 186] + [69] * 6,
        "Visor pins": [163, 99, 99] + [51] * 13,
        "Gorget": [360, 154, 141, 134] + [62] * 3,
        "Close links": [],
        "Tern": [100] * 13,
        "Fluted": [1244, 192, 165, 142] + [69] * 7,
        "Solar device": [196] + [87] * 5 + [8],
        "shaft of walnut": [947, 184, 133, 108] + [61] * 12,
        "shaft spearhead": [67, 34, 34],
        "shaft swivel": [145] + [45] * 7,
        "swallowtail": [1687],
        "Arrow braid": [293, 258, 240, 175, 175] + [57] * 4,
        "Falds": [1176],
        "Lining": [388],
        "Tassels": [199, 145, 112, 108] + [63] * 6,
        "Croupier": [677] + [63] * 8,
        "Lead leather": [331, 102, 102],
        "Sun curb": [248, 127, 106, 106] + [61] * 16,
        "Hand knot": [134, 58, 58],
        "Mane": [48] * 18,
        "Switch": [53] * 17,
        "Gauntlet": [44],
    }
    cage.CUTS = {**cuts, **{k: v for k, v in cage.CUTS.items() if k not in cuts}}
    cage.build(stage, ROLE)

    levels(stage)
    transfer(stage, ROLE, uniform=uniform, treatment=colour)


def levels(stage):
    from livery import ranks, tailor

    def select(data, labels, budgets):
        tailor(data, labels, budgets)
        g = data["groups"]
        for name in np.unique(g):
            # Pruning under one horse-sized bound erases hands and feet
            # before small high-contrast trims. Budget those joints alone.
            if name.startswith("Forearm | fluted"):
                labels[g == name] = "cuffs"
            elif name.startswith("Armet • Gorget"):
                labels[g == name] = "collar"
            elif name.startswith("Saddle • tree"):
                labels[g == name] = "tree"
            elif name.startswith("Barding • Falds"):
                labels[g == name] = "drape"
            elif name.startswith("Destrier • Mane"):
                labels[g == name] = "locks"
            elif name.startswith("Breast collar • Six"):
                labels[g == name] = "crinet"
            elif name.startswith("Sabatons"):
                labels[g == name] = "shoes"
            elif name.startswith(("M.Body", "Arm •", "Upper arm | overlapping")):
                labels[g == name] = "arms"
            elif name.startswith(("Cuisse", "Greave", "Sabatons", "Poleyn")):
                labels[g == name] = "legs"
            elif name.startswith(("Destrier • Anatomy", "Destrier • Hooves")):
                labels[g == name] = "horse"
            elif name.startswith(("Skirts", "Chest | Fluted")):
                labels[g == name] = "seat"
            elif "Solar device" in name or "Arrow braid" in name:
                labels[g == name] = "heraldry"
            elif "swallowtail" in name:
                labels[g == name] = "silk"
            elif "shaft" in name:
                labels[g == name] = "pole"
            elif "Kestrel" in name or "Visor pins" in name:
                labels[g == name] = "sallet"
        budgets.update(
            heraldry=[1940, 1026, 617],
            silk=[930, 434, 211],
            pole=[652, 323, 155],
            sallet=[854, 427, 203],
            body=[5250, 2010, 975],
            arms=[1730, 920, 698],
            legs=[1330, 701, 349],
            horse=[3210, 1730, 1015],
            seat=[1120, 479, 254],
            tree=[118, 65, 42],
            cuffs=[284, 156, 102],
            collar=[246, 101, 53],
            drape=[648, 288, 155],
            locks=[398, 190, 116],
            crinet=[630, 267, 151],
            shoes=[276, 163, 96],
        )

    ranks(stage, ROLE, tailor=select)


def bake(stage):
    import cavalier_motion
    from field import bake
    from issue import joints

    bake(
        stage,
        stage / "issued",
        ROLE,
        animation=cavalier_motion,
        roster={ROLE: ID},
        joints=lambda mesh, role: joints(mesh, "Knight"),
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    step, *folders = args
    {"extract": extract_one, "atlas": atlas, "bake": bake, "levels": levels}[step](
        *(Path(v).resolve() for v in folders)
    )

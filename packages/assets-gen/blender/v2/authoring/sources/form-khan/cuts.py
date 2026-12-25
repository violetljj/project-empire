"""Reduce semantic islands, regroup for the fitted stock motion and project from high-frequency sheets."""

from pathlib import Path
import sys
import json
import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s)) for s in ("guard", "oath", "jade", "court", "crown", "banner")
]
import cage
from tribes import catalog
from ranks import ranks
from transfer import transfer
from qiang_cage import team, lacquer, CUT
from qiang_field import fit_glove
from motion_arms import STAFF

# Upper layers use separate shells for the visor rim and the leather harness.
# Tiny quills, embroidery and individual scales bake onto their underlying sheet.
COST = {
    "Khan · Ruff": [1250, 276, 224, 118] + [35] * 28,
    "Khan · Khanate necklace": [223, 181, 163, 106, 92, 84] + [24] * 25,
    "Khan · Whiskers": [380, 108, 108] + [42] * 12,
    "Khan · Roll brim": [975, 455, 225, 185, 154, 145, 90, 72, 60] + [45] * 9,
    "Khan · Nape": [736, 198, 102, 102],
    "Khan · Tug": [93] * 22,
    "Khan · Twin braids": [134] * 12,
    "Khan · Cowl": [759, 122, 102, 97],
    "Khan · Flare": [1386, 211, 159, 134],
    "Khan · Pendant": [336, 336, 336, 336, 142, 142, 142, 142, 72, 72, 72, 72],
    "Khan · Deel": [2270, 530, 222, 191, 176, 126, 126],
    "Khan · Harness": [612, 145, 145, 121, 83, 68],
}


def cuts(key):
    # A derivative need not import Khan clothing. The three blades and
    # four bridges travel with the weapon blank, not with the costume.
    if key == "Ji":
        return {"Willow spine": [248], "crescent": [328], "Branch": [118, 118], **CUT}
    if key == "Qiang":
        return CUT
    if key in ("Dun", "Min", "Chan"):
        import importlib

        return importlib.import_module(key.lower() + "_issue").CUT
    if key == "Di":
        from di_issue import CUTS

        return CUTS
    if key == "Nu":
        from nu_stage import cuts, fitted

        return {**fitted, **cuts}
    from field_kit import equipment

    return equipment(key)


def regroup(key, d, parts):
    labels = d["groups"]
    p = d["p"]
    if key in ("Qiang", "Ji", "Chan", "Di", "HeraldPike", "Order"):
        names = np.array([bone or "head" for _, bone, _ in parts], dtype="<U20")[d["obj"]]
        body = labels == "M.Body"
        for side, s in (("_l", 1), ("_r", -1)):
            names[body & (s * p[:, 0] > 0.18)] = "hand" + side
        for i, (name, bone, _) in enumerate(parts):
            mask = d["obj"] == i
            if "Wing" in name and bone.startswith("upperarm"):
                names[mask] = "pauldron_" + bone[-1]
            if key == "HeraldPike" and name.startswith("Vigil / ") and bone == "spine_03":
                part = name[8:].split(".")[0]
                if part in ("Standard", "Tamga", "Cord", "Diamond", "Centre", "Orphrey", "Tassel"):
                    names[mask] = "silk"
                elif part not in ("Harness", "Stitch"):
                    names[mask] = "mast"
            if key in ("Qiang", "Ji") and "Tassel" in name:
                names[mask] = "silks"
        if key == "Order":
            names[names == "spine_02"] = "spine_03"
            names[np.isin(labels, ["Khan · Flare", "Khan · Pendant"])] = "skirt"
        if key == "Chan":
            names[names == "pelvis"] = "skirt"
            r = names == "hand_r"
            hand, d["n"][r] = fit_glove(p[r] - STAFF, d["n"][r])
            p[r] = hand + STAFF
        d["groups"] = names
    else:
        g = labels.astype("<U62")
        for i, (name, bone, _) in enumerate(parts):
            if name.startswith("Khan ·"):
                prefix = (
                    "Head • "
                    if bone == "head"
                    else "Lower | " + bone + " | "
                    if bone == "pelvis" or key == "Min"
                    else "Chest | "
                )
                if key != "Min" and name.endswith("Cowl"):
                    prefix = "Head | "
                g[d["obj"] == i] = prefix + name
        d["groups"] = g


def budget(parts):
    def layer(d, labels, cost):
        labels[:] = "fabric"
        cost["fabric"] = [1290, 563, 309]
        for i, (name, bone, _) in enumerate(parts):
            mask = d["obj"] == i
            if name == "M.Body":
                labels[mask] = "face"
                labels[mask & (d["p"][:, 2] < 1.38)] = "fingers"
            elif name.startswith(("Iris", "Brow", "Khan · Whiskers")):
                labels[mask] = "groom"
            elif bone.startswith(("thigh", "calf", "foot", "lowerarm", "upperarm", "prop")):
                labels[mask] = bone
            elif bone == "head":
                labels[mask] = "cap"
            elif bone == "pelvis":
                labels[mask] = "coat"
            elif bone.startswith("spine"):
                labels[mask] = "scales"
        for s in ("_l", "_r"):
            for k, v in (
                ("upperarm", 493),
                ("lowerarm", 362),
                ("calf", 396),
                ("thigh", 260),
                ("foot", 355),
                ("prop", 815),
            ):
                cost[k + s] = [v, round(0.42 * v), round(0.23 * v)]
        cost.update(
            face=[1968, 735, 359],
            fingers=[1272, 524, 264],
            cap=[1591, 612, 327],
            coat=[1703, 678, 318],
            scales=[1854, 865, 402],
            groom=[521, 102, 0],
        )

    return layer


def make(stage, key):
    role = catalog[key].role
    if key == "Gong":
        from field_kit import bow

        bow(stage, COST)
        return
    cage.CUTS = {**COST, **cuts(key), **cage.CUTS}
    cage.build(stage, role)
    parts = json.loads((stage / (role + "Source.json")).read_bytes())
    path = stage / (role + ".npz")
    with np.load(path) as src:
        d = dict(src)
    regroup(key, d, parts)
    groups = d["groups"][d["f"]]
    assert (groups == groups[:, :1]).all()
    np.savez(path, **d)
    ranks(stage, role, tailor=budget(parts))
    transfer(stage, role, uniform=team, treatment=lacquer)


if __name__ == "__main__":
    make(Path(sys.argv[-2]), sys.argv[-1])

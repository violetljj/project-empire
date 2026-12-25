"""Reduce the sculpt by semantic shells. Recover spots in surface space, not UV space."""

import json
import sys
from pathlib import Path
from unittest.mock import patch
import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s))
    for s in ("guard", "oath", "jade", "court", "crown", "banner", "khan", "civic")
]
import cage
import cuts
from codex_sun import roll
from poly_tags import civic
from qiang_cage import team, lacquer
from transfer import transfer
from ranks import ranks

SEAMS = {
    "Hair": [997, 246, 90, 90, 57, 57],
    "Earspools": [130] * 6,
    "Pelt cowl": [898, 240],
    "Pelt brow": [889, 275, 275, 168, 168, 91, 91, 110, 110],
    "Feline": [292, 292, 211, 152, 152] + [107] * 10 + [49] * 11,
    "Crown": [979, 164] + [42] * 8,
    "Beak": [609, 172, 172, 99, 99, 56, 56, 80, 80],
    "Diadem": [516, 294, 136, 117, 87] + [65] * 18,
    "Fan": [104] * 30 + [39] * 13,
    "Torso": [2377, 231, 111, 81, 78],
    "Nape": [548],
    "Harness": [225, 225, 69, 69],
    "Collar": [1042, 186, 151, 105],
    "Pelt collar": [1297, 209, 167],
    "Pendant": [357, 195, 124, 111] + [35] * 8,
    "Flight mantle": [81] * 63,
    "Pelt mantle": [1375, 214, 166],
    "Skirt": [1126, 235, 159],
    "Lappet": [459, 459, 196, 196] + [81] * 8,
    "Sash": [847, 144, 125, 180, 153],
    "Biceps": [667, 244, 82, 82],
    "Bracer": [563, 314, 117, 104, 68],
    "Pelt shoulder": [511, 136],
    "Wing": [476, 125] + [74] * 8,
    "Runner": [493],
    "Shin": [508, 305, 102, 78, 72] + [112] * 6,
    "Knee": [249, 86],
    "Sandal": [354, 303, 89, 84, 78, 58, 54, 50, 47, 47, 41, 41, 36],
    "Grip": [364, 121, 111, 111],
    "Cedar core": [204, 74, 74, 74, 74],
    "Obsidian": [44] * 16,
    "Shield disc": [1192, 872, 284, 246, 218, 164],
    "Buckle grip": [264, 138, 138, 117, 117, 62, 62, 53],
    "Quetzal fringe": [78] * 52,
    "Rays": [34] * 26,
    "Shield heart": [360, 212, 111, 111, 85, 83, 79, 82],
    "Binding": [217, 217, 162, 94],
    "Pad": [330, 117, 99],
    "Flint sun": [175, 122] + [74] * 7,
    "Wheel": [437, 382, 335, 279, 187] + [37] * 40,
    "Eclipse": [413, 246, 141, 70] + [26] * 16,
    "Shield stair": [218] + [93] * 7 + [44] * 11,
}
COST = {"Sun / " + k: v for k, v in SEAMS.items()}


def shade(parts, ids, paint, q, normal, high, tint, applique, ambient, role):
    lacquer(parts, ids, paint, q, normal, high, tint, applique, ambient, role)
    spotted = [j for j, (name, _, _) in enumerate(parts) if name.startswith("Sun / Pelt")]
    if not spotted:
        return
    mask = np.isin(ids, spotted) & ~tint & (paint[:, 4] < 0.21)
    # Project a repeatable jittered Voronoi field onto thick fur. Within each
    # cell a dark ring opens on one side, with smaller flecks on the rim.
    xyz = q[mask] * 21.65
    floor = np.floor(xyz)
    radius = np.full(len(xyz), np.inf)
    seed = np.zeros(len(xyz))
    for idx in np.ndindex(3, 3, 3):
        cell = floor + np.asarray(idx) - 1
        u = cell[:, 0] * 12.341 + cell[:, 1] * 45.793 + cell[:, 2] * 77.945
        off = np.sin(u[:, None] + np.array([0.0, 31.0, -54.0])) * 41671.2
        d = xyz - (cell + 0.113 + 0.774 * (off - np.floor(off)))
        dist = (d * d).sum(1)
        seed = np.where(dist < radius, u, seed)
        radius = np.minimum(radius, dist)
    x, y, z = xyz.T
    theta = 0.43 * np.sin(9 * x + 3 * y - 5 * z) + 0.3 * np.cos(seed + 10 * z)
    radius = np.sqrt(radius) + 0.018 * np.cos(27 * x + 14 * z) + 0.069 * theta
    dark = np.clip(1.72 - 22 * np.abs(radius - 0.253), 0, 1)
    patches = 0.52 + 0.48 * np.clip(np.sin(17 * x + 9 * y + 15 * z + seed) + 0.7, 0, 1)
    paint[mask, :3] *= (1 - 0.939 * dark * patches - 0.496 * np.clip((0.211 - radius) * 12, 0, 1))[:, None]


def regroup(pattern, mesh, parts):
    stock = pattern.stock
    original = mesh["groups"]
    cuts.regroup(stock, mesh, parts)
    g = mesh["groups"].astype("<U68")
    for i, (name, bone, _) in enumerate(parts):
        if not name.startswith("Sun / "):
            continue
        label = name[6:].split(".")[0]
        if stock in ("Qiang", "Ji", "Chan", "Di", "Order"):
            if stock == "Order" and bone == "pelvis" and label in ("Skirt", "Lappet"):
                g[mesh["obj"] == i] = "skirt"
            continue
        if stock == "meso_sun":
            tag = civic(name, bone)
        elif bone == "head":
            tag = "Head • " + name
        elif stock in ("Dun", "Dart") and bone.startswith(("upperarm", "lowerarm", "calf")):
            if bone.startswith("upperarm"):
                prefix = "Upper arm • " if "Wing" in name or "shoulder" in name else "Arm • "
            elif bone.startswith("lowerarm"):
                prefix = "Forearm | "
            elif label == "Knee":
                prefix = "Field • winged "
            else:
                prefix = "Field • ridged "
            tag = prefix + label + (".001" if bone.endswith("_r") else "")
        elif stock in ("Dart", "Dun", "Petard") and bone in ("prop_l", "prop_r"):
            tag = ("Escutcheon" if bone == "prop_l" else "Sword") + " • " + label
        elif stock == "Min" or bone.startswith(("pelvis", "foot", "thigh", "calf")):
            tag = "Lower | " + bone + " | " + name
        elif label == "Nape":
            tag = "Head | " + name
        else:
            tag = "Chest | " + name
        g[mesh["obj"] == i] = tag
    assert g.shape == original.shape
    mesh["groups"] = g


def archer(folder, quotas):
    import gong_issue
    import heraldbow_issue

    def panel(name, bone, fallback):
        if not name.startswith("Sun / "):
            return gong_issue.cut(name, bone, fallback)
        if "Skirt" in name or "Lappet" in name:
            bone = "skirt"
        elif bone == "spine_03":
            bone = "spine_02"
        return bone, next(v for k, v in quotas.items() if k in name)

    with patch.multiple(heraldbow_issue, ROLE="Archer", cut=panel, tailor=gong_issue.tailor, uniform=team):
        heraldbow_issue.issue(folder)


def make(stage, r):
    quotas = dict(COST)
    if r.crown not in ("巾", "束", "发"):
        quotas["Sun / Lappet"] = [459, 459] + [81] * 8
    if r.stock == "Gong":
        archer(stage, quotas)
        return
    if r.role == "Civic":
        from civic_cage import CUTS, hand

        other = CUTS
    else:
        other = cuts.cuts(r.stock)
    with patch.object(cage, "CUTS", {**quotas, **other, **cage.CUTS}):
        cage.build(stage, r.role)
    parts = json.loads((stage / (r.role + "Source.json")).read_bytes())
    path = stage / (r.role + ".npz")
    with np.load(path) as src:
        mesh = dict(src)
    regroup(r, mesh, parts)
    if r.stock == "Ji":
        # A blade missing before the first decimation would fool a comparison
        # between LODs. Require all five fitted objects independently.
        with np.load(stage / (r.role + "Source.npz")) as high:
            edges = [j for j, (name, _, _) in enumerate(parts) if name.startswith(
                ("Q · Willow spine", "Q · Branch", "Q · East crescent", "Q · West crescent")
            )]
            assert len(edges) == 5, "expected three blades and two pairs of braces"
            for j in edges:
                piece = mesh["p"][mesh["obj"] == j]
                authored = high["p" + str(j)]
                assert len(piece) and all(
                    np.max(np.abs(bound(piece, 0) - bound(authored, 0))) < 0.009
                    for bound in (np.min, np.max)
                ), parts[j][0]
    faces = mesh["groups"][mesh["f"]]
    assert (faces == faces[:, :1]).all()
    np.savez(path, **mesh)
    if r.part == "solar_captive_laborer":
        hand(stage)

    def allocation(model, labels, cost):
        cuts.budget(parts)(model, labels, cost)
        for j, (name, _, _) in enumerate(parts):
            for part, quota in [
                ("Sun / Fan", [974, 430, 222]),
                ("Willow spine", [151, 86, 52]),
                ("crescent", [355, 185, 110]),
                ("Branch", [228, 115, 62]),
                ("Flight mantle", [1232, 555, 261]),
                ("Cedar core", [144, 87, 58]),
                ("Obsidian", [334, 138, 76]),
                ("Shield disc", [746, 361, 196]),
                ("Binding", [202, 103, 54]),
                ("Quetzal fringe", [589, 269, 121]),
            ]:
                if part in name:
                    labels[model["obj"] == j] = part
                    cost[part] = quota
        if r.role == "Civic":
            for tool in ("pick", "axe", "mallet", "handle"):
                labels[np.char.endswith(model["groups"], " | " + tool)] = tool
                cost[tool] = [170, 74, 46]

    ranks(stage, r.role, tailor=allocation)
    transfer(stage, r.role, uniform=team, treatment=shade)


if __name__ == "__main__":
    folder, name = Path(sys.argv[-2]), sys.argv[-1]
    if "refresh" in sys.argv:
        from ridges import rebuild

        rebuild(folder, name, pattern=roll[name])
    else:
        make(folder, roll[name])

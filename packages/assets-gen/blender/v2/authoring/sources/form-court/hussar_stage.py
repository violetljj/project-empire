"""Single-unit production from Hussar.blend; share the guard's atlas pipeline.

Blender -P hussar_stage.py -- extract <master-directory> <stage>
uv ... python -B hussar_stage.py atlas <stage>
Blender -P hussar_stage.py -- bake <stage>
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-crown"),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
ROLE = "Hussar"
ID = "v2_hussar_raider_west_europe"


def extract_one(master, stage):
    from extract import extract

    extract(master, stage, "Hussar")
    source = stage / "HussarSource.npz"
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
        if name == "Chest | Pelisse":
            lining = "Chest | Satin lining"
            selection = np.ones(len(faces), bool)
        elif name.startswith("Bridle • curb"):
            lining = "Bridle • Rein reverse"
            selection = np.isin(indices, [n for n, m in enumerate(mats) if m[0].endswith("Saddle leather")])
        elif name.startswith("Barding • chevron"):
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
    import livery
    from scout_stage import preserve_rider

    policy = {
        "Busby": [782, 258, 96, 96],
        "Aigrette": [164] * 3 + [96, 96, 72, 62, 61] + [36] * 6,
        "Whisker": [122, 122],
        "Dolman": [1150, 212],
        "Stock": [361, 102, 102, 102],
        "Mirror": [805, 125, 125, 115, 115, 62, 62],
        "Hussar knots": [109] * 8 + [33] * 14,
        "Gorget chain": [144, 93, 78, 78, 67, 56, 55, 44],
        "Flank seam": [56] * 4,
        "Waist guard": [382, 128, 94, 94, 64],
        "Cloak cross": [125] * 5,
        "Pelisse": [1570, 143, 136, 118, 96, 69, 69],
        "Satin lining": [877],
        "Falcon arch": [467, 134, 134] + [84] * 6 + [38] * 8,
        "Falcon wing": [168] * 14 + [24] * 9,
        "Forelock jewel": [151, 112, 86, 82, 51],
        "Parade": [212, 112, 96] + [64] * 9 + [34] * 16,
        "Fringe": [76] * 4 + [31] * 4,
        "Rein reverse": [178, 178, 107, 107, 73, 73, 52, 52, 36, 36, 36, 36],
        "trace": [491, 121, 121],
        "Underlay": [463],
        "Metacarpal": [452],
        "Fingers": [270] * 4,
        "Thumb": [384],
        "field cuffs": [295, 209, 65, 65],
        "folded boots": [405, 102, 70, 70],
        "riding breeches": [454],
        "low heels": [308, 88, 74],
        "padded linen": [626, 88, 88],
        "shaft and guard": [304, 162, 94, 72, 72, 65, 65, 65],
        "eagle saber": [785, 61, 61],
        "chevron": [995, 124, 122, 92, 76],
        "ivory spurs": [98] * 5,
        "saddle seat": [360],
    }
    original = cage.CUTS
    try:
        cage.CUTS = {**policy, **original}
        cage.build(stage, ROLE)
    finally:
        cage.CUTS = original

    def tailor(data, labels, budgets):
        preserve_rider(data, labels, budgets)
        groups = data["groups"]
        for label, keys, budget in (
            ("jacket", ("Dolman",), (845, 418, 214)),
            ("neckwear", ("Stock",), (159, 80, 46)),
            ("sabre", ("eagle saber",), (426, 216, 115)),
            ("gloves", ("Gauntlet",), (1314, 666, 359)),
            ("chest", ("Mirror", "Hussar knots", "Gorget chain"), (983, 373, 178)),
            ("cape", ("Pelisse", "Satin lining", "Cloak cross"), (1291, 996, 856)),
            ("traces", ("trace",), (1022, 822, 722)),
            ("feathers", ("Falcon",), (1027, 527, 252)),
            ("helmet", ("Busby", "Aigrette"), (713, 295, 141)),
            ("parade", ("Parade", "Fringe", "Forelock jewel"), (366, 105, 49)),
            ("inner", ("Underlay",), (217, 87, 30)),
        ):
            for name in np.unique(groups):
                if any(key in name for key in keys):
                    labels[groups == name] = label
            budgets[label] = budget

    livery.ranks(stage, ROLE, tailor=tailor)
    simplify_detail(stage)
    livery.transfer(stage, ROLE, uniform=livery.uniform, treatment=livery.treatment)


def simplify_detail(stage):
    """Prune disconnected trim locally. Keep every piece of the torso."""
    import meshoptimizer as mo

    data = np.load(stage / (ROLE + ".npz"))
    pos = np.ascontiguousarray(data["p"], "f")
    path = stage / (ROLE + "Ranks.npz")
    with np.load(path) as ranks:
        levels = dict(ranks)
    for level in (2, 3):
        key = "lod" + str(level)
        faces = levels[key].reshape(-1, 3)
        labels = data["groups"][faces[:, 0]]
        kept = []
        for name in np.unique(labels):
            ids = faces[labels == name].astype("I").ravel()
            if name.startswith(
                (
                    "Destrier • Mane",
                    "Destrier • Switch",
                    "Sabatons",
                    "Bridle • curb",
                    "Bridle • Rein reverse",
                    "Lower",
                    "Breast collar",
                    "Armet • Aigrette",
                    "Chest | Hussar knots",
                    "Saddle • Falcon arch",
                    "Destrier • Eyes",
                    "Lance • shaft and",
                    "Chest | Stock",
                    "Barding • Fringe",
                    "Armet • Busby",
                    "Saddle • skirt",
                )
            ):
                out = np.empty_like(ids)
                target = int(len(ids) // 3 * (0.59 if level == 2 else 0.28))
                count = mo.simplify(
                    out,
                    ids,
                    pos,
                    target_index_count=target * 3,
                    target_error=0.16,
                    options=mo.SIMPLIFY_PRUNE | mo.SIMPLIFY_SPARSE,
                )
                if count >= target * 2 and np.all(
                    np.ptp(pos[out[:count]], axis=0) >= 0.67 * np.ptp(pos[ids], axis=0)
                ):
                    ids = out[:count]
            kept.append(ids)
        levels[key] = np.concatenate(kept)
    np.savez(path, **levels)


def bake_one(stage):
    import hussar_motion
    from field import bake

    bake(
        stage,
        stage / "issued",
        ROLE,
        animation=hussar_motion,
        roster={ROLE: ID},
        joints=hussar_motion.joints,
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    step, *folders = args
    {"extract": extract_one, "atlas": atlas, "bake": bake_one}[step](*(Path(v).resolve() for v in folders))

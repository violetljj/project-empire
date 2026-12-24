"""Tailoring and native issue. Keep Shuo's seven-clip, two-joint contract."""

import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ordos import HERD, HERE

sys.path[:0] = [
    str(HERE.parent / ("form-" + d))
    for d in ("frontier", "jade", "banner", "oath", "guard", "court")
]


def motion(unit):
    import canter
    import cavalier_motion
    import mounted_draw
    import mounted_shot

    if unit.mount == "camel":
        import caravan

        return caravan
    if unit.tool == "sabre":
        import falcon_cut

        return falcon_cut
    if unit.tool == "bow":
        return mounted_draw
    if unit.tool == "gun":
        return mounted_shot
    # Use the seated role, not the original one-unit Cavalier roster.
    from types import SimpleNamespace

    return SimpleNamespace(pose=cavalier_motion.pose, seconds=canter.seconds)


def atlas(stage, unit):
    import cage
    import shuo_stage

    cuts = {
        "Wolf teeth": [73] * 14,
        "Wolf tails": [458, 84, 84],
        "Crown": [680, 165, 119] + [46] * 9,
        "Braided beard": [37] * 17,
        "Felt turn": [548, 164, 170],
        "Ear cover": [382, 83],
        "Falcon tail": [67] * 13,
        "Guard scales": [437, 109, 97, 85, 65],
        "Sand veil": [170] * 3,
        "Diadem": [132, 62, 60, 53],
        "Twin horn": [201, 102, 74, 72, 57],
        "Plain deel": [793, 96, 92],
        "Scaled coat": [1168, 128, 102, 95],
        "Split plates": [554, 102, 89, 76],
        "Split deel": [508, 84, 84],
        "Diagonal lapel": [259, 75, 75],
        "Collar": [413, 102, 76],
        "Waist": [266, 98, 76],
        "Latch": [108, 70, 68, 44],
        "Wind tent": [605, 103, 104, 84, 81] + [35] * 10,
        "Hip plates": [531, 92, 83, 73],
        "Birch quiver": [332, 72, 74, 74, 74] + [58] * 8 + [32] * 14,
        "shaft Horn": [840, 840, 210, 116, 113, 80, 82] + [41] * 9,
        "shaft Cord": [80, 80],
        "shaft Dart": [225, 76, 40, 40, 40],
        "shaft Dragon": [650, 295, 180, 100, 90, 82] + [53] * 10,
        "shaft Lock": [174, 143, 110, 92, 58, 55, 55],
        "shaft blade": [510, 148, 110, 95] + [49] * 5,
        "shaft sabre": [414, 156, 144, 118, 114, 99] + [58] * 9,
        "shaft of horn": [545, 124, 100, 70] + [52] * 9,
        "Wind braid": [120] * 8,
        "Wind glyph": [218, 153, 105, 99, 88],
        "Bactrian": [530] + [130] * 6,
        "Caravan": [423] + [107] * 6,
        "Reed case": [464] + [66] * 13,
        "Fleece": [279, 167, 84, 83],
        "Powder tube": [82] * 13,
        "Horn call": [473, 123, 85, 73],
    }
    cage.CUTS = {**cuts, **cage.CUTS}
    for ext in ("Source.json", "Source.npz"):
        p = stage / (unit.code + ext)
        if p.exists():
            p.replace(stage / ("Shuo" + ext))
    shuo_stage.atlas(stage)
    for ext in (
        ".npz",
        "Map.npz",
        "Ranks.npz",
        "-normal.png",
        "-color.png",
        "-surface.png",
    ):
        (stage / ("Shuo" + ext)).replace(stage / ("Knight" + ext))


def bake(stage, unit):
    import issue
    from field import bake as emit

    def joints(mesh, role):
        link = issue.joints(mesh, role)
        if unit.tool == "bow":
            g = mesh["groups"]
            link[
                np.char.startswith(g, "Lance")
                | np.char.startswith(g, "Bridle")
                | (g == "M.Body")
                | np.char.startswith(g, "Forearm")
            ] = [34, 0]
        return link

    emit(
        stage,
        stage / "issued",
        "Knight",
        animation=motion(unit),
        roster={"Knight": unit.asset},
        joints=joints,
    )


def recut(stage, unit):
    import outline

    # The horse-sized visibility threshold can discard a closed gauntlet.
    # Protect the whole contact island before simplification, not isolated
    # front triangles: palms, strings and the two narrow rein ends.
    with np.load(stage / "Knight.npz") as cage:
        g = cage["groups"]
    critical = np.isin(
        g,
        [
            "M.Body",
            "Lance • shaft Cord",
            "Lance • shaft Dart",
            "Bridle • Hand knot",
            "Lance • shaft spearhead",
        ],
    )
    sheets = outline.sheets

    def marked(p, f):
        area, span, visible = sheets(p, f)
        keep = critical[f[:, 0]]
        return np.where(keep, np.inf, area), span, visible

    outline.sheets = marked
    try:
        outline.refresh(stage / "issued", unit.asset)
    finally:
        outline.sheets = sheets


if __name__ == "__main__":
    stage, action, code = sys.argv[-3:]
    globals()[action](Path(stage), next(o for o in HERD if o.code == code))

"""Form Oath offline uv packages: python -B di_issue.py stage, then
Blender -b -t 3 --factory-startup -P di_issue.py -- stage.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
ROLE = "Regent"
ID = "v2_king_east_asia"

CUTS = {
    "Swept locks": [720],
    "Long beard": [852] + [54] * 8,
    "Whiskers": [56] * 12,
    "Silk cap": [610, 138, 138, 138],
    "Lacquer board": [723, 128, 128, 128],
    "Pearl falls": [54] * 18,
    "Ear weights": [85, 52, 52] + [37] * 4,
    "Xuanyi": [1110],
    "Yoke": [765, 185, 154],
    "Ruyi": [40] * 8,
    "Sun": [260, 149, 122, 50],
    "Jade plaques": [444] + [108] * 4 + [32] * 16,
    "Xunshang": [1938, 303],
    "Silk skirt": [1360, 271, 174, 152],
    "Mountain": [687, 160, 135, 98],
    "Knee star": [210, 118, 102, 44],
    "Sleeves": [847, 178, 159],
    "Cuff": [824, 180, 141, 141, 127],
    "Trouser": [286],
    "Boot": [432, 161, 134],
    "Sole": [482, 131, 92],
    "Shaft": [548],
    "Bi ring": [602, 205, 143],
    "Bi heart": [201, 119, 97, 48],
}


def cage_mesh(stage):
    import cage
    from qiang_cage import lacquer, team
    from ranks import ranks
    from transfer import transfer

    cage.CUTS.update(CUTS)
    if "--ranks" not in sys.argv:
        cage.build(stage, ROLE)
    parts = json.loads((stage / "RegentSource.json").read_text(encoding="utf8"))
    path = stage / "Regent.npz"
    with np.load(path) as file:
        data = dict(file)
    g = np.array([bone or "head" for name, bone, _ in parts], dtype="<U20")[data["obj"]]
    body = data["obj"] == next(i for i, part in enumerate(parts) if part[0] == "M.Body")
    for s, k in [(-1, "_r"), (1, "_l")]:
        g[body & (s * data["p"][:, 0] > 0.18)] = "hand" + k
    g[data["obj"] == next(i for i, part in enumerate(parts) if "Pearl falls" in part[0])] = "beads"
    data["groups"] = g
    np.savez(path, **data)

    def tiers(mesh, labels, budgets):
        labels[:] = g
        budgets.update(
            head=[1933, 716, 376],
            beads=[483, 263, 146],
            spine_02=[1214, 549, 277],
            spine_03=[505, 219, 116],
            pelvis=[233, 150, 73],
            prop_r=[603, 353, 228],
        )
        for k in ("_r", "_l"):
            for name, budget in {
                "upperarm": [444, 208, 91],
                "lowerarm": [478, 202, 94],
                "hand": [609, 226, 113],
                "thigh": [191, 96, 52],
                "calf": [280, 136, 73],
                "foot": [310, 156, 87],
            }.items():
                budgets[name + k] = budget
        for i, (name, _, _) in enumerate(parts):
            if name in ("Iris", "Brow", "Di | Whiskers") or "Ruyi" in name:
                labels[mesh["obj"] == i] = "groom"
            if "Lacquer board" in name or "Silk cap" in name:
                labels[mesh["obj"] == i] = "mian"
            if "Sun" in name or "Knee star" in name:
                labels[mesh["obj"] == i] = "stars"
            mask = mesh["obj"] == i
            key = name.split(" | ")[-1].split(".")[0]
            if key in (
                "Mountain",
                "Xunshang",
                "Shaft",
                "Cuff",
                "Swept locks",
                "Silk skirt",
                "Lacquer board",
                "Long beard",
            ):
                labels[mask] = "board" if key == "Lacquer board" else key
            if key in (
                "Mountain",
                "Xunshang",
                "Cuff",
                "Sleeves",
                "Boot",
                "Sole",
                "Yoke",
                "Silk skirt",
                "Jade plaques",
                "Silk cap",
                "Lacquer board",
            ):
                labels[mask & (mesh["mat"] != 0)] = "trim"
        budgets.update(
            mian=[319, 143, 68],
            stars=[895, 463, 343],
            trim=[2050, 0, 0],
            Mountain=[704, 382, 208],
            Xunshang=[588, 319, 162],
            Shaft=[362, 173, 103],
            Cuff=[735, 410, 247],
        )
        budgets.update(
            {
                "Swept locks": [248, 104, 62],
                "Silk skirt": [560, 325, 164],
                "board": [283, 172, 122],
                "Long beard": [409, 201, 83],
            }
        )
        assert set(labels) <= set(budgets) and "body" not in labels

    ranks(stage, ROLE, tailor=tiers)
    with np.load(stage / "RegentRanks.npz") as streams:
        for level, t in [("lod0", data["f"]), *streams.items()]:
            f = t.reshape(-1, 3)
            count = {k: int((g[f[:, 0]] == k).sum()) for k in np.unique(g).tolist()}
            print(level, len(f), count, flush=True)
            assert min(count.values()) > 0
    if "--ranks" not in sys.argv:
        transfer(stage, ROLE, uniform=team, treatment=lacquer)


if __name__ == "__main__":
    stage = Path(sys.argv[-1]).resolve()
    if "--" in sys.argv:
        import di_motion
        import field

        field.bake(stage, stage / "issued", ROLE, animation=di_motion, roster={ROLE: ID})
    else:
        cage_mesh(stage)

"""Use Oath's UV1 correction palette and Guard's 30 Hz desktop packer.
See form-oath/issue.ps1 for transfer dependencies. After dart.py build extract:
    uv ... python -B dart_issue.py STAGE cage
    blender -t 3 -b -P dart_issue.py -- STAGE bake
    uv ... python -B dart_issue.py STAGE inspect  (run at repository root)
"""

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(HERE),
    str(HERE.parent / "form-crown"),
    str(HERE.parent / "form-oath"),
    str(HERE.parent / "form-guard"),
]
ROLE = "Skirmisher"
ID = "v2_skirmisher_west_europe"


def fit(stage):
    import cage
    from livery import tailor, treatment, uniform
    from ranks import ranks
    from transfer import transfer

    # Separate the two spare shafts from both hand contacts at every LOD.
    shaft = [382, 260, 142, 74, 66, 64, 64, 58, 42, 42, 42]
    cage.CUTS.update(
        {
            "summer brim": [890, 244],
            "gilt seams": [246, 113, 113, 113] + [48] * 7,
            "lining": [342, 64, 64, 62],
            "quilted jerkin": [2150],
            "button fly": [139, 62, 62],
            "sling belt": [356, 86, 86, 52, 52, 52, 52],
            "dipped cape": [1730, 192, 142],
            "pin and folds": [160, 144, 128, 112, 92, 68],
            "neck cloth": [94],
            "leather caps": [308, 136, 76, 76],
            "lacquer bowl": [666, 450],
            "copper welt": [446, 128, 128, 104],
            "flared umbo": [325, 168, 88, 76],
            "wrapped handle": [218, 86, 76] + [43] * 8,
            "throwing dart": shaft,
            "reserve darts": shaft,
            "quiver hoops": [162, 145, 146, 94, 76, 64, 54, 54, 46, 46, 44, 44],
        }
    )
    cage.build(stage, ROLE)

    def budget(mesh, labels, cost):
        tailor(mesh, labels, cost)
        labels[np.char.startswith(mesh["groups"], "Chest | reserve darts")] = "spare"
        cost.update(
            spare=[650, 328, 172], weapon=[585, 309, 150], shield=[1024, 510, 238]
        )

    ranks(stage, ROLE, tailor=budget)
    transfer(stage, ROLE, uniform=uniform, treatment=treatment)


def joints(mesh, role):
    from issue import joints as palette

    link = palette(mesh, role)
    g = mesh["groups"]
    # Rigid spare darts and back harness, not interpolated into the hip.
    link[
        np.char.startswith(g, "Chest | reserve")
        | np.char.startswith(g, "Chest | quiver")
    ] = [34.0, 0.0]
    link[np.char.startswith(g, "Head |")] = [34.0, 0.0]
    return link


if __name__ == "__main__":
    folder, mode = sys.argv[-2:]
    path = Path(folder)
    if mode == "cage":
        fit(path)
    elif mode == "bake":
        from field import bake

        import dart_motion

        bake(
            path,
            path / "issued",
            ROLE,
            animation=dart_motion,
            roster={ROLE: ID},
            joints=joints,
        )
    elif mode == "inspect":
        from dart_checks import check

        check(path, ROLE, ID)

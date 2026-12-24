"""Min / Levy fit. Run with the uv environment in form-oath/issue.ps1:
python -B min_issue.py STAGE cage
blender -b -t 4 --factory-startup --python-exit-code 1 -P min_issue.py -- STAGE bake
python -B min_issue.py STAGE inspect   # from the repo root
"""

import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(HERE),
    str(HERE.parent / "form-guard"),
    str(HERE.parent / "form-oath"),
]
ROLE = "Levy"
ASSET = "v2_militia_east_asia"

CUT = {
    "bound hair": [840, 84, 68, 68],
    "side locks": [145, 145],
    "kerchief": [558, 162, 162, 74],
    "Head • tie": [320, 315, 154, 57, 57, 57, 57],
    "quilted jacket": [1626],
    "folded lapels": [460, 316, 129, 129, 90, 90],
    "neck wrap": [264, 86],
    "short skirt": [913, 241, 113, 104],
    "belt": [423, 120, 120, 115, 115, 115, 115],
    "loose ends": [314, 237, 129, 58, 58, 58, 58],
    "padded sleeve": [790],
    "armband": [318, 103, 103],
    "rolled cuff": [281, 114, 114],
    "wide pants": [670],
    "bindings": [512, 168, 168, 111, 111],
    "cloth shoe": [438, 97, 97, 97, 97, 97],
    "pear haft": [326, 66],
    "twine": [154] + [54] * 12,
    "Hewing hook": [421, 32, 32],
}


def ranks_for(stage):
    from ranks import ranks

    def classify(mesh, labels, cost):
        # Labels "body", "trim" and "groom" are prunable. Never group an
        # entire hand, shoe, hook or trailing tie under those labels.
        labels[:] = "fabric"
        cost["fabric"] = [2710, 1020, 532]
        groups = mesh["groups"]
        for part, name, budget in [
            ("M.Body", "face", [1730, 650, 264]),
            ("bound hair", "bun", [427, 183, 91]),
            ("kerchief", "band", [352, 153, 77]),
            ("Head • tie", "trail", [381, 162, 85]),
            ("padded sleeve", "arms", [698, 311, 155]),
            ("rolled cuff", "cuffs", [406, 223, 94]),
            ("wide pants", "thighs", [565, 268, 155]),
            ("bindings", "calves", [830, 350, 172]),
            ("cloth shoe", "feet", [640, 298, 158]),
            ("folded lapels", "collar", [493, 240, 125]),
            ("quilted jacket", "torso", [609, 288, 144]),
            ("short skirt", "skirt", [583, 279, 148]),
            ("pear haft", "wood", [165, 81, 46]),
            ("Hewing hook", "knife", [165, 92, 52]),
            ("twine", "trim", [211, 57, 0]),
        ]:
            labels[np.char.find(groups, part) >= 0] = name
            cost[name] = budget
        arm = (groups == "M.Body") & (mesh["p"][:, 2] < 1.28)
        labels[arm] = "hands"
        labels[(groups == "Iris") | (groups == "Brow")] = "groom"
        cost.update(hands=[1551, 678, 325], groom=[450, 115, 0])

        # Mark disconnected piping by the area of the welded island, not
        # by its UV charts. Only the stitching is allowed to disappear.
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components

        p, t = mesh["p"], mesh["f"]
        _, weld = np.unique(p, axis=0, return_inverse=True)
        tri = weld[t]
        edges = csr_matrix(
            (np.ones(tri.size, "B"), (tri.ravel(), np.roll(tri, 1, 1).ravel()))
        )
        bins = connected_components(edges, directed=False)[1]
        a, b, c = p[t].transpose(1, 0, 2)
        areas = np.bincount(
            bins[tri[:, 0]], 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        )
        area = areas[bins[weld]]
        keep = np.isin(labels, ["face", "hands", "groom", "wood", "knife", "trail"])
        trim = (area < 0.029) & ~keep & ~np.char.startswith(groups, "Head • side locks")
        trim |= (labels == "trail") & (area < 0.009)
        labels[trim] = "trim"
        cost.update(trim=[2420, 220, 0], fabric=[1350, 531, 295])

    ranks(stage, ROLE, tailor=classify)
    low = np.load(stage / "Levy.npz")
    g = low["groups"]
    p = low["p"]
    tags = g.copy()
    for s, end in [(1, "_l"), (-1, "_r")]:
        tags[(g == "M.Body") & (p[:, 2] < 1.28) & (s * p[:, 0] > 0)] = "hand" + end
    with np.load(stage / "LevyRanks.npz") as streams:
        for lod, indices in [("lod0", low["f"]), *streams.items()]:
            t = indices.reshape(-1, 3)
            assert np.all(tags[t] == tags[t[:, 0], None])
            row = {
                key.item(): int(sum(tags[t[:, 0]] == key))
                for key in np.unique(tags)
                if key not in ("Iris", "Brow") and "twine" not in key
            }
            print(lod, len(t), ascii(row), flush=True)
            assert min(row.values()) > 0


if __name__ == "__main__":
    stage = Path(sys.argv[-2])
    mode = sys.argv[-1]
    start = time.perf_counter()
    if mode == "cage":
        import cage
        from qiang_cage import lacquer, team
        from transfer import transfer

        cage.CUTS = {**CUT, **cage.CUTS}
        cage.build(stage, ROLE)
        ranks_for(stage)
        transfer(stage, ROLE, uniform=team, treatment=lacquer)
    elif mode == "bake":
        import min_motion
        from field import bake
        from issue import joints

        bake(
            stage,
            stage / "issued",
            ROLE,
            animation=min_motion,
            roster={ROLE: ASSET},
            joints=joints,
        )
    elif mode == "inspect":
        from contacts import audit

        audit(stage, stage / "issued" / "desktop" / "vat" / ASSET, ROLE)
    elif mode == "levels":
        ranks_for(stage)
    else:
        raise ValueError(mode)
    print(mode, round(time.perf_counter() - start, 2), "s", flush=True)

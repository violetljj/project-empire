"""Stage the Warden-fit take: uv (form-oath/issue.ps1 deps) ... STAGE cage;
Blender -b ... -P dun_issue.py -- STAGE bake. Run the checks from the repo root.
"""

import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
ROLE = "Warden"
ASSET = "v2_shield_swordsman_east_asia"

CUT = {
    "nape": [740],
    "open crown": [815, 155, 109],
    "bound sable": [500, 102, 74, 62],
    "temple": [98, 98],
    "lacquer coat": [1520],
    "throat wrap": [415, 82, 86],
    "diagonal silk": [346, 346, 78, 78, 78, 78],
    "sash": [351, 106, 106],
    "Seal": [209, 120, 121, 47],
    "robe": [720, 134],
    "Skirts": [875],
    "fan": [735],
    "peak": [408, 96],
    "quilt": [546],
    "splint": [520, 71, 71, 71, 71],
    "breeches": [477],
    "ridged shin": [450],
    "winged knee": [350, 67, 67],
    "felt": [501, 129, 93],
    "Beast": [1354, 721],
    "vermilion rim": [1172, 412],
    "knocker": [246, 286, 112],
    "grip": [325, 72, 72, 64, 64],
    "braided hilt": [237],
    "annular pommel": [210, 215, 49, 49, 49, 49],
    "hollow bevel": [166],
}


def levels(stage):
    from march import channel
    from ranks import ranks

    def tailor(mesh, labels, budgets):
        # Give each articulated region a dedicated budget; never submit
        # the extremities or the curved rim to the detached-island pruner.
        labels[:] = "shell"
        budgets["shell"] = [2940, 1370, 846]
        groups = mesh["groups"]
        for key, name, quota in [
            ("M.Body", "face", [1650, 545, 226]),
            ("Head • bound", "knot", [292, 114, 62]),
            ("Spangenhelm", "crown", [441, 196, 93]),
            ("Arm •", "arm", [416, 201, 101]),
            ("Forearm", "wrist", [462, 254, 131]),
            ("Lower | foot", "sole", [569, 263, 148]),
            ("Lower | thigh", "leg", [390, 196, 97]),
            ("Field • ridged", "shin", [392, 213, 126]),
            ("Field • winged", "knee", [296, 168, 78]),
            ("Sword • hollow", "blade", [125, 81, 48]),
            ("Sword • annular", "ring", [336, 152, 91]),
            ("Sword • braided", "hilt", [121, 63, 39]),
            ("Escutcheon • Beast", "door", [637, 243, 122]),
            ("Escutcheon • vermilion", "rim", [717, 348, 147]),
            ("Escutcheon • grip", "bar", [314, 173, 106]),
            ("Escutcheon • knocker", "nose", [285, 128, 63]),
        ]:
            labels[np.char.startswith(groups, key)] = name
            budgets[name] = quota
        labels[np.char.startswith(groups, "Iris") | np.char.startswith(groups, "Brow")] = "groom"
        labels[(groups == "M.Body") & (abs(mesh["p"][:, 0]) > 0.18)] = "hands"
        # The rigid rolled hems have more UV seams than the shells. Separate
        # them before decimation, or the cuffs outlive the sleeve at LOD3.
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import connected_components

        p, t = mesh["p"], mesh["f"]
        _, weld = np.unique(p, axis=0, return_inverse=True)
        w = weld[t]
        edges = csr_matrix((np.ones(w.size, "B"), (w.ravel(), np.roll(w, 1, 1).ravel())))
        bins = connected_components(edges, directed=False)[1][weld]
        a, b, c = p[t].transpose(1, 0, 2)
        area = np.bincount(bins[t[:, 0]], np.linalg.norm(np.cross(b - a, c - a), axis=1) * 0.5)[bins]
        trim = np.isin(labels, ["wrist", "sole", "knee", "crown", "shell", "knot"]) & (area < 0.048)
        labels[trim | ((labels == "ring") & (area < 0.004)) | ((labels == "rim") & (area < 0.087))] = "trim"
        budgets.update(hands=[1456, 586, 249], groom=[412, 90, 0], trim=[1280, 0, 0])

    ranks(stage, ROLE, tailor=tailor)
    low = np.load(stage / "Warden.npz")
    p = low["p"]
    tag = np.array([channel(g) for g in low["groups"]], dtype="<U18")
    for s, side in [(1, "_l"), (-1, "_r")]:
        tag[(tag == "skin") & (s * p[:, 0] > 0.18)] = "hand" + side
    with np.load(stage / "WardenRanks.npz") as streams:
        for name, indices in [("lod0", low["f"]), *streams.items()]:
            t = indices.reshape(-1, 3)
            assert np.all(tag[t] == tag[t[:, 0], None])
            count = {g.item(): int(np.sum(tag[t[:, 0]] == g)) for g in np.unique(tag)}
            print(name, len(t), count, flush=True)
            assert min(count.values()) > 0


if __name__ == "__main__":
    stage = Path(sys.argv[-2])
    mode = sys.argv[-1]
    if mode == "cage":
        import cage
        from qiang_cage import lacquer, team
        from transfer import transfer

        cage.CUTS.update(CUT)
        cage.build(stage, ROLE)
        levels(stage)
        transfer(stage, ROLE, uniform=team, treatment=lacquer)
    elif mode == "bake":
        import dun_motion
        from field import bake
        from issue import joints

        bake(stage, stage / "issued", ROLE, animation=dun_motion, roster={ROLE: ASSET}, joints=joints)
    elif mode == "levels":
        levels(stage)
    else:
        raise ValueError(mode)

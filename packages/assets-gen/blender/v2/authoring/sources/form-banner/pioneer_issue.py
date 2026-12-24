"""Pioneer: uv (form-oath/issue.ps1 deps) STAGE cage, then blender ... -- STAGE bake."""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT)] + [
    str(ROOT.parent / f"form-{s}") for s in ("oath", "guard", "court", "crown")
]
ROLE = "Pioneer"
ASSET = "v2_field_pioneer_west_europe"


def fit(stage):
    import cage
    from livery import treatment, uniform
    from transfer import transfer

    cage.CUTS.update(
        {
            "digger hat": [976, 263],
            "rove band": [234, 164, 121, 121, 74, 74, 54],
            "chin laces": [297, 85, 63, 63],
            "folded kerchief": [1512, 187, 166, 86, 66],
            "work coat": [1340],
            "cross pattée": [98] * 10,
            "apron bib": [680, 122, 122, 98, 98],
            "yoke strap": [328, 93, 93, 62, 62, 62, 62],
            "quilted roll": [385, 311, 96, 96],
            "turned cuff": [224, 66],
            "winged brace": [136, 136, 66, 66],
            "ash helve": [376, 162, 166, 84, 72, 63, 52, 52, 52, 52, 45, 45],
            "socket iron": [225, 105, 95, 73, 73, 60, 60, 47, 47],
            "driving tooth": [211, 12],
            "trench adze": [221, 12],
            "split stake": [207],
            "stake sheath": [409, 136, 136, 109, 109, 96, 96],
            "company pennon": [302, 102, 102, 80, 80],
            "hemp lashings": [174] * 4 + [54] * 4,
        }
    )
    cage.build(stage, ROLE)

    levels(stage)
    transfer(stage, ROLE, uniform=uniform, treatment=treatment)


def levels(stage):
    from livery import tailor
    from ranks import ranks

    def split(mesh, labels, cost):
        tailor(mesh, labels, cost)
        g = mesh["groups"]
        labels[np.char.startswith(g, "Chest | pack split stake")] = "piles"
        labels[
            np.char.startswith(g, "Sword • driving")
            | np.char.startswith(g, "Sword • trench")
        ] = "edge"
        # Pruning tiny detached islands globally can discard entire shoes or hands.
        # Weld UV duplicates for island measurement only. Ring hardware, stitching,
        # extra lashes and braid are optional; keep every structural sheet.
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
        labels[labels == "body"] = "outline"
        rim = (
            (labels == "outline")
            & (area < 0.045)
            & (g != "M.Body")
            & ~np.char.startswith(g, "Head • curled")
            & ~(np.char.startswith(g, "Forearm | turned") & (area > 0.02))
        ) | ((labels == "weapon") & (area < 0.03))
        labels[rim | np.char.startswith(g, "Chest | pack hemp")] = "trim"
        for key, name, targets in [
            ("M.Body", "skin", [1780, 926, 661]),
            ("Spangenhelm • digger", "hat", [412, 176, 86]),
            ("Chest | pack stake", "pack", [285, 114, 65]),
            ("Chest | pack company", "pennon", [94, 42, 24]),
            ("Arm • rerebrace", "arms", [436, 214, 122]),
            ("Chest | work coat", "coat", [366, 165, 98]),
            ("Forearm | bunched", "sleeves", [422, 168, 102]),
            ("Lower | pelvis | Parted", "skirt", [488, 232, 144]),
        ]:
            labels[(labels == "outline") & np.char.startswith(g, key)] = name
            cost[name] = targets
        cost.update(
            outline=[5100, 2220, 1310],
            trim=[2680, 235, 0],
            piles=[565, 306, 171],
            weapon=[405, 181, 107],
            edge=[246, 136, 72],
            groom=[526, 72, 0],
            heraldry=[532, 282, 122],
        )

    ranks(stage, ROLE, tailor=split)


def joints(mesh, role):
    from issue import joints as palette

    link = palette(mesh, role)
    g = mesh["groups"]
    link[
        np.char.startswith(g, "Chest | pack") | np.char.startswith(g, "Head | folded")
    ] = [34.0, 0.0]
    # Both fists share the mattock correction. Fade the left cuff into the
    # rear hand's channel so a live contact adjustment cannot split them.
    left = (g == "M.Body") & (mesh["p"][:, 0] > 0.19) & (mesh["p"][:, 2] < 1.28)
    link[left] = [255.0, 0.0]
    cuff = np.char.startswith(g, "Forearm") & ~np.char.endswith(g, ".001")
    link[cuff, 0] = 8 + 16 * 15
    link[cuff, 1] = np.clip((-mesh["p"][cuff, 1] - 0.032) / 0.163, 0, 1)
    return link


if __name__ == "__main__":
    folder, mode = sys.argv[-2:]
    path = Path(folder)
    if mode == "cage":
        fit(path)
    elif mode == "levels":
        levels(path)
    elif mode == "bake":
        import pioneer_motion
        from field import bake

        bake(
            path,
            path / "issued",
            ROLE,
            animation=pioneer_motion,
            roster={ROLE: ASSET},
            joints=joints,
        )
    elif mode == "inspect":
        from pioneer_check import check

        check(path, ASSET)

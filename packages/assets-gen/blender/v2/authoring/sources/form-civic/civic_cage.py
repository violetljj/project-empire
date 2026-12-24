"""Fit workwear LODs and transfer the sculpted finger-opening gesture."""

import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
import cage
from finish import mottling
from ranks import ranks
from transfer import transfer

CUTS = {
    "hairline": [931],
    "temple": [192, 192, 61, 61, 49, 49],
    "straw brim": [594, 548, 214, 201],
    "beard": [717, 132, 132, 123, 108, 90, 72],
    "hood": [1187, 207, 207],
    "crown": [907, 142, 142],
    "hatband": [429, 362, 322] + [99] * 5,
    "neck veil": [391, 125],
    "overblouse": [1771],
    "neckband": [340, 126],
    "front facing": [485, 409, 126, 126, 126, 126],
    "work flap": [435, 235, 163, 114, 114, 86],
    "chest insert": [405, 251, 166, 77, 77, 77, 77],
    "roundel": [210, 72, 63],
    "fur cape": [846, 138, 121, 121],
    "skirt": [1048, 216, 147, 123, 103],
    "sash": [492, 214, 168, 132, 132, 108, 82],
    "sleeve": [843],
    "armband": [284, 108, 103],
    "turnback": [267, 106, 106],
    "breeches": [813],
    "hose": [405],
    "boot cuff": [428, 136, 112, 99, 88, 77],
    "shoes": [375, 161, 142, 97, 92, 89],
    "handle": [321, 75, 63, 49, 48],
    "axe": [425, 49],
    "pick": [375, 55],
    "mallet": [315, 55, 55],
}


def hand(stage):
    low = np.load(stage / "Civic.npz")
    p, n, g = low["p"], low["n"], low["groups"]
    open_pose = np.load(stage / "Open.npz")
    ids = np.flatnonzero((g == "M.Body") & (p[:, 0] < -0.18) & (p[:, 2] < 1.1))
    assert len(ids) > 300
    # A closed grip places fingertips next to the palm. Include normals when
    # sampling displacements to avoid pulling skin from the opposing surface.
    h = np.load(stage / "CivicSource.npz")
    face = next(int(j) for j in np.unique(low["obj"][ids]))
    mask = (h["p" + str(face)][:, 0] < -0.18) & (h["p" + str(face)][:, 2] < 1.1)
    normal = h["n" + str(face)][mask]
    match = cKDTree(np.c_[open_pose["p"], normal * 0.0038])
    d, j = match.query(np.c_[p[ids], n[ids] * 0.0038], k=5)
    w = 1 / (1e-7 + d * d)
    w /= w.sum(axis=1, keepdims=True)
    delta = (open_pose["d"][j] * w[:, :, None]).sum(axis=1)
    nrm = (open_pose["n"][j] * w[:, :, None]).sum(axis=1)
    np.savez(stage / "Reach.npz", ids=ids, delta=delta, normal=nrm)


def tailor(mesh, labels, cost):
    # Only braid and sub-centimetre fasteners may disappear. Separately
    # protect left and right limbs, the three tools and the open palms.
    g, p = mesh["groups"], mesh["p"]
    labels[:] = "cloth"
    cost["cloth"] = [2065, 741, 332]
    for key, name, b in [
        ("M.Body", "face", [1750, 624, 243]),
        ("Head •", "hair", [1314, 494, 264]),
        ("overblouse", "bodycloth", [654, 273, 121]),
        ("skirt", "skirt", [531, 245, 123]),
        ("sash", "sash", [357, 169, 92]),
        ("Iris", "groom", [374, 78, 0]),
        ("Brow", "groom", [422, 80, 0]),
        ("handle", "handle", [190, 109, 64]),
        ("axe", "axe", [119, 57, 31]),
        ("pick", "pick", [103, 63, 44]),
        ("mallet", "mallet", [94, 51, 36]),
    ]:
        labels[np.char.find(g, key) >= 0] = name
        cost[name] = b
    for side in ["_l", "_r"]:
        for key, b in [
            ("thigh", [329, 155, 74]),
            ("calf", [434, 182, 88]),
            ("foot", [296, 139, 75]),
            ("upperarm", [612, 243, 116]),
        ]:
            name = key + side
            labels[np.char.find(g, name) >= 0] = name
            cost[name] = b
        ids = (g == "M.Body") & (p[:, 2] < 1.35) & ((p[:, 0] > 0) == (side == "_l"))
        labels[ids] = "hand" + side
        cost["hand" + side] = [746, 296, 153]
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components

    _, weld = np.unique(p, axis=0, return_inverse=True)
    tri = weld[mesh["f"]]
    ed = csr_matrix((np.ones(tri.size, "B"), (tri.ravel(), np.roll(tri, 1, 1).ravel())))
    cc = connected_components(ed, directed=False)[1]
    a, b, c = p[mesh["f"]].transpose(1, 0, 2)
    sizes = np.bincount(cc[tri[:, 0]], 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1))
    protected = (g == "M.Body") | np.isin(g, ["Brow", "Iris"])
    labels[(sizes[cc[weld]] < 0.012) & ~protected] = "trim"
    cost["trim"] = [1474, 248, 0]


def team(name, mats, ids):
    return np.array(["Team silk" in v[0] for v in mats])[ids]


def dyes(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    grain = mottling(q, 9182)
    rgb = paint[:, :3]
    x, y, z = q[tint].T
    value = 0.091 + 0.011 * np.sin(124 * x + 17 * y + 13 * z)
    rgb[tint] = value[:, None] * [0.88, 0.97, 1.13]
    paint[tint, 3:] = [0.75, 0]
    for j, (name, _, _) in enumerate(files):
        if name == "M.Body":
            grain[srcid == j] *= 0.25
        if name == "Brow":
            rgb[srcid == j] = [0.025, 0.017, 0.008]
        if "straw brim" in name:
            selected = srcid == j
            x, y, z = q[selected].T
            rho = np.hypot(x, y + 0.045)
            rgb[selected] *= (
                0.96 + 0.109 * np.cos(927 * rho + 0.75 * np.cos(158 * np.arctan2(x, y + 0.045)))
            )[:, None]
    contrast = 0.71 + 0.29 * np.maximum(0, (normal * high).sum(axis=1))
    rgb *= ((1 + np.clip(grain, -0.245, 0.24)) * contrast * (0.39 + 0.61 * ambient))[:, None]


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    cage.CUTS = {**CUTS, **cage.CUTS}
    cage.build(stage, "Civic")
    hand(stage)
    ranks(stage, "Civic", tailor=tailor)
    transfer(stage, "Civic", uniform=team, treatment=dyes)

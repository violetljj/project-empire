"""Fitted field meshes. Keep independent pieces independent, including both reins."""

import json
import sys
from pathlib import Path
import numpy as np
import xatlas
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree, ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from retopo import reduce, unit, panels

# Per connected island, in descending order of surface area.
CUTS = {
    "Iris": [245] * 2,
    "Brow": [125] * 2,
    "Chestnut": [480],
    "skull": [920],
    "brass nasal": [240, 162] + [54] * 8,
    "padded arming": [1100, 850],
    "arming cap": [260, 130],
    "gathered surcoat": [1700],
    "cloth of gold": [62] * 8,
    "cross pattée": [98] * 5,
    "overlapping lames": [298, 180, 180],
    "brass caulking": [118] * 3,
    "rerebrace": [410, 76, 76],
    "bunched sleeve": [500],
    "reinforcing ribs": [84] * 4,
    "fluted vambrace": [420],
    "leather backing": [178],
    "buckled bands": [75] * 4,
    "Undercoat": [620],
    "Parted tabard": [680, 680, 128, 128] + [54] * 6,
    "Breeches": [570, 73, 73],
    "Campaign boot": [446] + [60] * 5,
    "Leather shoe": [235, 254, 95, 102, 80, 70, 60, 60],
    "greave": [348, 100, 68, 90, 60, 46],
    "winged": [318, 102, 102],
    "gesso": [1120],
    "edge irons": [280, 280] + [75] * 41,
    "peened": [550, 260, 174, 140, 54, 54, 54],
    "hollow ground": [192],
    "Diamond gambeson": [1280, 1250, 940, 550, 320, 320] + [87] * 10,
    "Toggle": [56] * 14,
    "Three ply": [86] * 18,
    "Rolled sleeves": [950, 300, 170, 130],
    "Gaiters": [630, 170, 150] + [79] * 8,
    "mantle": [1280, 800, 440, 440, 250, 210] + [90] * 14,
    "bonnet": [1150, 540, 360, 210, 170, 120, 100],
    "Copper curls": [66] * 25,
    "hatchet": [505] + [48] * 15,
    "Forged": [301, 175, 175],
    "Hewing": [580, 228],
    "Elbow": [200, 66, 66],
    "Gauntlet": [64],
    "swallowtail": [540, 92, 92, 80],
    "ash shaft": [610, 36] + [56] * 7,
    "Sabatons": [334] + [74] * 7,
    "Cuisse": [179, 245, 68, 68],
    "double appliqué": [54] * 10,
    "Skirts": [492, 97, 74, 74, 60],
    "Panache": [39] * 35,
    "Greave": [245, 69, 69],
    "ocular": [305, 870, 580],
    "pivots": [160] * 3 + [88] * 7,
    "Eyes": [210, 210] + [76] * 18,
    "Anatomy": [7400],
    "Switch": [66] * 22,
    "Mane": [46] * 23,
    "Hooves": [249] * 4,
    "Saddle • skirt": [210, 52, 52],
    "Bridle": [288, 288, 220, 120, 120] + [55] * 22,
    "girth": [116, 80, 80],
    "tree": [400],
    "cantle": [120] * 4,
    "Stirrups": [108, 132, 16, 16, 55, 55, 39, 16],
    "sweat flap": [183, 69, 63, 63, 55],
    "Breast collar": [178, 70, 70] + [59] * 9,
    "Barding": [653, 653, 440, 108, 108] + [65] * 33,
}


def islands(p, f, count):
    graph = csr_matrix((np.ones(f.size, "B"), (f.ravel(), np.roll(f, 1, 1).ravel())), shape=(len(p),) * 2)
    bins = connected_components(graph, directed=False)[1][f[:, 0]]
    a, b, c = p[f].transpose(1, 0, 2)
    areas = np.bincount(bins, np.linalg.norm(np.cross(b - a, c - a), axis=1))
    for k in np.argsort(-areas)[:count]:
        if areas[k] < 0.00006:
            break
        yield np.flatnonzero(bins == k)


def build(folder, role):
    src = np.load(folder / (role + "Source.npz"))
    parts = json.loads((folder / (role + "Source.json")).read_text(encoding="utf8"))
    rows = []
    for i, (name, bone, mats) in enumerate(parts):
        budgets = next((v for k, v in CUTS.items() if k in name), panels(name, bone)[1])
        if name == "M.Body":
            budgets = [1350, 1350] if role == "Knight" else [5100, 1660, 1660]
        if "walnut beard" in name:
            # Close the spaces between individual curls below the lip.
            hair = src["p" + str(i)].reshape(-1, 20, 3)
            h = hair[hair[:, 0, 2] < 1.574].reshape(-1, 3)
            h = h[h[:, 1] < -0.098]
            hull = ConvexHull(h)
            faces = hull.simplices.copy()
            a, b, c = h[faces].transpose(1, 0, 2)
            back = (np.cross(b - a, c - a) * hull.equations[:, :3]).sum(1) < 0
            faces[back] = faces[back, ::-1]
            v, l = np.unique(faces, return_inverse=True)
            rows.append((*reduce(h[v], l.reshape(-1, 3), 550), i, 1, False))
        if not budgets:
            continue
        p, n, t, m = [src[k + str(i)] for k in "pntm"]
        if "ocular" in name:
            # The vent panels meet on a non-uniform grid. Weld coincident
            # points, retain every breathing port and decimate as a whole.
            visor = t[6688 + 672 + 2784 :]
            assert len(visor) == 24 * 240 + 48 * 96 and np.all(m[-len(visor) :] == 0)
            vs, local = np.unique(visor, return_inverse=True)
            _, first, index = np.unique(
                np.round(p[vs], 6), axis=0, return_index=True, return_inverse=True
            )
            face = index[local].reshape(-1, 3)
            rows.append((*reduce(p[vs[first]], face, 2280), i, 0, False))
            t = t[: -len(visor)]
        for target, ids in zip(budgets, islands(p, t, len(budgets)), strict=False):
            vi, local = np.unique(t[ids], return_inverse=True)
            material = int(np.bincount(m[ids]).argmax())
            if "cross pattée" in name and material != 0:
                continue
            xyz = p[vi]
            points, geom, faces = reduce(xyz, local.reshape(-1, 3), target)
            if not len(faces):
                continue
            # Preserve fitted shading and avoid inverted back-face normals.
            original = n[vi[cKDTree(xyz).query(points)[1]]]
            original[(geom * original).sum(1) < 0] *= -1
            normal = unit(0.61 * geom + 0.39 * original)
            normal[np.linalg.norm(normal, axis=1) < 0.8] = [0, 0, 1]
            ivory = any(k in mats[material][0].lower() for k in ("appliqué", "ivory"))
            if ivory:
                # The event horse has two mirrored skirts and two faces of
                # silk. A double-sided atelier surface hides inward winding.
                if name.startswith("Barding"):
                    outward = np.sign(points[:, 0].mean())
                elif "double appliqué" in name:
                    outward = 1 if ids.min() < len(t) // 2 else -1
                else:
                    outward = 0
                if outward * normal[:, 0].mean() < 0:
                    normal = -normal
                    faces = faces[:, ::-1]
                points = points + 0.003 * normal
            # Thin sheets need an inside surface: wind turns the loose silk
            # over, while the seams between pavise boards expose the hide.
            lined = "swallowtail" in name or name.startswith("Escutcheon • vaulted enamel")
            if lined and material == 0:
                rows.append((points - normal * 0.0018, -normal, faces[:, ::-1], i, material, ivory))
            if name == "Escutcheon • gesso on linen":
                # The kite's nine rear staves open up independently as LOD
                # edges collapse. Put a continuous wooden skin behind them.
                wood = next(
                    (j, k)
                    for j, (part, _, colors) in enumerate(parts)
                    if part.startswith("Escutcheon • edge irons")
                    for k, color in enumerate(colors)
                    if color[0].endswith("Linden")
                )
                rows.append((points - normal * 0.006, -normal, faces[:, ::-1], *wood, False))
            rows.append((points, normal, faces, i, material, ivory))
    sizes = np.array([len(r[0]) for r in rows])
    p = np.vstack([r[0] for r in rows]).astype("f")
    n = np.vstack([r[1] for r in rows]).astype("f")
    f = np.vstack(
        [r[2] + offset for r, offset in zip(rows, np.cumsum(sizes) - sizes, strict=True)]
    ).astype("i")
    obj, mat, fixed = [np.repeat([r[j] for r in rows], sizes) for j in (3, 4, 5)]
    groups = np.array([s[0] for s in parts])[obj]
    proxy = p.copy()
    proxy[groups == "M.Body"] *= 1.46
    proxy[np.isin(groups, ["Iris", "Brow"])] *= 2.75
    print(role, len(p), len(f), flush=True)
    atlas = xatlas.Atlas()
    atlas.add_mesh(proxy, f)
    pack = xatlas.PackOptions()
    pack.resolution = 2048
    pack.padding = 4
    chart = xatlas.ChartOptions()
    chart.max_iterations = 1
    atlas.generate(chart_options=chart, pack_options=pack)
    v, t, uv = atlas[0]
    print("atlas", len(v), atlas.width, atlas.height, flush=True)
    assert np.array_equal(v[t], f) and len(v) <= 65535
    np.savez(
        folder / (role + ".npz"),
        p=p[v],
        n=n[v],
        f=t.astype("i"),
        groups=groups[v],
        uv=uv,
        obj=obj[v],
        mat=mat[v],
        fixed=fixed[v],
    )


if __name__ == "__main__":
    for role in sys.argv[2:]:
        build(Path(sys.argv[1]), role)

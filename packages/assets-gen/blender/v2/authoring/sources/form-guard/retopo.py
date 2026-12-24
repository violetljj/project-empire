"""Build the motion cage from component budgets; keep silhouettes, project the rest."""

import json
import sys
from pathlib import Path

import fast_simplification as fs
import numpy as np
import xatlas
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def split(t, p):
    g = csr_matrix((np.ones(t.size, "B"), (t.ravel(), np.roll(t, 1, 1).ravel())), shape=(len(p),) * 2)
    _, ids = connected_components(g, directed=False)
    a, b, c = p[t].transpose(1, 0, 2)
    bins = ids[t[:, 0]]
    areas = np.bincount(bins, np.linalg.norm(np.cross(b - a, c - a), axis=1))
    for k in np.argsort(-areas)[:30]:
        if areas[k] < 0.00012:
            break
        yield np.flatnonzero(bins == k)


def panels(name, bone):
    if name.endswith(".Body"):
        return "body", [930, 270, 270]
    if name == "Iris":
        return "head", [50, 50]
    if name == "Brow":
        return "head", [24, 24]
    if name.startswith("Chestnut"):
        return "head", ([375, 210] if name.endswith("cap") else [])
    if "lames" in name:
        return "pauldron_" + bone[-1], [184, 82, 70]
    if "Parted tabard" in name:
        return "skirt", [267, 267]
    if "Undercoat" in name:
        return "skirt", [140]
    if "quiver" in name:
        return "pack", [118]
    if "cross and mantle" in name:
        return "mantle", [410, 312, 120]
    if "diamond gambeson" in name:
        return "spine_03", [317, 317, 155, 90]
    if "Longbow" in name:
        return "prop_l", [260]
    if "swallowtail" in name:
        return "flag", [164]
    if "ash & ferrules" in name:
        return "prop_r", [88]
    if "hollow ground" in name:
        return "prop_r", [64]
    for key, limits in {
        "gathered surcoat": [514],
        "bunched sleeve": [165],
        "fluted vambrace": [142],
        "leather backing": [90],
        "kettle hat": [336, 122],
        "padded arming hood": [268, 252],
        "gambeson": [194],
        "boot": [206, 73, 42],
        "shoe": [132, 78, 44],
        "Garrison belt": [126, 30],
        "Purse": [95, 46, 30],
        "Field pouch": [102, 46, 30],
        "Breeches": [200],
        "gathered ochre": [202, 71],
        "grained bracer": [138, 45, 45],
    }.items():
        if key in name:
            return bone, limits
    return None, []


def patch(p, n, width, columns, rows):
    # Downsample the original regular cut, keeping boundary coordinates
    # exactly identical on both sides of the appliqué seams.
    grid = np.arange(len(p)).reshape(-1, width)
    ids = grid[
        np.ix_(
            np.rint(np.linspace(0, len(grid) - 1, rows)).astype(int),
            np.rint(np.linspace(0, width - 1, columns)).astype(int),
        )
    ].ravel()
    xy = p[ids]
    i = np.arange(rows * columns).reshape(rows, columns)[:-1, :-1].ravel()
    f = np.stack((i, i + 1, i + columns + 1, i, i + columns + 1, i + columns), axis=1).reshape(-1, 3)
    a, b, c = xy[f].transpose(1, 0, 2)
    if np.sum(np.cross(b - a, c - a) * n[ids[f]].mean(axis=1)) < 0:
        f = f[:, [0, 2, 1]]
    return xy, n[ids], f


def reduce(p, n, f, target):
    if len(f) > target:
        p, f = fs.simplify(p.astype("d") * 100, f.astype("i"), target_count=target, agg=6.5)
        p = p * 0.01
    a, b, c = p[f].transpose(1, 0, 2)
    norm = np.cross(b - a, c - a)
    f = f[np.linalg.norm(norm, axis=1) > 1e-10].copy()
    norm = np.zeros_like(p)
    a, b, c = p[f].transpose(1, 0, 2)
    cross = unit(np.cross(b - a, c - a))
    for k in range(3):
        np.add.at(norm, f[:, k], cross)
    return p, unit(norm), f


def tube(a, b, r, num, sides=5):
    d = unit(np.array([b - a]))[0]
    e = unit(np.array([np.cross(d, np.eye(3)[np.argmin(abs(d))])]))[0]
    angles = np.arange(sides) * np.pi * 2 / sides
    n = e * np.cos(angles[:, None]) + np.cross(d, e) * np.sin(angles[:, None])
    p = np.linspace(a, b, num + 1)[:, None, :] + n * r
    i = np.arange(num * sides).reshape(-1, sides)
    j = np.roll(i, -1, axis=1)
    f = np.stack([i, j, j + sides, i, j + sides, i + sides], axis=-1).reshape(-1, 3)
    return p.reshape(-1, 3), np.tile(n, (num + 1, 1)), f


def build(folder, role):
    path = folder / (role + "Source")
    src = np.load(path.with_suffix(".npz"))
    parts = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    rows = []

    def add(mesh, bone, obj, mat=0):
        p, n, f = mesh
        if len(f):
            rows.append((p, n, f, bone, obj, mat))

    for i, (name, bone, mats) in enumerate(parts):
        group, budgets = panels(name, bone)
        applique = "Chest | cross pattée" in name or "cross and mantle" in name or "quiver" in name
        if not budgets and not applique:
            continue
        p, n, t, m = [src[k + str(i)] for k in "pntm"]
        if applique:
            ivory = next(k for k, m in enumerate(mats) if "ivory" in m[0] or "appliqué" in m[0])
            surface = t[m == ivory]
            for ids in split(surface, p):
                vi, _fi = np.unique(surface[ids], return_inverse=True)
                pos = p[vi]
                front = "Chest" in name
                w = 13 if front else 7
                direction = pos.mean(0) - np.array([0.0, -0.033, 1.26])
                direction[2] = 0.48 * np.linalg.norm(direction[:2]) if "mantle" in name else 0
                if "quiver" in name:
                    direction = np.array([0.0, 1.0, 0.0])
                if front:
                    direction = np.array([0.0, np.sign(direction[1]), 0.0])
                direction /= np.linalg.norm(direction)
                xyz2, n2, f = patch(pos, n[vi], w, 3, 3 if len(vi) == w * w else 5)
                if np.mean(n2 @ direction) < 0:
                    n2 = -n2
                    f = f[:, [0, 2, 1]]
                add((xyz2 + (0.007 if front else 0.006) * direction, n2, f), group or "spine_03", i, ivory)
        if not budgets:
            continue
        if "ash & ferrules" in name:
            c = p.mean(0)
            z = np.array([0.0, 0.0, 1.0])
            o = c - c[2] * z
            add(tube(o, o + z * 2.098, 0.0188, 10, 9), "prop_r", i, 0)
            continue
        for k, (target, ids) in enumerate(zip(budgets, split(t, p), strict=False)):
            vs, local = np.unique(t[ids], return_inverse=True)
            xyz = p[vs]
            g = group
            if g == "body":
                if abs(xyz[:, 0].mean()) < 0.14:
                    g = "head"
                else:
                    g = "hand_l" if xyz[:, 0].mean() > 0 else "hand_r"
            if g not in ("head", "flag"):
                target = int(target * 0.83)
            if "overlapping lames" in name:
                xyz2, n2, f = patch(xyz, n[vs], 73, 15, 6 if k == 0 else 3)
            else:
                xyz2, n2, f = reduce(xyz, n[vs], local.reshape(-1, 3), target)
            nearest = cKDTree(xyz).query(xyz2)[1]
            smooth = n[vs[nearest]]
            flip = (smooth * n2).sum(axis=1) < 0
            smooth[flip] *= -1
            normals = unit(0.55 * n2 + 0.45 * smooth)
            if "Parted tabard" in name:
                # Give the hem its original gold binding, independent of team tint.
                xyz2, n2, f = patch(xyz, n[vs], 89, 21, 7)
                normals = n2
                a = np.arange(21)
                bottom = xyz2[a].copy()
                edge = bottom.copy()
                edge[:, 2] += 0.015
                strip = np.vstack((bottom, edge)) + np.tile(normals[a], (2, 1)) * 0.0026
                i0 = a[:-1]
                triangles = np.stack((i0, i0 + 1, i0 + 22, i0, i0 + 22, i0 + 21), axis=1).reshape(-1, 3)
                if np.sum(np.cross(strip[1] - strip[0], strip[21] - strip[0]) * normals[0]) < 0:
                    triangles = triangles[:, [0, 2, 1]]
                add((strip, np.tile(normals[a], (2, 1)), triangles), "skirt", i, 1)
            if "Purse" in name or "Field pouch" in name:
                xyz2[:, 1] -= 0.012
                xyz2[:, 0] *= 1.06
            if "Undercoat" in name:
                xyz2[:, 0] *= 0.966
                xyz2[:, 1] = -0.033 + (xyz2[:, 1] + 0.033) * 0.945
            if "Chestnut" in name:
                xyz2 = xyz2 + normals * 0.005
            if "padded arming" in name:
                xyz2 = xyz2 + normals * 0.004
            add((xyz2, normals, f), g, i, int(np.bincount(m[ids]).argmax()))
        if "cross and mantle" in name:
            center = np.array([0.0, -0.182, 1.332])
            axis = np.array([0.0, -1.0, 0.0])
            circle = np.arange(16) * np.pi / 8
            radial = np.stack((np.cos(circle), np.zeros(16), np.sin(circle)), axis=1)
            point = np.vstack(
                [
                    center + axis * h + radial * r
                    for h, r in [(-0.021, 0.024), (0.009, 0.025), (0.018, 0.012), (0.019, 0.0005)]
                ]
            )
            ring = np.arange(48).reshape(3, 16)
            j = np.roll(ring, -1, axis=1)
            faces = np.stack([ring, j, j + 16, ring, j + 16, ring + 16], axis=-1).reshape(-1, 3)
            add((point, unit(point - center), faces), "mantle", i, 3)
        if "quiver" in name:
            # Keep every shaft and reconstruct feather silhouettes with crossed vanes.
            for ids in split(t[m == 7], p):
                pts = p[np.unique(t[m == 7][ids])]
                if np.ptp(pts[:, 2]) < 0.2:
                    continue
                direction = np.linalg.svd(pts - pts.mean(0), full_matrices=False)[2][0]
                if direction[2] < 0:
                    direction = -direction
                z = pts @ direction
                a = pts.mean(0) + direction * (z.min() - z.mean())
                b = a + direction * np.ptp(z)
                add(tube(a, b, 0.0048, 1, 5), "pack", i, 7)
                add(tube(b - 0.105 * direction, b - 0.013 * direction, 0.009, 1, 5), "pack", i, 9)
        if "Longbow" in name:
            pts = p[np.unique(t[m == next(j for j, a in enumerate(mats) if "flax" in a[0])])]
            center = pts.mean(0)
            center[2] = 1.04
            a, b = center.copy(), center.copy()
            a[2], b[2] = pts[:, 2].min(), pts[:, 2].max()
            for x, y in [(a, center), (center, b)]:
                add(tube(x, y, 0.0021, 6, 4), "string", -1, 0)
            add(tube(np.zeros(3), np.array([0, -0.78, 0]), 0.0052, 2, 5), "arrow", -1, 1)
            add(tube(np.array([0, -0.02, 0]), np.array([0, -0.126, 0]), 0.011, 1, 6), "arrow", -1, 2)
    sizes = np.array([len(r[0]) for r in rows])
    p = np.vstack([r[0] for r in rows]).astype("f")
    n = np.vstack([r[1] for r in rows]).astype("f")
    f = np.vstack([r[2] + offset for r, offset in zip(rows, np.cumsum(sizes) - sizes, strict=True)]).astype(
        "i"
    )
    idx = np.repeat(np.arange(len(rows)), sizes)
    groups = np.array([r[3] for r in rows])[idx]
    obj = np.array([r[4] for r in rows])[idx]
    mat = np.array([r[5] for r in rows])[idx]
    print(role, len(p), len(f), set(groups), flush=True)
    # UV seams share bone labels and bind normals. Give the face extra texel density.
    proxy = p.copy()
    proxy[groups == "head"] *= 1.33
    atlas = xatlas.Atlas()
    atlas.add_mesh(proxy, f)
    pack = xatlas.PackOptions()
    pack.resolution = 1408
    pack.padding = 5
    chart = xatlas.ChartOptions()
    chart.max_iterations = 1
    atlas.generate(chart_options=chart, pack_options=pack)
    v, t, uv = atlas[0]
    assert np.array_equal(v[t], f)
    print("atlas", len(v), atlas.width, atlas.height, flush=True)
    np.savez(
        folder / (role + ".npz"),
        p=p[v],
        n=n[v],
        f=t.astype("i"),
        groups=groups[v],
        uv=uv,
        obj=obj[v],
        mat=mat[v],
    )


if __name__ == "__main__":
    for role in ["Spear", "Archer"]:
        build(Path(sys.argv[1]), role)

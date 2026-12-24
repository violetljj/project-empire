"""Transfer detailed V2 surfaces onto the field cage with local high-to-low ray casts."""

import json
import sys
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from PIL import Image
from scipy.ndimage import distance_transform_edt

from finish import finish
from retopo import unit


def dot(a, b):
    return (a * b).sum(1, keepdims=True)


def frame(p, n, t, uv):
    i, j, k = t.T
    x, y = p[j] - p[i], p[k] - p[i]
    u, v = (uv[j] - uv[i]).T
    s, w = (uv[k] - uv[i]).T
    sign = np.sign(u * w - v * s)[:, None]
    a, b = np.zeros_like(p), np.zeros_like(p)
    for ids in t.T:
        np.add.at(a, ids, unit(x * w[:, None] - y * v[:, None]) * sign)
        np.add.at(b, ids, unit(y * u[:, None] - x * s[:, None]) * sign)
    a = a - dot(a, n) * n
    small = np.linalg.norm(a, axis=1) < 1e-6
    a[small] = np.cross(n[small], np.eye(3)[np.abs(n[small]).argmin(1)])
    a = unit(a)
    return np.column_stack((a, np.where(dot(np.cross(n, a), b) > 0, 1.0, -1.0))).astype(
        "f"
    )


def pixels(uv, t, size):
    coords = uv[t] * size - 0.5
    lo = np.maximum(0, np.ceil(coords.min(axis=1)).astype(int))
    hi = np.minimum(size - 1, np.floor(coords.max(axis=1)).astype(int))
    out = []
    for i, ((x0, y0), (x1, y1), (a, b, c)) in enumerate(
        zip(lo, hi, coords, strict=True)
    ):
        if x0 > x1 or y0 > y1:
            continue
        x, y = np.meshgrid(np.arange(x0, x1 + 1) - a[0], np.arange(y0, y1 + 1) - a[1])
        u, v = b - a
        s, w = c - a
        det = u * w - v * s
        if abs(det) < 1e-6:
            continue
        j = (x * w - y * s) / det
        k = (y * u - x * v) / det
        yy, xx = np.nonzero((j >= 0) & (k >= 0) & (j + k <= 1))
        if len(yy):
            out.append(
                np.stack(
                    (xx + x0, yy + y0, np.full_like(xx, i), j[yy, xx], k[yy, xx]),
                    axis=1,
                )
            )
    x, y, face, j, k = np.vstack(out).T
    return (
        x.astype(int),
        y.astype(int),
        face.astype(int),
        np.stack((1 - j - k, j, k), axis=1).astype("f"),
    )


def families(name):
    if name.startswith("Chest |"):
        return "tabard"
    if "kettle" in name or "latten" in name or "rivets" in name or "sagittal" in name:
        return "helmet"
    if "mail" in name or "arming" in name:
        return "mail"
    if "lames" in name or "caulking" in name:
        return "plates"
    if "Upper arm" in name:
        return "sleeves"
    if "Head | cropped" in name or ".Body" in name:
        return "person"
    if "Forearm" in name and "sleeve" not in name:
        return "bracer"
    if "Chestnut" in name:
        return "hair"
    if "swallowtail" in name or "Spear • cross" in name:
        return "flag"
    if "Undercoat" in name or " links" in name:
        return "liner"
    return name


class Surface:
    def __init__(self, files, src, keys):
        self.scene = EmbreeScene()
        self.geo = []
        self.parts = []
        for i in keys:
            name, _bone, mats = files[i]
            xyz, n, t, mat = [src[k + str(i)] for k in "pntm"]
            self.geo.append(TriangleMesh(self.scene, xyz, t))
            palette = np.array([r[1:] for r in mats], dtype="f")
            self.parts.append((name, n, t, mat, palette))
        self.skin = src["skin"]

    def project(self, p, n, distance, default):
        hit = self.scene.run(
            np.ascontiguousarray(p + n * distance, "f"),
            np.ascontiguousarray(-n, "f"),
            output=1,
        )
        exists = (hit["primID"] >= 0) & (hit["tfar"] < distance * 2.2)
        paint = default.copy()
        normal = n.copy()
        for g, (name, ns, t, mat, colors) in enumerate(self.parts):
            ix = np.flatnonzero(exists & (hit["geomID"] == g))
            if not len(ix):
                continue
            face = hit["primID"][ix]
            tri = t[face]
            u, v = hit["u"][ix], hit["v"][ix]
            weights = np.stack((1 - u - v, u, v), axis=1)
            m = mat[face]
            paint[ix] = colors[m]
            if name.endswith(".Body"):
                skin = m == 0
                paint[ix[skin], :3] = (
                    self.skin[tri[skin]] * weights[skin, :, None]
                ).sum(axis=1)
            q = unit((ns[tri] * weights[:, :, None]).sum(axis=1))
            q[dot(n[ix], q).ravel() < 0] *= -1
            normal[ix] = q
        return paint, normal


def contact(p, n, t, arrow):
    scene = EmbreeScene()
    geo = TriangleMesh(scene, p, t[~arrow[t[:, 0]]])
    rng = np.random.default_rng(52)
    occ = np.zeros(len(p))
    for _ in range(48):
        d = unit(n + unit(rng.normal(size=p.shape)))
        dist = scene.run(
            np.ascontiguousarray(p + n * 0.004, "f"),
            np.ascontiguousarray(d, "f"),
            query="DISTANCE",
        )
        occ += np.maximum(0, 1 - dist / 0.22)
    assert geo is not None
    occ[arrow] = 0
    return np.maximum(0.42, 1 - 0.94 * occ / 48)


def transfer(folder, role, size=2048, *, uniform=None, treatment=finish):
    path = folder / (role + "Source")
    src = np.load(path.with_suffix(".npz"))
    files = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    low = np.load(folder / (role + ".npz"))
    p, n, t, uv, obj, mat, groups = [
        low[k] for k in ("p", "n", "f", "uv", "obj", "mat", "groups")
    ]
    tan = frame(p, n, t, uv)
    bitan = np.cross(n, tan[:, :3]) * tan[:, 3:]
    ao = contact(p, n, t, groups == "arrow")
    x, y, face, weights = pixels(uv, t, size)
    ids = t[face]

    def sample(v):
        return (v[ids] * weights[:, :, None]).sum(axis=1)

    q = sample(p)
    normal = unit(sample(n))
    high = normal.copy()
    paint = np.empty((len(p), 5), "f")
    team = np.zeros(len(p), bool)
    applique = team.copy()
    buckets = {}
    for i, (name, bone, mats) in enumerate(files):
        ix = obj == i
        paint[ix] = np.array([r[1:] for r in mats])[mat[ix]]
        if any(
            key in name
            for key in ("Parted tabard", "gathered surcoat", "cross and mantle")
        ):
            team[ix & (mat == 0)] = True
        if uniform is not None:
            team[ix] = uniform(name, mats, mat[ix])
        for j, a in enumerate(mats):
            if "appliqué" in a[0] or "ivory" in a[0]:
                applique[ix & (mat == j)] = True
        buckets.setdefault(families(name), []).append(i)
    paint[obj == -2] = [0.022, 0.014, 0.013, 0.83, 0.0]  # dark cloth lining
    paint[obj == -1] = np.array(
        [
            [0.045, 0.022, 0.009, 0.53, 0],
            [0.34, 0.18, 0.065, 0.5, 0],
            [0.92, 0.83, 0.6, 0.6, 0],
        ]
    )[mat[obj == -1]]
    fixed = low["fixed"][ids[:, 0]]
    paint = paint[ids[:, 0]]
    raw = paint[fixed].copy()
    srcid = obj[ids[:, 0]]
    for family, keys in buckets.items():
        ix = np.flatnonzero(np.isin(srcid, keys))
        if not len(ix):
            continue
        distance = {
            "Iris": 0.003,
            "Brow": 0.002,
            "mail": 0.014,
            "person": 0.008,
            "hair": 0.022,
            "plates": 0.009,
            "liner": 0.009,
            "bracer": 0.014,
            "helmet": 0.011,
            "flag": 0.004,
        }.get(family, 0.016)
        source = Surface(files, src, keys)
        paint[ix], high[ix] = source.project(q[ix], normal[ix], distance, paint[ix])
    paint[fixed] = raw
    high[fixed] = normal[fixed]
    rgb = paint[:, :3]
    tint = team[ids[:, 0]]

    ambient = sample(ao[:, None]).ravel()
    treatment(
        files, srcid, paint, q, normal, high, tint, applique[ids[:, 0]], ambient, role
    )
    rgb = np.clip(rgb, 0, 1)
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    tx = unit(sample(tan[:, :3]))
    ty = unit(sample(bitan))
    bump = unit(np.hstack((dot(high, tx), dot(high, ty), dot(high, normal) + 0.31)))
    orm = np.column_stack(
        (ambient, np.clip(paint[:, 3], 0.32, 0.92), np.clip(paint[:, 4], 0, 0.85))
    )
    holes = np.ones((size, size), bool)
    holes[y, x] = False
    near = distance_transform_edt(holes, return_distances=False, return_indices=True)
    for label, a in [("color", rgb), ("normal", 0.5 + 0.5 * bump), ("surface", orm)]:
        image = np.zeros((size, size, 3), "B")
        image[y, x] = np.rint(np.clip(a, 0, 1) * 255).astype("B")
        mask = holes & (
            (near[0] - np.arange(size)[:, None]) ** 2 + (near[1] - np.arange(size)) ** 2
            < 100
        )
        image[mask] = image[near[0, mask], near[1, mask]]
        Image.fromarray(image).save(
            folder / (role + "-" + label + ".png"), compress_level=3
        )
    assert not np.ptp(team[t].astype("i"), axis=1).any()
    np.savez(folder / (role + "Map.npz"), tan=tan, team=team)
    print(role, len(x), len(p), len(t), flush=True)


if __name__ == "__main__":
    for role in ["Spear", "Archer"]:
        transfer(Path(sys.argv[1]), role)

"""Surface atelier. Work in mm. Evaluate the sculpt at full resolution before
sampling the game cage; retain the same seams, grain direction and object IDs."""

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from numpy import sin, cos, pi, exp
from layout import stage as root

base = root / "orchard"
base.mkdir(parents=True, exist_ok=True)


def unit(v):
    return v / np.maximum(1.0e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def ease(v):
    x = np.clip(v, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def gauss(x, s):
    return exp(-((x / s) ** 2))


def triangles(h, w, periodic, reverse=False):
    z = np.arange(h * w, dtype="i").reshape(h, w)[:-1]
    b = np.roll(z, -1, 1)
    f = np.stack([z, b, b + w, z, b + w, z + w], -1)
    if not periodic:
        f = f[:, :-1]
    f = f.reshape(-1, 3)
    return f[:, ::-1] if reverse else f


def normals(p, f):
    n = np.zeros_like(p)
    a, b, c = p[f].transpose(1, 0, 2)
    fn = unit(np.cross(b - a, c - a))
    for k in f.T:
        np.add.at(n, k, fn)
    n = unit(n)
    n[np.linalg.norm(n, axis=1) < 0.1] = [0, 0, 1]
    return n


class Sculpt:
    def __init__(self):
        self.high = []
        self.game = []

    def piece(self, high, i, m, p, f, n=None):
        p = np.asarray(p, "f").reshape(-1, 3)
        f = np.asarray(f, "i").reshape(-1, 3)
        n = normals(p, f) if n is None else np.asarray(n, "f").reshape(-1, 3)
        (self.high if high else self.game).append((i, m, p, f, n))

    def patch(self, i, m, P, periodic=False, reverse=False):
        P = np.asarray(P, float)
        h, w, _ = P.shape
        fine = m in ("straw", "apron", "indigo", "breeches", "linen", "olive", "pocket", "cuff")
        # Spline-limit shell. Rings around limbs remain periodic; open patches like
        # the two apron panels end exactly on their piped side seams.
        R = 16 if fine else 8
        C = 16 if fine else 8
        if h < 3:
            R = 4
        a = np.arange(R * (h - 1) + 1) / R
        q = np.arange(C * (w - 1) + 1) / C
        if periodic:
            q = np.arange(C * w) / C
            P = np.concatenate((P, P[:, :1]), axis=1)
        A = CubicSpline(np.arange(P.shape[1]), P, axis=1, bc_type="periodic" if periodic else "natural")(q)
        grid = CubicSpline(np.arange(h), A, axis=0, bc_type="natural")(a)
        s, t = np.meshgrid(q / w, a / (h - 1))
        z = grid[:, :, 2]
        x = grid[:, :, 0]
        y = grid[:, :, 1]
        theta = 2 * pi * s

        def dirs(v):
            tangent = (np.roll(v, -1, 1) - np.roll(v, 1, 1)) if periodic else np.gradient(v, axis=1)
            return unit(np.cross(tangent, np.gradient(v, axis=0))) * (-1 if reverse else 1)

        normal = dirs(grid)
        d = np.zeros_like(z)
        if m == "straw":
            # natural raffia spiral and crossing weft follow the crown into the brim
            path = np.cumsum(np.linalg.norm(np.gradient(grid, axis=0), axis=-1), axis=0)
            warp = path * 1.21 + theta
            d += 0.50 * sin(warp) + 0.30 * sin(96 * theta + 0.38 * sin(warp)) * cos(0.52 * warp)
            d += 0.21 * sin(path * 3.6 + 0.35 * cos(81 * theta))
        if m == "braid":
            d += 0.85 * cos(theta * 112 - 2 * pi * t)
        if m in ("linen", "cuff", "breeches", "olive"):
            # tension ridges crossing compression at an elbow, knee or below the waist
            bias = 1 if x.mean() > 0 else -1
            if i in (163, 170):
                fold = z + 19 * sin(theta * 2 + 0.035 * z) + bias * 22 * cos(theta)
                d += (4.2 * sin(fold * 0.102) + 1.25 * sin(0.213 * fold + 0.64)) * gauss(z - 1194, 105)
                d += 2.9 * sin(11 * theta + z * 0.016) * gauss(z - 1263, 143)
            if m == "breeches":
                fold = z + 0.31 * bias * (x - x.mean()) + 11 * cos(theta * 3 + 0.043 * z)
                d += 4.8 * sin(fold * 0.109) * gauss(z - 460, 108) + 3 * sin(9 * theta + 0.009 * z) * gauss(
                    z - 676, 160
                )
            if i in (61, 80):
                d += 3.82 * sin(13 * theta - z * 0.015) * gauss(z - 939, 320)
                d += 4.7 * cos(0.088 * z + 0.021 * x + sin(4 * theta)) * gauss(z - 1100, 60)
            d += 0.17 * sin(55 * theta + 0.006 * z) * cos(z * 1.7)
        if m in ("apron", "pocket"):
            # grain compressed by the sash and stretched from the two bronze studs
            u = 2 * s * w / (w - 1) - 1
            d += 0.48 * sin(x * 0.58 + y * 0.61) * cos(z * 0.72) + 0.21 * sin(z * 0.91 + x * 0.59)
            if m == "apron":
                d += 5.1 * cos(u * 7.6 + 0.011 * z) * gauss(z - 794, 236)
                d += (6.2 * sin(0.054 * (z - 0.20 * x) + 1.04 * cos(u * 4)) + 3 * sin(u * 13 + 0.009 * z)) * gauss(
                    z - 1106, 114
                )
            edge = np.minimum((1 - abs(u)) * 140, np.minimum(t, 1 - t) * (z.max() - z.min()))
            d += 1.28 * gauss(edge - 4, 1.65) - 0.95 * gauss(edge - 9, 1.5)
        if m == "indigo":
            wv = 0.21 * z + sin(theta * 3) + x * 0.025
            d += 2.9 * sin(wv) + 1.5 * sin(0.5 * wv + 0.021 * x)
        if m in ("boot", "welt", "leather"):
            d += 1.35 * sin(z * 0.123 + 0.013 * x + 1.7 * cos(3 * theta)) + 0.25 * sin(z * 0.7 + theta * 12)
        grid += normal * d[:, :, None]
        if i in (239, 299, 247, 307):
            grid[:, :, 2] = np.maximum(0.0, grid[:, :, 2])
        self.piece(True, i, m, grid, triangles(*grid.shape[:2], periodic, reverse), dirs(grid))
        # Low-pass *before* decimation, preserving the broad sculpt without aliasing
        # the weave onto the silhouette. Sample high-res normals separately.
        low = gaussian_filter1d(grid, C * 0.19, axis=1, mode="wrap" if periodic else "nearest")
        low = gaussian_filter1d(low, R * 0.19, axis=0, mode="nearest")
        keep = low[::R, ::C].copy()
        if m == "sole":
            keep[:, :, 2] = np.where(keep[:, :, 2] < 2, 0, keep[:, :, 2])
        norm = dirs(low)[::R, ::C].copy()
        face = triangles(h, w, periodic, reverse)
        approx = normals(keep.reshape(-1, 3), face)
        norm = unit(0.69 * norm.reshape(-1, 3) + 0.31 * approx)
        self.piece(False, i, m, keep, face, norm)

    def save(self):
        for high in (True, False):
            meshes = self.high if high else self.game
            start = 0
            P = []
            N = []
            O = []
            M = []
            F = []
            pieces = []
            for i, m, p, f, n in meshes:
                P.append(p)
                N.append(n)
                F.append(f + start)
                start += len(p)
                pieces.append([int(i), m, len(p), len(f)])
                if not high:
                    M.extend([m] * len(p))
                    O.extend([i] * len(p))
            p = np.concatenate(P) / 1000
            data = dict(p=p.astype("f"), n=np.concatenate(N).astype("f"), f=np.concatenate(F))
            if high:
                import json

                (base / "parts.json").write_text(json.dumps(pieces))
                np.savez(base / "sculpt.npz", **data)
            else:
                np.savez(base / "man.npz", **data, obj=np.asarray(O, "i"), m=np.array(M), sw=p[np.array(O) == 0])
            print("sculpt" if high else "field", len(p), len(data["f"]), flush=True)

"""Chamfered profile tools for hand gear. Pattern space: mm, up Y, forward Z."""

from math import tau

import numpy as np

X, Y, Z = np.eye(3)


def V(*x):
    return np.array(x, float)


ASH, HIDE, ROPE, LACQUER, IRON, SILVER, GOLD, BRONZE = range(8)
CLOTH, LINEN, TEAM, BLUE, GLASS, OBSIDIAN, JADE, SOOT = range(8, 16)


def unit(x):
    x = np.asarray(x)
    return x / np.maximum(1e-9, np.linalg.norm(x, axis=-1, keepdims=True))


def frame(axis, right=None):
    z = unit(axis)
    if right is None:
        right = Z if abs(z[0]) > 0.84 else X
    y = unit(np.cross(z, right))
    return np.cross(y, z), y, z


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def cap(v):
    """Ear clipping for recurved edges and other non-convex profiles."""
    ids = list(range(len(v)))
    while len(ids) > 2:
        for i, b in enumerate(ids):
            a, c = ids[i - 1], ids[(i + 1) % len(ids)]
            r, s, t = v[a], v[b], v[c]
            if cross2(s - r, t - r) <= 1e-6:
                continue
            rest = v[[j for j in ids if j not in (a, b, c)]]
            if np.any((cross2(s - r, rest - r) >= 0) & (cross2(t - s, rest - s) >= 0) & (cross2(r - t, rest - t) >= 0)):
                continue
            yield a, b, c
            ids.remove(b)
            break
        else:
            raise ValueError("Twisted plate", v)


def grid(rows, cols):
    a = np.arange(cols * rows).reshape(rows, cols)[:-1, :-1].ravel()
    b, c, d = a + 1, a + cols + 1, a + cols
    return np.r_[np.stack((a, b, c), 1), np.stack((a, c, d), 1)]


def phase(n):
    return np.linspace(0, tau, n + 1)[:, None]


class Workbench:
    def __init__(self, pattern):
        self.pat = pattern
        self.drop = np.zeros(len(pattern.p), bool)
        self.parts = []
        self.joints = {}

    def pin(self, name, link, group):
        self.joints[name] = (link, self.pat.index[group])
        self.joint = name

    def part(self, p, f, mat, detail, uv=None, n=None):
        p = np.asarray(p).reshape(-1, 3)
        if n is None:
            a, b, c = p[f].transpose(1, 0, 2)
            normals = np.cross(b - a, c - a)
            n = np.zeros_like(p)
            for k in range(3):
                np.add.at(n, f[:, k], normals)
        n = unit(n.reshape(-1, 3))
        if uv is None:
            u, v = np.argsort(np.ptp(p, 0))[-2:]
            uv = p[:, [u, v]]
            uv = (uv - uv.min(0)) / np.maximum(1, np.ptp(uv, 0))
        uv = (np.asarray(uv).reshape(-1, 2) * 228 + 14 + V(2048 + 256 * (mat % 2), 256 * (mat // 2))) / V(2560, 2048)
        assert np.linalg.norm(n, axis=1).min() > 0.99, self.joint
        self.parts.append((self.joint, p, n, uv, mat == TEAM, f, detail))

    def rod(self, a, b, r, mat, detail=3, steps=10):
        axis = np.asarray(b) - a
        h = np.linalg.norm(axis)
        r0, r1 = (r, r) if np.isscalar(r) else r
        bevel = min(r0 * 0.22, r1 * 0.22, h * 0.2)
        self.lathe(a, axis, [(0, r0 - bevel), (bevel, r0), (h - bevel, r1), (h, r1 - bevel)], mat, detail, steps)

    def lathe(self, pos, axis, profile, mat, detail=3, steps=16, oval=1, right=None):
        x, y, z = frame(axis, right)
        t = phase(steps)
        w = np.cos(t) * x + np.sin(t) * y * oval
        radial = unit(np.cos(t) * x + np.sin(t) * y / oval)
        p = np.array([pos + z * h + r * w for h, r in profile])
        g = np.gradient(np.array(profile, float), axis=0)
        n = np.array([dh * radial - dr * z for dh, dr in g])
        uv = np.stack(np.meshgrid(np.linspace(0, 1, steps + 1), np.linspace(0, 1, len(p))), axis=2)
        self.part(p, grid(len(p), steps + 1), mat, detail, uv, n)
        for k, side in [(0, -1), (-1, 1)]:
            a = np.arange(steps)
            f = np.stack((a, (a + 1) % steps, a * 0 + steps), 1)[:, ::side]
            self.part(
                np.vstack((p[k, :steps], pos + z * profile[k][0])),
                f,
                mat,
                detail,
                np.vstack((np.c_[np.cos(t[:-1]), np.sin(t[:-1])] * 0.5 + 0.5, [0.5, 0.5])),
                np.tile(side * z, (steps + 1, 1)),
            )

    def ring(self, pos, axis, r, tube, mat, detail=2, steps=24, oval=1, right=None):
        x, y, z = frame(axis, right)
        q = phase(steps)
        centre = pos + (x * np.cos(q) + oval * y * np.sin(q)) * r
        u = unit(x * np.cos(q) + y * np.sin(q) / oval)
        s = phase(6)[:, None, :]
        n = np.cos(s) * u + np.sin(s) * z
        uv = np.stack(np.meshgrid(q.ravel() / tau, s.ravel() / tau), axis=2)
        self.part(centre + tube * n, grid(len(s), steps + 1), mat, detail, uv, n)

    def plate(self, pos, u, v, profile, depth, mat, detail=3, edge=None, bevel=0.08):
        poly = np.array(profile, float)
        if cross2(poly, np.roll(poly, -1, axis=0)).sum() < 0:
            poly = poly[::-1]
        f = np.array(list(cap(poly)))
        n = unit(np.cross(u, v))
        w = pos + poly[:, 0:1] * u + poly[:, 1:2] * v
        mid = w.mean(0)
        inset = (w - mid) * (1 - bevel) + mid
        top, bot = inset + depth * 0.5 * n, inset - depth * 0.5 * n
        for p, faces in [(top, f), (bot, f[:, ::-1])]:
            self.part(p, faces, mat, detail)
        # Faceted cutting edge. Split at corners and bevel boundaries.
        rim = w + depth * 0.19 * n
        for i, (a, b) in enumerate(((bot, w - depth * 0.19 * n), (w - depth * 0.19 * n, rim), (rim, top))):
            pp = np.stack((a, np.roll(a, -1, axis=0), np.roll(b, -1, axis=0), b), axis=1)
            normals = unit(np.cross(pp[:, 1] - pp[:, 0], pp[:, 3] - pp[:, 0]))
            faces = np.arange(len(a))[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])
            uv = np.tile([[0, 0], [1, 0], [1, 1], [0, 1]], (len(a), 1))
            self.part(
                pp,
                faces.reshape(-1, 3),
                mat if edge is None or i == 1 else edge,
                detail,
                uv,
                np.repeat(normals, 4, axis=0),
            )

    def block(self, pos, u, v, width, height, depth, mat, detail=3, edge=None):
        a, b = width * 0.5, height * 0.5
        t = min(a, b) * 0.23
        poly = [
            (-a, -b + t),
            (-a + t, -b),
            (a - t, -b),
            (a, -b + t),
            (a, b - t),
            (a - t, b),
            (-a + t, b),
            (-a, b - t),
        ]
        self.plate(pos, u, v, poly, depth, mat, detail, edge)

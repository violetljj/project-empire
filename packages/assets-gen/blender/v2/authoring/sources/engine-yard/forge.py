"""Ash & bronze — hard-surface tools in bind-space metres (+Y up, +Z travel)."""

import itertools
from math import tau

import numpy as np

X, Y, Z = np.eye(3)


def unit(v):
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def basis(axis, ref=None):
    d = unit(np.asarray(axis))
    a = ref if ref is not None else (Y if abs(d[1]) < 0.95 else Z)
    b = unit(np.cross(d, a))
    return np.cross(b, d), b, d


class Foundry:
    def __init__(self, pivots, style):
        self.keys = list(pivots)
        self.centres = pivots
        self.style = style
        self.joint = 0
        self.patches = []
        self.faces = []
        self.count = 0
        self.seed = np.random.default_rng(228)
        self.oak = (0, 1, 2, 3, 1, 0, 3, 2)[style]
        self.alloy = (6, 5, 7, 6, 4, 6, 7, 5)[style]

    def drive(self, name):
        self.joint = self.keys.index(name) if name else 0
        return self.centres[self.keys[self.joint]]

    def patch(self, p, f, uv, mat, *, smooth=None, team=False):
        # UV of the authored strip before placement in the common workshop atlas.
        p = np.asarray(p).reshape(-1, 3)
        f = np.asarray(f).reshape(-1, 3)
        uv = np.asarray(uv, dtype=float).reshape(-1, 2)
        if mat == 15:  # individual embroidered fields
            x, y = self.style % 4, self.style // 4
            rect = [x * 512, 1536 + y * 256, 512, 256]
        elif mat < 4:
            rect = [1024 * (mat % 2), 384 * (mat // 2), 1024, 384]
        else:
            rect = [512 * (mat % 4), 768 + 256 * ((mat - 4) // 4), 512, 256]
        origin = np.array(rect[:2]) + 14
        span = np.array(rect[2:]) - 28
        uv = (origin + span * uv) / 2048
        self.patches.append((p, uv, smooth, mat == 15 or team, self.joint))
        self.faces.append(f + self.count)
        self.count += len(p)

    def strip(self, p, mat, *, normals=None, stamp=False, team=False):
        # Rows and columns follow V and U respectively. Wind tangent then bitangent.
        rows, cols, _ = p.shape
        i = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1].reshape(-1, 1)
        f = i + np.array([0, 1, cols, cols, 1, cols + 1])
        u, v = (
            np.r_[0, np.cumsum(np.median(np.linalg.norm(np.diff(p, axis=ax), axis=2), axis=1 - ax))]
            for ax in (1, 0)
        )
        if stamp or mat == 15:
            u /= max(1e-8, u[-1])
            v /= max(1e-8, v[-1])
        else:
            su, sv = (0.91, 0.333) if mat < 4 else (0.43, 0.2)
            u /= max(su, u[-1])
            v /= max(sv, v[-1])
            u += self.seed.uniform() * max(0, 1 - u[-1])
            v += self.seed.uniform() * max(0, 1 - v[-1])
        uv = np.stack(np.meshgrid(u, v), axis=-1)
        self.patch(p, f, uv, mat, smooth=normals, team=team)

    def turned(self, a, b, profile, mat, n=20, ref=None, *, caps=True, stamp=False, phase=0):
        """Lathe. Profiles are (axial fraction, radius); allow hollow, rolled and flared edges."""
        a, b = np.array(a), np.array(b)
        u, v, d = basis(b - a, ref)
        t = np.linspace(0, tau, n + 1) + phase
        ray = np.outer(np.cos(t), u) + np.outer(np.sin(t), v)
        h, rad = np.array(profile).T
        p = a + (b - a) * h[:, None, None] + rad[:, None, None] * ray
        # Per-ring surface normals, splitting lips, flats and shoulders at creases.
        tangent = unit(np.column_stack((np.diff(h) * np.linalg.norm(b - a), np.diff(rad))))
        breaks = [0, *(1 + np.nonzero(np.sum(tangent[1:] * tangent[:-1], axis=1) < 0.72)[0]), len(h) - 1]
        for start, end in itertools.pairwise(breaks):
            tangents = tangent[start:end]
            e = unit(np.vstack([tangents[0], tangents[:-1] + tangents[1:], tangents[-1]]))
            normal = ray * e[:, 0, None, None] - d * e[:, 1, None, None]
            self.strip(p[start : end + 1], mat, normals=normal, stamp=stamp)
        if caps:
            self.cap(p[0, :-1][::-1], mat)
            self.cap(p[-1, :-1], mat)

    def cap(self, points, mat):
        p = np.asarray(points)
        center = p.mean(axis=0)
        u = unit(p[1] - p[0])
        v = unit(np.cross(np.cross(u, center - p[0]), u))
        plane = (p - center) @ np.stack((u, v)).T
        uv = 0.5 + plane / max(0.26, np.abs(plane).max() * 2.1)
        i = np.arange(len(p))
        self.patch(
            np.vstack([p, center]),
            np.stack([i, (i + 1) % len(p), np.full(len(i), len(i))], 1),
            np.vstack([uv, [0.5, 0.5]]),
            mat,
        )

    def rod(self, a, b, r, mat=4, n=12, **kw):
        self.turned(a, b, [(0, r), (1, r)], mat, n, **kw)

    def beam(self, a, b, w, h, mat=None, cut=0.003, ref=None):
        """Hand-chamfered post; grain goes along the span, not across it."""
        mat = self.oak if mat is None else mat
        a, b = np.asarray(a), np.asarray(b)
        u, v, _d = basis(b - a, ref)
        x, y = w / 2, h / 2
        k = min(cut, x * 0.5, y * 0.5)
        if k:
            section = np.array(
                [
                    [x, y - k],
                    [x - k, y],
                    [k - x, y],
                    [-x, y - k],
                    [-x, k - y],
                    [k - x, -y],
                    [x - k, -y],
                    [x, k - y],
                ]
            )
        else:
            section = np.array([[x, y], [-x, y], [-x, -y], [x, -y]])
        section = section[:, 0:1] * u + section[:, 1:2] * v
        # Four broad faces with hard edges and small chamfer ribbons.
        sides = np.stack([a + section, b + section], axis=1)
        points = np.stack([np.roll(sides, -1, axis=0), sides], axis=1)
        length = min(1, np.linalg.norm(b - a) / (0.87 if mat < 4 else 0.43))
        across = np.minimum(
            1, np.linalg.norm(np.roll(section, -1, axis=0) - section, axis=1) / (0.31 if mat < 4 else 0.20)
        )
        uv = np.zeros((len(section), 2, 2, 2))
        uv[:, :, 1, 0] = length
        uv[:, 1, :, 1] = across[:, None]
        uv += self.seed.random((len(section), 1, 1, 2)) * (1 - uv[:, 1:2, 1:2])
        idx = np.arange(len(section))[:, None] * 4 + [0, 1, 2, 2, 1, 3]
        self.patch(points, idx, uv, mat)
        self.cap(a + section[::-1], mat)
        self.cap(b + section, mat)

    def cord(self, pts, r=0.004, mat=8, n=7):
        p = np.asarray(pts)
        dirs = unit(np.gradient(p, axis=0))
        u = basis(dirs[0])[0]
        frames = []
        for d in dirs:
            u, b, _ = basis(d, u)
            frames.append((u, b))
        t = np.linspace(0, tau, n + 1)
        rays = np.stack([np.cos(t), np.sin(t)], axis=1) @ np.array(frames)
        self.strip(p[:, None] + r * rays, mat, normals=rays)

    def data(self):
        p, uv, _smooth, _team, _joint = zip(*self.patches)
        p, uv, f = np.vstack(p), np.vstack(uv), np.vstack(self.faces)
        A, B, C = f.T
        e, g = p[B] - p[A], p[C] - p[A]
        ab, ac = uv[B] - uv[A], uv[C] - uv[A]
        normal = np.cross(e, g)
        denom = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
        if np.min(abs(denom)) < 1e-13 or np.min(np.linalg.norm(normal, axis=1)) < 1e-11:
            raise ValueError("singular face in joinery")

        def mean(vals):
            result = np.zeros_like(p)
            for i in f.T:
                np.add.at(result, i, vals)
            return unit(result)

        N = mean(normal)
        off = 0
        teams, bones = [], []
        for pts, _, ns, dye, bone in self.patches:
            if ns is not None:
                N[off : off + len(pts)] = ns.reshape(-1, 3)
            off += len(pts)
            teams.extend([dye] * len(pts))
            bones.extend([bone] * len(pts))
        t = mean((e * ac[:, 1:2] - g * ab[:, 1:2]) / denom[:, None])
        t = unit(t - N * np.sum(N * t, axis=1, keepdims=True))
        if not np.allclose(np.linalg.norm(t, axis=1), 1) or not np.allclose(np.linalg.norm(N, axis=1), 1):
            raise ValueError("degenerate frame")
        if np.min(np.sum(normal * N[A], axis=1)) <= 0:
            raise ValueError("inverted face")
        return p, N, np.column_stack([t, np.ones(len(t))]), uv, np.array(teams), np.array(bones), f

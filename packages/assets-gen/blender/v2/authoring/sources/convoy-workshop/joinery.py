"""Closed joinery in glTF bind coordinates. Y is up; Z points to the prow."""
from math import tau
import numpy as np

X, Y, Z = np.eye(3)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-13)


def basis(axis, up=None):
    z = unit(axis)
    if up is None:
        up = X if abs(z[1]) > .92 else Y
    x = unit(np.cross(up, z))
    return x, np.cross(z, x), z


def face_normal(xyz, tri):
    p, q, r = xyz[tri].transpose(1, 0, 2)
    return np.cross(q - p, r - p)


def smoothed(xyz, tri):
    area = face_normal(xyz, tri)
    normal = np.zeros_like(xyz)
    for ids in tri.T:
        np.add.at(normal, ids, area)
    return unit(normal)


def shade_frames(xyz, tri, uv, normal):
    # Tangent handedness also matters at mirrored gunwales.
    p, q, r = xyz[tri].transpose(1, 0, 2)
    a, b, c = uv[tri].transpose(1, 0, 2)
    u, v = (b - a).T
    w, t = (c - a).T
    sign = np.where(u * t - w * v >= 0, 1., -1.)[:, None]
    du = ((q - p) * t[:, None] - (r - p) * v[:, None]) * sign
    dv = ((r - p) * u[:, None] - (q - p) * w[:, None]) * sign
    frame, cross = np.zeros_like(xyz), np.zeros_like(xyz)
    for ids in tri.T:
        np.add.at(frame, ids, du)
        np.add.at(cross, ids, dv)
    frame -= normal * np.sum(normal * frame, axis=1)[:, None]
    pole = np.linalg.norm(frame, axis=1) < 1e-12
    if pole.any():
        n = normal[pole]
        frame[pole] = np.cross(n, np.where(np.abs(n[:, 1:2]) > .8, X, Y))
    hand = np.where((np.cross(normal, frame) * cross).sum(1) < 0, -1., 1.)
    return np.column_stack((unit(frame), hand))


def lattice(h, w):
    k = np.arange(h*w).reshape(h, w)[:-1, :-1].reshape(-1, 1)
    return (k + np.array([0, 1, w+1, 0, w+1, w])).reshape(-1, 3)


def cloth_arc(p, q, r, samples=13):
    """Quadratic curved warps, cables and lashings."""
    t = np.linspace(0, 1, samples)[:, None]
    return (1-t)**2 * p + 2*t*(1-t) * q + t*t*r


class Loom:
    def __init__(self, bones, pivots, culture):
        self.joints, self.pivot, self.culture = bones, pivots, culture
        self.bone = next(iter(bones))
        self.blocks = []
        self.rng = np.random.default_rng(510)
        self.scheme = {"oak": 2, "cedar": 3, "honey": 6, "iron": 7, "bronze": 8,
                       "leather": 9, "cord": 10, "canvas": 11, "team": 12,
                       "brocade": 13, "enamel": 14, "stone": 15}

    def add(self, xyz, tri, uv, mat, *, normals=None, seam=0):
        xyz, tri = np.asarray(xyz, float), np.asarray(tri, int)
        normals = smoothed(xyz, tri) if normals is None else normals
        if seam:
            merge = unit(normals[::seam] + normals[seam - 1::seam])
            normals[::seam] = normals[seam - 1::seam] = merge
        if mat == 'keel':
            uv = (.022 + np.asarray(uv) * .956) / 2
        else:
            tile = self.scheme[mat]
            uv = (np.array((tile % 4, tile // 4)) + .04 + np.asarray(uv) * .92) / 4
        j, w = np.zeros((len(xyz), 4), np.uint8), np.zeros((len(xyz), 4))
        if isinstance(self.bone, str):
            j[:, 0], w[:, 0] = self.joints[self.bone], 1.
        else:
            # Flexible traces interpolate between frame and draught harness.
            first, last, z0, z1 = self.bone
            j[:, :2] = [self.joints[first], self.joints[last]]
            w[:, 1] = np.clip((xyz[:, 2] - z0) / (z1 - z0), 0., 1.)
            w[:, 0] = 1 - w[:, 1]
        mask = np.full((len(xyz), 4), 255, np.uint8)
        if mat != 'team':
            mask[:, 0] = 0
        self.blocks.append((xyz, normals, uv, j, w, mask, tri))

    def grid(self, rows, mat, *, seam=False, flip=False, full=False):
        rows = np.asarray(rows)
        h, w, _ = rows.shape
        tri = lattice(h, w)
        if flip:
            tri = tri[:, ::-1]
        # Weave along the object, not around its circumference.
        u, v = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
        uv = np.column_stack((v.ravel(), u.ravel()))
        if not full and mat not in ("team", "brocade", "canvas"):
            scale = np.array([np.linalg.norm(np.diff(rows, axis=i), axis=-1).sum(i).mean() for i in (0, 1)])
            scale = np.clip(scale * (2.8 if mat == 'cord' else 1.55), .07, 1.)
            uv = uv * scale + (1. - scale) * self.rng.random(2)
        self.add(rows.reshape(-1, 3), tri, uv, mat, seam=w if seam else 0)

    def tube(self, path, radius, mat, n=8, *, up=None, cap=True, flat=1.):
        path = np.asarray(path)
        dirs = unit(np.gradient(path, axis=0))
        side, vertical, _ = basis(dirs[0], up)
        rings = []
        for i, d in enumerate(dirs):
            side = unit(np.cross(vertical, d))
            vertical = np.cross(d, side)
            angle = np.linspace(0., tau, n + 1)[:, None]
            r = radius if np.isscalar(radius) else radius[i]
            rings.append(path[i] + r * (np.cos(angle)*side + flat*np.sin(angle)*vertical))
        self.grid(rings, mat, seam=True)
        if cap:
            self.cap(rings[0][:-1], mat, True)
            self.cap(rings[-1][:-1], mat, False)

    def cap(self, points, mat, flip):
        n = len(points)
        tri = np.array([[0, i, i+1] for i in range(1, n-1)])
        if flip:
            tri = tri[:, ::-1]
        angle = np.arange(n)*tau/n
        self.add(points, tri, np.column_stack((.5+.32*np.cos(angle), .5+.32*np.sin(angle))), mat)

    def spar(self, p, q, w, h, mat, *, up=None, bevel=.10):
        """Rectangular mortised timber with protected chamfers."""
        p, q = np.asarray(p), np.asarray(q)
        x, y, _ = basis(q - p, up)
        a, b = .5*w, .5*h
        t = min(a, b)*bevel*2.
        outline = [(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t),(-a+t,-b),(a-t,-b)]
        if not bevel:
            outline = [(a,-b),(a,b),(-a,b),(-a,-b)]
        section = np.array(outline)
        loop = section[:, 0:1]*x + section[:, 1:]*y
        # Separate projected corners. No shared normal across a right angle.
        edges = np.stack([loop, np.roll(loop,-1,axis=0)], axis=1)
        verts = np.concatenate((p + edges, q + edges), axis=1)
        tri = (np.arange(len(loop))[:, None]*4+[0,1,3,0,3,2]).reshape(-1, 3)
        uv = np.array([[0.,0.],[0.,1.],[1.,0.],[1.,1.]])
        size = np.column_stack((np.full(len(loop), np.linalg.norm(q-p)),np.linalg.norm(edges[:,1]-edges[:,0],axis=1)))
        size = np.clip(size*1.55, .06, 1.)[:, None, :]
        mapped = uv*size + self.rng.random((len(loop), 1, 2))*(1.-size)
        self.add(verts.reshape(-1, 3), tri, mapped.reshape(-1, 2), mat)
        self.cap(p+loop, mat, True)
        self.cap(q+loop, mat, False)

    def block(self, center, size, mat, bevel=.10):
        center = np.asarray(center)
        i = int(np.argmax(size))
        vec = np.eye(3)[i] * size[i] * .5
        self.spar(center-vec, center+vec, size[(i+1)%3], size[(i+2)%3], mat,
                  up=np.eye(3)[(i+2)%3], bevel=bevel)

    def ring(self, center, axis, radius, depth, width, mat, n=32):
        """A rolled hoop with chamfered rims; depth along its axle."""
        x,y,z = basis(axis)
        angle = np.linspace(0., tau, n+1)[:,None]
        tube = np.cos(angle)*x + np.sin(angle)*y
        a, b = radius, radius-width
        h = depth/2
        t = min(width/4, h/3)
        cross = [(a-t,-h),(a,-h+t),(a,h-t),(a-t,h),(b+t,h),(b,h-t),(b,-h+t),(b+t,-h),(a-t,-h)]
        for start,end in ((0,3),(3,4),(4,7),(7,8)):
            rows = [center + tube*r + d*z for r,d in cross[start:end+1]]
            self.grid(rows, mat, seam=True)

    def turn(self, center, axis, profile, mat, n=12, *, cap=True):
        """Ordered (distance, radius) profile for urns, rivets and axles."""
        self.tube([np.array(center)+d*axis for d,r in profile], [r for d,r in profile], mat, n, cap=cap)

    def stud(self, center, axis, radius=.009, mat='bronze', n=7):
        self.turn(center, axis, [(-.4*radius,radius),(.4*radius,radius),(.85*radius,.55*radius)], mat, n)

    def assemble(self):
        parts = list(zip(*self.blocks))
        items = [np.concatenate(i) for i in parts[:-1]]
        offsets = np.cumsum([0] + [len(i) for i in parts[0][:-1]])
        tri = np.concatenate([a+b for a,b in zip(parts[-1], offsets)])
        return *items, tri

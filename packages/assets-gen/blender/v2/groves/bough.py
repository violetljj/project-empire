"""Bent stems and curved, two-sided sprays. Author in Z-up tiles and top-left UV."""
from math import cos, sin, tau

import numpy as np


def unit(v):
    length = np.linalg.norm(v)
    if not np.isfinite(length) or length < 1.e-9:
        raise ValueError("Coincident control points or degenerate basis")
    return v / length


def linear(code):
    srgb = np.frombuffer(bytes.fromhex(code.lstrip('#')), dtype=np.uint8) / 255.
    if len(srgb) != 3:
        raise ValueError("Expected #rrggbb")
    return np.where(srgb < .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)


class Part:
    """A stem or a spray. Use one indexed set per material, even for the smallest twigs."""
    def __init__(self):
        self.points = []
        self.data = []
        self.faces = []
        self.sweeps = []

    def sweep(self, points, colours, sides):
        count, extra = divmod(len(points), sides)
        if extra or count < 2:
            raise ValueError("Incomplete rings in wood surface")
        self.sweeps.append((len(self.points), sides, count, len(self.faces)))
        self.add(points, colours, grid_faces(sides, count, True))

    def add(self, points, data, faces):
        if len(points) != len(data):
            raise ValueError("One attribute per point")
        start = len(self.points)
        self.points.extend(points)
        self.data.extend(data)
        self.faces.extend((start + a, start + b, start + c) for a, b, c in faces)

    def arrays(self):
        p = np.asarray(self.points, dtype='<f4')
        p = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])  # glTF, +Y up
        indices = np.asarray(self.faces, dtype=np.int32)
        if not len(indices) or len(p) > 65535 or indices.min() < 0 or indices.max() >= len(p):
            raise ValueError("Invalid index range")
        a, b, c = p[indices].transpose(1, 0, 2)
        field = np.cross(b-a, c-a).astype(np.float64)
        area = np.linalg.norm(field, axis=1)
        if area.min() < 1.e-10:
            raise ValueError(f"Collapsed face at {int(np.argmin(area))}")
        normals = np.zeros(p.shape, dtype=np.float64)
        for column in indices.T:
            np.add.at(normals, column, field)
        lengths = np.linalg.norm(normals, axis=1)
        if lengths.min() < 1.e-11:
            raise ValueError("Unreferenced vertex or cancelling normals")
        n = (normals / lengths[:, None]).astype('<f4')
        attr = np.asarray(self.data, dtype='<f4')
        if not all(np.isfinite(arr).all() for arr in (p, n, attr)) or attr.min() < 0. or attr.max() > 1.:
            raise ValueError("Invalid coordinates or surface attributes")
        return p, n, attr, indices.astype('<u2').reshape(-1)


def tangents(p, normals, uv, indices):
    """Derive a right/left handed frame from the *actual* glTF texture axes.

    Use the same vertex layout on both levels and on Blackwood timber.
    A blade tip or a tiny end grain can project to a line in UV; weight by
    area and let the adjacent faces carry that tangent.
    """
    faces = indices.reshape((-1, 3))
    a, b, c = p[faces].astype(float).transpose(1, 0, 2)
    x, y, z = uv[faces].astype(float).transpose(1, 0, 2)
    e, f = b-a, c-a
    du, dv = y-x, z-x
    det = du[:, 0]*dv[:, 1] - du[:, 1]*dv[:, 0]
    area = np.linalg.norm(np.cross(e, f), axis=1)
    weight = np.divide(area, det, out=np.zeros_like(area), where=np.abs(det) > 1.e-10)
    d = (e*dv[:, 1:]-f*du[:, 1:])*weight[:, None]
    h = (f*du[:, :1]-e*dv[:, :1])*weight[:, None]
    grad, across = np.zeros(p.shape, float), np.zeros(p.shape, float)
    for ids in faces.T:
        np.add.at(grad, ids, d)
        np.add.at(across, ids, h)
    n = normals.astype(float)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    t = grad - n*(grad*n).sum(axis=1, keepdims=True)
    missing = np.linalg.norm(t, axis=1) < 1.e-10
    axis = np.eye(3)[np.argmin(np.abs(n[missing]), axis=1)]
    t[missing] = np.cross(n[missing], axis)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    sign = np.where((np.cross(n, t)*across).sum(axis=1) < 0., -1., 1.)
    return np.column_stack((t, sign)).astype('<f4')


def fan(n):
    return [(0, j, j+1) for j in range(1, n-1)]


def grid_faces(w, h, loop=False):
    for j in range(h-1):
        for i in range(w if loop else w-1):
            a, b = j*w+i, j*w+(i+1) % w
            yield a, b, b+w
            yield a, b+w, a+w


class Bough:
    def __init__(self):
        self.wood = Part()
        self.leaves = Part()

    def tris(self):
        return len(self.wood.faces) + len(self.leaves.faces)

    def twig(self, points, radii, colour, sides=6):
        """Sweep a parallel-transported ring and cap both ends with flat shading."""
        p = np.asarray(points, dtype=float)
        radii = np.broadcast_to(radii, (len(p),))
        if len(p) < 2 or sides < 3 or np.min(radii) <= 0.:
            raise ValueError("Need two or more nonzero sections")
        colours = [colour] * len(p) if isinstance(colour, str) else colour
        if len(colours) != len(p):
            raise ValueError("One colour per section")
        segments = [unit(v) for v in np.diff(p, axis=0)]
        axis = np.eye(3)[np.argmin(np.abs(segments[0]))]
        section = []
        rgb = []
        for i, point in enumerate(p):
            tangent = unit(segments[max(0, i-1)] + segments[min(i, len(p)-2)])
            axis = unit(axis - tangent * np.dot(axis, tangent))
            across = np.cross(tangent, axis)
            pigment = linear(colours[i])
            for k in range(sides):
                angle = tau*k/sides
                section.append(point + radii[i]*(cos(angle)*axis + sin(angle)*across))
                relief = .99 + .08*sin(2*angle + .42*i) + .045*cos(5*angle + .3*i)
                rgb.append(np.minimum(1., pigment*relief))
        self.wood.sweep(section, rgb, sides)
        self.face(section[:sides][::-1], colours[0])
        self.face(section[-sides:], colours[-1])

    def face(self, points, colour):
        self.wood.add(points, [linear(colour)] * len(points), fan(len(points)))

    def card(self, points, uvs):
        self.leaves.add(points, uvs, fan(len(points)))

    def patch(self, grid, uv=(0., 0., 1., 1.)):
        """UV rectangle from the top-left to the bottom-right of the patch."""
        h, w, xyz = np.shape(grid)
        if xyz != 3 or min(w, h) < 2:
            raise ValueError("Need at least 2 x 2 XYZ points")
        left, top, right, bottom = uv
        uvs = [(u, v) for v in np.linspace(top, bottom, h) for u in np.linspace(left, right, w)]
        self.leaves.add(np.reshape(grid, (-1, 3)), uvs, grid_faces(w, h))

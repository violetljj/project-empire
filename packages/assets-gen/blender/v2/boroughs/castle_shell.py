"""Bake the outside of a static landmark after shading the complete stonework.

The low curtain, corner towers, gallery and central hall are authored as
overlapping solids. Their hidden faces belong in the local shadow bake, not
the match draw. Test opaque triangles from above the horizon all the way
around the plot. This is a sampled exterior, not a cutaway/interior mesh.
"""
from math import cos, sin, tau

import numpy as np


def visible(points, triangles, heading, slope, pitch):
    """Orthographic depth pass. Return face IDs, retaining almost-equal depths."""
    eye = np.array((cos(heading), sin(heading), slope))
    eye /= np.linalg.norm(eye)
    right = np.array((-sin(heading), cos(heading), 0.))
    screen = points @ np.stack([right, np.cross(eye, right), eye], axis=1)*pitch
    screen[:, :2] += np.ceil(-screen[:, :2].min(axis=0))
    width, height = screen[:, :2].max(axis=0).astype(int)+1

    a, b, c = screen[triangles].transpose(1, 2, 0)
    u, v = b-a, c-a
    det = u[0]*v[1]-u[1]*v[0]
    x, y = np.ceil(np.minimum(np.minimum(a[:2], b[:2]), c[:2])).astype(np.int32)
    end = np.floor(np.maximum(np.maximum(a[:2], b[:2]), c[:2])).astype(np.int32)
    w = end[0]-x+1
    sizes = np.where(det > 1.e-7, w*(end[1]-y+1), 0)
    # Sample the actual projected footprint, not just the corners of a
    # parapet: those can ALL be inside towers while the walk remains visible.
    idx = np.repeat(np.arange(len(triangles), dtype=np.int32), sizes)
    start = np.cumsum(sizes, dtype=np.int32)-sizes
    pos = np.arange(len(idx), dtype=np.int32)-np.repeat(start, sizes)
    px, py = x[idx]+pos % w[idx], y[idx]+pos//w[idx]
    dx, dy = px-a[0, idx], py-a[1, idx]
    r = (dx*v[1, idx]-dy*v[0, idx])/det[idx]
    s = (dy*u[0, idx]-dx*u[1, idx])/det[idx]
    inside = (r >= -1.e-6) & (s >= -1.e-6) & (r+s <= 1.000001)
    idx, r, s = idx[inside], r[inside], s[inside]
    pixel = (px+py*width)[inside]
    d = a[2, idx]+u[2, idx]*r+v[2, idx]*s
    depth = np.full(width*height, -np.inf)
    np.maximum.at(depth, pixel, d)
    return idx[depth[pixel] <= d+.0003*pitch]


def exterior(position, normal, tangent, uv, colour, mask, triangles):
    # glTF to survey axes (+Z up). Keep both sides of every standard and
    # the entire footprint rim, even when concealed by the gate or stairs.
    points = position[:, [0, 2, 1]]*(1., -1., 1.)
    keep = (mask[triangles[:, 0], 0] > 0) | np.any(points[triangles, 2] < .00001, axis=1)
    # First ring: native camera (40,40,40) in each orientation at close range.
    # Stagger the others to cover reveals, shadow casters and roof overlaps.
    for slope, n, pitch, phase in ((2**-.5, 8, 144, 0), (.108, 16, 72, 0),
                                   (.32, 16, 72, .5), (.57, 16, 72, .25),
                                   (.99, 12, 72, .5), (1.7, 12, 72, 0),
                                   (4.4, 8, 72, .5)):
        for j in range(n):
            keep[visible(points, triangles, tau*(j+phase)/n, slope, pitch)] = True

    used, remap = np.unique(triangles[keep].ravel(), return_inverse=True)
    streams = (position, normal, tangent, uv, colour, mask)
    print(f'  exterior: {len(triangles)} -> {keep.sum()} drawn triangles', flush=True)
    # The encoder chooses the index width from the final vertex range.
    return (*(part[used] for part in streams), remap.reshape(-1, 3))

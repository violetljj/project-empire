"""Preserve silhouette-defining embellishments as explicit geometry on the field cage."""

import numpy as np


def grid(p, n, width, rows, columns, wrap=False):
    """Subsample a regular patch on its actual boundary, optionally closing each ring."""
    ids = np.arange(len(p)).reshape(-1, width)[np.ix_(rows, columns)].ravel()
    a = np.arange(len(ids)).reshape(len(rows), -1)[:-1]
    b = np.roll(a, -1, axis=1)
    if not wrap:
        a, b = a[:, :-1], b[:, :-1]
    k = len(columns)
    f = np.stack((a, b, b + k, a, b + k, a + k), axis=-1).reshape(-1, 3)
    v, norm = p[ids], n[ids]
    x, y, z = v[f].transpose(1, 0, 2)
    if np.sum(np.cross(y - x, z - x) * norm[f].mean(axis=1)) < 0:
        f = f[:, [0, 2, 1]]
    return v, norm, f


def hair(p, n, add, obj):
    # Primary combing field, partial forelocks, fill, six braid lanes, then
    # chignon. Skip the narrow flyaways that can only appear in the bake.
    start = 0
    for count, length, fuzz, steps, stride in [
        (72, 23, True, 10, 3),
        (33, 23, True, 7, 3),
        (39, 23, False, 10, 4),
        (6, 102, False, 59, 1),
        (13, 22, True, 10, 2),
    ]:
        for j in range(count):
            stop = start + length * 6
            if j % stride == 0:
                rows = np.rint(np.linspace(0, length - 1, steps)).astype(int)
                a, b, f = grid(p[start:stop], n[start:stop], 6, rows, [0, 2, 5])
                add((a + b * 0.0012, b, f), "head", obj, 3 + j % 3)
            start = stop + (length * 2 if fuzz else 0)


def tube_trim(p, n, steps, thicken=1.24):
    """Downsample eight-sided piping without pinching its cross section."""
    rows = np.rint(np.linspace(0, len(p) // 8 - 1, steps)).astype(int)
    centre = p.reshape(-1, 8, 3).mean(axis=1).repeat(8, axis=0)
    return grid(centre + (p - centre) * thicken, n, 8, rows, [0, 2, 4, 6], True)


def selvage(add, xyz, normals, i):
    # Reuse the very same contour as the tabard, even on the slit. The cut
    # never peeks through in the stride since the two share movement weights.
    v = np.arange(len(xyz)).reshape(-1, 35)
    for edge, next_row, ratio in [
        (v[0], v[1], 0.5),
        (v[:, 0], v[:, 1], 0.62),
        (v[:, -1], v[:, -2], 0.62),
    ]:
        start = xyz[edge] + normals[edge] * 0.0019
        strip = np.vstack([start, start + ratio * (xyz[next_row] - xyz[edge])])
        size = len(edge)
        skin = np.tile(normals[edge], (2, 1))
        add(grid(strip, skin, size, [0, 1], np.arange(size)), "skirt", i, 1, True)


def fletch(add, obj, tip, d, tube, phase):
    # Keep the swept profile of each vane and both sides of the paper-thin blade.
    x = np.cross(d, np.eye(3)[np.argmin(abs(d))])
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    for theta in phase + np.arange(3) * np.pi * 2 / 3:
        side = x * np.cos(theta) + y * np.sin(theta)
        normal = np.cross(side, d)
        points = []
        for t in [0.105, 0.25, 0.66, 1]:
            root = tip + d * (-0.109 + 0.087 * t) + side * 0.0035
            points.extend(
                [
                    root,
                    root + d * 0.009 + side * (0.0143 * (1 - (1 - t) ** 3) * (1 - 0.19 * t**5)),
                ]
            )
        for s in [-1, 1]:
            n = np.tile(s * normal, (len(points), 1))
            add(
                grid(np.asarray(points) + n * 0.00028, n, 2, range(4), range(2)),
                "pack",
                obj,
                9,
                True,
            )
    for h in [0.014, 0.112]:
        add(tube(tip - (h + 0.006) * d, tip - h * d, 0.0059, 1, 5), "pack", obj, 8, True)

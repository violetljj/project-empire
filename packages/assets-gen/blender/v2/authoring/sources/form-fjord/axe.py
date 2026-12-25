"""Fjord axes. Weapon-space X− becomes the downward tangent at contact."""

from math import pi, sin

import bpy
import nap as n
from mathutils import Vector as V
from qiang_kit import seal
from regalia import Forge, Z, lathe, seq


def make(tag, base, staff):
    if tag == "Ash":
        prev = set(bpy.data.objects)
        base()
        for ob in set(bpy.data.objects) - prev:
            if "Shaft" in ob.name:
                ob.data.materials[0] = n.old
            if "Tassel" in ob.name:
                ob.data.materials[0] = n.blue
                for v in ob.data.vertices:
                    v.co.y += 0.057 * max(0, min(1, (2.16 - v.co.z) * 5))
        return
    x, y = staff[:2]
    high = tag == "Hook"
    long = tag == "Skald"
    low = 0.014 if high else 0.644 if long else 0.749
    z = 2.318 if high else 1.98 if long else 1.871
    root = V((x, y, 0))
    f = Forge()
    lathe(
        f,
        root,
        Z,
        [
            (low, 0.002),
            (low + 0.002, 0.022),
            (low + 0.008, 0.026),
            (low + 0.056, 0.026),
            (low + 0.065, 0.028),
            (low + 0.078, 0.018),
            (1.034, 0.0178),
            (1.646, 0.0178),
            (z - 0.125, 0.019),
            (z, 0.022),
            (z + 0.046, 0.019),
            (z + 0.049, 0.001),
        ],
        n.oak if not high else n.old,
        32,
    )
    seal(f, "Shaft", "prop_r")
    f = Forge()
    for a, r in [
        (low + 0.04, 0.025),
        (low + 0.086, 0.021),
        (1.006, 0.02),
        (z - 0.105, 0.023),
        (z - 0.07, 0.024),
    ]:
        lathe(
            f,
            root,
            Z,
            [(a - 0.012, r - 0.001), (a - 0.009, r), (a + 0.009, r), (a + 0.012, r - 0.001)],
            n.amber if long else n.iron,
            18,
        )
    lathe(
        f,
        root,
        Z,
        [
            (z - 0.092, 0.021),
            (z - 0.057, 0.031),
            (z + 0.057, 0.032),
            (z + 0.075, 0.026),
            (z + 0.079, 0.002),
        ],
        n.iron,
        28,
    )
    seal(f, "Socket", "prop_r")
    f = Forge()
    if high:
        # A stepped spear protrudes above the bill. The point is also an orientation landmark.
        f.panel(
            [
                [V((x + r * u, y + d * v, t)) for u, v in ((1, 0), (0, 1), (-1, 0), (0, -1))]
                for t, r, d in [
                    (z + 0.052, 0.019, 0.009),
                    (z + 0.11, 0.028, 0.008),
                    (z + 0.246, 0.002, 0.002),
                ]
            ],
            n.bright,
            True,
        )
    else:
        lathe(
            f,
            root,
            Z,
            [(z + 0.064, 0.022), (z + 0.079, 0.026), (z + 0.09, 0.021), (z + 0.098, 0.001)],
            n.amber,
            20,
        )
    seal(f, "Willow spine", "prop_r")
    for side, key in [(-1, "West crescent"), (1, "East crescent")]:
        if side > 0:
            if high:
                rings = [
                    (-0.203, 0.156, 0.159),
                    (-0.144, 0.12, 0.151),
                    (-0.079, 0.069, 0.139),
                    (-0.054, 0.017, 0.128),
                    (0.019, 0.006, 0.098),
                    (0.052, 0.004, 0.059),
                    (0.068, 0.021, 0.023),
                ]
            elif long:
                rings = [
                    (-0.091, 0.118, 0.119),
                    (-0.084, 0.088, 0.114),
                    (-0.064, 0.045, 0.112),
                    (-0.039, 0.007, 0.107),
                    (0.035, 0.005, 0.098),
                    (0.047, 0.07, 0.092),
                    (0.056, 0.089, 0.091),
                ]
            else:
                rings = [
                    (-0.041, 0.067, 0.069),
                    (-0.038, 0.003, 0.077),
                    (0.04, 0.003, 0.079),
                    (0.043, 0.068, 0.072),
                ]
        elif tag == "Ulf":
            rings = [
                (-0.214, 0.154, 0.158),
                (-0.192, 0.133, 0.17),
                (-0.152, 0.121, 0.19),
                (-0.096, 0.109, 0.211),
                (-0.081, 0.081, 0.216),
                (-0.056, 0.008, 0.219),
                (0.034, 0.005, 0.219),
                (0.062, 0.071, 0.214),
                (0.087, 0.114, 0.201),
                (0.108, 0.171, 0.176),
            ]
        elif long:
            rings = [
                (-0.206, 0.199, 0.201),
                (-0.164, 0.17, 0.211),
                (-0.122, 0.124, 0.228),
                (-0.074, 0.042, 0.245),
                (-0.055, 0.011, 0.249),
                (0.039, 0.004, 0.241),
                (0.075, 0.09, 0.239),
                (0.123, 0.134, 0.218),
                (0.161, 0.172, 0.187),
                (0.164, 0.18, 0.182),
            ]
        else:
            rings = [
                (-0.179, 0.143, 0.145),
                (-0.141, 0.074, 0.16),
                (-0.116, 0.051, 0.169),
                (-0.063, 0.004, 0.177),
                (0.059, 0.005, 0.173),
                (0.083, 0.097, 0.173),
                (0.144, 0.166, 0.168),
            ]
        rows = []
        f = Forge()
        for t, a, b in rings:
            rows.append(
                [
                    V((x + side * (a + (b - a) * u), y + d * min(1, (b - a) * 53), z + t))
                    for u, d in [
                        (1, 0),
                        (0.916, 0.005),
                        (0.859, 0.01),
                        (0.121, 0.015),
                        (0, 0.012),
                        (0, -0.012),
                        (0.121, -0.015),
                        (0.859, -0.01),
                        (0.916, -0.005),
                    ]
                ]
            )
        f.panel(rows, n.iron, True, side < 0)
        f.m.append(n.bright)
        for i in range(len(f.indices)):
            if i % 9 in (0, 1, 7, 8):
                f.indices[i] = 1
        seal(f, key, "prop_r")
    f = Forge()
    for s in [-1, 1]:
        f.stud(V((x, y + s * 0.032, z)), 0.013, n.amber)
        if long:
            f.pipe(
                [V((x - 0.06 - 0.129 * t, y + s * 0.018, z + 0.026 * sin(t * pi * 3))) for t in seq(39)],
                0.004,
                n.amber,
            )
        else:
            f.pipe(
                [V((x - 0.024 - 0.068 * t, y + s * 0.016, z - 0.044 * t)) for t in seq(12)],
                0.003,
                n.amber,
            )
    seal(f, "Branch", "prop_r")

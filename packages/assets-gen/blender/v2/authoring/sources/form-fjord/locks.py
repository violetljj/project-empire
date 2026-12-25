"""Braids around a fitted brow band. Hanging hardware stops above the cape clasp."""

from math import cos, pi, sin, tau

import bpy
import nap as n
import workshop as w
from mathutils import Vector as V
from regalia import Forge, Z, angles, lathe, seq
from roll import kits


def rope(f, a, b, r, m):
    axis = (b - a).normalized()
    x = axis.orthogonal().normalized()
    y = axis.cross(x)
    for j in range(3):
        pts = []
        for t in seq(61):
            u = j * tau / 3 + 17 * t
            pts.append(a.lerp(b, t) + r * (0.9 - 0.4 * t) * (x * cos(u) + y * sin(u)))
        f.pipe(pts, r * 0.84, m, n=8)
    lathe(
        f,
        b,
        axis,
        [(-0.014, 1.21 * r), (-0.012, 1.6 * r), (0.006, 1.41 * r), (0.009, 1.3 * r)],
        n.amber,
        12,
    )
    lathe(f, b, axis, [(0.006, r), (0.021, r * 1.2), (0.033, r * 0.15)], m, 14)


def station(center, role):
    p = V(center)
    body = bpy.data.objects.get("M.Body") or bpy.data.objects.get("F.Body")
    if body:
        bpy.context.view_layer.update()
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        a = [v.co.y for v in ev.data.vertices if abs(v.co.z - p.z) < 0.009 and abs(v.co.x) < 0.072]
        if a:
            p.y = (max(a) + min(a)) * 0.5
    p.z += 0.019 if role != "Toxon" else 0.015
    return p


def head(tag, p, names, small=False):
    style = kits[tag][3]
    start = set(bpy.data.objects)
    f = Forge()
    steel = style in ("gilt", "rim", "nasal", "crest", "mask")
    crop = style in ("wolf", "bare")

    def dome(a, t):
        m = 0.121 if steel else 0.108
        s = (0.114 if steel else 0.107) * cos(t * 1.543)
        if crop:
            s += 0.005 * sin(18 * a + t * 7) * sin(t * pi)
        drift = 0.035 * sin(pi * t) if style in ("band", "dock", "wrap") else 0
        if style == "wolf":
            s *= 0.923 + 0.033 * t
            drift += 0.018 * sin(t * pi)
        lift = (0.019 + 0.006 * cos(9 * a)) * max(0, cos(a)) ** 2 * (1 - t) ** 2 if style == "wolf" else 0
        if style == "bare":
            # Cropped temple and a real hairline over the ear. A spherical
            # fringe sitting on the forehead used to read as a wool bonnet.
            s *= 0.914 + 0.108 * t
            m = 0.104
            drift = 0.005 * sin(t * pi)
            lift = (
                0.026 * max(cos(a + 0.26), 0) ** 2
                - 0.026 * abs(sin(a)) ** 3
                - 0.023 * max(-cos(a), 0)
                + 0.006 * sin(7 * a)
            ) * (1 - t) ** 1.8 + 0.044 * max(0, -cos(a)) ** 2 * (1 - (1 - t) ** 2)
        return p + V(
            (
                s * sin(a) + drift,
                -s * 1.238 * cos(a) + 0.026 * t**3,
                0.001 + lift + m * sin(t * 1.57) - 0.044 * max(0, -cos(a)) ** 2,
            )
        )

    cloth = {"dock": n.kelp, "band": n.blue, "linen": n.cream, "fold": n.blue, "wrap": n.ash}.get(
        style, n.hair
    )
    rows = [[dome(a, t) for a in angles(90)] for t in seq(27)]
    f.panel(rows, n.iron if steel else cloth)
    if crop:
        for j in range(28):
            u = (j + 0.5) * tau / 28
            f.pipe(
                [dome(u + 0.38 * t, t) + Z * 0.003 for t in seq(28, 0.016, 0.895)],
                0.0041 if style == "wolf" else 0.003,
                n.hair if j % 3 else n.oak,
            )
        if style == "bare":
            for j in range(13):
                u = (j - 6) * 0.136
                f.pipe(
                    [
                        dome(u + 0.6 * t, 0.04 + t * 0.52) + V((0.003, 0.0, 0.004 * sin(t * pi)))
                        for t in seq(24)
                    ],
                    0.008,
                    n.hair,
                )
        if style == "wolf":
            # Comb a high part into longer locks, not a helmet of parallel pipes.
            for j in [-1, 0, 1]:
                f.pipe(
                    [
                        p
                        + V(
                            (
                                0.018 * j + 0.008 * sin(17 * t),
                                -0.114 * cos(t * pi) + 0.021 * sin(t * pi) ** 2,
                                0.017 + 0.091 * sin(t * pi),
                            )
                        )
                        for t in seq(54)
                    ],
                    0.011,
                    n.hair,
                )
    else:
        rim = n.amber if style == "gilt" else n.bright if steel else n.fiber
        f.pipe(rows[0], 0.009, rim, True)
        f.pipe(rows[3], 0.004, rim, True)
        if steel:
            for a in [0, pi / 2, pi, pi * 1.5]:
                f.pipe([dome(a, t) for t in seq(28)], 0.006, rim)
            for j in range(16):
                f.stud(dome((j + 0.5) * tau / 16, 0.064), 0.0048, n.amber)
            if style in ("nasal", "mask", "gilt"):
                f.pipe(
                    [p + V((0, -0.143, 0.012)), p + V((0, -0.157, -0.061)), p + V((0, -0.168, -0.089))],
                    0.009,
                    rim,
                )
            if style in ("mask", "gilt"):
                for s in [-1, 1]:
                    f.pipe(
                        [
                            p + V((s * x, y, z))
                            for x, y, z in [
                                (0, -0.144, -0.009),
                                (0.037, -0.134, 0.006),
                                (0.087, -0.098, -0.009),
                                (0.097, -0.082, -0.031),
                                (0.052, -0.129, -0.071),
                                (0.01, -0.146, -0.057),
                            ]
                        ],
                        0.008,
                        rim,
                    )
            if style == "crest":
                f.pipe(
                    [
                        dome(a, t) + Z * 0.023 * sin(pi * t * 0.82)
                        for a, t in [(0, t) for t in seq(26)] + [(pi, t) for t in seq(26, 1, 0)]
                    ],
                    0.013,
                    n.amber,
                )
            if style == "rim":
                f.panel(
                    [
                        [
                            p
                            + V(
                                (
                                    (0.113 + 0.057 * t) * sin(a),
                                    -(0.137 + 0.056 * t) * cos(a),
                                    0.012 - 0.029 * t,
                                )
                            )
                            for a in angles(76)
                        ]
                        for t in seq(6)
                    ],
                    n.iron,
                    True,
                )
        elif style == "wrap":
            for i in range(4):
                f.pipe(
                    [
                        p + V((0.1 * sin(a), -0.145 * cos(a), -0.096 - 0.018 * i + 0.012 * sin(a * 2)))
                        for a in seq(36, -1.27, 1.27)
                    ],
                    0.015,
                    n.ash,
                )
    w.done(f, names[0], "head", 0.0025)
    f = Forge()
    rows = [
        [
            p
            + V(
                (
                    (0.093 + 0.006 * sin(23 * a + 3 * t)) * sin(a),
                    -0.119 * cos(a) + 0.017,
                    0.045 - 0.148 * t + 0.014 * sin(9 * a) * t,
                )
            )
            for a in seq(61, 1.101, tau - 1.101)
        ]
        for t in seq(13)
    ]
    f.panel(rows, n.hair, False, True)
    if tag in ("Ulf", "Skald", "Gull", "Adze", "Spray"):
        for s in [-1, 1]:
            rope(f, p + V((0.091 * s, -0.041, 0.012)), p + V((0.098 * s, 0.024, -0.113)), 0.009, n.hair)
    w.done(f, names[1], "head", 0.003)
    if tag not in ("Pine", "Gull", "Tar", "Keel"):
        f = Forge()
        for i in range(23):
            a = (i - 11) / 11
            f.pipe(
                [
                    p
                    + V(
                        (
                            0.076 * a * (1 - 0.503 * t),
                            -0.122 + 0.057 * a * a - 0.007 * sin(pi * t) - 0.016 * t,
                            -0.105 + 0.057 * a * a - (0.054 + 0.019 * a * a) * t + 0.004 * sin(15 * a),
                        )
                    )
                    for t in seq(12)
                ],
                0.008,
                n.hair,
            )
        for s in [-1, 1]:
            f.pipe(
                [p + V((0.055 * t * s, -0.143 + 0.041 * t * t, -0.103 - 0.015 * t * t)) for t in seq(18)],
                0.0065,
                n.hair,
            )
        rope(
            f,
            p + V((0, -0.138, -0.13)),
            p + V((0, -0.157, -0.182 if tag in ("Ulf", "Skald") else -0.17)),
            0.01,
            n.hair,
        )
        w.done(f, names[2] if len(names) > 2 else names[1], "head")
    if small:
        for ob in set(bpy.data.objects) - start:
            for v in ob.data.vertices:
                v.co = p + (v.co - p) * 0.845

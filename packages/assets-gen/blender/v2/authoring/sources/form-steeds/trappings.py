"""Matched padded saddle blanket, picket braids and purpose-built panniers."""

from math import cos, sin

import bpy
import deel as d
import numpy as np
from mathutils import Vector as V
from ordos import COATS
from regalia import Forge, X, Y, Z, angles, lathe, seq


def groom(unit):
    # Dorsal stripe, socks and seasonal dappling on the original painted coat.
    coat = COATS[unit.mount]
    tint = np.array([int(coat[j : j + 2], 16) / 255.0 for j in (0, 2, 4)]) ** 2.16
    body = bpy.data.objects["Destrier • Anatomy & coat"].data
    hue = body.materials[0]
    hue.diffuse_color = (*tint, 1)
    xyz = np.empty((len(body.vertices), 3), "f")
    body.vertices.foreach_get("co", xyz.ravel())
    x, y, z = xyz.T
    v = (0.92 + 0.125 * np.sin(y * 28 - z * 7) * np.sin(z * 46 + 5 * x)) * np.clip(
        (z - 0.24) * 2, 0.23, 1
    )
    v *= 1 - 0.35 * (np.abs(x) < 0.041) * (z > 1.372)
    c = tint * v[:, None]
    if unit.mount in ("dun", "roan", "sorrel", "cream"):
        w = np.clip(1 - (z - 0.179) / 0.134, 0, 1) * (x > 0)
        c = c * (1 - w[:, None]) + w[:, None] * np.array([0.43, 0.402, 0.316])
    body.color_attributes["Pigment"].data.foreach_set(
        "color", np.column_stack((c, np.ones_like(x))).astype("f").ravel()
    )


def flank(unit, s):
    length = [0.288, 0.394, 0.457, 0.534][unit.grade]

    def at(u, v):
        r = (
            (0.393 + 0.022 * (1 - v) - 0.18 * v**3 - 0.07 * u**3)
            if unit.grade == 3
            else (0.404 + 0.021 * (1 - v) - 0.409 * v**13 - 0.03 * u**5 * (1 - v**4))
        )
        low = 1.29 - length + 0.094 * abs(2 * u - 1) ** 1.64
        return V(
            (
                s * (r + 0.009 * sin(19 * u + 6 * v)),
                0.152 + 0.671 * u - 0.015 * v,
                low
                + ((1.527 if unit.grade == 3 else 1.555) - low) * v
                - 0.022 * u**4 * v,
            )
        )

    f = Forge()
    rows = [[at(u, v) for u in seq(53)] for v in seq(37)]
    f.panel(rows, d.blue, False, s < 0)
    for i in (0, 1, 4):
        f.pipe(rows[i], 0.007, d.cream if i == 1 else d.copper)
    for i in [0, -1]:
        f.pipe([row[i] for row in rows], 0.009, d.copper)
    for i in range(10):
        a = at(0.078 + 0.095 * i, 0)
        lathe(
            f,
            a,
            -Z,
            [(0, 0.009), (0.019, 0.014), (0.033, 0.008), (0.079, 0.019), (0.08, 0.001)],
            d.accent,
            10,
        )
        f.stud(a + 0.015 * -Z, 0.012, d.copper)
    f.finish("Barding • Wind tent", 0.004)
    d.badge(at(0.535, 0.31) + s * X * 0.018, s * X, 0.102, "Barding • Twin horn", "")
    if unit.grade == 3:

        def rump(u, v, h):
            return V(
                (
                    s * (0.436 + h - 0.429 * v**7 - 0.112 * u**4 * (1 - v**4)),
                    0.353 + 0.675 * u,
                    1.21 + 0.348 * v - 0.106 * u**5,
                )
            )

        d.k.field("Saddle • Hip plates", "", rump, 15, 5, s < 0)


def quiver(unit, s):
    f = Forge()
    p = V((s * 0.369, 0.196, 1.347))
    w = V((s * 0.174, 0.383, 0.91)).normalized()
    lathe(
        f,
        p,
        w,
        [
            (0, 0.003),
            (0.01, 0.061),
            (0.038, 0.071),
            (0.476, 0.097),
            (0.519, 0.1),
            (0.534, 0.111),
            (0.549, 0.11),
            (0.549, 0.089),
            (0.504, 0.081),
            (0.476, 0.001),
        ],
        d.roan,
    )
    for t, r in [(0.043, 0.071), (0.125, 0.079), (0.402, 0.097), (0.532, 0.108)]:
        lathe(
            f,
            p + w * t,
            w,
            [(-0.018, r), (-0.013, r + 0.005), (0.013, r + 0.005), (0.018, r)],
            d.copper,
        )
    for i in range(8):
        a = i * 2.4
        q = p + w * 0.461 + 0.062 * (X * cos(a) + Y * sin(a))
        u = w + X * 0.236 * cos(a) + Y * 0.26 * sin(a)
        lathe(f, q, u, [(0, 0.005), (0.373 + 0.02 * sin(i * 5), 0.005)], d.roan, 9)
        for j in [-1, 1]:
            f.pipe(
                [q + u * 0.281 + X * (0.015 * j), q + u * 0.352 + X * (0.017 * j)],
                0.011,
                d.cream,
                n=6,
            )
    f.finish("Saddle • Birch quiver")


def trim(unit):
    for s in [-1, 1]:
        flank(unit, s)
    if unit.tool == "bow":
        quiver(unit, -1)
    if unit.grade >= 2:

        def front(u, v, h):
            a = 3.65 * (u - 0.5)
            r = 0.401 - 0.077 * v**3 + h
            return V(
                (
                    r * sin(a),
                    -0.531 - r * cos(a),
                    0.973 + 0.394 * v + 0.109 * (1 - cos(a)),
                )
            )

        d.k.field("Breast collar • Front scales", "", front, 22, 5)
        d.badge(V((0, -0.954, 1.169)), -Y, 0.115, "Breast collar • Twin horn", "")
    else:
        f = Forge()
        for i in [0, 1]:
            f.pipe(
                [
                    V(
                        (
                            0.345 * sin(a),
                            -0.527 - 0.352 * cos(a),
                            1.071 + 0.073 * i + 0.146 * (1 - cos(a)),
                        )
                    )
                    for a in seq(57, -2, 2)
                ],
                0.021,
                d.roan,
            )
        f.finish("Breast collar • Cord")
        d.badge(V((0, -0.902, 1.12)), -Y, 0.087, "Breast collar • Twin horn", "")


def extras(unit):
    if unit.code in ("Swift", "Lark", "Swallow"):
        f = Forge()
        p = V((0, 0.521, 1.642))
        lathe(
            f,
            p,
            X,
            [
                (-0.36, 0.002),
                (-0.354, 0.073),
                (-0.302, 0.098),
                (-0.125, 0.084),
                (0, 0.092),
                (0.207, 0.083),
                (0.338, 0.095),
                (0.351, 0.083),
                (0.352, 0.005),
            ],
            d.cream,
        )
        for s in [-1, 1]:
            lathe(f, p + s * X * 0.223, X, [(-0.018, 0.101), (0.018, 0.101)], d.roan)
            f.pipe(
                [
                    p + 0.355 * s * X + (0.002 + a * 0.0043) * (Y * sin(a) + Z * cos(a))
                    for a in seq(85, 0, 17.96)
                ],
                0.005,
                d.jade,
            )
        f.finish("Saddle • Fleece")
    if unit.code == "Swift":
        f = Forge()
        rows = []
        for a in seq(37, 0, 1.16):
            r = 0.01 + 0.064 * (a / 1.16) ** 1.82
            keel = V((-0.486, 0.196 + 0.327 * sin(a), 1.46 - 0.327 * (1 - cos(a))))
            rows.append(
                [
                    keel + r * (X * cos(b) + V((0, sin(a), cos(a))) * sin(b))
                    for b in angles(22)
                ]
            )
        f.panel(rows, d.cream, True, True)
        for j in [0, 9, 29, -1]:
            f.pipe(rows[j], 0.007, d.copper, True)
        for j in [0, 29]:
            f.pipe([rows[j][0], rows[j][0] + V((0.103, 0, 0.147))], 0.009, d.k.hide)
        f.finish("Saddle • Horn call", 0.003)
    if unit.tool == "gun":
        f = Forge()
        for j in range(7):
            y = 0.241 + 0.047 * j
            p = V((-0.441, y, 1.301 - 0.075 * abs(j - 3) / 3))
            lathe(f, p, Z, [(-0.043, 0.018), (0.108, 0.018), (0.12, 0.013)], d.roan, 12)
            lathe(
                f, p, Z, [(0.105, 0.022), (0.133, 0.022), (0.139, 0.002)], d.copper, 14
            )
        f.finish("Saddle • Powder tube")
        f = Forge()
        for j in range(6):
            p = V((-0.047 + 0.037 * j, -0.176 + 0.002 * j**2, 2.15 - 0.044 * j))
            lathe(
                f,
                p,
                Z,
                [
                    (-0.035, 0.014),
                    (0.048, 0.014),
                    (0.051, 0.017),
                    (0.068, 0.017),
                    (0.068, 0.001),
                ],
                d.copper,
                14,
            )
        f.finish("Chest | Powder tube")
    if unit.code == "Iron":
        # Segmented nasal with a raised median ridge and cutouts clear of both eyes.
        from math import exp

        import destrier

        f = Forge()

        def nasal(u, v):
            h = 0.022 + 0.385 * v - 0.065 * abs(u) ** 1.4 * v**3
            a = u * (1.407 - 0.96 * exp(-(((h - 0.168) / 0.072) ** 2)) - 0.21 * v)
            return destrier.face(h, a) + (0.014 + 0.03 * (1 - abs(u)) ** 3) * (
                X * sin(a) + destrier.N * cos(a)
            )

        rows = [[nasal(t, u) for t in seq(48, -1, 1)] for u in seq(57)]
        f.panel(rows, d.pewter, False, True)
        for j in (0, -1):
            f.pipe(rows[j], 0.008, d.copper)
            f.pipe([row[j] for row in rows], 0.005, d.jade)
        f.pipe([r[24] for r in rows], 0.005, d.copper)
        for i in range(3, 56, 5):
            for j in (4, -5):
                f.stud(rows[i][j], 0.005, d.copper)
        f.finish("Bridle • Bronze brow", 0.004)
        d.badge(
            nasal(0, 0.161) + destrier.N * 0.012,
            destrier.N,
            0.041,
            "Bridle • Twin horn",
            "",
        )
    if unit.code == "Wolf":
        # Two bias-cut pennons under a cream pelt. The upper roots move with
        # the scapula. They are not rigid plumes attached to the saddle.
        for s in (-1, 1):
            f = Forge()
            rows = []
            for t in seq(68):
                rows.append(
                    [
                        V(
                            (
                                s
                                * (0.128 + 0.084 * sin(6 * t) + 0.064 * u + 0.123 * t),
                                0.122 + 0.642 * t + 0.043 * u,
                                2.243
                                - 0.295 * t**1.91
                                + 0.048 * sin(9 * t + u)
                                + 0.049 * u,
                            )
                        )
                        for u in seq(14, -1, 1)
                    ]
                )
            f.panel(rows, d.wine, False, s < 0)
            for j in [0, -1]:
                f.pipe([row[j] for row in rows], 0.006, d.copper)
            f.finish("Chest | Wolf tails", 0.005)
        f = Forge()
        for s in [-1, 1]:
            for j in range(7):
                h = 0.116 + 0.054 * cos(j * 0.8)
                p = V((s * (0.114 + 0.008 * sin(j)), 0.016 + 0.025 * j, 2.502))
                f.pipe([p, p + s * 0.028 * X + Y * 0.024 + Z * 0.017], 0.007, d.copper)
                lathe(
                    f,
                    p + s * 0.028 * X + Y * 0.024 + Z * 0.017,
                    (Z + 0.71 * Y + s * 0.22 * X).normalized(),
                    [(0, 0.016), (0.076, 0.01), (h + 0.028, 0.001)],
                    d.cream,
                    13,
                )
        f.finish("Armet • Wolf teeth")

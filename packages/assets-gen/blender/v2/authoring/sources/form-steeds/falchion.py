"""Steppe weapons. Every dimension is measured along the actual closed palm."""

from math import cos, pi, sin

import deel as d
from cavalier_motion import GRIP, NORMAL, SHAFT, SPAN
from mathutils import Vector as V
from regalia import Forge, angles, lathe, seq

P, A, W, N = map(V, [GRIP, SHAFT, SPAN, NORMAL])
E = -W


def curved(heavy):
    f = Forge()
    lathe(
        f,
        P,
        A,
        [
            (-0.115, 0.003),
            (-0.108, 0.025),
            (-0.092, 0.024),
            (-0.073, 0.016),
            (0.074, 0.016),
            (0.086, 0.028),
            (0.097, 0.024),
        ],
        d.k.hide,
    )
    for z in [-0.097, 0.061, 0.09]:
        lathe(
            f,
            P + z * A,
            A,
            [(-0.006, 0.018), (-0.005, 0.027), (0.005, 0.027), (0.006, 0.021)],
            d.copper,
        )
    for z in seq(15, -0.077, 0.058):
        f.pipe(
            [P + A * z + 0.016 * (E * cos(a) - N * sin(a)) for a in angles(20)],
            0.0018,
            d.sable,
            True,
            7,
        )
    for sign in [1, -1]:
        p = P + A * 0.088
        q = p + sign * E * (0.12 if heavy else 0.087)
        f.pipe([p, q - 0.018 * sign * E, q + 0.022 * A * sign], 0.013, d.copper)
        f.stud(q + 0.023 * A * sign, 0.017, d.copper)
    d.k.done(f, "Lance • shaft sabre", "hand_r")
    f = Forge()
    # Broad cutting bevel, recessed fuller, blunt spine. Keep the sweep aft
    # of the cutting edge so it cannot visibly reverse direction in contact.
    length = 0.947 if heavy else 0.824
    rows = []
    for t in seq(87):
        r = 0.024 * (1 - 0.27 * t + 0.25 * t**6) * (1 - t**15) + 0.0002
        p = P + A * (0.09 + t * length) - E * (0.216 if heavy else 0.156) * t**2.14
        rows.append(
            [
                p + r * (N * x + E * y)
                for x, y in [
                    (0, 1.27),
                    (-0.29, 0.07),
                    (-0.19, -0.17),
                    (-0.29, -0.56),
                    (-0.29, -0.91),
                    (0.29, -0.91),
                    (0.29, -0.56),
                    (0.19, -0.17),
                    (0.29, 0.07),
                ]
            ]
        )
    f.panel(rows, d.k.iron, True, True)
    for j in [2, -2]:
        f.pipe([r[j] for r in rows[:-12]], 0.0028, d.pewter)
    if heavy:
        for j in [3, -3]:
            f.pipe([r[j] for r in rows[:-35]], 0.0018, d.copper)
    d.k.done(f, "Lance • shaft blade", "hand_r")


def spear(mounted):
    f = Forge()
    b = 0.935 if mounted else 0.857
    length = 1.621 if mounted else 1.481
    lathe(
        f,
        P,
        A,
        [
            (-b - 0.047, 0.001),
            (-b, 0.028),
            (-b + 0.054, 0.021),
            (-0.079, 0.016),
            (0.079, 0.016),
            (0.161, 0.022),
            (length, 0.017),
        ],
        d.roan,
    )
    lathe(
        f,
        P,
        A,
        [(-0.076, 0.015), (-0.068, 0.017), (0.068, 0.017), (0.076, 0.015)],
        d.sable,
    )
    for z in [-b, -b + 0.016, -0.09, 0.087, 0.165, length - 0.088, length - 0.034]:
        lathe(
            f,
            P + z * A,
            A,
            [(-0.011, 0.016), (-0.008, 0.024), (0.008, 0.024), (0.011, 0.016)],
            d.copper,
            16,
        )
    d.k.done(f, "Lance • shaft of horn", "hand_r")
    f = Forge()
    start = P + A * length
    profile = [
        (-0.058, 0.016),
        (-0.036, 0.026),
        (-0.004, 0.021),
        (0.018, 0.055),
        (0.119, 0.038),
        (0.318, 0.003),
    ]
    f.panel(
        [
            [start + z * A + r * (W * cos(a) - N * sin(a)) for a in angles(3)]
            for z, r in profile
        ],
        d.k.iron,
    )
    f.pipe([start + z * A + r * W for z, r in profile], 0.002, d.copper)
    d.k.done(f, "Lance • shaft spearhead", "hand_r")


def banner(heavy):
    length = 1.31 if heavy else 1.04
    height = 0.767 if heavy else 0.575

    def wing(u, v, r=0):
        cut = 0.31 * (1 - abs(2 * v - 1)) if not heavy else 0.09 * sin(pi * v * 4) ** 2
        y = length * u - cut * u**4
        z = 1.458 - height * (1 - v) - 0.164 * y**1.87
        return P + z * A + (0.022 + y) * W + N * (r + 0.072 * y * sin(7 * y + 2 * v))

    f = Forge()
    rows = [[wing(u, v) for u in seq(90)] for v in seq(64)]
    f.panel(rows, d.blue, False)
    d.k.done(f, "Lance • swallowtail silk", "hand_r", 0.002)
    f = Forge()
    for j in [0, 4, -5, -1]:
        f.pipe(rows[j], 0.012, d.copper if j in [0, -1] else d.cream)
    for j in [0, -1]:
        f.pipe([r[j] for r in rows], 0.013, d.copper)
    for v in seq(6, 0.04, 0.96):
        c = wing(0, v)
        f.pipe([c + W * 0.01, c - W * 0.045], 0.018, d.copper)
    d.k.done(f, "Lance • Wind braid", "hand_r")
    f = Forge()
    for s in [-1, 1]:
        uv = [(0.16, 0.5), (0.375, 0.863), (0.585, 0.5), (0.375, 0.137)]
        f.pipe([wing(u, v, s * 0.012) for u, v in uv], 0.023, d.cream, True)
        for side in [-1, 1]:
            f.pipe(
                [
                    wing(0.375 + side * u, v, s * 0.018)
                    for u, v in [
                        (0, 0.309),
                        (0.12, 0.565),
                        (0.268, 0.71),
                        (0.295, 0.57),
                        (0.238, 0.50),
                        (0.23, 0.578),
                    ]
                ],
                0.019,
                d.copper,
            )
        f.stud(wing(0.375, 0.585, s * 0.016), 0.043, d.cream)
    d.k.done(f, "Lance • Wind glyph", "hand_r")


def equip(unit):
    if unit.tool == "sabre":
        curved(unit.code == "Wolf")
    else:
        spear(unit.mount != "camel")
        if unit.tool == "banner":
            banner(unit.grade == 3)

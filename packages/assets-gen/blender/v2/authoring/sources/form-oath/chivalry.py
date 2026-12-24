"""A visor with real breathing ports and two ranks of curled ostrich plumes."""

import itertools
from math import cos, exp, pi, sin
from random import Random

from mathutils import Vector as V
from regalia import (
    Forge,
    X,
    Y,
    Z,
    angles,
    cloth,
    disk,
    dyes,
    insignia,
    lathe,
    paint,
    seq,
)


def helmet():
    steel, gold, _dark, light = dyes()
    void = paint("Blackened interior", (0.005, 0.003, 0.002), 0.08, 0.87)

    def dome(a, t):
        c = cos(t * 1.565)
        return V(
            (
                0.129 * sin(a) * c,
                -0.054 - 0.159 * cos(a) * c,
                1.648 + 0.168 * sin(t * 1.565) + 0.036 * cos(a) * c + 0.018 * t**5,
            )
        )

    def visor(u, v):
        a = 1.43 * u
        r = 1 - 0.21 * (1 - v) ** 2
        return V(
            (
                0.133 * r * sin(a),
                -0.063 - r * (0.172 * cos(a) + 0.042 * exp(-abs(3 * u))),
                1.497 + 0.053 * abs(u) + v * (0.162 - 0.043 * abs(u)) + 0.018 * (1 - v) * u * u,
            )
        )

    f = Forge()
    f.panel([[dome(a, t) for a in angles(88)] for t in seq(38)], steel)
    f.panel(
        [
            [V((w * sin(a), -0.04 - r * cos(a), z)) for a in angles(84)]
            for z, w, r in [
                (1.435, 0.108, 0.117),
                (1.49, 0.117, 0.134),
                (1.54, 0.102, 0.14),
                (1.61, 0.121, 0.147),
                (1.69, 0.124, 0.145),
            ]
        ],
        void,
    )
    f.panel(
        [
            [
                V(
                    (
                        (0.135 - 0.028 * sin(t * pi)) * sin(a),
                        -0.044 - (0.166 - 0.043 * sin(t * pi)) * cos(a),
                        1.49 + 0.18 * t + 0.022 * cos(a),
                    )
                )
                for a in seq(58, 1.23, 5.053)
            ]
            for t in seq(24)
        ],
        steel,
        False,
    )
    # Cut twelve round vents on each cheek into the tapered visor.
    for sign in [-1, 1]:
        us = [0, 0.078, 0.212, 0.346, 0.48, 0.64, 1]
        vs = [0, 0.13, 0.296, 0.462, 0.628, 0.794, 1]
        for i, (a, b) in enumerate(itertools.pairwise(us)):
            for j, (c, d) in enumerate(itertools.pairwise(vs)):
                if 1 <= i <= 3 and 1 <= j <= 4:
                    rows = []
                    for t in seq(5):
                        ring = []
                        for q in angles(24):
                            m, n = cos(q), sin(q)
                            k = 0.5 / max(abs(m), abs(n))
                            ring.append(
                                visor(
                                    sign * (a + b + (b - a) * m * 2 * (0.254 + t * (k - 0.254))) * 0.5,
                                    (c + d + (d - c) * n * 2 * (0.262 + t * (k - 0.262))) * 0.5,
                                )
                            )
                        rows.append(ring)
                    f.panel(rows, steel, True, sign > 0)
                else:
                    f.panel(
                        [[visor(sign * u, v) for u in seq(8, a, b)] for v in seq(6, c, d)],
                        steel,
                        False,
                        sign < 0,
                    )
    f.finish("Armet • ocular and 24 pierced vents", 0.003)
    f = Forge()
    for i in [0, 1]:
        f.pipe([visor(u, i) for u in seq(84, -1, 1)], 0.0043, gold)
    f.pipe([visor(0, v) for v in seq(24)], 0.004, light)
    f.pipe([dome(a, 0) for a in angles(95)], 0.0047, gold, True)
    for a in angles(4):
        f.pipe([dome(a, t) for t in seq(40)], 0.0038, gold)
        for t in [0.1, 0.42, 0.68]:
            f.stud(dome(a, t), 0.005, light)
    for s in [1, -1]:
        f.pipe([visor(s, t) for t in seq(18)], 0.003, gold)
        disk(f, visor(s, 0.877), X * s, 0.024)
    for i in range(3):

        def gorget(a, t, i=i):
            r = 0.194 - i * 0.026 - 0.024 * t
            return V(
                (r * sin(a), -0.035 - r * cos(a), 1.397 + 0.037 * sin(a) ** 2 + 0.037 * i + 0.057 * t)
            )

        f.panel([[gorget(a, t) for a in angles(88)] for t in seq(9)], steel)
        f.pipe([gorget(a, 0) for a in angles(88)], 0.005, gold, True)
    lathe(
        f,
        V((0, -0.054, 1.827)),
        Z,
        [(0, 0.036), (0.012, 0.033), (0.025, 0.023), (0.041, 0.031), (0.049, 0.031)],
        gold,
    )
    f.finish("Armet • pivots & articulated gorget", 0.002)


def plumes():
    rng = Random(21)
    f = Forge()
    colors = [
        paint("Cobalt " + str(i), c, 0, 0.53, 377)
        for i, c in enumerate(
            [
                (0.01, 0.023, 0.112),
                (0.024, 0.055, 0.205),
                (0.033, 0.063, 0.231),
                (0.012, 0.026, 0.109),
                (0.66, 0.31, 0.048),
            ]
        )
    ]
    for i in range(23):
        s = rng.uniform(-1, 1)
        mat = colors[4 if i in (6, 13, 15) else i % 4]
        p = V((0.019 * s, -0.056, 1.851))
        w = rng.uniform(0.31, 0.477)
        h = rng.uniform(0.153, 0.287)
        drop = rng.uniform(0.07, 0.26)

        def spine(t, drop=drop, h=h, p=p, s=s, w=w):
            return p + V(
                (
                    s * (0.112 * t + 0.025 * sin(t * 4)),
                    w * (1 - cos(t * pi * 0.54)),
                    h * sin(pi * 0.83 * t) - drop * t**3,
                )
            )

        f.pipe([spine(t) for t in seq(38)], 0.002, mat, n=6)
        for sign in [1, -1]:
            rows = []
            for j in range(91):
                t = j / 90
                v = (spine(t + 0.002) - spine(t)).normalized()
                tip = v.cross(X).normalized()
                span = (
                    0.053
                    * (sin(pi * t) ** 0.58)
                    * sign
                    * (0.94 + 0.07 * sin(28 * t) + rng.uniform(-0.13, 0.11))
                )
                if j % 7 == 1:
                    span *= rng.uniform(0.47, 0.98)
                rows.append(
                    [
                        spine(t)
                        + span * ((tip + X * (s * 0.7 + 0.42)) * a)
                        + abs(span) * (v * 0.86 * a**1.4 - Z * 0.32 * a * a)
                        for a in seq(5)
                    ]
                )
            f.panel(rows, mat, False)
    f.finish("Panache • cobalt & saffron vanes")


LANCE = V((0.037, 0.091, 1)).normalized()


def standard(h):
    steel, gold, dark, _bright = dyes()
    blue, ivory, braid, leather = cloth()
    axis = LANCE
    f = Forge()
    lathe(
        f,
        h,
        axis,
        [
            (-1.69, 0.001),
            (-1.68, 0.022),
            (-0.17, 0.028),
            (-0.12, 0.0158),
            (0.13, 0.0158),
            (0.15, 0.031),
            (0.24, 0.037),
            (0.41, 0.022),
            (0.88, 0.017),
        ],
        leather,
    )
    for t in [-1.69, -0.135, 0.135, 0.243, 0.543, 0.835, 0.885]:
        r = 0.029 if t <= 0.15 else (0.038 if t < 0.3 else 0.024)
        lathe(
            f,
            h,
            axis,
            [(t - 0.009, r), (t - 0.007, r + 0.002), (t + 0.007, r + 0.002), (t + 0.009, r)],
            gold,
        )
    lathe(f, h, axis, [(0.89, 0.015), (0.91, 0.033), (0.928, 0.043), (1.082, 0.0005)], steel, 6)
    for i in range(28):
        f.pipe(
            [h + axis * (-0.12 + 0.009 * i) + 0.0153 * (X * sin(a) + Y * cos(a)) for a in angles(18)],
            0.0015,
            dark,
            True,
            n=6,
        )
    f.finish("Lance • ash shaft & coronel")
    f = Forge()

    def clothpt(t, v):
        w = 0.529 * (1 - 0.319 * (1 - abs(v * 2 - 1)) ** 2 * t**3)
        return (
            h
            + axis * (0.548 + 0.28 * v - 0.08 * t)
            + V((0.306 * t + 0.034 * sin(t * 10 + v), 0.72 * t * w, 0.022 * sin(t * 6 + v) * t))
        )

    f.panel([[clothpt(t, v) for t in seq(62)] for v in seq(38)], blue, False)
    for i in [0, 1]:
        f.pipe([clothpt(t, i) for t in seq(60)], 0.005, braid)
    f.pipe([clothpt(1, v) for v in seq(50)], 0.004, braid)
    f.finish("Lance • swallowtail", 0.002)
    f = Forge()
    for i in [1, -1]:
        insignia(
            f, lambda x, z, i=i: clothpt(0.33 + x * 1.8, 0.5 + z * 3.55) + X * i * 0.004, 0.107, ivory
        )
    f.finish("Lance • double appliqué")

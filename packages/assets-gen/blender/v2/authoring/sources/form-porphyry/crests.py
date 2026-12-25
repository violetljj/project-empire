"""Helmet vaults, turnbacks, cheek scales and tied veils around a measured brow."""

from math import cos, pi, sin

import workshop as w
from mathutils import Vector as V
from regalia import Forge, Z, angles, lathe, seq


def headpiece(r, c, labels, scale=1):
    kind = r.helm
    metal = kind in ["vault", "kettle", "eagle"]
    linen = kind in ["coil", "linen"]
    h = {
        "soft": 0.138,
        "linen": 0.134,
        "kettle": 0.143,
        "coil": 0.129,
        "felt": 0.126,
        "eagle": 0.181,
        "vault": 0.179,
    }[kind]

    def polar(a, v):
        radius = 0.106 * (1 - v ** (1.49 if metal else 2.18)) ** 0.6 + 0.003
        return c + scale * V(
            (
                radius * sin(a),
                -0.009
                - 1.15 * radius * cos(a)
                + (0.035 if not metal else 0.008) * v * v,
                v * h + 0.006 * cos(a) * (1 - v),
            )
        )

    mat = (
        w.tin
        if metal
        else w.ivory
        if kind == "linen"
        else w.wine
        if kind == "soft"
        else w.leather
    )
    f = Forge()
    rows = [[polar(a, v) for a in angles(84)] for v in seq(32)]
    f.panel(rows, mat)
    if metal:
        for i in range(0, 84, 7):
            f.pipe([row[i] for row in rows], 0.004, w.brass)
        for p in rows[2][::4]:
            f.stud(p, 0.005, w.bright)
    for i in [0, 3]:
        f.pipe(rows[i], 0.006, w.brass if metal else w.field, True)
    if linen:
        for j in range(4):
            line = []
            for a in angles(95):
                k = 0.113 + 0.006 * sin(j * pi / 3)
                line.append(
                    c
                    + scale
                    * V(
                        (
                            k * sin(a),
                            -0.004 - 1.123 * k * cos(a),
                            0.014 + j * 0.018 + 0.013 * sin(a + j),
                        )
                    )
                )
            f.pipe(
                line, 0.017, w.ivory if j != 0 or kind == "linen" else w.wine, True, 12
            )
    if r.mounted and kind == "soft":
        # Gold thread following the six seams and an embroidered front band.
        for i in range(0, 84, 14):
            f.pipe([row[i] for row in rows[3:]], 0.0019, w.ochre)
        f.pipe(rows[5], 0.004, w.brass, True)
        for i in range(0, 84, 3):
            f.stud(rows[3][i], 0.0038, w.ivory)
    if kind == "kettle":
        lines = [
            [
                c
                + scale
                * V(
                    (
                        (0.102 + 0.063 * v) * sin(a),
                        -0.009 - (0.127 + 0.061 * v) * cos(a),
                        0.036 - 0.051 * v + 0.007 * cos(a),
                    )
                )
                for a in angles(84)
            ]
            for v in seq(10)
        ]
        f.panel(lines, w.tin, True, True)
        f.pipe(lines[-1], 0.006, w.brass, True)
    top = rows[-1][0]
    lathe(f, top, Z, [(-0.011, 0.018), (0.008, 0.017), (0.026, 0.004)], w.brass)
    w.done(f, labels[0], "head", 0.004)
    if kind == "linen":
        f = Forge()
        for side in [-1, 1]:
            lines = [
                [
                    c
                    + scale
                    * V(
                        (
                            side * (0.093 + 0.009 * sin(6 * u + 3 * v) + 0.037 * v),
                            -0.043 + 0.139 * u + 0.069 * v,
                            0.014 - 0.214 * v + 0.034 * u * v,
                        )
                    )
                    for u in seq(25)
                ]
                for v in seq(21)
            ]
            f.panel(lines, w.ivory, False, side > 0)
            f.pipe(lines[-1], 0.004, w.brass)
        if r.mounted:
            lines = [
                [
                    c
                    + scale
                    * V(
                        (
                            0.112 * sin(a),
                            -0.013 - (0.151 - 0.026 * v) * cos(a),
                            -0.064 - 0.113 * v + 0.012 * sin(a * 4 + v),
                        )
                    )
                    for a in seq(55, -1.54, 1.54)
                ]
                for v in seq(23)
            ]
            f.panel(lines, w.ivory, False, True)
            for j in [0, 4]:
                f.pipe(lines[j], 0.004, w.ochre)
        w.done(f, labels[1], "head", 0.005)
    elif metal:

        def guard(u, v, d):
            a = 1.035 + (2 * pi - 2.07) * u
            return c + scale * V(
                (
                    (0.138 - 0.033 * v + d) * sin(a),
                    0.016 - (0.148 - 0.049 * v + d) * cos(a),
                    -0.165 + 0.171 * v + 0.007 * cos(a),
                )
            )

        w.scales(labels[1], "head", guard, 11, 4)
    else:
        f = Forge()
        for j, a in enumerate(seq(34, 1.1, 5.16)):
            phi = a + 0.027 * sin(8 * j)
            f.pipe(
                [
                    c
                    + scale
                    * V(
                        (
                            (0.087 + 0.009 * sin(6 * v + j)) * sin(phi + 0.061 * v),
                            0.004 - 0.107 * cos(phi + 0.066 * v) + 0.018 * v * v,
                            0.017
                            - (0.116 + 0.024 * cos(3 * a) + 0.014 * sin(7 * j)) * v,
                        )
                    )
                    for v in seq(13)
                ],
                0.013 + 0.0012 * sin(6 * j),
                w.jet if j % 3 else w.nut,
            )
        w.done(f, labels[1], "head")
    if r.mounted and kind in ["vault", "eagle"]:
        f = Forge()
        for j in range(18):
            a = 2 * pi * j / 18
            p = top + V((0.013 * sin(a), 0.011 * cos(a), 0))
            f.pipe(
                [
                    p
                    + V(
                        (
                            0.062 * sin(a) * v,
                            0.391 * v,
                            0.272 * sin(2.93 * v) + 0.043 * sin(a) * v,
                        )
                    )
                    for v in seq(38)
                ],
                0.012,
                w.wine if kind == "vault" else w.ivory,
            )
        w.done(f, labels[2], "head")

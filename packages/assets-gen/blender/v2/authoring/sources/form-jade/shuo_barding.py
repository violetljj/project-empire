"""Shuo • nasal and flared neck guard, breast, rump and pair of silk saddle flags."""

from math import cos, exp, pi, sin

import cavalier_horse
import destrier as horse
import shuo_kit as k
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, lathe, seq
from tack import saddle


def mask():
    f = Forge()

    def bridge(u, v, d=0):
        # The edges open around both eyes instead of painting on blinders.
        h = 0.043 + 0.342 * v + 0.039 * (1 - u * u) * v
        a = u * (1.61 - 0.977 * exp(-(((h - 0.186) / 0.066) ** 2)) - 0.35 * v)
        return horse.face(h, a) + (0.019 + d + 0.018 * (1 - abs(u)) ** 7) * (
            X * sin(a) + horse.N * cos(a)
        )

    rows = [[bridge(u, v) for u in seq(64, -1, 1)] for v in seq(60)]
    f.panel(rows, k.lacquer, False, True)
    for j in (0, -1):
        f.pipe(rows[j], 0.006, k.red)
        f.pipe([r[j] for r in rows], 0.005, k.gilt)
    f.pipe([bridge(0, v) for v in seq(46)], 0.005, k.gilt)
    for s in [-1, 1]:
        f.pipe([bridge(0.84 * s, v) for v in seq(46)], 0.002, k.red)
        for v in seq(8, 0.049, 0.941):
            f.stud(bridge(0.75 * s, v), 0.004, k.gilt)
    f.finish("Bridle • Bronze brow", 0.004)
    k.sun("Bridle • Morning star", "", bridge(0, 0.166, 0.007), horse.N, 0.054)


def bard():
    def neck(u, v, d):
        a = (u - 0.5) * 4.67
        h = 1.348 + 0.458 * v + 0.15 * (1 - cos(a)) * 0.5
        return horse.neck(h, a) + (0.021 + d) * (X * sin(a) - Y * cos(a))

    k.field("Breast collar • Crinet", "", neck, 19, 7)

    def tippet(u, v, d):
        a = 3.72 * (u - 0.5)
        r = 0.399 - 0.061 * v**3 + 0.012 * cos(7 * a) + d
        h = 0.885 + 0.488 * v + 0.145 * (1 - cos(a))
        return V((r * sin(a), -0.523 - r * cos(a), h))

    k.field("Breast collar • Front scales", "", tippet, 26, 7)
    k.sun("Breast collar • Sun boss", "", V((0, -0.946, 1.184)), -Y, 0.118)
    for s in (-1, 1):

        def rump(u, v, d, s=s):
            t = u
            a = v * pi * 0.5
            width = 0.416 - 0.253 * t**4 + 0.009 * sin(t * 5) + d
            return V(
                (
                    s * width * cos(a),
                    0.269 + 0.816 * t - 0.111 * t**4 * sin(a),
                    1.324 + 0.055 * sin(t * 4) + (0.249 + d) * sin(a),
                )
            )

        k.field("Saddle • Rump", "", rump, 14, 6, s < 0)

        def flank(u, v, d, s=s):
            width = 0.422 - 0.253 * u**4 + 0.01 * sin(u * 5) + 0.022 * (1 - v) + d
            return V(
                (
                    s * width,
                    0.269 + 0.816 * u - 0.027 * (1 - v) * u,
                    1.333 + 0.055 * sin(u * 4) - (0.362 + 0.105 * sin(pi * u)) * (1 - v),
                )
            )

        k.field("Barding • Flank", "", flank, 14, 6, s < 0)

        def point(u, v, d=0, s=s):
            wave = 0.012 * sin(17 * u + v * 5) + 0.008 * sin(31 * u + v * 7)
            return V(
                (
                    s
                    * (0.487 - 0.014 * v - 0.199 * max(0, (v - 0.826) / 0.174) ** 1.62 + wave + d),
                    0.153 + 0.396 * u + 0.097 * (1 - v),
                    0.733 + 0.076 * (1 - u) + 0.844 * v - 0.045 * u + 0.062 * v**4,
                )
            )

        f = Forge()
        rows = [[point(u, v) for u in seq(60)] for v in seq(48)]
        f.panel(rows, k.team, False, s < 0)
        for i in [0, -1]:
            f.pipe(rows[i], 0.008, k.gilt)
            f.pipe([r[i] for r in rows], 0.008, k.gilt)
        for i in (1, -1):
            f.pipe(
                [
                    point(0.5 + i * x, y, 0.012)
                    for x, y in [
                        (0.01, 0.061),
                        (0.433, 0.061),
                        (0.433, 0.823),
                        (0.39, 0.823),
                        (0.39, 0.201),
                        (0.219, 0.201),
                        (0.219, 0.117),
                        (0.37, 0.117),
                        (0.37, 0.16),
                        (0.307, 0.16),
                    ]
                ],
                0.005,
                k.gilt,
            )
        for u in [0.09, 0.91]:
            p = point(u, 0)
            lathe(
                f,
                p,
                -Z,
                [(-0.016, 0.012), (0.016, 0.018), (0.027, 0.011), (0.116, 0.027), (0.117, 0.001)],
                k.red,
            )
            f.stud(p - Z * 0.02, 0.018, k.gilt)
        f.finish("Barding • Silk drop", 0.006)
        k.sun("Barding • Daystar", "", point(0.5, 0.469, 0.022), s * X, 0.125)


def tack(feet):
    cavalier_horse.bridle(
        [k.lacquer, k.iron, None, None, k.team, k.gilt, k.gilt, k.dark, k.red, k.hide]
    )
    saddle(feet)
    mask()
    bard()

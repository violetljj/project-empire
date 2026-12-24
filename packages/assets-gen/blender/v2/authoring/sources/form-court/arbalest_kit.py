"""Waxed brigandine, ribbed sallet, heraldic collar, fitted back cartridge."""

from math import cos, sin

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


def lames():
    _steel, _gold, dark, bright = dyes()
    blue, ivory, braid, hide = cloth()
    leather = paint("Chestnut lamellar", (0.182, 0.059, 0.024), 0.038, 0.48, 311, 0.39)

    def shape(a, t, d=0):
        r = 0.174 + 0.051 * sin(1.74 * t) ** 2 - 0.086 * max(0, (t - 0.85) / 0.15) ** 1.4
        h = 0.119 + 0.047 * sin(2.5 * t) ** 2 - 0.027 * t**7
        y = -0.042 + 0.011 * t
        return V(((r + d) * sin(a), y - (h + d) * cos(a), 1.069 + 0.427 * t))

    f = Forge()
    f.panel([[shape(a, t) for a in angles(88)] for t in seq(46)], dark)
    f.finish("Chest | hide lining")
    for j in range(5):
        f = Forge()

        def pad(a, u, j=j):
            t = 0.042 + 0.178 * j + 0.192 * u
            return shape(a, t, 0.009 + 0.006 * (1 - u) + 0.002 * cos(24 * a))

        rows = [[pad(a, u) for a in angles(120)] for u in seq(11)]
        f.panel(rows, leather)
        f.pipe(rows[0], 0.003, hide, True)
        f.pipe(rows[1], 0.0016, braid, True)
        for a in angles(22):
            f.stud(pad(a, 0.29), 0.0049, bright)
        f.finish("Chest | scalloped brigandine", 0.004)
    f = Forge()
    for s in [-1, 1]:
        f.pipe([shape(s * 1.025, t, 0.021) for t in seq(56, 0.05, 0.92)], 0.0085, dark)
        for t in seq(11, 0.08, 0.89):
            f.stud(shape(s * 1.025, t, 0.029), 0.0037, bright)
    f.finish("Chest | oiled seam")

    # Pointed blue plastron rises above the stock, with the cross set on the bias.
    def bib(a, t, d=0):
        z = 0.395 + 0.273 * sin(a) ** 2 + 0.086 * (1 - cos(a))
        return shape(a, z + (1 - z) * t, d + 0.028 + 0.006 * sin(a * 9 + t * 2))

    f = Forge()
    rows = [[bib(a, t) for a in angles(108)] for t in seq(28)]
    f.panel(rows, blue)
    for i in [0, 2]:
        f.pipe(rows[i], 0.0035 if not i else 0.002, braid, True)
    f.finish("Chest | pointed plastron", 0.006)
    f = Forge()

    def patch(x, z):
        a = x / 0.227
        u = 0.395 + 0.273 * sin(a) ** 2 + 0.086 * (1 - cos(a))
        return bib(a, (0.694 + z / 0.427 - u) / (1 - u), 0.006)

    insignia(f, patch, 0.089, ivory)
    f.finish("Chest | cross pattée")
    f = Forge()
    for j in range(3):
        f.panel(
            [
                [
                    V(
                        (
                            (0.139 - 0.016 * j + 0.015 * cos(t)) * sin(a),
                            -0.048 - (0.149 - 0.017 * j + 0.017 * cos(t)) * cos(a),
                            1.467
                            + j * 0.025
                            + 0.023 * sin(t)
                            - 0.014 * cos(a)
                            + 0.006 * sin(j + a * 4),
                        )
                    )
                    for a in angles(76)
                ]
                for t in seq(18, -2.6, 2.64)
            ],
            blue,
        )
    f.finish("Head | wadded collar")


def sallet():
    steel, gold, _dark, bright = dyes()
    blue, _ivory, braid, hide = cloth()

    def shell(a, t, d=0):
        r = (1 - t**2.38) ** 0.516
        return V(
            (
                (0.101 * r + d) * sin(a),
                -0.079 - (0.138 * r + d) * cos(a) + 0.003 * t,
                1.661 + 0.146 * t + 0.052 * cos(a) * (1 - t) + 0.012 * sin(a) ** 2,
            )
        )

    f = Forge()
    f.panel([[shell(a, t) for a in angles(98)] for t in seq(44, 0, 0.99999)], steel)
    f.finish("Spangenhelm • skull", 0.004)

    def brim(a, t):
        r = 0.009 + t * (0.044 - 0.012 * cos(a))
        return shell(a, 0.043, r) - Z * (0.013 + 0.029 * t + 0.008 * t * t - 0.015 * t * cos(a))

    f = Forge()
    rows = [[brim(a, t) for a in angles(106)] for t in seq(16)]
    f.panel(rows, steel, True, True)
    for row in (rows[-1], rows[0]):
        f.pipe(row, 0.0035, gold, True)
    for a in angles(22):
        f.stud(brim(a, 0.31), 0.0033, bright)
    f.finish("Spangenhelm • flared lip", 0.003)
    f = Forge()
    f.panel([[shell(a, t, 0.003) for a in angles(90)] for t in seq(6, 0.03, 0.147)], blue)
    for t in [0.03, 0.147]:
        f.pipe([shell(a, t, 0.004) for a in angles(90)], 0.0024, bright, True)
    for a in angles(4):
        f.pipe([shell(a, t, 0.002) for t in seq(31, 0.145, 0.999)], 0.0046, gold)
    for s in [-1, 1]:
        disk(f, shell(1.51 * s, 0.096, 0.003), X * s, 0.014)
    f.finish("Spangenhelm • cobalt tape")
    f = Forge()
    for s in [-1, 1]:

        def cheek(t, a, s=s):
            b = 1.063 + 0.162 * t + a * 0.933
            return V(
                (
                    s * (0.099 - 0.018 * t) * sin(b),
                    -0.068 - (0.128 - 0.028 * t) * cos(b),
                    1.661 - 0.114 * t + 0.022 * a,
                )
            )

        rows = [[cheek(t, a) for a in seq(24)] for t in seq(20)]
        f.panel(rows, hide, False, s > 0)
        f.pipe(rows[-1], 0.003, braid)
        f.pipe([r[0] for r in rows], 0.003, braid)
    f.finish("Spangenhelm • cheek guards", 0.004)


def quiver():
    _steel, gold, dark, _bright = dyes()
    blue, ivory, _braid, hide = cloth()
    p = V((0.065, 0.169, 1.048))
    axis = V((0.36, 0.034, 1)).normalized()
    u = axis.cross(Y).normalized()
    h = axis.cross(u)
    f = Forge()
    lathe(
        f,
        p,
        axis,
        [(0, 0.001), (0.017, 0.08), (0.304, 0.086), (0.432, 0.098), (0.435, 0.087), (0.4, 0.085)],
        hide,
    )
    lathe(f, p, axis, [(0.351, 0.09), (0.425, 0.099)], blue)
    for t, r in [(0.034, 0.083), (0.115, 0.084), (0.352, 0.096), (0.419, 0.103)]:
        lathe(
            f,
            p + axis * t,
            axis,
            [(-0.008, r - 0.005), (-0.004, r), (0.005, r), (0.007, r - 0.003)],
            gold,
        )
    for t in [0.049, 0.31]:
        f.pipe([p + axis * t, p + axis * t - Y * 0.084], 0.021, dark)
    f.finish("Chest | cartridge")
    for j, a in enumerate(angles(6)):
        f = Forge()
        direction = (axis + 0.102 * (u * cos(a) + h * sin(a))).normalized()
        tail = (
            p
            + axis * 0.294
            + (u * cos(a) + h * sin(a)) * 0.039
            + direction * (0.292 + 0.021 * (j % 3))
        )
        lathe(
            f,
            tail,
            direction,
            [(-0.29, 0.008), (-0.01, 0.008), (0, 0.009), (0.009, 0.001)],
            hide,
            12,
        )
        for k in angles(3):
            f.panel(
                [
                    [
                        tail
                        + direction * (t + 0.014 * d)
                        + (u * cos(k) + h * sin(k)) * (0.007 + 0.017 * d)
                        for t in [-0.119, -0.036]
                    ]
                    for d in [0, 1]
                ],
                ivory if j % 2 else blue,
                False,
            )
        f.finish("Chest | spare fletching", 0.0017)

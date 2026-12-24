"""Chanfron, jointed crinet, breast armour, lance and swallowtail."""

from math import cos, exp, pi, sin, tau

import destrier as horse
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, disk, insignia, lathe, seq
from sentinel_mail import paint


def chamfron(palette):
    silver, gold, old, white, blue, _pearl, _shadow = palette
    f = Forge()

    def face(t, v, d=0):
        top = 0.024 + 0.026 * v * v
        h = top + (0.459 - 0.044 * abs(v) - top) * t
        a = v * (
            1.304 - 0.784 * exp(-(((h - 0.18) / 0.058) ** 2)) - 0.397 * exp(-(((h - 0.445) / 0.085) ** 2))
        )
        n = horse.N * cos(a) + X * sin(a)
        return horse.face(h, a) + n * (0.022 + d + 0.018 * exp(-abs(a) * 9))

    rows = [[face(t, u) for u in seq(74, -1, 1)] for t in seq(76)]
    # +X across, then down the face -> inward. Reverse to the frontal normal.
    f.panel(rows, white, False, True)
    for line in [rows[0], rows[-1], [r[0] for r in rows], [r[-1] for r in rows]]:
        f.pipe(line, 0.0061, old)
    for s in [-1, 1]:
        f.pipe([face(t, s * 0.89, 0.002) for t in seq(75)], 0.0023, gold)
        for t in seq(15, 0.021, 0.979):
            f.stud(face(t, s * 0.865, 0.003), 0.0038, old)
        for i in range(3):
            # Temple ornaments curve over but never across the eye.
            p = face(0.113 + i * 0.033, 0.84 * s)
            q = p + X * s * (0.052 - i * 0.008) + Y * 0.024 + Z * (0.109 - 0.023 * i)
            u = (q - p).normalized()
            v = Y.cross(u)
            f.panel(
                [
                    [
                        p.lerp(q, t)
                        + X * s * 0.013 * sin(pi * t)
                        + (0.016 * (1 - t**2) + 0.0003) * (v * cos(a) + u.cross(v) * sin(a) * 0.52)
                        for a in angles(13)
                    ]
                    for t in seq(16)
                ],
                old if i == 0 else silver,
            )
    f.pipe([face(t, 0, 0.003) for t in seq(54, 0.23, 0.99)], 0.0068, gold)
    f.finish("Destrier • Eyes • Chanfron", 0.005)
    f = Forge()
    c = face(0.149, 0, 0.009)
    disk(f, c, horse.N, 0.056)
    insignia(f, lambda x, z: c + X * x - horse.D * z + horse.N * 0.018, 0.038, blue)
    f.finish("Destrier • Eyes • Sun disc")


def crinet(palette):
    silver, gold, old, white, blue, _pearl, _shadow = palette
    f = Forge()
    for j in range(8):

        def shell(t, u, j=j):
            a = u * (1.354 + 0.193 * cos(t * pi))
            h = 1.377 + 0.069 * j + 0.107 * t
            z = h + 0.066 * (abs(u) ** 1.55) - 0.028 * cos(u * pi) * (0.88 - 0.068 * j)
            p = horse.neck(z, a)
            n = X * sin(a) - Y * cos(a)
            return p + n * (0.047 - 0.021 * t + 0.004 * cos(16 * a) + 0.015 * exp(-abs(a) * 9))

        rows = [[shell(t, u) for u in seq(72, -1, 1)] for t in seq(18)]
        f.panel(rows, white if j in (0, 3, 7) else silver, False)
        f.pipe(rows[0], 0.0061, old)
        f.pipe(rows[2], 0.0027, gold)
        for s in [-1, 1]:
            f.pipe([r[0 if s < 0 else -1] for r in rows], 0.0047, gold)
            for u in [0.12, 0.44, 0.91]:
                f.stud(shell(0.19, u * s), 0.0062, old)
    f.finish("Breast collar • Crinet", 0.004)
    f = Forge()
    for i in range(4):

        def shell(t, u, i=i):
            a = u * 1.532
            return V(
                (
                    0.398 * sin(a),
                    -0.502 - 0.463 * cos(a),
                    1.065 + i * 0.082 + 0.119 * t + 0.146 * u * u - 0.092 * exp(-4 * abs(u)),
                )
            ) + (0.028 - 0.021 * t + 0.006 * cos(14 * a)) * (X * sin(a) - Y * cos(a))

        rows = [[shell(t, u) for u in seq(112, -1, 1)] for t in seq(16)]
        f.panel(rows, white if i == 2 else silver, False)
        f.pipe(rows[0], 0.008, old)
        f.pipe(rows[2], 0.003, gold)
        for u in seq(18, -1, 1):
            f.stud(shell(0.14, u), 0.006, old)
    f.finish("Breast collar • Peytral", 0.006)
    f = Forge()
    c = V((0, -1.005, 1.211))
    disk(f, c, -Y, 0.132)
    lathe(f, c, -Y, [(0.019, 0.113), (0.032, 0.098), (0.045, 0.034), (0.046, 0.003)], blue)
    insignia(
        f, lambda x, z: c + X * x + Z * z - Y * (0.048 - 0.014 * (x * x + z * z) / 0.0081), 0.088, white
    )
    f.finish("Breast collar • Pectoral seal", 0.003)


def standard(palette):
    silver, gold, old, _white, blue, pearl, _shadow = palette
    p = V((-0.5027, -0.3174, 2.0119))
    axis = V((0.037, 0.091, 1.0)).normalized()
    f = Forge()
    lathe(
        f,
        p,
        axis,
        [
            (-1.067, 0.001),
            (-1.065, 0.034),
            (-1.04, 0.038),
            (-1.01, 0.032),
            (-0.215, 0.026),
            (-0.16, 0.017),
            (0.16, 0.017),
            (0.177, 0.047),
            (0.266, 0.042),
            (1.569, 0.022),
            (1.579, 0.001),
        ],
        blue,
    )
    lathe(f, p, axis, [(0.139, 0.019), (0.183, 0.085), (0.195, 0.089), (0.208, 0.085), (0.301, 0.039)], old)
    for t, r in [
        (-1.04, 0.039),
        (-0.129, 0.026),
        (0.129, 0.026),
        (0.189, 0.091),
        (0.317, 0.048),
        (0.58, 0.044),
        (0.94, 0.034),
        (1.069, 0.034),
        (1.521, 0.029),
    ]:
        lathe(
            f, p, axis, [(t - 0.009, r * 0.72), (t - 0.006, r), (t + 0.006, r), (t + 0.009, r * 0.72)], gold
        )
    for i in range(17):
        f.pipe(
            [
                p
                + axis * (i * 0.058 + 0.328 + 0.052 * u)
                + (0.0425 - 0.015 * (i + u) / 18) * (X * cos(tau * u) + axis.cross(X) * sin(tau * u))
                for u in seq(24)
            ],
            0.004,
            old,
        )
    lathe(f, p, axis, [(1.525, 0.03), (1.574, 0.023), (1.611, 0.07), (1.849, 0.0007)], silver, 6)
    f.finish("Lance • Comet shaft")
    f = Forge()

    def silk(u, v):
        span = 0.782 - 0.256 * (1 - abs(2 * v - 1)) ** 1.25 * u**2
        return (
            p
            + axis * (1.041 + 0.449 * v - 0.11 * u**2)
            + V((0.38 * u + 0.051 * sin(9 * u + v), span * u, 0.043 * u * sin(5 * u + v)))
        )

    rows = [[silk(u, v) for u in seq(86)] for v in seq(52)]
    f.panel(rows, blue, False)
    for line in [rows[0], rows[-1], [r[-1] for r in rows]]:
        f.pipe(line, 0.0095, gold)
    for v in [0.052, 0.948]:
        f.pipe([silk(u, v) for u in seq(58)], 0.005, pearl)
    f.finish("Lance • Banner swallowtail", 0.004)
    f = Forge()
    for s in [1, -1]:
        insignia(
            f,
            lambda x, z, s=s: silk(0.321 + x * 1.16, 0.488 + z * 2.17) + s * 0.006 * X,
            0.173,
            paint("Order ivory", (0.85, 0.75, 0.56), 0, 0.61),
        )
    f.finish("Lance • Order double appliqué", 0.002)

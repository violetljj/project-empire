"""Flame-cut caparison. Bridling route is measured from the near gauntlet to both cheeks."""

from math import cos, exp, pi, sin

import bpy
import destrier as horse
import numpy as np
from cavalier_guidon import seal
from cavalier_motion import REIN
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, disk, lathe, seq
from tack import strap


def grey():
    body = bpy.data.objects["Destrier • Anatomy & coat"].data
    p = np.empty((len(body.vertices), 3), "f")
    body.vertices.foreach_get("co", p.ravel())
    x, y, z = p.T
    edge = np.clip((z - 0.27) * 2.6, 0.21, 1) * np.clip((y + 1.55) * 4.9, 0.21, 1)
    value = (0.435 + 0.069 * np.sin(12 * x + 27 * y) * np.cos(29 * z - 9 * y)) * edge
    body.color_attributes["Pigment"].data.foreach_set(
        "color",
        np.column_stack((value * 1.06, value, value * 0.96, np.ones_like(x)))
        .astype("f")
        .ravel(),
    )
    body.materials[0].diffuse_color = (0.388, 0.387, 0.379, 1)


def bridle(palette):
    _, steel, _, _, _, bronze, gold, _, braid, hide = palette
    hand = V(REIN)
    f = Forge()

    def at(h, a, d=0):
        return horse.face(h, a) + (0.013 + d) * (X * sin(a) + horse.N * cos(a))

    for h, span in [(0.061, 1.91), (0.402, pi)]:
        rows = [
            [at(t, a) for a in seq(84, -span, span)]
            for t in seq(6, h - 0.017, h + 0.017)
        ]
        f.panel(rows, hide, False, True)
        for r in [rows[0], rows[-1]]:
            f.pipe(r, 0.0028, braid)
    for s in [-1, 1]:

        def cheek(t, s=s):
            return at(0.017 + 0.493 * t, s * (1.816 + 0.314 * t + 0.11 * sin(t * pi)))

        strap(f, [cheek(t) for t in seq(58)], 0.018, s * X, True)
        for t in [0.089, 0.796]:
            disk(f, cheek(t), s * X, 0.029 if t < 0.5 else 0.021)
        p = cheek(1) - horse.N * 0.011
        f.pipe(
            [p + 0.037 * (Y * cos(a) + Z * sin(a)) for a in angles(42)],
            0.006,
            bronze,
            True,
        )
        f.pipe([p, p - s * 0.108 * X], 0.007, steel)
        for t in [0.338, 0.616]:
            f.pipe(
                [
                    cheek(t + b) + horse.N * a + s * 0.005 * X
                    for a, b in [
                        (-0.021, -0.027),
                        (0.021, -0.027),
                        (0.021, 0.027),
                        (-0.021, 0.027),
                    ]
                ],
                0.003,
                gold,
                True,
            )
        lead = Forge()
        start = p + Y * 0.037
        end = hand + s * 0.053 * Z
        # At the far side this crosses above the mane instead of taking
        # a taut shortcut through the neck. A rolled return enters the fist.
        stations = [
            (0, *start),
            (0.18, s * 0.261, -1.109, 1.553),
            (0.42, s * 0.348, -0.882, 1.614),
            (0.66, s * 0.338, -0.642, 1.777),
            (0.79, s * 0.231, -0.51, 1.913),
            (0.92, 0.069 if s < 0 else 0.182, -0.451, end.z + 0.04),
            (1, *end),
        ]
        pts = [V(horse.sample(stations, t)) for t in seq(94)]
        for i, q in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if i == 0:
                lateral = d.cross(X).normalized()
            cross = d.cross(lateral).normalized()
            lateral = cross.cross(d).normalized()
            if i == 0:
                rows = []
            rows.append(
                [
                    q + 0.013 * (lateral * cos(a) + 0.28 * cross * sin(a))
                    for a in angles(12)
                ]
            )
        lead.panel(rows, hide)
        for j in [0, 6]:
            lead.pipe([r[j] for r in rows], 0.0024, braid)
        for j in [4, 6, 17, 38]:
            lead.stud(pts[j], 0.007, bronze)
        lead.finish("Bridle • Lead leather")
    f.finish("Bridle • Sun curb", 0.003)
    f = Forge()
    lathe(
        f,
        hand,
        Z,
        [(-0.059, 0.003), (-0.052, 0.013), (0.052, 0.013), (0.059, 0.003)],
        hide,
        24,
    )
    for s in [-1, 1]:
        f.stud(hand + s * 0.053 * Z, 0.014, hide)
    f.finish("Bridle • Hand knot")


def armour(palette):
    iron, steel, _, _, team, bronze, gold, _, _braid, _hide = palette
    f = Forge()

    def cham(t, u, d=0):
        h = 0.042 + 0.429 * t - 0.099 * t**5 * abs(u)
        a = u * (
            1.296
            - 0.777 * exp(-(((h - 0.18) / 0.062) ** 2))
            - 0.349 * exp(-(((h - 0.451) / 0.071) ** 2))
        )
        return horse.face(h, a) + (0.024 + 0.019 * exp(-abs(a) * 6) + d) * (
            X * sin(a) + horse.N * cos(a)
        )

    rows = [[cham(t, u) for u in seq(80, -1, 1)] for t in seq(65)]
    f.panel(rows, iron, False, True)
    for r in [rows[0], rows[-1], [r[0] for r in rows], [r[-1] for r in rows]]:
        f.pipe(r, 0.006, gold)
    for s in [-1, 1]:
        f.pipe([cham(t, s * 0.849, 0.002) for t in seq(64)], 0.0028, bronze)
        for t in seq(12, 0.029, 0.959):
            f.stud(cham(t, s * 0.861, 0.005), 0.004, gold)
    f.pipe([cham(t, 0, 0.003) for t in seq(59, 0.313, 1)], 0.006, bronze)
    disk(f, cham(0.181, 0, 0.009), horse.N, 0.048)
    f.stud(cham(0.181, 0, 0.019), 0.022, team)
    f.finish("Destrier • Eyes • Kestrel face", 0.004)
    f = Forge()
    for j in range(6):

        def neck(t, u, j=j):
            a = u * (1.68 - 0.124 * t)
            z = (
                1.392
                + 0.083 * j
                + 0.123 * t
                + 0.137 * abs(u) ** 1.61
                - 0.023 * exp(-abs(u) * 7)
            )
            return horse.neck(z, a) + (X * sin(a) - Y * cos(a)) * (
                0.052 - 0.029 * t + 0.006 * cos(13 * a)
            )

        rows = [[neck(t, u) for u in seq(86, -1, 1)] for t in seq(19)]
        f.panel(rows, iron if j % 3 else steel, False)
        for r in [rows[0], [r[0] for r in rows], [r[-1] for r in rows]]:
            f.pipe(r, 0.0054, bronze)
        f.pipe(rows[2], 0.0022, gold)
        for u in seq(12, -0.91, 0.91):
            f.stud(neck(0.133, u), 0.005, gold)
    f.finish("Breast collar • Six leaves", 0.004)
    f = Forge()
    for j in range(3):

        def front(t, u, j=j):
            a = u * 1.84
            z = 1.013 + 0.127 * j + 0.165 * t + 0.218 * u * u - 0.079 * exp(-abs(u) * 7)
            return V((0.407 * sin(a), -0.51 - 0.41 * cos(a), z)) + (
                X * sin(a) - Y * cos(a)
            ) * (0.037 - 0.032 * t + 0.009 * cos(12 * a))

        rows = [[front(t, u) for u in seq(105, -1, 1)] for t in seq(18)]
        f.panel(rows, steel if j == 1 else iron, False)
        f.pipe(rows[0], 0.008, gold)
        f.pipe(rows[2], 0.003, bronze)
        for u in seq(16, -0.923, 0.923):
            f.stud(front(0.133, u), 0.006, gold)
    f.finish("Breast collar • Chevron", 0.006)
    f = Forge()
    p = V((0, -0.971, 1.241))
    disk(f, p, -Y, 0.123)
    lathe(
        f, p, -Y, [(0.021, 0.102), (0.031, 0.094), (0.042, 0.018), (0.043, 0.002)], team
    )
    f.finish("Breast collar • Escarbuncle")
    seal(
        lambda x, z, d: p + x * X + z * Z - (0.047 + d) * Y,
        0.078,
        1,
        palette,
        "Breast collar • Solar device",
    )


def falds(palette):
    iron, _steel, _, _, team, bronze, gold, _, braid, _hide = palette
    for s in [-1, 1]:

        def cut(t, v, d=0, s=s):
            edge = (
                0.68
                + 0.114 * abs(sin(pi * (t - 0.46) * 3.42))
                + 0.087 * cos(2 * pi * t) ** 2
            )
            fold = (1 - v) * (
                0.021 * sin(31 * t + 1.45 * v) + 0.013 * cos(19 * t - 1.7 * v)
            )
            x = 0.438 + fold - 0.039 * v - 0.33 * max(0, (t - 0.69) / 0.31) ** 2
            y = 0.191 + 0.948 * t - 0.083 * t**4 + 0.024 * (1 - v)
            return V(
                (s * (x + d), y, edge + (1.432 - edge) * v + 0.035 * sin(6 * t) * v)
            )

        f = Forge()
        rows = [[cut(t, v) for t in seq(132)] for v in seq(62)]
        f.panel(rows, team, False, s < 0)
        f.finish("Barding • Falds", 0.004)
        f = Forge()
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.007, braid)
        f.pipe(rows[0], 0.013, braid)
        f.pipe([cut(t, 0.078, 0.003) for t in seq(124)], 0.005, gold)
        for t in [0.17, 0.46, 0.753]:
            p = cut(t, 0)
            lathe(
                f,
                p,
                -Z,
                [
                    (-0.011, 0.012),
                    (0.021, 0.024),
                    (0.042, 0.016),
                    (0.118, 0.039),
                    (0.124, 0.013),
                    (0.112, 0.001),
                ],
                braid,
            )
            f.stud(p - 0.023 * Z, 0.024, bronze)
            for a in angles(12):
                f.pipe(
                    [
                        p
                        - Z * (0.04 + 0.079 * v)
                        + (X * cos(a) + Y * sin(a)) * (0.016 + 0.023 * v)
                        for v in seq(8)
                    ],
                    0.0022,
                    gold,
                )
        f.finish("Barding • Tassels")

        def sign(x, z, d, cut=cut):
            t = 0.47 + x / 0.948
            low = cut(t, 0).z
            high = cut(t, 1).z
            return cut(t, (1.109 + z - low) / (high - low), 0.013 + d)

        seal(sign, 0.217, s, palette, "Barding • Solar device")
        f = Forge()

        def rump(t, u, s=s):
            a = u * pi / 2
            return V(
                (
                    s * (0.421 - 0.267 * t**5 + 0.006 * cos(13 * a)) * cos(a),
                    0.245 + 0.813 * t - 0.102 * t * sin(a),
                    1.352 + 0.052 * cos(7 * t) + 0.25 * sin(a) - 0.05 * t**3,
                )
            )

        rows = [[rump(t, u) for t in seq(94)] for u in seq(47)]
        f.panel(rows, iron, False, s < 0)
        f.pipe(rows[0], 0.009, bronze)
        for j in [2, 4]:
            f.pipe(rows[j], 0.003, gold)
        for j in range(5):
            t = 0.091 + j * 0.208
            f.pipe([rump(t, u) + X * s * 0.003 for u in seq(35)], 0.006, bronze)
            for u in seq(8, 0.065, 0.916):
                f.stud(rump(t, u), 0.007, gold)
        f.finish("Saddle • Croupier", 0.006)


def bard(palette):
    grey()
    bridle(palette)
    armour(palette)
    falds(palette)

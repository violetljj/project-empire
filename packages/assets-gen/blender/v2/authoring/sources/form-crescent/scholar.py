"""Scholar: linen wrap, almond-shaped foliate shrine, astrolabe staff and prayer cord."""

from math import cos, pi, sin, tau
from unittest.mock import patch

import workshop as w
from mathutils import Vector as V
from regalia import Z, angles, paint, seq


def linen():
    from halberd import panel, rim, stud

    c = V((0, -0.069, 1.691))

    def cloth(a, t):
        radius = 0.113 * (1 - t**2.7) ** 0.73 + 0.001
        return c + V((radius * sin(a), -radius * 1.172 * cos(a), 0.01 + 0.143 * t))

    panel(
        "Hood",
        "head",
        w.ivory,
        [[cloth(a, t) for a in angles(92)] for t in seq(39)],
        (14, 40),
        True,
        thick=0.004,
    )
    for j in range(6):

        def coil(a, t, j=j):
            rad = (
                0.118
                + 0.009 * sin(t * pi)
                + 0.011 * sin(j * pi / 5)
                - 0.017 * (j / 6) ** 3
            )
            return c + V(
                (
                    rad * sin(a),
                    -1.143 * rad * cos(a),
                    0.007
                    + 0.017 * j
                    + 0.033 * t
                    + 0.017 * (-1) ** j * sin(a)
                    + 0.004 * cos(3 * a + j),
                )
            )

        rows = [[coil(a, t) for a in angles(98)] for t in seq(12)]
        panel("Fold", "head", w.wine if j == 2 else w.ivory, rows, (5, 39), True)
        rim(
            "Piping",
            "head",
            w.brass if j in [0, 3] else w.ivory,
            rows[0],
            0.003,
            29,
            True,
        )

    def shadow(a, t):
        radius = 0.119 + 0.011 * sin(a * 11 + t) + 0.033 * t
        return c + V(
            (
                radius * sin(a),
                -radius * cos(a) + 0.051 * t,
                0.025 - 0.316 * t + 0.067 * t * abs(sin(a)),
            )
        )

    rows = [[shadow(a, t) for a in seq(55, 1.013, tau - 1.013)] for t in seq(24)]
    panel("Shadow", "head", w.ivory, rows, (17, 28), False, True, thick=0.005)
    for k in [0, -1]:
        rim("Piping", "head", w.wine, [row[k] for row in rows], 0.004, 16)

    def collar(a, t, d=0):
        rad = 0.121 + 0.181 * (1 - t) + 0.002 * sin(19 * a + t) + d
        return V(
            (
                rad * sin(a),
                -0.036 - 0.763 * rad * cos(a),
                1.174
                + 0.338 * t
                + 0.224 * (1 - t) * abs(sin(a)) ** 1.45
                + 0.008 * sin(14 * a + 3 * t),
            )
        )

    rows = [[collar(a, t) for a in angles(106)] for t in seq(45)]
    panel("Mantilla", "spine_03", w.field, rows, (21, 51), True, thick=0.004)
    for j in (0, 2, 6, 10, -1):
        rim(
            "Cape hem",
            "spine_03",
            w.ivory if j == 2 else w.brass,
            rows[j],
            0.004,
            48,
            True,
        )
    for s in (-1, 1):
        for j in (0, 1):
            rim(
                "Flory",
                "spine_03",
                w.ochre if j else w.brass,
                [
                    collar(s * (0.021 + 0.644 * t + 0.051 * j), t, 0.006)
                    for t in seq(27)
                ],
                0.006,
                16,
            )
        for t in seq(6, 0.133, 0.701):
            stud(
                "Boss",
                "spine_03",
                collar(s * (0.021 + 0.644 * t), t, 0.011),
                0.008,
                w.ivory,
            )


def relics(m):
    import monk_relics
    from halberd import rim, stud

    x = V((0.946, 0.324, 0))
    z = Z
    base = V((-0.36, -0.3492, 1.894))
    base_panel = monk_relics.panel

    def wood(name, *rest, **kwargs):
        if name != "Reliquary":
            return base_panel(name, *rest, **kwargs)

    def cord(name, joint, mat, path, radius, n, *rest):
        if name == "Pendant" and radius < 0.0059:
            pivot = path[0].lerp(path[1], 0.5)
            path = [pivot + 0.018 * x * sin(a) + 0.022 * z * cos(a) for a in angles(22)]
            return rim(name, joint, mat, path, 0.003, 13, True)
        return rim(name, joint, mat, path, radius, n, *rest)

    with (
        patch.object(monk_relics, "panel", wood),
        patch.object(monk_relics, "rim", cord),
    ):
        monk_relics.relics(m)
    for i in range(8):
        a = tau * i / 8
        axis = x * cos(a) + Z * sin(a)
        tangent = x * sin(a) - Z * cos(a)
        points = [
            base + axis * (0.052 + 0.042 * cos(t)) + tangent * (0.021 * sin(t))
            for t in angles(33)
        ]
        rim("Reliquary", "prop_r", w.brass, points, 0.005, 18, True, False)
        stud("Boss", "prop_r", base + axis * 0.058, 0.008, w.wine)
    for s in [-1, 1]:
        stud("Jewel", "prop_r", base + s * 0.021 * z.cross(x), 0.015, w.ochre)


def fit(stage):
    import monk
    import palace

    def wool(*args):
        return paint("Qamar • raw silk", (0.421, 0.197, 0.067), 0, 0.782, 337)

    body = monk.panel

    def textile(name, joint, mat, rows, *args, **kwargs):
        if name == "Flory" and joint == "skirt":
            return None
        result = body(name, joint, mat, rows, *args, **kwargs)
        if name == "Stole":
            # Follow the actual woven grid: an eight-point star on each split hem.
            side = 1 if rows[0][0].x > 0 else -1

            def pos(a, t):
                x = 0.5 + 0.352 * t * cos(a)
                y = 0.112 + 0.053 * t * sin(a)
                u = x * (len(rows[0]) - 1)
                v = y * (len(rows) - 1)
                i, j = int(u), int(v)

                def row(k):
                    return rows[k][i].lerp(rows[k][i + 1], u - i)

                return row(j).lerp(row(j + 1), v - j) + V((side * 0.003, -0.005, 0))

            ring = [
                [pos(a, r * (0.748 + 0.252 * cos(8 * a))) for a in angles(32)]
                for r in seq(7, 0.086, 1)
            ]
            body("Flory", joint, w.ivory, ring, (4, 16), True, side > 0, thick=0.002)
        return result

    with (
        patch.object(monk, "panel", textile),
        patch.object(palace, "kalimavkion", linen),
        patch.object(monk, "relics", relics),
        patch.object(palace, "paint", wool),
    ):
        palace.priest(stage)

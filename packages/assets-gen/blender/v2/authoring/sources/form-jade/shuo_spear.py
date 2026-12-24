"""The 3.234 m shuo • counterweight, grip, socket, blade and horsehair."""

from math import cos, pi, sin

from cavalier_motion import GRIP, SHAFT
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, lathe, seq
from shuo_kit import dark, done, gilt, hide, iron, lacquer, red, vermilion


def spear():
    f = Forge()
    h, w = V(GRIP), V(SHAFT)
    x = Z.cross(w).normalized()
    y = w.cross(x)
    lathe(
        f,
        h,
        w,
        [
            (-1.075, 0.009),
            (-1.052, 0.021),
            (-0.14, 0.019),
            (-0.1, 0.0158),
            (0.1, 0.0158),
            (0.134, 0.02),
            (0.34, 0.021),
            (1.394, 0.017),
            (1.546, 0.017),
        ],
        hide,
    )
    lathe(f, h, w, [(-1.177, 0.001), (-1.063, 0.024), (-1.027, 0.025), (-0.994, 0.02)], lacquer)
    for t in [-1.041, -1.015, -0.115, 0.116, 0.138, 1.379, 1.47, 1.54]:
        r = 0.027 if t < -0.5 else 0.022
        lathe(
            f,
            h,
            w,
            [(t - 0.01, r - 0.004), (t - 0.009, r), (t + 0.009, r), (t + 0.01, r - 0.004)],
            gilt,
        )
    for j in range(26):
        f.pipe(
            [h + w * (-0.104 + j * 0.008) + 0.0155 * (x * cos(a) + y * sin(a)) for a in angles(22)],
            0.0017,
            dark,
            True,
            6,
        )
    done(f, "Lance • shaft of ash", "prop_r")
    f = Forge()
    profile = [
        (1.408, 0.02, 0.02),
        (1.493, 0.023, 0.023),
        (1.548, 0.018, 0.017),
        (1.584, 0.041, 0.014),
        (1.644, 0.044, 0.016),
        (1.943, 0.024, 0.009),
        (2.057, 0.0004, 0.0004),
    ]
    f.panel(
        [[h + w * t + x * r * cos(a) + y * d * sin(a) for a in angles(4)] for t, r, d in profile],
        iron,
    )
    f.pipe([h + w * t + y * d for t, _, d in profile[:-1]], 0.003, lacquer)
    done(f, "Lance • shaft spearhead", "prop_r")
    f = Forge()
    for j, a in enumerate(angles(22)):

        def point(t, a=a):
            return (
                h
                + w * (1.464 - (0.237 + 0.036 * cos(a * 3)) * t)
                + (x * cos(a) + y * sin(a)) * (0.024 + 0.038 * t)
                + Y * 0.11 * t * t
            )

        f.panel(
            [
                [
                    point(t) + (0.003 + 0.011 * sin(pi * t)) * (x * cos(b) - y * sin(b))
                    for b in angles(9)
                ]
                for t in seq(16)
            ],
            vermilion if j % 3 else red,
        )
    done(f, "Lance • shaft streamers", "prop_r")

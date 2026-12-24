"""Sun wheel, gilded spearhead and the triple-tailed fly."""

from math import cos, pi, sin, tau

from cavalier_motion import GRIP, NORMAL, SHAFT, SPAN
from mathutils import Vector as V
from regalia import Forge, angles, insignia, lathe, seq


def seal(at, r, sign, palette, label):
    _, _, white, _, _, _, gold, _, _, _ = palette
    crest = Forge()
    crest.pipe(
        [at(0.715 * r * cos(a), 0.715 * r * sin(a), 0) for a in angles(96)],
        r * 0.056,
        gold,
        True,
    )
    insignia(crest, lambda x, z: at(sign * x, z, r * 0.037), r, white)
    crest.panel(
        [
            [
                at(x * r * 0.15, z * r * 0.15, r * 0.062)
                for x, z in [(0, -1), (sign, 0)]
            ],
            [
                at(x * r * 0.15, z * r * 0.15, r * 0.062)
                for x, z in [(-sign, 0), (0, 1)]
            ],
        ],
        gold,
        False,
    )
    crest.finish(label, 0.001)


def weapon(palette):
    iron, steel, white, _, team, bronze, gold, dark, braid, hide = palette
    p, axis, w, n = map(V, (GRIP, SHAFT, SPAN, NORMAL))
    f = Forge()
    lathe(
        f,
        p,
        axis,
        [
            (-0.973, 0.011),
            (-0.958, 0.033),
            (-0.912, 0.027),
            (-0.239, 0.021),
            (-0.119, 0.0165),
            (0.118, 0.0165),
            (0.217, 0.032),
            (1.728, 0.021),
            (1.742, 0.013),
        ],
        hide,
    )
    lathe(
        f,
        p,
        axis,
        [(-0.122, 0.012), (-0.101, 0.0174), (0.10, 0.0174), (0.125, 0.012)],
        dark,
    )
    lathe(
        f,
        p,
        axis,
        [(0.113, 0.017), (0.127, 0.068), (0.146, 0.075), (0.19, 0.059), (0.247, 0.032)],
        bronze,
    )
    lathe(
        f,
        p,
        axis,
        [
            (-1.023, 0.001),
            (-1.005, 0.036),
            (-0.971, 0.045),
            (-0.928, 0.039),
            (-0.899, 0.026),
        ],
        iron,
    )
    for t, r in [
        (-0.976, 0.046),
        (-0.894, 0.032),
        (-0.121, 0.027),
        (0.145, 0.076),
        (0.249, 0.038),
        (0.681, 0.037),
        (1.641, 0.039),
        (1.723, 0.036),
    ]:
        lathe(
            f,
            p,
            axis,
            [
                (t - 0.013, r * 0.72),
                (t - 0.009, r),
                (t + 0.009, r),
                (t + 0.013, r * 0.72),
            ],
            gold,
        )
    for j in range(4):
        f.pipe(
            [
                p
                + axis * (0.263 + 0.409 * t)
                + 0.031
                * (n * cos(t * tau + j * pi / 2) + w * sin(t * tau + j * pi / 2))
                for t in seq(50)
            ],
            0.004,
            braid,
        )
    f.finish("Lance • shaft of walnut")
    f = Forge()
    profile = [
        (1.659, 0.023),
        (1.724, 0.029),
        (1.768, 0.083),
        (1.818, 0.069),
        (2.067, 0.0005),
    ]
    f.panel(
        [
            [p + axis * t + r * (w * cos(a) - n * 0.43 * sin(a)) for a in angles(4)]
            for t, r in profile
        ],
        steel,
    )
    for s in [-1, 1]:
        f.pipe([p + axis * t + s * r * 0.43 * n for t, r in profile], 0.004, gold)
    f.finish("Lance • shaft spearhead")
    f = Forge()
    lathe(f, p, axis, [(0.702, 0.032), (1.627, 0.032)], team)
    for h in seq(6, 0.714, 1.62):
        lathe(
            f,
            p,
            axis,
            [
                (h - 0.011, 0.03),
                (h - 0.007, 0.035),
                (h + 0.007, 0.035),
                (h + 0.011, 0.03),
            ],
            gold,
        )
    f.finish("Lance • shaft swivel")

    def fly(u, v, d=0):
        # Rectangular inboard field, pointed fly with two deep V notches.
        notch = 0.35 * abs(sin(2 * pi * v)) - 0.035 * cos(4 * pi * v) + 0.021
        a = u - notch * max(0, (u - 1.02) / 0.66) ** 1.47
        ripple = 0.072 * sin(6 * a + 2 * v) + 0.041 * sin(11 * a - 1.5 * v)
        return (
            p
            + axis * (0.724 + 0.88 * v - 0.054 * a**1.44)
            + w * (a + 0.026)
            + n * (d + min(1, a * 1.7) * ripple)
        )

    f = Forge()
    rows = [[fly(u, v) for u in seq(115, 0, 1.68)] for v in seq(76)]
    f.panel(rows, team, False)
    f.finish("Lance • swallowtail silk", 0.0018)
    f = Forge()
    for row in [rows[0], rows[-1], [r[-1] for r in rows]]:
        f.pipe(row, 0.015, braid)
    for v in [0.052, 0.948]:
        f.pipe([fly(u, v) for u in seq(90, 0, 1.66)], 0.0067, white)
    for s in [-1, 1]:
        for i in [0, 1]:
            f.panel(
                [
                    [
                        fly(
                            0.844
                            + 0.161 * i
                            + (0.387 - 0.13 * u - 0.077 * i) * (1 - abs(z)),
                            0.50 + z * (0.378 - 0.073 * i),
                            0.011 * s,
                        )
                        for u in seq(9)
                    ]
                    for z in seq(60, -1, 1)
                ],
                braid,
                False,
                s > 0,
            )
        seal(
            lambda x, z, d, s=s: fly(0.49 + x, 0.5 + z / 0.88, s * (0.011 + d)),
            0.326,
            s,
            palette,
            "Lance • Solar device",
        )
    f.finish("Lance • Arrow braid")

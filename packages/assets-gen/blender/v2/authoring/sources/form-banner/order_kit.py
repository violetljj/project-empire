"""Twin-faced swallow-tail, water reliquary and field dispensary. +Z up."""

from math import cos, pi, sin, tau

from halberd import panel, rim, seq, stud
from mathutils import Vector as V

UP = V((0, 0, 1))
STAFF = V((-0.347, -0.3452, 0))
FLY = V((-0.794, 0.608, 0))
FACE = FLY.cross(UP)
ANGLES = seq(64, 0, tau)[:-1]


def spindle(name, joint, mat, centre, rings, n=12):
    panel(
        name,
        joint,
        mat,
        [[centre + V((r * cos(a), r * sin(a), z)) for a in ANGLES] for z, r in rings],
        (len(rings), n),
        True,
    )


def standard(m):
    _clay, white, blue, gold, hide, dark, aqua = m
    j = "prop_r"
    spindle(
        "Ash",
        j,
        dark,
        STAFF,
        [
            (0.006, 0.019),
            (0.086, 0.019),
            (0.63, 0.015),
            (1.03, 0.013),
            (1.26, 0.013),
            (1.72, 0.018),
            (2.285, 0.019),
            (2.352, 0.016),
        ],
    )
    spindle("Heel", j, gold, STAFF, [(0.003, 0.001), (0.005, 0.019), (0.068, 0.022), (0.073, 0.018)])
    spindle("Leather", j, hide, STAFF, [(1.027, 0.0143), (1.275, 0.0143)])
    for z in [0.077, 1.028, 1.273, 1.687, 2.286, 2.344]:
        rim(
            "Ring",
            j,
            gold,
            [STAFF + V((0.019 * cos(a), 0.019 * sin(a), z)) for a in ANGLES],
            0.004,
            12,
            True,
        )
    rim(
        "Lash",
        j,
        dark,
        [
            STAFF + V((0.0136 * cos(t * 18 * tau), 0.0136 * sin(t * 18 * tau), 1.032 + t * 0.232))
            for t in seq(411)
        ],
        0.0008,
        80,
    )
    spindle(
        "Lip",
        j,
        gold,
        STAFF,
        [(2.301, 0.021), (2.321, 0.029), (2.339, 0.025), (2.353, 0.042), (2.366, 0.016)],
    )
    spindle(
        "Aqua",
        j,
        aqua,
        STAFF,
        [(2.362, 0.012), (2.381, 0.031), (2.405, 0.033), (2.431, 0.019), (2.465, 0.001)],
    )
    for r in (-1, 1):
        rim(
            "Ampulla",
            j,
            gold,
            [STAFF + UP * (2.345 + 0.154 * t) + FLY * (r * 0.062 * sin(pi * t**0.68)) for t in seq(68)],
            0.0095,
            18,
            trim=False,
        )
    stud("Seal", j, STAFF + UP * 2.494, 0.013, gold)

    def fly(x, h, offset=0):
        # Horizontal reed supports the top edge. The cleft hangs from its own warp.
        scallop = 0.144 * (1 - abs(2 * x - 1)) * (1 - h) ** 5
        curl = (0.027 * sin(8.8 * x + 2 * h) + 0.021 * sin(13 * x - 1.4 * h)) * (1 - h) * (0.44 + x)
        return (
            STAFF
            + FLY * (0.021 + 0.592 * x)
            + UP * (1.649 + 0.621 * h + scallop - 0.014 * x)
            + FACE * (offset + curl)
        )

    rim(
        "Yard",
        j,
        gold,
        [STAFF + FLY * x + UP * (2.280 - 0.024 * x) for x in seq(24, -0.05, 0.64)],
        0.013,
        6,
        trim=False,
    )
    for x in [-0.05, 0.64]:
        stud("Stop", j, STAFF + FLY * x + UP * (2.28 - 0.024 * x), 0.02, gold)
    for z in [1.69, 1.94, 2.23]:
        rim(
            "Tie",
            j,
            gold,
            [STAFF + FLY * (0.025 + 0.049 * cos(a)) + UP * z + FACE * 0.025 * sin(a) for a in ANGLES],
            0.007,
            12,
            True,
        )
    for s in (-1, 1):
        panel(
            "Silk",
            j,
            blue,
            [[fly(x, h, 0.002 * s) for x in seq(100)] for h in seq(60)],
            (16, 25),
            flip=s < 0,
        )
        for h in (0.048, 0.935):
            panel(
                "Braid",
                j,
                gold,
                [[fly(x, h + k, 0.006 * s) for x in seq(98)] for k in (-0.018, 0.018)],
                (2, 23),
                flip=s < 0,
            )
        for x in (0.035, 0.964):
            panel(
                "Braid",
                j,
                gold,
                [[fly(x + k, h, 0.006 * s) for k in (-0.021, 0.021)] for h in seq(62)],
                (13, 2),
                flip=s < 0,
            )

        def badge(x, z, s=s):
            return fly(0.50 + x, 0.526 + z, 0.009 * s)

        def drop(u, t, badge=badge):
            return badge(0.135 * u * (0.009 + sin(pi * t**0.581) ** 0.93), -0.115 + 0.418 * t)

        panel(
            "Spring",
            j,
            white,
            [[drop(u, t) for u in seq(26, -1, 1)] for t in seq(42)],
            (15, 7),
            flip=s < 0,
        )
        for side in (-1, 1):

            def wing(u, t, side=side, badge=badge):
                a = (1 - t) ** 2
                b = 2 * t * (1 - t)
                c = t * t
                x = 0.013 * a + (0.362 - 0.193 * u) * b + (0.408 - 0.213 * u) * c
                z = (-0.235 + 0.082 * u) * a + (-0.20 + 0.112 * u) * b + (0.197 - 0.103 * u) * c
                return badge(side * x, z)

            panel(
                "Wing",
                j,
                white,
                [[wing(u, t) for u in seq(17)] for t in seq(50)],
                (15, 6),
                flip=side * s > 0,
            )

            def pinion(u, t, side=side, badge=badge):
                return badge(
                    side * (0.24 + 0.181 * t + 0.049 * u * (1 - t * 0.985)),
                    -0.19 + 0.206 * t + 0.05 * u * (1 - t * 0.985),
                )

            panel(
                "Quill",
                j,
                white,
                [[pinion(u, t) for u in seq(5, -1, 1)] for t in seq(16)],
                (6, 4),
                flip=side * s < 0,
            )
    for x in (0, 1):
        rim("Binding", j, gold, [fly(x, h) for h in seq(52)], 0.0045, 11)
    rim("Binding", j, gold, [fly(x, 0) for x in seq(94)], 0.005, 26)


def dispensary(m):
    _clay, _white, _blue, gold, hide, dark, aqua = m
    j = "pelvis"
    o = V((0.132, -0.188, 0.958))
    cross = V((0.861, 0.509, 0.0))
    front = cross.cross(UP)

    def shape(a, t):
        def root(v):
            return (1 if v > 0 else -1) * abs(v) ** 0.428

        w = 0.84 + 0.16 * sin(t * pi) ** 0.31
        return (
            o
            + 0.113 * w * root(cos(a)) * cross
            - 0.053 * w * root(sin(a)) * front
            + UP * (-0.084 + 0.154 * t)
        )

    panel("Pouch", j, dark, [[shape(a, t) for a in ANGLES] for t in seq(29)], (9, 25), True, thick=0.006)
    for k in (0, 1):
        panel(
            "Base",
            j,
            dark,
            [[(o + UP * (-0.084 + 0.154 * k)).lerp(shape(a, k), t) for a in ANGLES] for t in (0.001, 1)],
            (2, 25),
            True,
            flip=k > 0,
        )

    def flap(u, t):
        z = 0.089 * sin(t * pi / 1.65) - 0.024 * (1 - t) ** 3 * (1 - abs(u))
        return o + 0.118 * u * cross + front * (0.062 - 0.028 * abs(u) ** 5 - 0.115 * t**3) + UP * z

    panel(
        "Pouch flap",
        j,
        hide,
        [[flap(u, t) for u in seq(51, -1, 1)] for t in seq(42)],
        (9, 18),
        thick=0.007,
    )
    rim("Welt", j, gold, [flap(u, 0.05) for u in seq(52, -1, 1)], 0.0026, 17)
    for x in (-0.046, 0.046):
        panel(
            "Strap",
            j,
            hide,
            [
                [o + cross * (x + u) + front * 0.068 + UP * h for u in (-0.013, 0.013)]
                for h in (-0.063, 0.061)
            ],
            (2, 2),
            thick=0.004,
        )
        rim(
            "Buckle",
            j,
            gold,
            [
                o + cross * (x + 0.019 * u) + front * 0.074 + UP * (0.016 * h - 0.01)
                for u, h in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ],
            0.0045,
            4,
            True,
        )
        stud("Rivet", j, o + cross * x + front * 0.073 - UP * 0.043, 0.005, gold)
    jar = V((-0.058, -0.235, 0.958))
    spindle(
        "Bottle",
        j,
        aqua,
        jar,
        [
            (-0.060, 0.002),
            (-0.056, 0.034),
            (-0.029, 0.045),
            (0.029, 0.044),
            (0.055, 0.024),
            (0.081, 0.022),
        ],
        16,
    )
    spindle("Stopper", j, hide, jar, [(0.077, 0.019), (0.106, 0.021), (0.108, 0.001)])
    for z, r in [(0.078, 0.024), (-0.027, 0.046), (0.025, 0.046)]:
        rim(
            "Vial wire", j, gold, [jar + V((r * cos(a), r * sin(a), z)) for a in ANGLES], 0.004, 14, True
        )
    for a in seq(5, 0, tau)[:-1]:
        rim(
            "Cage",
            j,
            dark,
            [
                jar + V((r * cos(a), r * sin(a), z))
                for z, r in [
                    (0.078, 0.022),
                    (0.031, 0.045),
                    (-0.029, 0.046),
                    (-0.057, 0.031),
                    (-0.061, 0.003),
                ]
            ],
            0.0045,
            5,
        )
    rim(
        "Sling",
        j,
        hide,
        [jar + V((0.026 * cos(t), 0.065 * sin(t), 0.087 + 0.067 * sin(t))) for t in seq(36, 0, pi)],
        0.006,
        12,
    )

"""The swallow limb is curved in plan. The foot loop stays under the projectile."""

from math import cos, pi, sin

from arbalest_stations import CATCH, FRONT, GRIP, REST, STRING
from lian_kit import dyes
from mathutils import Matrix
from mathutils import Vector as V
from nu_stations import TIP, WIDTH
from regalia import Forge, lathe, paint, seq


def make():
    ink, gold, red, team, hide = dyes()
    ash = paint("Cured mulberry", (0.169, 0.049, 0.013), 0.07, 0.39, 207, 0.4)
    horn = paint("Water buffalo", (0.025, 0.032, 0.041), 0.29, 0.32, 415, 0.21)
    steel = paint("Arrow iron", (0.362, 0.365, 0.379), 0.83, 0.29, 349, 0.26)
    cord = paint("Hemp cable", (0.54, 0.319, 0.161), 0, 0.66, 571, 0.41)
    R = Matrix(REST.tolist())
    right, back, up = R.col

    def p(x, t, z):
        return V(GRIP) + R @ V((x, -t, z))

    def timber(f, stations, mat):
        def row(t, w, b, h):
            c = min(0.006, w * 0.4, (h - b) * 0.32)
            return [
                p(x, t, z)
                for x, z in [
                    (w, b + c),
                    (w, h - c),
                    (w - c, h),
                    (-w + c, h),
                    (-w, h - c),
                    (-w, b + c),
                    (-w + c, b),
                    (w - c, b),
                ]
            ]

        f.panel([row(*s) for s in stations], mat)

    f = Forge()
    timber(
        f,
        [
            (-0.226, 0.003, 0.049, 0.056),
            (-0.223, 0.038, 0.015, 0.113),
            (-0.199, 0.04, 0.021, 0.112),
            (-0.175, 0.036, 0.044, 0.109),
            (-0.102, 0.031, 0.06, 0.121),
            (-0.036, 0.034, 0.068, 0.143),
            (0.106, 0.034, 0.076, 0.144),
            (0.424, 0.028, 0.082, 0.144),
            (0.546, 0.036, 0.076, 0.144),
            (0.617, 0.027, 0.079, 0.144),
            (0.622, 0.002, 0.1, 0.106),
        ],
        ash,
    )
    for s in (-1, 1):
        f.pipe([p(0.013 * s, t, 0.15) for t in seq(24, -0.016, 0.614)], 0.0095, ink)
        f.pipe(
            [p(s * (0.033 + 0.003 * sin(t * 9)), t, 0.116) for t in seq(38, -0.098, 0.588)],
            0.003,
            gold,
        )
    f.finish("Sword • mulberry")
    f = Forge()
    for t in (-0.192, -0.071, 0.088, 0.374, 0.499, 0.591):
        h = 0.105 if t < -0.09 else 0.14 if t >= 0 else 0.122
        timber(
            f,
            [(t + d, 0.038, 0.069, h) for d in [-0.012, 0.012]],
            gold if t > 0 else red,
        )
        for s in (-1, 1):
            f.stud(p(s * 0.038, t, 0.092), 0.005, gold)
    f.finish("Sword • inlays")
    f = Forge()
    pts = [
        p(x, t, 0.096)
        for x, t in [
            (-0.028, 0.565),
            (-0.084, 0.64),
            (-0.093, 0.733),
            (-0.087, 0.757),
            (-0.078, 0.761),
            (0.078, 0.761),
            (0.087, 0.757),
            (0.093, 0.733),
            (0.084, 0.64),
            (0.028, 0.565),
        ]
    ]
    f.pipe(pts, 0.014, ink, False, 16)
    lathe(
        f,
        p(0, 0.761, 0.096),
        right,
        [(-0.071, 0.014), (-0.066, 0.019), (0.066, 0.019), (0.071, 0.014)],
        hide,
    )
    for s in (-1, 1):
        for u in seq(3, 0.044, 0.063):
            lathe(
                f,
                p(u * s, 0.761, 0.096),
                right,
                [(-0.002, 0.019), (0, 0.021), (0.002, 0.019)],
                gold,
                16,
            )
    f.finish("Sword • foot loop")
    for j, t in enumerate([0, FRONT]):
        f = Forge()
        q = p(0, t, 0)
        lathe(
            f,
            q,
            up,
            [
                (-0.088, 0.001),
                (-0.087, 0.024),
                (-0.079, 0.024),
                (-0.06, 0.016),
                (0.056, 0.016),
                (0.066, 0.023),
                (0.091, 0.026),
            ],
            hide,
        )
        for r in [-0.074, 0.066]:
            lathe(
                f,
                q + r * up,
                up,
                [(-0.006, 0.021), (-0.004, 0.025), (0.004, 0.025), (0.006, 0.021)],
                gold,
                24,
            )
        f.pipe(
            [
                p(0.016 * cos(u), t + 0.016 * sin(u), -0.06 + 0.117 * u / (pi * 18))
                for u in seq(200, 0, pi * 18)
            ],
            0.0023,
            red,
            False,
        )
        if not j:
            f.pipe(
                [p(0, t0, z) for t0, z in [(0.014, 0.069), (0.042, 0.026), (0.046, 0.001)]],
                0.006,
                gold,
            )
            f.pipe(
                [
                    p(0, t0, z)
                    for t0, z in [
                        (0.084, 0.083),
                        (0.069, -0.051),
                        (0.046, -0.067),
                        (0, -0.083),
                    ]
                ],
                0.006,
                ink,
            )
        else:
            timber(f, [(t + d, 0.036, 0.065, 0.108) for d in [-0.042, 0.042]], ink)
        f.finish("Sword • " + ("foregrip" if j else "trigger"))
    f = Forge()
    for side in (-1, 1):
        f.pipe(
            [
                p(side * 0.022, t, z)
                for t, z in [(CATCH, 0.126), (CATCH, 0.175), (CATCH + 0.014, 0.181)]
            ],
            0.0068,
            gold,
        )
    f.finish("Sword • tooth")
    f = Forge()
    for side in (-1, 1):
        f.pipe(
            [
                p(side * 0.035, -0.003, 0.093),
                p(side * 0.035, 0.028, 0.141),
                p(side * 0.035, 0.028, 0.173),
            ],
            0.008,
            ink,
        )
        lathe(
            f,
            p(side * 0.035, 0.022, 0.113),
            side * right,
            [(-0.008, 0.022), (0.004, 0.023), (0.009, 0.018), (0.011, 0.001)],
            gold,
        )
    f.finish("Sword • cheeks")
    for side in (-1, 1):

        def arc(u, h=0, d=0, side=side):
            y = 0.546 + (TIP - 0.546) * u**2 + 0.043 * sin(2 * pi * u) - 0.045 * sin(u * pi)
            return p(side * WIDTH * u, y + d, 0.113 + (STRING - 0.113) * u + h)

        f = Forge()
        for j, length in enumerate([1, 0.86]):

            def row(u, j=j):
                w = 0.04 - 0.024 * u
                b = 0.016 - 0.008 * u
                return [
                    arc(u, h * w * (1 - 0.13 * j), b * (d - j * 1.91))
                    for h, d in [
                        (-0.86, -1),
                        (0.86, -1),
                        (1, -0.73),
                        (1, 0.73),
                        (0.86, 1),
                        (-0.86, 1),
                        (-1, 0.73),
                        (-1, -0.73),
                    ]
                ]

            f.panel(
                [row(u) for u in seq(82, 0, length)],
                horn if not j else ash,
                True,
                side < 0,
            )
        f.finish("Sword • swallow")
        f = Forge()
        for q in [0.124, 0.369, 0.664, 0.887]:
            w = 0.041 - 0.024 * q
            b = 0.017 - 0.008 * q
            for t in seq(6, q - 0.023, q + 0.023):
                f.pipe(
                    [
                        arc(t, h * w, d * b)
                        for h, d in [
                            (-1, 1),
                            (1, 1),
                            (1, -3 if q < 0.85 else -1),
                            (-1, -3 if q < 0.85 else -1),
                        ]
                    ],
                    0.004,
                    red,
                    True,
                )
        for h in (1, -1):
            f.pipe([arc(q, h * (0.04 - 0.024 * q), 0) for q in seq(71)], 0.0038, gold)
        f.stud(arc(1), 0.018, gold)
        f.finish("Sword • tendons")
        f = Forge()
        f.pipe(
            [p(0, CATCH, STRING).lerp(arc(1), t) for t in seq(28)],
            0.0058,
            cord,
            False,
            12,
        )
        f.finish("Sword • bowstring")
    f = Forge()
    butt = p(0, CATCH, STRING)
    lathe(
        f,
        butt,
        -back,
        [(0, 0.004), (0.005, 0.01), (0.57, 0.01), (0.574, 0.003)],
        ash,
        18,
    )
    lathe(
        f,
        butt,
        -back,
        [
            (0.562, 0.011),
            (0.569, 0.014),
            (0.585, 0.014),
            (0.59, 0.022),
            (0.678, 0.0001),
        ],
        steel,
        4,
    )
    for s in [-1, 1]:
        f.panel(
            [
                [butt + right * r * s - back * t for t in (a, b)]
                for a, b, r in [
                    (0.028, 0.109, 0.008),
                    (0.02, 0.143, 0.026),
                    (0.028, 0.109, 0.008),
                ]
            ],
            team,
            False,
        )
    f.finish("Sword • quarrel")

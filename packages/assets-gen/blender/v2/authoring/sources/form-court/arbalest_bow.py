"""The cranequin, prod, string, bolt and windlass share one measured bed."""

from math import cos, pi, sin

from arbalest_stations import CATCH, FRONT, GRIP, REST, STRING, TIP, WIDTH, WINCH
from mathutils import Matrix
from mathutils import Vector as V
from regalia import Forge, angles, cloth, disk, dyes, lathe, paint, seq


def make():
    steel, gold, dark, bright = dyes()
    blue, _ivory, braid, hide = cloth()
    walnut = paint("Oiled walnut", (0.175, 0.062, 0.018), 0.02, 0.41, 182, 0.58)
    horn = paint("Blued spring", (0.047, 0.048, 0.062), 0.76, 0.33, 355, 0.23)
    hemp = paint("Twisted cord", (0.32, 0.2, 0.11), 0, 0.62, 540)

    def p(x, t, z):
        return V(GRIP) + Matrix(REST.tolist()) @ V((x, -t, z))

    right, front, up = Matrix(REST.tolist()).col
    front = -front

    def sheet(f, stations, m):
        def row(t, w, b, h):
            c = 0.005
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

        f.panel([row(*station) for station in stations], m)

    f = Forge()
    sheet(
        f,
        [
            (-0.235, 0.006, 0.015, 0.035),
            (-0.233, 0.038, 0.005, 0.112),
            (-0.215, 0.042, 0.02, 0.116),
            (-0.15, 0.035, 0.056, 0.117),
            (-0.039, 0.03, 0.07, 0.146),
            (0.04, 0.036, 0.061, 0.146),
            (0.16, 0.034, 0.075, 0.146),
            (0.37, 0.032, 0.079, 0.146),
            (0.58, 0.031, 0.083, 0.146),
            (0.61, 0.03, 0.085, 0.146),
            (0.614, 0.005, 0.11, 0.123),
        ],
        walnut,
    )
    for x in [-0.017, 0.017]:
        f.pipe([p(x, t, 0.149) for t in seq(26, -0.025, 0.6)], 0.006, bright)
    for x in [-0.039, 0.039]:
        f.pipe([p(x, t, 0.107) for t in seq(36, -0.215, 0.58)], 0.003, braid)
    f.finish("Sword • walnut stock")
    f = Forge()
    for t in [-0.198, -0.065, 0.105, 0.316, 0.505, 0.579]:
        sheet(f, [(t + d, 0.038, 0.074, 0.148) for d in [-0.011, 0.011]], gold if t > 0 else horn)
        for s in [-1, 1]:
            f.stud(p(0.039 * s, t, 0.115), 0.006, bright)
    # The stirrup is forward of the prod, not part of its elastic arc.
    f.pipe(
        [p(0.088 * sin(a), 0.607 + 0.136 * cos(a), 0.106) for a in seq(40, -1.72, 1.72)],
        0.011,
        horn,
    )
    for s in [-1, 1]:
        f.pipe(
            [p(s * x, t, 0.106) for x, t in [(0.018, 0.558), (0.074, 0.573), (0.087, 0.599)]],
            0.012,
            steel,
        )
    f.finish("Sword • stirrup and lashing")
    for j, t in enumerate([0, FRONT]):
        f = Forge()
        q = p(0, t, 0)
        lathe(
            f,
            q,
            up,
            [
                (-0.089, 0.001),
                (-0.087, 0.019),
                (-0.068, 0.02),
                (-0.061, 0.016),
                (0.047, 0.016),
                (0.058, 0.023),
                (0.086, 0.024),
            ],
            dark,
            32,
        )
        for r in [-0.073, 0.062]:
            lathe(
                f,
                q + r * up,
                up,
                [(-0.006, 0.021), (-0.003, 0.023), (0.005, 0.023), (0.006, 0.019)],
                bright,
            )
        for a in seq(8, -0.056, 0.043):
            lathe(f, q + a * up, up, [(-0.002, 0.016), (0.001, 0.0168), (0.002, 0.016)], hide, 16)
        if not j:
            f.pipe(
                [p(0, t0, z) for t0, z in [(0.018, 0.065), (0.044, 0.024), (0.048, -0.001)]],
                0.006,
                steel,
            )
            f.pipe(
                [
                    p(0, t0, z)
                    for t0, z in [(0.093, 0.085), (0.074, -0.051), (0.047, -0.069), (0, -0.082)]
                ],
                0.006,
                gold,
            )
        f.finish("Sword • " + ("foregrip" if j else "trigger"))
    # Lever, cheek plates and counter-rotating mechanical details.
    axle = p(WINCH[0], -WINCH[1], WINCH[2])
    f = Forge()
    lathe(
        f,
        axle,
        right,
        [
            (-0.024, 0.001),
            (-0.023, 0.055),
            (-0.013, 0.061),
            (0.022, 0.061),
            (0.027, 0.053),
            (0.029, 0.001),
        ],
        horn,
    )
    for a in angles(20):
        v = front * cos(a) + up * sin(a)
        f.pipe([axle + v * 0.055, axle + v * 0.068], 0.008, gold)
    for a in angles(6):
        f.pipe(
            [axle - right * 0.025, axle - right * 0.025 + 0.049 * (front * cos(a) + up * sin(a))],
            0.005,
            bright,
        )
    f.pipe(
        [axle - right * 0.024 + 0.046 * (front * cos(a) + up * sin(a)) for a in angles(48)],
        0.005,
        gold,
        True,
    )
    crank = axle - right * 0.039
    f.pipe([axle, crank, crank + front * 0.053 - up * 0.074], 0.011, steel)
    lathe(
        f,
        crank + front * 0.053 - up * 0.074,
        -right,
        [(-0.006, 0.001), (0, 0.015), (0.069, 0.014), (0.072, 0.001)],
        hide,
    )
    disk(f, crank, -right, 0.017)
    f.finish("Sword • crank wheel")
    f = Forge()
    for side in [-1, 1]:
        f.pipe(
            [
                p(0.022 * side, 0.026, 0.152),
                p(0.022 * side, 0.023, 0.19),
                p(0.022 * side, 0.048, 0.193),
            ],
            0.007,
            steel,
        )
    f.finish("Sword • catch hooks")
    for s in [-1, 1]:

        def curve(q, h=0, d=0, s=s):
            return p(s * WIDTH * q, 0.555 - (0.555 - TIP) * q**2.82 + d, 0.114 + 0.055 * q + h)

        f = Forge()
        for j, length in enumerate([1, 0.77, 0.52]):

            def strip(q, j=j):
                w = (0.039 - 0.022 * q) * (1 - 0.12 * j)
                d = -j * 0.018
                return [
                    curve(q, w * h, d + v * 0.011)
                    for h, v in [
                        (-0.9, -1),
                        (0.9, -1),
                        (1, -0.8),
                        (1, 0.8),
                        (0.9, 1),
                        (-0.9, 1),
                        (-1, 0.8),
                        (-1, -0.8),
                    ]
                ]

            f.panel([strip(q) for q in seq(80, 0, length)], horn if not j else steel, True, s < 0)
        f.finish("Sword • laminated spring")
        f = Forge()
        for q in [0.13, 0.41, 0.696, 0.941]:
            w = 0.042 - 0.022 * q
            f.pipe(
                [
                    curve(q, w * h, v)
                    for h, v in [
                        (-1, 0.012),
                        (1, 0.012),
                        (1, -0.05 if q < 0.5 else -0.034),
                        (-1, -0.05 if q < 0.5 else -0.034),
                    ]
                ],
                0.006,
                bright,
                True,
            )
        f.pipe([curve(q, 0.04 - 0.022 * q, 0.008) for q in seq(48)], 0.0023, bright)
        f.stud(curve(1), 0.018, gold)
        f.finish("Sword • prod bands")
        f = Forge()
        f.pipe([p(0, CATCH, STRING).lerp(curve(1), v) for v in seq(36)], 0.0056, hemp, False, 12)
        f.finish("Sword • bowstring")
    f = Forge()
    lathe(
        f,
        p(0, CATCH, STRING),
        front,
        [(0, 0.004), (0.005, 0.011), (0.558, 0.01), (0.562, 0.001)],
        walnut,
        20,
    )
    lathe(
        f,
        p(0, CATCH, STRING),
        front,
        [(0.531, 0.008), (0.537, 0.016), (0.564, 0.016), (0.568, 0.024), (0.658, 0.0002)],
        steel,
        4,
    )
    for a in [0, pi]:
        d = cos(a) * right + sin(a) * up
        f.panel(
            [
                [p(0, CATCH + t, STRING) + d * r for t in [0.012 + u * 0.02, 0.096 + u * 0.028]]
                for u, r in [(0, 0.009), (1, 0.035)]
            ],
            blue,
            False,
        )
    f.finish("Sword • quarrel")

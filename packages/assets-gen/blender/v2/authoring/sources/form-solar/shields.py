"""Two-sided cedar boards, stone flakes and palm-indexed macuahuitl grips."""

from math import cos, sin, pi, tau
from mathutils import Vector as V
from march_arms import POINTS, forward, frame
from regalia import Forge, X, Y, Z, seq, angles, lathe
from inlay import cabochon, feather, put, bead


def club(r, d):
    _, _, wrist, grip, axis = forward(True)
    x, y, z = map(V, frame(axis, grip - wrist).T)

    def p(u, v, h):
        return V(grip) + x * u + y * v + z * h

    size = {"豹": 0.629, "鹰": 0.465, "阶": 0.581}[r.crown]
    f = Forge()
    lathe(
        f,
        V(grip),
        z,
        [
            (h, w)
            for h, w in [
                (-0.129, 0.001),
                (-0.12, 0.025),
                (-0.105, 0.026),
                (-0.092, 0.017),
                (-0.082, 0.0139),
                (0.078, 0.0139),
                (0.095, 0.023),
                (0.135, 0.023),
                (0.145, 0.005),
            ]
        ],
        d.bark,
        32,
    )
    f.pipe(
        [p(0.014 * cos(t), 0.014 * sin(t), -0.084 + 0.00124 * t) for t in seq(442, 0, 126)],
        0.00124,
        d.leather,
        n=7,
    )
    for h in (-0.099, 0.083):
        lathe(f, p(0, 0, h), z, [(-0.006, 0.015), (-0.004, 0.019), (0.006, 0.019), (0.009, 0.016)], d.gold)
    put(f, "Grip", "prop_r")
    f = Forge()
    width = 0.06 if r.crown == "豹" else 0.053

    def face(h, w, s=1):
        return p(0.022 * s, width * w, h)

    ring = [(1, 0.75), (0.84, 1), (-0.84, 1), (-1, 0.75), (-1, -0.75), (-0.84, -1), (0.84, -1), (1, -0.75)]
    f.panel(
        [
            [p(u * 0.021 * v, q * width * v, h) for u, q in ring]
            for v, h in [
                (0.31, 0.075),
                (0.53, 0.102),
                (0.812, 0.135),
                (1, 0.156),
                (1, size - 0.014),
                (0.89, size),
                (0.01, size + 0.003),
            ]
        ],
        d.leather,
    )
    for s in (-1, 1):
        for q in (-0.6, 0.6):
            f.pipe([face(h, q, s) for h in seq(32, 0.152, size - 0.036)], 0.0021, d.sun)
        for i in range(6):
            h = 0.16 + (size - 0.222) * i / 6
            f.pipe(
                [
                    face(h + k, w, s)
                    for k, w in [(0.0, -0.4), (0.033, 0.26), (0.049, -0.12), (0.036, -0.12)]
                ],
                0.003,
                d.bark,
            )
        bead(f, face(size - 0.031, 0, s), x * s, 0.016, d)
    put(f, "Cedar core", "prop_r")
    f = Forge()
    # Fitted sockets straddle both long edges. Each flake has two bevels; no floating teeth.
    n = 8 if r.crown == "豹" else 6
    span = (size - 0.168) / n
    for side in (-1, 1):
        for i in range(n):
            at = 0.149 + span * i
            reach = 0.027 + 0.003 * sin(i * 9.0)

            def tooth(k):
                h = at + k * span
                w = side * (width - 0.009)
                return [
                    p(u, w + side * v, h + span * 0.066 * joint)
                    for u, v, joint in [
                        (0.012, 0, 0),
                        (0.011, 0.01, 0),
                        (0.003, reach + 0.005, 1),
                        (0.0004, reach + 0.011, 0.44),
                        (-0.005, reach + 0.006, 0),
                        (-0.013, 0.009, 0),
                        (-0.012, 0, 0),
                    ]
                ]

            top, base = tooth(0.905), tooth(0.029)
            midway = [
                v.lerp(top[j], 0.44) + (0.003 if j in (2, 4) else 0.0007) * x for j, v in enumerate(base)
            ]
            f.panel([base, midway, top], d.glass, True, side < 0)
            for row in [top, base]:
                center = sum(row, V()) / len(row)
                f.panel(
                    [row, [v.lerp(center, 0.996) for v in row]], d.flint, True, (side > 0) != (row is top)
                )
            f.pipe([q[3] for q in [base, midway, top]], 0.00091, d.flint)
    put(f, "Obsidian", "prop_r")


def shield(r, d):
    hand = V(POINTS[True, 1][3])
    leopard = r.crown == "豹"
    radius = 0.309 if leopard else 0.262 if r.crown == "鹰" else 0.365
    base = hand - Y * 0.177 - Z * 0.016

    def pos(theta, v, h=0):
        return base + V((radius * sin(theta) * v, 0.058 * v * v - h, radius * v * cos(theta)))

    f = Forge()
    for side in (1, -1):
        f.panel(
            [[pos(a, v, side * 0.013) for a in angles(112)] for v in seq(26, 0.001, 1)],
            (d.clay if leopard else d.blue) if side == 1 else d.leather,
            True,
            side < 0,
        )
    f.panel([[pos(a, 1, v) for a in angles(112)] for v in (-0.013, 0.013)], d.bark, True, True)
    for i in range(9):
        f.pipe([pos(a, 0.38 + i * 0.07, -0.013) for a in angles(100)], 0.0026, d.flax, True)
    for rad, material in [
        (1, d.bark),
        (0.973, d.sun),
        (0.953, d.gold),
        (0.925, d.leather),
        (0.349, d.gold),
    ]:
        f.pipe(
            [pos(a, rad, 0.013) for a in angles(128)], 0.0045 if rad != 1 else 0.009, material, True, n=10
        )
    for j, a in enumerate(angles(72)):
        f.pipe(
            [pos(a + 0.023 * t, 0.956 + 0.053 * t, 0.016 * (1 - 2 * t)) for t in seq(5)], 0.0021, d.chalk
        )
    put(f, "Shield disc", "prop_l")
    f = Forge()
    for s in (-1, 1):
        rail = hand + Z * (0.107 * s)
        f.pipe([rail, rail - Y * 0.076, rail - Y * 0.154], 0.0145, d.bark, n=19)
        f.pipe(
            [rail - X * 0.123 - Y * 0.14, rail - Y * 0.153, rail + X * 0.123 - Y * 0.14],
            0.012,
            d.leather,
            n=14,
        )
        for k in (1, -1):
            lathe(f, rail - Y * 0.126 + X * (k * 0.107), -Y, [(-0.004, 0.008), (0.036, 0.009)], d.sun, 12)
    f.pipe([hand + Z * v for v in seq(20, -0.117, 0.117)], 0.0147, d.leather, n=24)
    f.pipe(
        [hand + Z * (-0.105 + t * 0.00156) + 0.0146 * (X * cos(t) + Y * sin(t)) for t in seq(530, 0, 131)],
        0.00121,
        d.flax,
    )
    put(f, "Buckle grip", "prop_l")
    f = Forge()
    if leopard:
        for j, a in enumerate(angles(23)):
            feather(
                f,
                pos(a, 0.22, 0.019),
                pos(a + 0.06, 0.9, 0.023),
                0.038,
                -Y,
                -Y * 0.009,
                d.jade if j % 2 else d.quetzal,
                d,
            )
        for i, a in enumerate(angles(18)):
            feather(
                f,
                pos(a, 0.21, 0.037),
                pos(a + 0.065, 0.697, 0.047),
                0.027,
                -Y,
                -Y * 0.008,
                d.clay if i % 2 else d.sea,
                d,
            )
        for i in range(-5, 6):
            a = pi - i * 0.134
            start = pos(a, 0.825, -0.02)
            tip = start + V((i * 0.009, 0.022, -0.228 + abs(i) * 0.016))
            feather(f, start, tip, 0.028, -Y, Y * 0.014, [d.sea, d.jade, d.quetzal][i % 3], d)
    else:
        n = 13 if r.crown == "鹰" else 8
        for j in range(n):
            a = j * tau / n
            k = tau / n
            for s in (-1, 1):
                f.panel(
                    [
                        [pos(a + s * h * k, z, 0.019 + t * 0.004) for t, h in ((0, w), (1, 0))]
                        for z, w in [(0.275, 0.23), (0.52, 0.381), (0.647, 0.224), (0.889, 0.022)]
                    ],
                    (d.sun if s == -1 else d.gold) if r.crown == "鹰" else (d.jade if s == -1 else d.mint),
                    False,
                    s > 0,
                )
            bead(f, pos(a + k * 0.5, 0.789, 0.016), -Y, 0.013, d)
    put(f, "Quetzal fringe" if leopard else "Rays", "prop_l")
    f = Forge()
    cabochon(f, d, base - (0.039 if leopard else 0.023) * Y, 0.098 if leopard else 0.091)
    put(f, "Shield heart", "prop_l")

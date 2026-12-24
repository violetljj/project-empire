"""Ember Swallow / cut felt, two plumes, hooked moustache, buff and linen."""

from math import cos, exp, pi, sin

import sentinel_arm as arm
from mathutils import Vector as V
from regalia import (
    Forge,
    Y,
    Z,
    angles,
    cloth,
    disk,
    dyes,
    finish,
    insignia,
    lathe,
    paint,
    seq,
)


def face():
    red = paint("Burnt sienna", (0.116, 0.029, 0.012), 0, 0.68, 302, 0.64)
    copper = paint("Copper hair", (0.217, 0.074, 0.023), 0, 0.71, 166, 0.48)
    f = Forge()
    for s in (-1, 1):
        # The two curls turn back into the cheeks just below the nose.
        def curl(t, a, s=s):
            x = 0.002 + 0.079 * t
            y = -0.195 + 0.038 * t * t
            z = 1.597 - 0.023 * sin(t * pi * 0.86) + 0.019 * t**6
            rad = 0.013 * sin(t * pi) ** 0.6 + 0.005 * (1 - t)
            return V((s * x, y + rad * cos(a), z + 1.2 * rad * sin(a)))

        f.panel([[curl(t, a) for a in angles(32)] for t in seq(43, 0, 0.999)], red, True, s < 0)
        for a in angles(16):
            f.pipe([curl(t, a + t) for t in seq(32, 0, 0.96)], 0.00081, copper)

        # Sideburn ending in a sculpted point at the jaw.
        def side(t, a, s=s):
            return V(
                (
                    s * (0.079 + 0.02 * cos(a) - 0.019 * t * t),
                    -0.087 + 0.055 * sin(a) * (1 - 0.71 * t) - 0.031 * t,
                    1.713 - 0.16 * t + 0.012 * sin(a),
                )
            )

        f.panel([[side(t, a) for a in angles(36)] for t in seq(35)], red, True, s > 0)
    f.finish("Head • handlebar")
    f = Forge()
    f.panel(
        [
            [
                V(
                    (
                        0.091 * sin(a),
                        -0.058 - 0.103 * cos(a),
                        1.526 + 0.162 * t + 0.014 * cos(4 * a) * (1 - t) ** 2,
                    )
                )
                for a in seq(86, 1.29, 5.0)
            ]
            for t in seq(40)
        ],
        red,
        False,
    )
    for a in seq(65, 1.29, 5):
        f.pipe(
            [
                V(
                    (
                        0.092 * sin(a + t * 0.04),
                        -0.058 - 0.106 * cos(a + t * 0.04),
                        1.526 + 0.162 * t + 0.014 * cos(4 * a) * (1 - t) ** 2,
                    )
                )
                for t in seq(21)
            ],
            0.0022,
            copper if sin(a * 11) > 0.6 else red,
        )
    f.finish("Head • nape")
    f = Forge()
    f.panel(
        [
            [
                V(
                    (
                        0.036 * sin(a) * (0.01 + sin(2.42 * t) ** 0.69),
                        -0.181 + 0.018 * cos(a) * t - 0.009 * sin(pi * t),
                        1.502 + 0.068 * t,
                    )
                )
                for a in angles(38)
            ]
            for t in seq(42)
        ],
        red,
        True,
        True,
    )
    for a in angles(68):
        f.pipe(
            [
                V(
                    (
                        0.036 * sin(a) * (0.01 + sin(2.42 * t) ** 0.69),
                        -0.182 + 0.018 * cos(a) * t - 0.009 * sin(pi * t),
                        1.502 + 0.068 * t,
                    )
                )
                for t in seq(18, 0.06, 0.98)
            ],
            0.0007,
            copper if sin(a * 7) > 0.58 else red,
        )
    f.finish("Head • pointed beard")


def hat():
    _, gold, dark, _ = dyes()
    blue, ivory, braid, _ = cloth()
    felt = paint("Raven felt", (0.027, 0.035, 0.048), 0, 0.82, 493, 0.42)
    plume = paint("Heron plumes", (0.78, 0.658, 0.452), 0, 0.61, 340, 0.25)

    def crown(a, t, d=0):
        r = 1 - 0.124 * t - 0.017 * sin(2 * pi * t) - 0.86 * t**15
        return V(
            (
                (0.117 * r + d) * sin(a) - 0.016 * t,
                -0.072 - (0.145 * r + d) * cos(a),
                1.698 + 0.121 * t + 0.009 * cos(a) + 0.005 * cos(2 * a) * t - 0.023 * t**12,
            )
        )

    f = Forge()
    f.panel([[crown(a, t) for a in angles(96)] for t in seq(54)], felt)
    f.finish("Spangenhelm • blocked felt", 0.003)
    f = Forge()

    def brim(a, t):
        lift = exp(5.18 * (sin(a) - 1))
        r = t * (0.097 - 0.041 * lift)
        return crown(a, 0.007, r) + Z * (
            0.014 * t * sin(a * 2) + 0.021 * t * t - 0.029 * t + 0.104 * lift * t**2
        )

    rows = [[brim(a, t) for a in angles(136)] for t in seq(27)]
    f.panel(rows, felt, True, True)
    f.panel([[p - Z * 0.004 for p in row] for row in rows], dark)
    f.pipe(rows[-1], 0.0043, braid, True)
    f.pipe(rows[-3], 0.00135, gold, True)
    f.finish("Spangenhelm • rolled brim")
    f = Forge()
    f.panel([[crown(a, t, 0.004) for a in angles(82)] for t in seq(16, 0.046, 0.338)], blue)
    for t in [0.054, 0.334]:
        f.pipe([crown(a, t, 0.006) for a in angles(82)], 0.0027, braid, True)
    disk(f, brim(1.133, 0.92), V((0.91, -0.425, 0.0)), 0.028)
    f.finish("Spangenhelm • company pin")
    for j in range(2):
        f = Forge()

        def centre(t, j=j):
            return V(
                (
                    0.153 + 0.036 * sin(4 * t) + 0.076 * t,
                    -0.126 + (0.34 + 0.04 * j) * t,
                    1.77 + (0.142 - 0.075 * j) * sin(t * 2.92) - 0.039 * t * j,
                )
            )

        def blade(t, u, d, j=j, centre=centre):
            w = (0.04 - 0.012 * j) * sin(pi * t) ** 0.56
            notch = 1 - 0.35 * max(0, sin(t * 55 + u * 7)) ** 16 * abs(u) ** 2
            return centre(t) + V(
                (0.39 * u * w + 0.005 * cos(u * 2) * sin(pi * t) + d, 0.016 * u, w * u * notch)
            )

        for sign in [-1, 1]:
            rows = [[blade(t, u, 0.0013 * sign) for u in seq(18, -1, 1)] for t in seq(94, 0.001, 0.999)]
            f.panel(rows, plume, False, sign > 0)
        f.pipe([centre(t) for t in seq(44)], 0.0027, braid)
        for sign in [-1, 1]:
            for t in seq(25, 0.09, 0.95):
                f.pipe([blade(t + abs(u) * 0.038, u, 0.0016) for u in seq(8, 0, sign)], 0.0007, ivory)
        f.finish("Spangenhelm • swallow plume")


def jerkin():
    _, _, _, bright = dyes()
    blue, ivory, braid, hide = cloth()
    buff = paint("Ox blood buff", (0.203, 0.071, 0.027), 0.037, 0.53, 222, 0.53)

    def form(a, t, d=0):
        r = 0.178 + 0.051 * sin(1.81 * t) ** 2 - 0.122 * t**15
        h = 0.121 + 0.043 * sin(t * 2.51) ** 2 - 0.023 * t**9
        return V(((r + d) * sin(a), -0.035 - (h + d) * cos(a), 1.056 + 0.445 * t))

    f = Forge()
    f.panel(
        [
            [form(a, t, 0.003 * cos(10 * a + 2 * t) + 0.002 * sin(t * 35)) for a in angles(136)]
            for t in seq(64)
        ],
        buff,
    )
    for a in [0, 1.05, -1.05, pi]:
        f.pipe([form(a, t, 0.004) for t in seq(40)], 0.008, hide)
        for t in seq(11, 0.087, 0.907):
            f.stud(form(a, t, 0.014), 0.0056, bright)
    f.finish("Chest | buff jerkin", 0.004)
    f = Forge()

    # A high cutout on the gun side leaves the right shoulder free.
    def cape(a, t, d=0):
        hem = 0.67 - 0.21 * sin(a) - 0.13 * sin(a) ** 2 + 0.056 * cos(a)
        v = hem + (0.985 - hem) * t
        lift = (
            0.021
            + max(0, sin(a)) ** 3 * 0.104 * (1 - t * t)
            + 0.011 * cos(12 * a + t) * (0.98 - t * 0.44)
        )
        return form(a, v, d + lift) + Z * (0.009 * cos(a * 7) + 0.017 * t)

    rows = [[cape(a, t) for a in angles(152)] for t in seq(41)]
    f.panel(rows, blue)
    for i in [0, 3]:
        f.pipe(rows[i], 0.0046 if not i else 0.0018, braid, True)
    f.finish("Chest | left half cloak", 0.004)
    f = Forge()

    def patch(x, z):
        a = 0.56 + x / 0.226
        hem = 0.67 - 0.21 * sin(a) - 0.13 * sin(a) ** 2 + 0.056 * cos(a)
        return cape(a, (0.796 + z / 0.445 - hem) / (0.985 - hem), 0.009)

    insignia(f, patch, 0.068, ivory)
    f.finish("Chest | cross pattée")
    f = Forge()
    for j in range(3):
        f.panel(
            [
                [
                    V(
                        (
                            (0.138 - 0.015 * j + 0.013 * cos(u)) * sin(a),
                            -0.049 - (0.136 - 0.011 * j + 0.014 * cos(u)) * cos(a),
                            1.483
                            + 0.022 * j
                            + 0.018 * sin(u)
                            - 0.021 * cos(a)
                            + 0.007 * sin(4 * a - j),
                        )
                    )
                    for a in angles(91)
                ]
                for u in seq(20, -2.76, 2.7)
            ],
            blue,
        )
    f.finish("Head | silk collar")


def powder():
    _, _, dark, bright = dyes()
    _, _, braid, hide = cloth()
    box = paint("Boxwood", (0.271, 0.094, 0.027), 0, 0.46, 295)

    def at(t, u=0):
        x = -0.124 + 0.284 * t + 0.82 * u
        return V(
            (
                x,
                0.099 + 0.073 * sin(pi * t) + 0.026 * t - 0.016 * sin(t * 2 * pi),
                1.093 + 0.375 * t - 0.57 * u,
            )
        )

    f = Forge()
    rows = [[at(t, u) for u in seq(10, -0.037, 0.037)] for t in seq(62)]
    f.panel(rows, hide, False, True)
    for k in [0, -1]:
        f.pipe([row[k] for row in rows], 0.003, braid)
    for t in [0.035, 0.975]:
        f.pipe([at(t), at(t) - Y * 0.091], 0.03, dark)
    f.finish("Chest | sling", 0.007)
    for i in range(7):
        t = 0.089 + i * 0.13
        p = at(t) + Y * 0.023
        axis = V((-0.42, -0.094, 1)).normalized()
        f = Forge()
        lathe(
            f,
            p,
            axis,
            [
                (-0.12, 0.001),
                (-0.113, 0.019),
                (-0.107, 0.022),
                (-0.04, 0.022),
                (-0.02, 0.018),
                (-0.017, 0.013),
                (-0.011, 0.012),
            ],
            box,
            28,
        )
        for z, r in [(-0.102, 0.023), (-0.031, 0.023), (-0.011, 0.018)]:
            lathe(
                f,
                p + axis * z,
                axis,
                [(-0.006, r - 0.003), (-0.005, r), (0.004, r), (0.006, r - 0.002)],
                bright,
                24,
            )
        f.pipe(
            [
                p - axis * 0.019 + V((0.013 * cos(a), -0.017 * sin(a), 0.038 * sin(a)))
                for a in seq(26, 0, pi)
            ],
            0.005,
            hide,
        )
        f.finish("Chest | charge")


def sleeves(rig):
    steel, gold, dark, bright = dyes()
    blue, _, braid, _ = cloth()
    for s, side in [(1, "_l"), (-1, "_r")]:
        a, b, c = [rig.pose.bones[name + side].head.copy() for name in ["upperarm", "lowerarm", "hand"]]

        def armlet(a=a, b=b, s=s):
            _, ray = arm.frame(a, b, s)
            f = Forge()

            def puff(u, t):
                r = (
                    0.079
                    + 0.031 * sin(pi * t) ** 2
                    + 0.006 * sin(13 * u + t * 4)
                    + 0.004 * cos(29 * t + 3 * u)
                )
                return b.lerp(a, t) + ray(u) * r

            rows = [[puff(u, t) for u in angles(92)] for t in seq(60, -0.08, 1.03)]
            axis, _ = arm.frame(a, b, s)
            dome = [
                [b - axis * (0.077 * sin(t)) + ray(u) * (0.081 * cos(t)) for u in angles(92)]
                for t in seq(13, 1.562, 0.34)
            ]
            f.panel(dome + rows, blue)
            for t in [0.08, 0.13, 0.63]:
                f.pipe([puff(u, t) for u in angles(92)], 0.003, braid, True)
            f.finish("Arm • slashed silk")

        finish("upperarm" + side, armlet)
        finish(
            "upperarm" + side, arm.pauldrons, a, b, s, (blue if s > 0 else steel, gold, dark, bright)
        )
        finish("lowerarm" + side, arm.cuff, b, c, s, (steel, gold, dark, bright), blue)

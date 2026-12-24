"""Pick-axe with a trenching adze behind the eye, stake scabbard and rope lashing."""

from math import cos, pi, sin, tau

from mathutils import Vector as V
from pioneer_motion import REST, frame
from regalia import (
    Forge,
    X,
    Y,
    Z,
    angles,
    cloth,
    disk,
    dyes,
    insignia,
    lathe,
    paint,
    seq,
)


def emit(f, name, bone="spine_03", thick=0):
    obj = f.finish(name, thick)
    obj["joint"] = bone
    return obj


def mattock():
    iron, gold, dark, bright = dyes()
    blue, _, braid, hide = cloth()
    wood = paint("Oiled ash", (0.335, 0.156, 0.055), 0, 0.46, 355, 0.38)
    bevel = paint("Draw filed edge", (0.58, 0.56, 0.54), 0.81, 0.27)
    origin = V(REST[:3])
    w, d, z = map(V, frame(REST[3:6], -Y - 1.43 * Z).T)
    eye = origin + 0.635 * z
    f = Forge()
    lathe(
        f,
        origin,
        z,
        [
            (-0.337, 0.001),
            (-0.337, 0.023),
            (-0.33, 0.025),
            (-0.31, 0.024),
            (-0.29, 0.019),
            (-0.267, 0.0128),
            (0.267, 0.0137),
            (0.311, 0.019),
            (0.556, 0.024),
            (0.65, 0.026),
            (0.696, 0.025),
            (0.701, 0.022),
            (0.701, 0.001),
        ],
        wood,
    )
    lathe(
        f,
        origin,
        z,
        [
            (-0.285, 0.017),
            (-0.268, 0.01396),
            (-0.064, 0.01396),
            (0.064, 0.01463),
            (0.249, 0.01463),
            (0.266, 0.016),
        ],
        hide,
    )
    for h, r, l, material in [
        (-0.318, 0.025, 0.012, gold),
        (-0.291, 0.02, 0.013, dark),
        (0.255, 0.02, 0.016, gold),
        (0.402, 0.022, 0.032, blue),
        (0.431, 0.023, 0.009, gold),
        (0.521, 0.027, 0.013, gold),
        (0.535, 0.026, 0.061, dark),
    ]:
        lathe(
            f,
            origin,
            z,
            [
                (h, r * 0.83),
                (h, r),
                (h + l * 0.08, r * 1.024),
                (h + l, r),
                (h + l, r * 0.82),
            ],
            material,
        )
    f.pipe(
        [
            origin
            + z * (-0.269 + 0.519 * u)
            + (0.01386 + 0.00067 * u) * (w * sin(36 * tau * u) + d * cos(36 * tau * u))
            for u in seq(720)
        ],
        0.00037,
        dark,
    )
    for i in range(6):
        f.pipe(
            [
                origin + z * (0.541 + 0.0094 * i) + 0.026 * (w * sin(a) + d * cos(a))
                for a in angles(34)
            ],
            0.0036,
            hide,
            True,
        )
    emit(f, "Sword • ash helve", "prop_r")
    f = Forge()
    lathe(
        f,
        eye,
        z,
        [
            (-0.056, 0.024),
            (-0.046, 0.04),
            (-0.038, 0.043),
            (0.031, 0.043),
            (0.044, 0.041),
            (0.048, 0.023),
        ],
        iron,
    )
    for h in [-0.045, 0.037]:
        lathe(
            f,
            eye,
            z,
            [(h, 0.04), (h, 0.043), (h + 0.006, 0.043), (h + 0.006, 0.04)],
            gold,
        )
    for s in (1, -1):
        disk(f, eye + w * 0.041 * s, w * s, 0.019)
        f.stud(eye + w * 0.047 * s, 0.008, bright)
    emit(f, "Sword • socket iron", "prop_r")

    # Cross-sections are eased octagons. The point descends towards the hands
    # while the transverse blade opens into a rolled lip, as on a grub hoe.
    for s in (-1, 1):
        f = Forge()
        rows = []
        for t in seq(44):
            if s == 1:
                bend = -0.067 * t * t + 0.009 * sin(t * pi)
                width = 0.023 * (1 - t) ** 0.8 + 0.0008
                depth = 0.038 * (1 - t) ** 0.73 + 0.001
            else:
                bend = -0.034 * t * t + 0.014 * sin(pi * t)
                width = 0.021 + 0.054 * t**2.8
                depth = 0.011 + 0.018 * (1 - t) ** 3 - 0.009 * t**9
            c = eye + d * (s * (0.022 + t * (0.233 if s > 0 else 0.186))) + z * bend
            rows.append(
                [
                    c + w * (width * x) + z * (depth * y * s)
                    for x, y in [
                        (-0.71, 1),
                        (0.71, 1),
                        (1, 0.48),
                        (1, -0.48),
                        (0.71, -1),
                        (-0.71, -1),
                        (-1, -0.48),
                        (-1, 0.48),
                    ]
                ]
            )
        f.panel(rows, iron)
        f.panel([rows[-1], [sum(rows[-1], V()) / 8] * 8], bevel)
        for i in range(38 * 8, 44 * 8):
            f.indices[i] = 1
        emit(f, "Sword • " + ("driving tooth" if s > 0 else "trench adze"), "prop_r")


def rack():
    steel, gold, dark, bright = dyes()
    blue, ivory, braid, leather = cloth()
    split = paint("Riven pine", (0.46, 0.274, 0.118), 0, 0.68, 256, 0.45)
    oak = paint("Barked piles", (0.17, 0.07, 0.023), 0, 0.66, 270, 0.48)
    cord = paint("Tarred flax", (0.34, 0.195, 0.084), 0, 0.77, 435, 0.48)
    # The four stakes are individually faceted, bark edge and sapwood tip
    # belong to one island so the cut survives far-index simplification.
    for j, (x, top) in enumerate(
        [(-0.123, 1.869), (-0.041, 1.976), (0.041, 1.861), (0.123, 1.782)]
    ):
        p = V((x, 0.204, 1.026))
        axis = V((x * 0.73 - 0.077, 0.082, 1))

        def pile(a, h, r, p=p, axis=axis, j=j):
            irregular = (
                1
                + 0.047 * sin(7 * a + 3 * j)
                + 0.028 * cos(6 * a + 18 * h)
                + 0.015 * sin(3 * a - 13 * h)
            )
            return p + h * axis + r * irregular * (sin(a) * X - cos(a) * Y)

        f = Forge()
        h = top - p.z
        aa = angles(18)
        cuts = [0.126 + 0.031 * cos(3 * a + j) + 0.02 * sin(7 * a) for a in aa]
        rows = [
            [pile(a, b, r) for a in aa]
            for b, r in [
                (0, 0.001),
                (0, 0.036),
                (0.01, 0.041),
                (0.213, 0.042),
                (0.452, 0.043),
            ]
        ]
        rows.append([pile(a, h - u, 0.043) for a, u in zip(aa, cuts, strict=True)])
        f.panel(rows, oak)
        # Add the chiselled point using shared vertices along the cut.
        for i in range(18):
            f.v.append(pile(aa[i], h, 0.002))
        f.m.append(split)
        for i in range(18):
            a = 90 + i
            b = 90 + (i + 1) % 18
            f.f.append((a, b, b + 18, a + 18))
            f.indices.append(1)
        emit(f, "Chest | pack split stake")
        f = Forge()
        for i, a in enumerate(aa):
            f.pipe(
                [
                    pile(a + 0.033 * sin(17 * b + j), b, 0.0426)
                    for b in seq(12, 0.461 + 0.017 * cos(i), h - cuts[i])
                ],
                0.0014,
                leather if i % 3 else cord,
            )
        emit(f, "Chest | pack cambium")

    def shell(a, t, d=0):
        def flat(v):
            return (abs(v) ** 0.43) * (1 if v > 0 else -1)

        return V(
            (
                -0.037 * t + (0.192 + 0.019 * t + d) * flat(sin(a)),
                0.212 + 0.036 * t - (0.072 + d) * flat(cos(a)),
                1.016 + 0.436 * t + 0.006 * sin(4 * a) * t,
            )
        )

    f = Forge()
    f.panel([[shell(a, t) for a in angles(68)] for t in seq(25)], leather)
    for t in [0, 0.068, 0.912, 1]:
        f.pipe([shell(a, t, 0.002) for a in angles(68)], 0.005, braid, True)
    for t in [0, 0.914]:
        f.panel(
            [[shell(a, u, 0.003) for a in angles(68)] for u in seq(4, t, t + 0.07)],
            dark,
        )
    emit(f, "Chest | pack stake sheath", thick=0.008)
    f = Forge()

    def panel(x, t, d=0):
        return V(
            (
                x - 0.04 * t,
                0.307 + 0.037 * t + d - 0.012 * (x / 0.184) ** 4,
                1.069 + t * 0.308 + 0.003 * cos(46 * x),
            )
        )

    rows = [[panel(x, t) for x in seq(42, -0.183, 0.183)] for t in seq(32)]
    f.panel(rows, blue, False, True)
    for line in (rows[0], rows[-1], [r[0] for r in rows], [r[-1] for r in rows]):
        f.pipe(line, 0.005, braid)
    for x in [-0.166, 0.166]:
        for t in [0.058, 0.942]:
            f.stud(panel(x, t, 0.002), 0.007, bright)
    emit(f, "Chest | pack company pennon", thick=0.005)
    f = Forge()
    insignia(f, lambda x, z: panel(-x, 0.5 + z / 0.308, 0.005), 0.124, ivory, braid)
    emit(f, "Chest | pack cross pattée")
    f = Forge()
    for i in range(4):
        rope = [
            shell(a, 1.057 + 0.029 * i + 0.042 * sin(a + pi * i), -0.009) - X * 0.006
            for a in angles(92)
        ]
        f.pipe(rope, 0.0078, cord, True, n=12)
        for j in range(2):
            f.pipe(
                [
                    q
                    + 0.007
                    * (
                        Z * cos(a * 30 + j * pi)
                        + V((sin(a), -cos(a), 0)) * sin(a * 30 + j * pi)
                    )
                    for q, a in zip(rope, angles(92), strict=True)
                ],
                0.0024,
                braid,
                True,
            )
    emit(f, "Chest | pack hemp lashings")

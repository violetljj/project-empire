"""Ceremonial cask: staved heartwood, clapper-shaped medallion, three tongues of fire."""

from math import cos, pi, sin

from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, cloth, dyes, insignia, lathe, paint, seq

CENTRE = V((0, -0.46, 1.182))
SPAN = 0.286


def make():
    steel, gold, dark, bright = dyes()
    navy, ivory, braid, hide = cloth()
    amber = paint("Red elm", (0.242, 0.046, 0.014), 0.03, 0.49, 165, 0.44)
    cords = paint("Old wine", (0.132, 0.025, 0.01), 0.07, 0.43, 231)
    iron = paint("Blue iron", (0.06, 0.064, 0.076), 0.74, 0.32)
    fire = paint("Coal heart", (1, 0.16, 0.013), 0.16, 0.3)
    sun = paint("Coal tip", (1, 0.69, 0.09), 0.11, 0.28)
    for m in [fire, sun]:
        shader = m.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Color"].default_value = m.diffuse_color
        shader.inputs["Emission Strength"].default_value = 0.68
    p = CENTRE

    def side(a, t, d=0):
        r = 0.192 - 0.022 * t**2 + d
        return p + V((r * sin(a), -r * cos(a), 0.212 * t))

    f = Forge()
    f.panel(
        [
            [side(a, t, -0.003 if i % 9 == 0 else 0) for i, a in enumerate(angles(144))]
            for t in seq(20, -1, 1)
        ],
        amber,
    )
    f.m.append(cords)
    f.indices = [int((i // 9 % 16) % 3 == 0) for i in range(len(f.f))]
    for j, a in enumerate(angles(16)):
        row = seq(9, a, a + pi / 8)
        rows = [
            [side(b, t, -0.003 if i in (0, 9) else 0) for i, b in enumerate(row)]
            for t in seq(20, -1, 1)
        ]

        f.pipe([r[0] for r in rows], 0.0016, dark)
        for k in (2, 5, 8):
            f.pipe([r[k] - Y * 0.0003 for r in rows], 0.00056, cords)
    f.finish("Sword • wine staves", 0.006)
    for s in [-1, 1]:
        f = Forge()
        lathe(
            f,
            p,
            s * Z,
            [(0.202, 0.166), (0.208, 0.167), (0.209, 0.112), (0.209, 0.0001)],
            hide,
            66,
        )
        lathe(
            f,
            p,
            s * Z,
            [
                (0.171, 0.176),
                (0.177, 0.186),
                (0.21, 0.181),
                (0.219, 0.181),
                (0.22, 0.161),
                (0.203, 0.157),
            ],
            gold,
            72,
        )
        lathe(
            f,
            p,
            s * Z,
            [(0.113, 0.185), (0.115, 0.192), (0.141, 0.19), (0.143, 0.179)],
            iron,
            72,
        )
        for t, d in ((0.548, 0.005), (0.665, 0.006), (0.856, 0.009), (1, 0.011)):
            f.pipe([side(a, s * t, d) for a in angles(88)], 0.0038, bright, True)
        for a in angles(18):
            f.stud(side(a, s * 0.61, 0.006), 0.0065, steel)
            f.stud(side(a, s * 0.924, 0.009), 0.004, bright)
        f.finish("Sword • bell girdle")
        f = Forge()
        q = p + X * (SPAN * s)
        radius = 0.01556 if s < 0 else 0.01455
        lathe(
            f,
            q,
            Z,
            [(-0.1, 0.017), (-0.081, radius), (0.08, radius), (0.105, 0.017)],
            dark,
            22,
        )
        for j in (-1, 1):
            v = q + j * Z * 0.093
            f.pipe(
                [
                    v,
                    v + Z * j * 0.014,
                    v + Z * j * 0.028 - X * s * 0.014,
                    p + X * s * 0.175 + Z * j * 0.129,
                ],
                0.018,
                gold,
                n=18,
            )
            lathe(
                f,
                v,
                j * Z,
                [(-0.019, 0.016), (-0.016, 0.026), (-0.006, 0.026), (0.005, 0.019)],
                bright,
            )
        f.finish("Sword • bail")
    f = Forge()
    q = p - Y * 0.19
    lathe(
        f,
        q,
        -Y,
        [
            (-0.049, 0.078),
            (-0.012, 0.117),
            (0, 0.128),
            (0.014, 0.123),
            (0.019, 0.103),
            (0.015, 0.097),
        ],
        gold,
        68,
    )
    lathe(
        f,
        q,
        -Y,
        [(0.012, 0.104), (0.021, 0.086), (0.028, 0.045), (0.03, 0.0001)],
        navy,
        60,
    )
    for a in angles(16):
        f.stud(q - Y * 0.015 + (X * sin(a) + Z * cos(a)) * 0.113, 0.005, bright)
    f.finish("Sword • sun boss")
    f = Forge()
    insignia(
        f, lambda x, z: q + V((x, -0.033 + 1.81 * (x * x + z * z), z)), 0.085, ivory
    )
    f.finish("Sword • cross pattée")
    f = Forge()
    base = p + V((0.094, -0.041, 0.208))
    lathe(f, base, Z, [(0, 0.058), (0.012, 0.05), (0.018, 0.022), (0.032, 0.024)], gold)
    f.pipe(
        [base + V((0.061 * t * t, 0, 0.027 + 0.049 * sin(1.9 * t))) for t in seq(24)],
        0.016,
        iron,
    )
    f.finish("Sword • votive lamp")
    f = Forge()
    for offset, h, w, skew, m in [
        (0, 0.138, 0.039, -0.025, fire),
        (0.032, 0.086, 0.02, 0.013, fire),
        (-0.013, 0.081, 0.023, 0.016, sun),
    ]:

        def row(t):
            c = base + V(
                (
                    0.046 + offset + 0.016 * sin(6 * t) + skew * t,
                    -0.031 if m == sun else 0.0,
                    0.066 + h * t,
                )
            )
            return [
                c + (X * cos(a) + Y * sin(a)) * w * (0.052 + sin(t**0.55 * pi))
                for a in angles(28)
            ]

        f.panel([row(t) for t in seq(28)], m)
    f.finish("Sword • ember")

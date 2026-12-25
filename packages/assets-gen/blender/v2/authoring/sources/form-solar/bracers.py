"""Warriors' leather sandals, anatomical limbs and articulated feather epaulets."""

from math import sin, cos, pi
from mathutils import Vector as V
from regalia import X, Y, Forge, seq, angles, lathe
from march_arms import POINTS
from qiang_kit import sweep
from inlay import ell, put, bead, feather


def war_arm(r, d, s):
    a, e, w = map(V, POINTS[True, s][:3])
    side = "_l" if s > 0 else "_r"
    for start, end, bone, profile in (
        (
            a,
            e,
            "upperarm",
            [
                (-0.24, 0.01),
                (-0.18, 0.057),
                (-0.067, 0.081),
                (0.048, 0.084),
                (0.18, 0.079),
                (0.3, 0.066),
                (0.391, 0.063),
                (0.585, 0.066),
                (0.7, 0.059),
                (0.779, 0.051),
                (0.919, 0.048),
                (1.02, 0.046),
                (1.15, 0.03),
                (1.18, 0.003),
            ],
        ),
        (
            e,
            w,
            "lowerarm",
            [
                (-0.161, 0.006),
                (-0.096, 0.035),
                (-0.039, 0.044),
                (0.08, 0.049),
                (0.186, 0.057),
                (0.275, 0.055),
                (0.366, 0.053),
                (0.574, 0.046),
                (0.78, 0.041),
                (0.942, 0.038),
                (1.047, 0.035),
                (1.109, 0.018),
            ],
        ),
    ):
        u = (end - start).normalized()
        x = V((0, -1, 0)).cross(u).normalized()
        y = u.cross(x)
        arm = bone == "upperarm"

        def skin(t, h, angle):
            ridge = (
                1
                + 0.024 * cos(3 * angle + t)
                + (0.117 if arm else 0.073) * cos(2 * angle + 1.9 * t) * sin(pi * t)
            )
            return start.lerp(end, t) + (x * cos(angle) + y * sin(angle)) * (h * ridge)

        f = Forge()
        f.panel(
            [[skin(t, h, angle) for angle in angles(52)] for t, h in profile], d.skin if r.totem else d.ink
        )
        if arm:
            top, bot, rad = 0.303, 0.429, 0.074
        else:
            top, bot, rad = 0.29, 0.875, 0.059

        def cuff(t, angle, extra=0):
            return skin(
                top + t * (bot - top),
                rad + extra + 0.002 * sin(3 * pi * t) - (0.012 * t if not arm else 0),
                angle,
            )

        f.panel([[cuff(t, b) for b in angles(50)] for t in seq(19)], d.leather if not arm else d.gold)
        for t in [0, 0.2, 0.807, 1]:
            f.pipe([cuff(t, b, 0.003) for b in angles(54)], 0.0029, d.gold if t in (0, 1) else d.sun, True)
        if not arm:
            for j in angles(13):
                f.panel(
                    [[cuff(t, j + b, 0.004) for b in seq(6, -0.168, 0.168)] for t in seq(8, 0.23, 0.8)],
                    d.sun if r.totem else d.jade,
                    False,
                )
                f.stud(cuff(0.42, j, 0.0045), 0.003, d.gold)
        put(f, "Biceps" if arm else "Bracer", bone + side)
    f = Forge()

    def shell(t, b):
        # A closed deltoid cap with a scalloped free edge. The inboard end
        # passes underneath the yoke. No exposed tube on high camera angles.
        r0 = 0.0007 + 0.102 * sin(t * pi * 0.785) ** 0.6
        x = 0.004 + 0.042 * t
        drop = 0.145 * t**1.56 + 0.01 * t * t * cos(8 * b)
        if r.crown == "豹":
            drop += 0.036 * t**3.2 * abs(cos(b * 5)) ** 1.95
        return a + V((s * (x + r0 * cos(b)), -0.019 + 1.087 * r0 * sin(b), 0.077 - drop))

    f.panel([[shell(t, b) for b in angles(52)] for t in seq(19)], d.cloth, True, s > 0)
    if r.crown != "豹":
        f.pipe([shell(0.86, b) for b in angles(58)], 0.0046, d.edge, True)
    if r.crown == "鹰":
        for j in seq(7, -1.14, 1.14):
            feather(
                f,
                shell(0.22, j),
                shell(0.6, j) + V((0.044 * s, -0.012, -0.117)),
                0.027,
                X * s + Y * sin(j),
                X * (0.021 * s),
                d.jade if j < 0 else d.quetzal,
                d,
            )
    put(f, "Pelt shoulder" if r.crown == "豹" else "Wing", "upperarm" + side, 0.0028)


def leg(r, d, s):
    side = "_l" if s > 0 else "_r"
    bare = r.totem or r.crown in ("发", "束", "巾")
    f = Forge()
    sweep(
        f,
        [
            (z, w, w * 1.12, y, x * s)
            for z, w, y, x in [
                (0.465, 0.022, -0.038, 0.121),
                (0.48, 0.049, -0.044, 0.121),
                (0.508, 0.061, -0.047, 0.12),
                (0.53, 0.064, -0.045, 0.12),
                (0.57, 0.069, -0.029, 0.119),
                (0.647, 0.081, -0.022, 0.116),
                (0.73, 0.093, -0.014, 0.115),
                (0.788, 0.097, -0.009, 0.114),
                (0.886, 0.088, -0.004, 0.113),
                (0.94, 0.072, 0.003, 0.112),
            ]
        ],
        d.skin if bare else d.bark,
        0.012,
    )
    put(f, "Runner", "thigh" + side)
    f = Forge()
    sweep(
        f,
        [
            (z, w, w * 1.18, y, x * s)
            for z, w, y, x in [
                (0.065, 0.039, -0.027, 0.136),
                (0.136, 0.037, -0.013, 0.134),
                (0.234, 0.043, -0.014, 0.13),
                (0.322, 0.058, -0.014, 0.127),
                (0.36, 0.061, -0.022, 0.125),
                (0.403, 0.057, -0.025, 0.124),
                (0.446, 0.052, -0.033, 0.121),
                (0.484, 0.056, -0.043, 0.12),
                (0.504, 0.059, -0.046, 0.12),
                (0.542, 0.052, -0.044, 0.12),
            ]
        ],
        d.skin if bare else d.leather,
    )
    h = 0.312 if r.crown == "豹" else 0.218 if bare else 0.38

    def wrap(a, t, k=0):
        z = 0.114 + t * (h - 0.114)
        w = 0.043 + (0.012 if h < 0.23 else 0.023) * t**1.43 + 0.0019 * sin(35 * t + a) + k
        return V((s * (0.134 - 0.008 * t) + w * sin(a), -0.019 - 1.156 * w * cos(a), z))

    f.panel([[wrap(a, t) for a in angles(69)] for t in seq(48)], d.bark)
    for k in (1, -1):
        f.pipe([wrap(k * 13 * t, t, 0.0021) for t in seq(112)], 0.0042, d.flax, n=7)
    for t in (0, 0.94, 1):
        f.pipe(
            [wrap(a, t, 0.0025) for a in angles(69)], 0.0047, d.gold if r.crown == "鹰" else d.leather, True
        )
    if r.crown == "阶" and r.role in ("Spear", "Warden"):
        for i in range(-2, 3):

            def tile(row, u):
                a = 0.481 * i + 0.206 * u
                z = 0.152 + 0.257 * row + 0.047 * row * (1 - abs(i) / 3)
                w = 0.055 + 0.024 * sin(row * 2)
                return V((s * 0.13 + w * sin(a), -0.023 - 1.265 * w * cos(a), z))

            f.panel([[tile(t, x) for x in seq(7, -1, 1)] for t in seq(13)], d.sea, False)
            f.pipe([tile(0.87, x) for x in seq(7, -1, 1)], 0.003, d.gold)
            f.stud(tile(0.942, 0), 0.004, d.sun)
    put(f, "Shin", "calf" + side)
    if r.role == "Warden" or bare:
        f = Forge()
        ell(
            f,
            V((0.12 * s, -0.059, 0.517)),
            (0.057, 0.054, 0.058) if bare else (0.064, 0.073, 0.064),
            d.skin if bare else d.leather,
        )
        if not bare:
            lathe(
                f,
                V((0.12 * s, -0.101, 0.517)),
                -Y,
                [(-0.013, 0.065), (0.015, 0.062), (0.024, 0.057), (0.028, 0.032), (0.028, 0.002)],
                d.sun,
                36,
            )
            bead(f, V((0.12 * s, -0.13, 0.517)), -Y, 0.034, d)
        put(f, "Knee", "calf" + side)
    f = Forge()
    x = 0.136 * s
    sweep(
        f,
        [
            (z, a, b, y, x)
            for z, a, b, y in [
                (0.0008, 0.001, 0.001, -0.096),
                (0.001, 0.048, 0.139, -0.095),
                (0.009, 0.056, 0.151, -0.095),
                (0.021, 0.057, 0.151, -0.095),
                (0.024, 0.048, 0.139, -0.095),
                (0.025, 0.001, 0.001, -0.095),
            ]
        ],
        d.bark,
    )
    sweep(
        f,
        [
            (z, a, b, y, x)
            for z, a, b, y in [
                (0.018, 0.047, 0.119, -0.078),
                (0.034, 0.053, 0.126, -0.078),
                (0.057, 0.05, 0.096, -0.059),
                (0.081, 0.047, 0.064, -0.035),
                (0.11, 0.042, 0.048, -0.02),
                (0.148, 0.039, 0.044, -0.018),
            ]
        ],
        d.skin,
    )
    for j in range(5):
        ell(
            f,
            V((x + s * (-0.039 + 0.0194 * j), -0.206 + 0.006 * j, 0.035)),
            (0.012 - 0.0009 * j, 0.031, 0.017 - 0.001 * j),
            d.skin,
            15,
            8,
        )
    for k in (-1, 1):

        def strap(a, t):
            return V((x + 0.054 * sin(a), -0.118 + 0.048 * k * sin(a) + t, 0.023 + 0.057 * cos(a)))

        f.panel(
            [[strap(a, t) for t in seq(5, -0.011, 0.011)] for a in seq(26, -pi / 2, pi / 2)],
            d.leather,
            False,
            True,
        )
        f.pipe([strap(a, 0) for a in seq(26, -pi / 2, pi / 2)], 0.0024, d.flax)
        f.pipe(
            [
                V((x + 0.049 * k, -0.114, 0.025)),
                V((x + 0.045 * k, -0.053, 0.098)),
                V((x + 0.036 * k, 0.018, 0.108)),
            ],
            0.008,
            d.leather,
        )
    f.pipe(
        [V((x + 0.046 * sin(a), -0.022 - 0.053 * cos(a), 0.098 + 0.006 * cos(a))) for a in angles(46)],
        0.009,
        d.leather,
        True,
    )
    put(f, "Sandal", "foot" + side)

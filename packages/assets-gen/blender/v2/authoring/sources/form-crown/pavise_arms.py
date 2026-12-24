"""The gate of sunrise: nine boards, a vaulted face and an eight-flanged mace.

Use the two palm frames already solved by the V2 grasp pass. The rigid
accessories keep Escutcheon/Sword channel prefixes for the Oath VAT rig.
"""

from math import cos, exp, pi, sin, sqrt
from random import Random

from march_arms import POINTS
from mathutils import Vector as V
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


def link(f, name, joint, thickness=0):
    obj = f.finish(name, thickness)
    obj["joint"] = joint
    return obj


def pavise():
    _, gold, dark, bright = dyes()
    _, ivory, braid, hide = cloth()
    blue = paint("Enamel", (0.018, 0.047, 0.151), 0.17, 0.43, 206, 0.35)
    wood = paint("Linden boards", (0.235, 0.093, 0.038), 0.01, 0.54, 86, 0.48)
    iron = paint("Blued iron", (0.076, 0.092, 0.131), 0.77, 0.44)
    grip = V(POINTS[True, 1][3])
    half = 0.338

    def crown(u):
        return 1.515 - 0.34 * (1 - sqrt(max(0, 1 - u * u))) - 0.061 * abs(u)

    def pt(u, h, d=0):
        # h is measured from the shoe, not the floor. The front is -Y.
        rib = 0.032 * exp(-((u / 0.107) ** 2))
        return V(
            (
                grip.x + half * u,
                grip.y
                - 0.144
                + 0.084 * u * u
                + 0.019 * u
                - 0.058 * (h - 1.04)
                - rib
                - d,
                0.064 + h,
            )
        )

    us = [sin(a) for a in seq(110, -pi / 2, pi / 2)]
    ts = seq(53)
    f = Forge()
    f.panel([[pt(u, t * crown(u)) for u in us] for t in ts], blue, False)
    link(f, "Escutcheon • vaulted enamel", "prop_l", 0.005)
    # Individual back boards with iron-shod ends. The back must stand up
    # to the same inspection as the front when the camera follows a march.
    f = Forge()
    for i in range(9):
        part = seq(8, -1 + i * 2 / 9 + 0.002, -1 + (i + 1) * 2 / 9 - 0.002)
        f.panel(
            [[pt(u, t * crown(u), -0.022) for u in part] for t in ts],
            wood if i % 2 else hide,
            False,
            True,
        )
    link(f, "Escutcheon • linden slats", "prop_l")

    f = Forge()
    for sign in (-1, 1):
        for face in (1, -1):

            def side(t, w, sign=sign, face=face):
                u = sign * (1 - 0.093 * w)
                return pt(u, t * crown(u), 0.003 if face == 1 else -0.026)

            rows = [[side(t, w) for w in seq(9)] for t in ts]
            f.panel(rows, gold if face == 1 else iron, False, sign == face)
            for j in (0, -1):
                f.pipe([r[j] for r in rows], 0.0036, bright)
            for t in seq(10, 0.019, 0.986):
                f.stud(side(t, 0.52), 0.007, bright)
        f.pipe([pt(sign, t * crown(1), -0.011) for t in ts], 0.014, gold)
    for top in (0, 1):

        def cap(u, v, top=top):
            return crown(u) - 0.035 * v if top else 0.048 * v

        for face in (1, -1):
            rows = [
                [pt(u, cap(u, v), 0.004 if face == 1 else -0.026) for u in us]
                for v in seq(5)
            ]
            f.panel(rows, gold if face == 1 else iron, False, top == (face == 1))
            for j in (0, -1):
                f.pipe(rows[j], 0.004, bright)
            for u in seq(10, -0.88, 0.88):
                f.stud(
                    pt(u, cap(u, 0.5), 0.004 if face == 1 else -0.026), 0.007, bright
                )
        f.pipe([pt(u, cap(u, 0), -0.011) for u in us], 0.014, gold)
    link(f, "Escutcheon • edge banding", "prop_l")

    f = Forge()
    for sign in (-1, 1):
        u = 0.858 * sign
        f.pipe(
            [pt(u, t, 0.002) for t in seq(44, 0.079, crown(u) - 0.067)], 0.003, bright
        )
    f.pipe(
        [pt(u, crown(u) - 0.067, 0.002) for u in seq(96, -0.858, 0.858)], 0.003, bright
    )
    for start, width in [(0.363, 0.056), (0.426, 0.012)]:
        rows = [
            [pt(u, start + v - 0.158 * abs(u), 0.003) for u in seq(66, -0.813, 0.813)]
            for v in (-width, 0)
        ]
        f.panel(rows, gold, False)
        for r in rows:
            f.pipe(r, 0.0025, bright)
    for bottom, top in [(0.047, 0.739), (1.220, 1.49)]:
        rows = [
            [pt(u, h, 0.005) for u in seq(14, -0.061, 0.061)]
            for h in seq(20, bottom, top)
        ]
        f.panel(rows, gold, False)
        for i in (0, 7, -1):
            f.pipe([r[i] for r in rows], 0.003, bright)
    ring = [
        [pt(r * cos(a) / half, 0.98 + r * sin(a), 0.004) for a in angles(150)]
        for r in (0.207, 0.193)
    ]
    f.panel(ring, gold)
    for row in ring:
        f.pipe(row, 0.002, bright, True)
    link(f, "Escutcheon • sunrise gilding", "prop_l")
    f = Forge()
    insignia(
        f, lambda x, z: pt(0.265 * x / half, 0.98 + 0.265 * z, 0.010), 1, ivory, braid
    )
    link(f, "Escutcheon • cross pattée", "prop_l")
    f = Forge()
    disk(f, pt(0, 0.98, 0.016), -Y, 0.038)
    f.stud(pt(0, 0.98, 0.023), 0.022, bright)
    link(f, "Escutcheon • sun boss", "prop_l")

    f = Forge()
    lathe(
        f,
        grip,
        Z,
        [
            (-0.13, 0.012),
            (-0.119, 0.016),
            (-0.087, 0.0144),
            (0.087, 0.0144),
            (0.119, 0.016),
            (0.13, 0.012),
        ],
        dark,
    )
    f.pipe(
        [
            grip + V((0.0143 * cos(a), 0.0143 * sin(a), -0.093 + 0.0014 * a))
            for a in seq(360, 0, 134)
        ],
        0.00155,
        hide,
    )
    for s in (-1, 1):
        h = grip.z - 0.064 + s * 0.119
        bar = grip + Z * (s * 0.119)
        f.pipe([bar, pt(0, h, -0.021)], 0.015, iron, n=20)
        f.stud(bar, 0.019, gold)
        for u in (-0.77, -0.42, 0, 0.42, 0.77):
            f.stud(pt(u, h, -0.032), 0.008, bright)
        rows = [
            [pt(u, h + v, -0.031) for u in seq(68, -0.9, 0.9)] for v in (-0.021, 0.021)
        ]
        f.panel(rows, iron, False, True)
        for row in rows:
            f.pipe(row, 0.0028, gold)
    link(f, "Escutcheon • crossbar grip", "prop_l")
    rng = Random(386)
    f = Forge()
    for _ in range(260):
        u = rng.uniform(-0.91, 0.91)
        p = pt(u, rng.uniform(0.048, crown(u) - 0.041), 0.0016)
        step = rng.uniform(0.0005, 0.002)
        tip = p + (2 * X + 3 * Z) * step
        f.panel(
            [[p - X * step, p + X * step], [tip, tip + X * step * 0.12]], braid, False
        )
    link(f, "Escutcheon • flecks", "prop_l")


def mace():
    steel, gold, dark, bright = dyes()
    hide = cloth()[3]
    from pavise_socket import AXIS, GRIP

    base, axis = V(GRIP), V(AXIS)
    d = axis.normalized()
    x = Y.cross(d).normalized()
    y = d.cross(x)
    f = Forge()
    lathe(
        f,
        base,
        d,
        [
            (-0.16, 0.001),
            (-0.15, 0.022),
            (-0.12, 0.024),
            (-0.09, 0.014),
            (0.09, 0.014),
            (0.18, 0.02),
            (0.405, 0.017),
        ],
        dark,
    )
    lathe(
        f,
        base,
        d,
        [
            (0.115, 0.02),
            (0.15, 0.022),
            (0.36, 0.021),
            (0.397, 0.033),
            (0.412, 0.035),
            (0.535, 0.032),
            (0.565, 0.024),
            (0.599, 0.001),
        ],
        steel,
        24,
    )
    for t, r in [
        (-0.14, 0.026),
        (-0.091, 0.022),
        (0.103, 0.031),
        (0.133, 0.026),
        (0.353, 0.026),
        (0.389, 0.034),
        (0.562, 0.032),
    ]:
        lathe(
            f,
            base,
            d,
            [
                (t - 0.009, r * 0.61),
                (t - 0.005, r),
                (t + 0.005, r),
                (t + 0.009, 0.6 * r),
            ],
            gold,
        )
        lathe(f, base, d, [(t - 0.002, r + 0.001), (t + 0.002, r + 0.001)], bright)
    f.pipe(
        [
            base
            + (0.014 * cos(a)) * x
            + (0.014 * sin(a)) * y
            + (-0.087 + 0.00125 * a) * d
            for a in seq(480, 0, 149)
        ],
        0.0016,
        hide,
    )
    link(f, "Sword • mace helve", "prop_r")
    f = Forge()
    for a in angles(8):
        normal = x * cos(a) + y * sin(a)
        lateral = d.cross(normal)

        def tooth(t, r, w, normal=normal, lateral=lateral):
            center = base + t * d
            return [
                center + u * normal + v * lateral
                for u, v in [
                    (0.023, -0.008),
                    (r * 0.86, -w),
                    (r, -0.001),
                    (r, 0.001),
                    (r * 0.86, w),
                    (0.023, 0.008),
                ]
            ]

        f.panel(
            [
                tooth(t, r, w)
                for t, r, w in [
                    (0.377, 0.024, 0.002),
                    (0.405, 0.045, 0.006),
                    (0.467, 0.089, 0.009),
                    (0.484, 0.089, 0.01),
                    (0.542, 0.049, 0.006),
                    (0.564, 0.026, 0.004),
                ]
            ],
            steel,
        )
        f.pipe([base + t * d + 0.021 * normal for t in (0.15, 0.354)], 0.0025, gold)
    o = link(f, "Sword • eight flanges", "prop_r")
    for poly in o.data.polygons:
        poly.use_smooth = False

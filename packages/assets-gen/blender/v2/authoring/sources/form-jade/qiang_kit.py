"""Hand-laid Xuanyao lamellae and lower kit, on the posed V2 male armature."""

from math import sin, cos, pi, tau
from mathutils import Vector as V
from sentinel_mail import Forge, paint, angles
from motion_math import limbs


def hues():
    global ink, lapis, red, silk, gilt, steel, hide, linen, hair, vermilion
    ink = paint("Q · Lacquer", (0.037, 0.062, 0.081), 0.43, 0.36)
    lapis = paint("Q · Slate", (0.067, 0.103, 0.128), 0.42, 0.44)
    red = paint("Q · Cinnabar", (0.45, 0.039, 0.011), 0.1, 0.49)
    vermilion = paint("Q · Horsehair", (0.67, 0.052, 0.015), 0, 0.65)
    silk = paint("Q · Team silk", (0.039, 0.166, 0.315), 0, 0.74)
    gilt = paint("Q · Hammered bronze", (0.69, 0.358, 0.088), 0.64, 0.51)
    steel = paint("Q · Edge", (0.53, 0.61, 0.67), 0.7, 0.32)
    hide = paint("Q · Oxhide", (0.102, 0.038, 0.017), 0, 0.63)
    linen = paint("Q · Linen", (0.064, 0.082, 0.105), 0, 0.84)
    hair = paint("Q · Sable", (0.017, 0.008, 0.004), 0, 0.72)


def seal(tool, name, bone, depth=0):
    obj = tool.finish("Q · " + name, depth)
    obj["joint"] = bone
    return obj


def sweep(tool, shape, mat, flutes=0, n=64):
    """Loft an oval section in +Z order. Profile: z, x-radius, y-radius, y-origin, optional x."""
    rows = []
    for h, rx, ry, cy, *offset in shape:
        rows.append(
            [
                V(
                    (
                        (offset or [0])[0] + sin(a) * rx * (1 + flutes * cos(13 * a + 5 * h)),
                        cy - cos(a) * ry * (1 + flutes * cos(13 * a + 5 * h)),
                        h,
                    )
                )
                for a in angles(n)
            ]
        )
    tool.panel(rows, mat)
    return rows


def lamellar(name, bone, surface, cols, tiers, start=0, end=tau, reverse=False):
    """An underlying curved field receives the projection of individually domed,
    staggered plates. Embossed heads, corner lacings and rolled lower hem."""
    t = Forge()
    wrap = end - start > tau - 0.01

    def row(v, d=0):
        return [surface(start + (end - start) * i / 96, v, d) for i in range(96 if wrap else 97)]

    t.panel([row(i / 32) for i in range(33)], ink, wrap, reverse)
    for j in range(tiers):
        for i in range(cols):

            def p(u, v, d=0):
                a = start + (end - start) * (i + 0.5 + 0.48 * u) / cols
                f = (j + 0.03 + v * 0.94 + 0.066 * u * u * (1 - v)) / tiers
                return surface(a, f, 0.003 + 0.0025 * (1 - u * u) + d + 0.001 * (1 - v))

            rows = [[p(k / 4, h) for k in range(-4, 5)] for h in (0, 0.046, 0.29, 0.84, 0.96, 1)]
            t.panel(rows, lapis if (i + 2 * j) % 3 else ink, False, reverse)
            t.stud(p(0, 0.734), 0.0042, gilt)
            for s in (-1, 1):
                t.pipe([p(0.62 * s, 0.11), p(0.50 * s, 0.29)], 0.0019, red, n=5)
    for v, d, r, mat in [(0, 0.004, 0.009, red), (0.025, 0.008, 0.0026, gilt), (1, 0.004, 0.005, gilt)]:
        t.pipe(row(v, d), r, mat, wrap)
    if not wrap:
        for a in (start, end):
            t.pipe([surface(a, i / 32, 0.004) for i in range(33)], 0.006, red)
    seal(t, name, bone, 0.0011)


def star(center, size, bone, name, sign=-1):
    t = Forge()

    def point(a, r, d):
        return V(center) + V((sin(a) * r, sign * d, cos(a) * r)) * size

    t.panel(
        [
            [point(a, r, d) for a in angles(64)]
            for d, r in [(-0.35, 0.78), (-0.12, 1), (0.01, 1), (0.036, 0.94), (0.037, 0.02)]
        ],
        hide,
        True,
        sign < 0,
    )
    t.pipe([point(a, 0.96, 0.01) for a in angles(48)], 0.053 * size, gilt, True)
    ring = [(0.88 if i % 4 == 0 else 0.60) if i % 2 == 0 else 0.27 for i in range(16)]
    t.panel(
        [
            [point(i * pi / 8, r * k, d) for i, r in enumerate(ring)]
            for k, d in [(1, 0.05), (0.8, 0.076), (0.24, 0.16), (0.01, 0.16)]
        ],
        gilt,
        True,
        sign < 0,
    )
    t.stud(point(0, 0, 0.132), size * 0.13, red)
    seal(t, name, bone)


def cuirass():
    def chest(a, v, d):
        bulge = sin(v * pi)
        rx = 0.167 + 0.043 * v + 0.022 * bulge
        ry = 0.134 - 0.032 * v + 0.046 * bulge
        return V(((rx + d) * sin(a), -0.034 - (ry + d) * cos(a), 1.038 + 0.445 * v + 0.022 * cos(2 * a) * v))

    lamellar("Brigade shell", "spine_03", chest, 25, 8)
    t = Forge()
    sweep(
        t,
        [
            (1.422, 0.202, 0.146, -0.035),
            (1.482, 0.214, 0.122, -0.035),
            (1.521, 0.131, 0.113, -0.041),
            (1.555, 0.084, 0.091, -0.053),
        ],
        red,
        0.026,
    )
    for i in range(3):
        t.pipe(
            [
                V((0.149 * sin(a), -0.044 - 0.13 * cos(a), 1.502 - 0.011 * i - 0.033 * cos(a)))
                for a in angles(78)
            ],
            0.013,
            red if i != 1 else hide,
            True,
        )
    seal(t, "Cross collar", "neck_01")
    star((0, -0.211, 1.327), 0.082, "spine_03", "Sun mirror")
    star((0, 0.143, 1.321), 0.079, "spine_03", "Back mirror", 1)
    t = Forge()
    rows = sweep(
        t,
        [
            (1.012, 0.194, 0.164, -0.031),
            (1.031, 0.201, 0.171, -0.031),
            (1.071, 0.197, 0.167, -0.031),
            (1.105, 0.185, 0.161, -0.031),
        ],
        hide,
    )
    for j in (0, 3):
        t.pipe(rows[j], 0.005, gilt, True)
    for k, p in enumerate(rows[2]):
        if k % 2 == 0:
            t.stud(p, 0.006, gilt)
    seal(t, "Waist", "pelvis")
    star((0, -0.207, 1.055), 0.052, "pelvis", "Buckle")

    def skirt(a, v, d):
        return V(
            (
                (0.255 - 0.077 * v + d) * sin(a),
                -0.03 - (0.198 - 0.055 * v + d) * cos(a),
                0.675 + 0.37 * v + 0.025 * cos(2 * a) * (1 - v),
            )
        )

    lamellar("Split skirt", "pelvis", skirt, 28, 6)
    t = Forge()
    rows = sweep(
        t,
        [
            (0.595, 0.273, 0.211, -0.031),
            (0.649, 0.257, 0.195, -0.031),
            (0.703, 0.237, 0.186, -0.031),
            (0.838, 0.202, 0.151, -0.031),
        ],
        silk,
        0.031,
    )
    t.pipe(rows[0], 0.009, red, True)
    seal(t, "Tunic", "pelvis", 0.003)
    for s in (-1, 1):
        t = Forge()
        rows = [
            [
                V(
                    (
                        k * 0.011 * (1 - 0.135 * v),
                        -0.03 + s * (0.234 - 0.068 * v - 0.009 * (k / 8) ** 2 + 0.004 * cos(k * 1.6 + v)),
                        0.582 + 0.441 * v + 0.05 * (abs(k) / 8) * (1 - v),
                    )
                )
                for k in range(-8, 9)
            ]
            for v in [i / 32 for i in range(33)]
        ]
        t.panel(rows, silk, False, s > 0)
        for edge in [rows[0], *[list(r) for r in list(zip(*rows))[::16]]]:
            t.pipe(edge, 0.005, gilt)
        seal(t, "Apron", "pelvis", 0.002)
        star((0, -0.03 + s * 0.232, 0.721), 0.049, "pelvis", "Apron seal", s)


def limbwear(s):
    suffix = "_l" if s > 0 else "_r"
    arm, leg = limbs(s, True)
    shoulder, elbow, wrist = map(V, arm)

    def shoulder_plate(a, v, d):
        r = 0.122 + 0.018 * sin(pi * v) - 0.121 * v**5 + d
        return V(
            (
                s * (0.249 - 0.064 * v + r * sin(a)),
                -0.019 - r * 1.18 * cos(a),
                1.286 + 0.245 * v + 0.038 * sin(a) * (1 - v),
            )
        )

    lamellar("Wing", "upperarm" + suffix, shoulder_plate, 15, 4, -0.93, pi + 0.93, s < 0)

    def arm_sweep(p, q, shape, mat, part, bone, flute):
        axis = (q - p).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        t = Forge()
        rows = []
        for f, r in shape:
            rows.append(
                [
                    p.lerp(q, f) + (x * cos(a) + y * sin(a)) * r * (1 + flute * cos(12 * a + 6 * f))
                    for a in angles(56)
                ]
            )
        t.panel(rows, mat)
        if bone == "lowerarm":
            for j in (2, 4, 6):
                t.pipe(rows[j], 0.007, gilt if j != 4 else red, True)
            for j in range(0, 56, 4):
                t.pipe([row[j] for row in rows[2:7]], 0.0028, lapis)
                t.stud(rows[3][j], 0.004, gilt)
        seal(t, part, bone + suffix)

    arm_sweep(
        shoulder,
        elbow,
        [
            (-0.2, 0.028),
            (-0.13, 0.08),
            (0.15, 0.092),
            (0.59, 0.084),
            (0.76, 0.081),
            (0.84, 0.088),
            (0.92, 0.083),
            (1.08, 0.066),
            (1.19, 0.031),
            (1.2, 0.001),
        ],
        silk,
        "Cloud sleeve",
        "upperarm",
        0.062,
    )
    arm_sweep(
        elbow,
        wrist,
        [
            (-0.16, 0.015),
            (-0.07, 0.068),
            (0.16, 0.076),
            (0.24, 0.071),
            (0.39, 0.065),
            (0.68, 0.057),
            (0.89, 0.056),
            (0.95, 0.053),
            (0.98, 0.039),
        ],
        ink,
        "Wrist guard",
        "lowerarm",
        0.014,
    )
    t = Forge()
    sweep(
        t,
        [
            (z, r, r * 1.08, -0.037, 0.116 * s)
            for z, r in [
                (0.385, 0.052),
                (0.43, 0.085),
                (0.45, 0.093),
                (0.476, 0.086),
                (0.491, 0.089),
                (0.52, 0.081),
                (0.595, 0.104),
                (0.674, 0.096),
                (0.763, 0.088),
                (0.85, 0.082),
            ]
        ],
        linen,
        0.046,
    )
    seal(t, "Trousers", "thigh" + suffix)

    def leg_plate(a, v, d):
        r = 0.057 + 0.024 * v + 0.01 * sin(v * pi) + d
        return V(
            (s * (0.137 - 0.015 * v) + r * sin(a), -0.026 - 0.014 * v - r * 1.12 * cos(a), 0.081 + 0.35 * v)
        )

    lamellar("Shin", "calf" + suffix, leg_plate, 12, 5)
    t = Forge()
    rows = sweep(
        t,
        [
            (z, rx, ry, cy, s * cx)
            for z, rx, ry, cy, cx in [
                (0.001, 0.001, 0.001, -0.1, 0.147),
                (0.001, 0.056, 0.14, -0.1, 0.147),
                (0.012, 0.061, 0.147, -0.101, 0.147),
                (0.028, 0.064, 0.146, -0.101, 0.147),
                (0.055, 0.061, 0.138, -0.101, 0.146),
                (0.071, 0.059, 0.126, -0.092, 0.144),
                (0.077, 0.057, 0.113, -0.074, 0.141),
                (0.095, 0.056, 0.089, -0.051, 0.138),
                (0.135, 0.051, 0.067, -0.03, 0.136),
                (0.14, 0.042, 0.048, -0.026, 0.136),
            ]
        ],
        hide,
    )
    for j in [2, 7]:
        t.pipe(rows[j], 0.005, gilt if j == 7 else ink, True)
    t.panel(
        [
            [V((s * 0.15 + 0.058 * cos(a) * r, -0.235 - 0.022 * sin(a) * r, z)) for a in angles(24)]
            for z, r in [(0.022, 0.8), (0.058, 0.83), (0.088, 0.57), (0.096, 0.015)]
        ],
        hide,
        True,
        True,
    )
    seal(t, "Turned shoe", "foot" + suffix)

"""Cut of the blue wool mantle, embroidered cross, slouch cap and curled locks."""

from math import cos, pi, sin

from greaves_craft import Panel, interval, material
from levy_tailor import circle
from mathutils import Vector as V
from ranger import profile


def mantle(d):
    p = Panel("spine_03", "Watchman's mantle")
    shape = [(0, 10, 10), (0.16, 16, 12.65), (0.4, 24.11, 15.67), (0.65, 29.44, 17.11), (1, 32.23, 18.69)]

    def wool(a, t, extra=0):
        w, b = profile(shape, t)
        s, c = sin(a), cos(a)
        crease = (
            0.45 * sin(14 * a - 0.46 * t) + 0.4 * sin(9 * a + 0.28 * t) + 0.24 * cos(18 * a + 0.81 * t)
        ) * (0.57 + t * 0.83)
        flare = abs(s) ** 1.33
        # Front overlap carried one hand to the wearer's right.
        h = 141.9 - 11.78 * abs(sin(a + 0.41)) ** 1.17 - 14.8 * max(0, -c) ** 2
        z = (
            154.54
            + (h - 154.54) * t**1.26
            + 1.11 * sin(5 * a + 0.21) * t
            + 0.67 * cos(11 * a + 0.44) * t * t
        )
        y = -3 - (b + extra + crease + flare * 2.24) * c
        return V(((w + extra + crease) * s, y, z))

    aa = circle(162)

    p.surface(
        d.felt,
        [
            [wool(a, t, r) for a in aa]
            for t, r in [(1, 0), (1.011, -0.29), (1.014, -0.54), (0.928, -0.91)]
        ],
        True,
        reverse=True,
    )
    for t, r, m in [(1, 0.237, d.felt), (0.964, 0.087, d.cord)]:
        p.pipe(m, [wool(a, t, 0.09) for a in aa], r, 8, True)
    # One continuous bias-cut scarf. Each return sits above its inner fold.
    turns = [
        (0, 5.1, 5, 154),
        (0.11, 7, 8, 156.1),
        (0.21, 9.2, 10.87, 157.8),
        (0.32, 12.4, 12.42, 157.24),
        (0.41, 13.67, 13.63, 155.21),
        (0.52, 13.96, 13.92, 154.55),
        (0.57, 14.49, 14.26, 155.02),
        (0.66, 16.61, 15.04, 155.18),
        (0.77, 19.1, 16.73, 153.63),
        (0.88, 20, 17.61, 151.41),
        (1, 19.04, 16.8, 149.24),
    ]

    def folded(a, t):
        s, c = sin(a), cos(a)
        w, b, z = profile(turns, t)
        w += 0.42 * cos(5 * a + 0.7 * t)
        b += 0.43 * sin(4 * a + 1.68 * t)
        dz = -(3.7 - 1.14 * t) * max(0, c) - 1.22 * sin(a + 0.86 * t) + 0.91 * sin(3 * a + 2.53 * t)
        return V((w * s, -3.48 - b * c, z + dz))

    # Cut the mantle and cowl from the same points along the neck seam.
    rings = [[wool(a, t) for a in aa] for t in interval(32, 1, 0.395)]
    rings.extend([[folded(a, t) for a in aa] for t in interval(50, 1, 0)])
    p.surface(d.blue, rings, True)

    def overlap(u, t, r=0):
        a = -0.62 + 0.35 * u + 0.37 * t
        return wool(a, 0.395 + t * (0.55 - 0.14 * u), r + 0.235 + 0.48 * sin(pi * u))

    p.surface(d.blue, [[overlap(u, t) for u in interval(11)] for t in interval(23, 1, 0)])
    p.pipe(d.felt, [overlap(0, t) for t in interval(29)], 0.24)
    anchor = overlap(0.37, 0.48, 0.4)
    p.stud(d.dark, anchor, 1.09)
    p.stud(d.gold, anchor + V((0, -0.48, 0.13)), 0.87)

    # Cast the four flared arms directly onto the curved shoulder panel.
    def cross(x, y):
        return wool(0.502 + x * 0.037 - y * 0.009, 0.681 - y * 0.039 - x * 0.019, 0.23)

    p.surface(
        d.badge, [[cross(x, y) for x in interval(17, -1.26, 1.26)] for y in interval(17, -1.26, 1.26)]
    )
    for j in range(4):

        def blade(u, v, j=j):
            x = (1.26 + v * v * 1.21) * u
            y = 1.26 + v * (3.57 + 0.53 * u * u)
            a = j * pi / 2
            return cross(x * cos(a) - y * sin(a), x * sin(a) + y * cos(a))

        p.surface(d.badge, [[blade(u, v) for u in interval(17, -1, 1)] for v in interval(12)])
        p.pipe(d.badge, [blade(u, 1) for u in interval(18, -1, 1)], 0.078)
    p.finish()


def bonnet(d):
    p = Panel("head", "Gathered bonnet")

    def fold(a, t):
        u, b, dx, dz = profile(
            [
                (0, 10.36, 12.58, 0, 0),
                (0.12, 11.04, 13.17, -0.24, 1.49),
                (0.33, 11.74, 12.93, -1.76, 2.08),
                (0.45, 12.65, 13.48, -2.06, 3.61),
                (0.57, 12.4, 13.19, -2.73, 5.41),
                (0.72, 10, 11.39, -2.76, 8.54),
                (0.88, 6, 7, -2.81, 10.37),
                (1, 0.48, 0.71, -3, 11.03),
            ],
            t,
        )
        bunched = sin(pi * t) ** 0.68 * (
            0.71 * cos(11 * a + 2.1 * t) + 0.29 * cos(21 * a - 0.63 * t) + 0.54 * sin(8 * a + 0.69 * t)
        )
        h = 168.57 + dz + (3.33 * cos(a) + 2.5 * sin(a + 0.16) + 0.43 * cos(5 * a + 0.66)) * (1 - t * t)
        return V((dx + (u + bunched) * sin(a), -5.41 - (b + bunched) * cos(a), h + 1.91 * t))

    aa = circle(108)
    p.surface(d.felt, [[fold(a, t) for a in aa] for t in interval(41)], True, True)
    for t, rad in [(0.028, 0.33), (0.163, 0.26), (0.198, 0.113)]:
        p.pipe(d.blue, [fold(a, t) for a in aa], rad, 8, True)
    for a in circle(104):
        p.pipe(d.cord, [fold(a + u, 0.073) for u in [0, 0.039]], 0.07, 5)
    p.stud(d.blue, (-3, -5.4, 182.04), 0.83)
    p.finish()


def curls():
    p = Panel("head", "Copper curls")
    mats = [
        material("Chestnut " + str(i), c, 0.53)
        for i, c in enumerate(
            [(0.062, 0.019, 0.007), (0.101, 0.029, 0.011), (0.138, 0.044, 0.017), (0.17, 0.058, 0.023)]
        )
    ]
    for i, a in enumerate(circle(47)):
        s, c = sin(a), cos(a)
        # Longer locks at the nape, short wisps at the front.
        length = 3.72 + 6.38 * (1 - c) * 0.5 + 1.15 * sin(7.71 * i) + 0.87 * cos(3.2 * i)
        root = 169.19 + 2.38 * s + 3.36 * c
        # The cap covers the temples. Lift the loose fringe clear of both brows.
        if cos(a + 0.11) > 0.57:
            length = min(length, root - 169.35 + 0.27 * sin(i * 2.2))
            length = max(0.96, length)

        def lock(t, v, i=i, length=length, a=a, c=c, root=root):
            phase = i * 1.34 + t * (5.41 + 0.24 * length) * (-1 if i % 3 else 1)
            curl = 0.81 * t**0.64
            a0 = a + 0.097 * sin(phase + 0.11) + 0.21 * t
            tip = 0.14 + 0.86 * (1 - t**4) ** 0.76
            rad = (
                -0.78
                + 1.28 * min(1, t * 3.33)
                + curl * cos(phase)
                + tip * (0.94 + 0.091 * cos(7 * v + 0.04 * i)) * cos(v)
            )
            w = (8.59 + rad) * (1 - 0.163 * max(0, c) ** 2 * t)
            b = 10.82 + rad
            h = root - length * t + 0.651 * sin(phase) * t
            return V(
                (
                    w * sin(a0) + tip * 0.71 * sin(v) * cos(a0),
                    -5.19 - b * cos(a0) + tip * 0.71 * sin(v) * sin(a0),
                    h,
                )
            )

        p.surface(mats[i % 2], [[lock(t, v) for v in circle(15)] for t in interval(19, 1, 0)], True, True)
        for k in [-1, 1]:
            p.pipe(
                mats[2 + (i % 3 == 0)],
                [lock(t, 0.63 * k + 0.26 * t) for t in interval(19, 0.05, 0.94)],
                0.052,
                5,
            )
    p.finish()

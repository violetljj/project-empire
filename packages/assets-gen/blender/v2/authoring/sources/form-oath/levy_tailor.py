"""Ash & woad. Patterns are laid out in centimetres, local to the posed man."""

from math import cos, exp, pi, sin, tau

from greaves_boots import blend, breeches, shoe
from greaves_craft import Dyes, Panel, interval, material
from mathutils import Vector as V


class Homespun(Dyes):
    def __init__(self):
        super().__init__(False)
        self.ecru = material("Unbleached linen", (0.533, 0.367, 0.204), 0.79)
        self.baste = material("Buttonhole", (0.255, 0.144, 0.071), 0.79)
        self.thread = material("Hemp", (0.34, 0.201, 0.084), 0.69)
        self.linen = material("Moss wool", (0.093, 0.078, 0.041), 0.8)
        self.felt = material("Fuller's blue", (0.017, 0.028, 0.093), 0.81)
        self.cord = material("Washed indigo", (0.042, 0.073, 0.175), 0.74)
        self.badge = material("Ivory worsted", (0.827, 0.717, 0.487), 0.71)
        self.steel = material("Blackened iron", (0.225, 0.218, 0.195), 0.42, 0.64)
        self.edge = material("Honed edge", (0.47, 0.448, 0.409), 0.29, 0.82)


def circle(n):
    return interval(n, 0, tau)[:-1]


def cord(p, d, pts, radius):
    path = list(map(V, pts))
    axis = (path[1] - path[0]).normalized().orthogonal()
    strands = [[], [], []]
    dist = 0
    for i, v in enumerate(path):
        if i:
            dist += (v - path[i - 1]).length
        along = (path[min(len(path) - 1, i + 1)] - path[max(i - 1, 0)]).normalized()
        side = along.cross(axis).normalized()
        axis = side.cross(along)
        for j, strand in enumerate(strands):
            a = (j / 3 + dist / (radius * 6)) * tau
            strand.append(v + (axis * cos(a) + side * sin(a)) * 0.51 * radius)
    for j, strand in enumerate(strands):
        p.pipe([d.flax, d.thread, d.thread][j], strand, 0.52 * radius)


def pourpoint(d):
    p = Panel("spine_02", "Diamond gambeson")
    section = [
        (70, 22.5, 16.6, -1.8),
        (87, 21, 15.8, -2.1),
        (96, 19.5, 15.2, -2.1),
        (105, 16.8, 12.8, -3.0),
        (108, 16.5, 12.7, -3.0),
        (111, 17.5, 13.3, -3.0),
        (119, 17.4, 13.3, -3.1),
        (131, 20, 14.3, -3.6),
        (140, 21.9, 13.8, -3.1),
        (147, 18.4, 12.6, -3.0),
        (151, 14.3, 11.7, -3.2),
    ]

    def point(a, h, extra=0):
        w, b, y = blend(section, h)
        inset = max(0, (h - 139) * 0.62)
        w -= inset
        b -= inset
        t = max(0, (94 - h) / 24)
        a += 0.114 * t * t * (1 - a / pi)
        h += 0.51 * sin(a * 3 + 0.34) + 0.33 * sin(a * 7 + 0.11 * h)
        s = a * 8
        v = (h - 72) * pi / 10
        r = 0.73 * (abs(sin(s + v) * sin(s - v)) ** 0.42 - 0.31)
        r += 0.27 * sin(11 * a + h * 0.114) + 0.17 * sin(8 * a - h * 0.135)
        r += 0.5 * sin(14 * a + 0.68) * t + 0.23 * cos(a * 21 + 0.08 * h) * t
        return V(((w + extra + r) * sin(a), y - (b + extra + r) * cos(a), h))

    az = interval(240, 0, tau)
    ht = interval(151, 71, 151)
    p.surface(d.ecru, [[point(a, z) for a in az] for z in ht])
    # Each lock stitch follows a diagonal groove through the eased seams.
    for i in range(16):
        for sign in [-1, 1]:
            segment = []
            prev = 0
            for h in interval(238, 71, 151):
                a = (i * pi + sign * (h - 72) * pi / 10) / 8 % tau
                if segment and abs(a - prev) > pi:
                    if len(segment) > 1:
                        p.pipe(d.baste, segment, 0.062, 5)
                    segment = []
                segment.append(point(a, h, 0.07))
                prev = a
            if len(segment) > 1:
                p.pipe(d.baste, segment, 0.062, 5)
    for x in [0, tau]:
        p.pipe(d.baste, [point(x, z) for z in ht], 0.27)
        p.pipe(d.ecru, [point(x, z, 0.1) for z in ht], 0.239)
    p.pipe(d.baste, [point(a, 71) for a in az], 0.34)
    p.pipe(d.ecru, [point(a, 71, 0.13) for a in az], 0.27)
    p.surface(d.linen, [[point(a, z, -1.6) for a in circle(72)] for z in interval(14, 72, 117)], True)
    p.finish()

    p = Panel("spine_02", "Toggle closures")
    for h in [90, 101, 117, 128]:
        y = min(point(a, h).y for a in az[:8]) - 0.25

        def bar(u, v, add=0, y=y, h=h):
            return V((u, y + 0.022 * u * u - add, h + v + 0.1 * u))

        p.surface(
            d.dark,
            [
                [bar(a, v, 0.19 * cos(v * 1.3)) for a in interval(16, -4.52, 4.52)]
                for v in interval(8, -1, 1)
            ],
        )
        for k in [-1, 1]:
            p.pipe(d.hide, [bar(a, k * 0.94) for a in interval(12, -4.5, 4.5)], 0.15)
            p.stud(d.gold, bar(k * 3.54, 0, 0.2), 0.34)
        p.pipe(d.oil, [bar(a, 0, 0.54) for a in interval(8, -2.3, 2.1)], 0.44)
        for x in [-0.87, 0.31]:
            p.pipe(d.flax, [bar(x, v, 1.02 - v * v * 0.42) for v in interval(5, -0.89, 0.94)], 0.144)
    p.finish()

    p = Panel("pelvis", "Three ply belt")
    for dz in [-0.65, 0.65]:
        cord(
            p,
            d,
            [
                (18.12 * sin(a), -3 - 14.48 * cos(a), 106.5 + dz + sin(a + 0.5) * 0.66)
                for a in interval(408, 0, tau)
            ],
            0.87,
        )
    for side in [-1, 1]:
        cord(
            p,
            d,
            [
                (
                    3.9 + 1.55 * sin(tau * t) + side * 0.61,
                    -17.86 - 0.43 * side - 0.92 * cos(tau * t),
                    107 + 1.64 * cos(tau * t),
                )
                for t in interval(36)
            ],
            0.92,
        )
        end = 21 + side * 3
        path = [
            V(
                (
                    3.9 + side * (2.1 * t + 0.91) + sin(5 * t),
                    -18.3 - 0.81 * t - 0.76 * sin(2 * t),
                    106.7 - t * end,
                )
            )
            for t in interval(82)
        ]
        cord(p, d, path, 0.62)
        p.stud(d.thread, path[-1], 0.83)
        for a in circle(9):
            p.pipe(
                d.flax,
                [
                    path[-1]
                    + V(((0.2 + t) * sin(a), (0.2 + t) * cos(a), -3.7 * t + 0.28 * sin(a * 3) * t))
                    for t in interval(6)
                ],
                0.144,
            )
    p.finish()


def arms(d, rig, s, side):
    p = Panel("upperarm" + side, "Rolled sleeves")
    upper = rig.pose.bones["upperarm" + side]
    arm = rig.pose.bones["lowerarm" + side]

    def pt(a, z, r=0):
        shoulder, elbow, wrist = [p * 100 for p in [upper.head, arm.head, arm.tail]]
        centre = elbow.lerp(shoulder, z / 25) if z > 0 else elbow.lerp(wrist, -z / 26)
        tuck = min(1, max(0, (z - 11) / 8))
        centre.y -= 2.73 * tuck
        centre.x -= 1.88 * s * tuck
        crown = max(0, min(1, (z - 4) / 6))
        centre.x -= s * 0.9 * crown
        centre.y -= 1.22 * crown
        rad = blend(
            [(-5, 6.5), (-1, 6.98), (3, 7.62), (11, 7.29), (20, 8.61), (24, 8.5), (29, 5.29), (31, 1.58)],
            z,
        )[0]
        t = a * s
        k = z + cos(t + 0.3) * 1.4 + sin(2 * t + 0.2) * 0.8 + 0.61 * s
        rad += 0.274 * cos(t * 6 - z * 0.25) + 0.14 * cos(9 * t + z * 0.26)
        rad += 0.65 * sin(k * 1.41) * exp(-(((z - 1) / 4.8) ** 2)) + 0.47 * cos(k * 0.76)
        rad -= 3.69 * tuck * tuck
        return centre + V(
            (
                (rad + r) * sin(a),
                -(1.04 * rad + r) * cos(a),
                0.67 * sin(t + 0.24) + 0.39 * sin(t * 3 + 0.81),
            )
        )

    aa = circle(50)
    p.surface(d.ecru, [[pt(a, z) for a in aa] for z in interval(48, -4.3, 21)], True, True)
    for z0 in [-4.37, -1.68]:
        shape = [
            (-1.6, -1.4),
            (-1.7, 0.28),
            (-1.16, 0.94),
            (-0.5, 1.17),
            (0.43, 1.28),
            (1.16, 1.04),
            (1.62, 0.2),
            (1.27, -1.42),
        ]
        p.surface(d.ecru, [[pt(a, z0 + h + 0.4 * cos(a * 3), r) for a in aa] for h, r in shape], True)
        p.pipe(d.baste, [pt(a, z0 - 1.52 + 0.4 * cos(a * 3), 0.65) for a in aa], 0.09, closed=True)
    p.finish()


def leggings(d, rig, s, side):
    breeches(d, side, rig, s, False)
    shoe(d, side, rig, s, False)
    p = Panel("calf" + side, "Gaiters and latchets")
    joint = rig.pose.bones["calf" + side]

    def pt(a, z, r=0):
        knee = joint.head * 100
        ankle = joint.tail * 100
        k = ankle.lerp(knee, (z - ankle.z) / (knee.z - ankle.z))
        w, b, y = blend(
            [
                (3, 4.4, 6.2, -1.7),
                (9.2, 4.8, 6.4, -1.1),
                (17, 4.34, 5, -0.31),
                (23, 4.94, 5.53, 0.16),
                (32, 6.3, 7.12, 0.73),
                (39, 6.94, 7.3, 0.96),
                (43, 6.53, 7.17, 1.3),
                (46, 6.25, 7.1, 1.38),
            ],
            z,
        )
        r += 0.19 * cos(4 * a + z * 0.18) + 0.089 * sin(7 * a - z * 0.5) + 0.147 * sin(1.83 * z + cos(a))
        return V((k.x + (w + r) * sin(a), k.y + y - (b + r) * cos(a), z + 0.35 * sin(a + 0.27)))

    aa = circle(44)
    p.surface(d.ecru, [[pt(a, z) for a in aa] for z in interval(44, 15, 45)], True)
    # A single spiral of unbleached canvas and two crossing leather thongs.
    turns = 6
    az = interval(240, 0, tau * turns)

    def wrap(a, h, r):
        return pt(a, 16.52 + 24 * a / (tau * turns) + h + 1.22 * sin(a + 0.4 * s), r)

    p.surface(
        d.ecru,
        [
            [wrap(a, h, r) for a in az]
            for h, r in [(-1.4, 0.13), (-1, 0.25), (1, 0.34), (2, 0.51), (3, 0.39), (3.3, 0)]
        ],
    )
    p.pipe(d.baste, [wrap(a, 2.94, 0.4) for a in az], 0.089)
    for k in [-1, 1]:
        p.pipe(
            d.dark,
            [pt(k * t * 4 * pi + 0.24 * s, 16.8 + 26 * t, 0.68 + 0.14 * k) for t in interval(118)],
            0.31,
        )
    p.surface(
        d.hide,
        [
            [pt(a, z, r) for a in aa]
            for z, r in [
                (4, -0.3),
                (7, 0.28),
                (12, 0.15),
                (16, 0.4),
                (17, 0.74),
                (17.3, 1),
                (17.5, -0.85),
            ]
        ],
        True,
    )
    for z in [16.23, 17.24]:
        p.pipe(d.seam, [pt(a, z, 0.81) for a in aa], 0.135, closed=True)
    for i in range(4):
        for k in [-1, 1]:
            z = 7.9 + i * 1.91
            a = 0.47 * k
            p.stud(d.gold, pt(a, z, 0.56), 0.32)
            p.pipe(
                d.thread,
                [pt(a * (1 - 2 * t), z + 1.82 * t, 0.83 + 0.09 * k) for t in interval(13)],
                0.176,
            )
    p.finish()

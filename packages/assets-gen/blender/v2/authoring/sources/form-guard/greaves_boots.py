"""Articulated trouser legs and stitched tall boots around the posed V2 leg axes."""

from itertools import pairwise
from math import cos, exp, pi, sin, tau

from mathutils import Vector as V

from greaves_craft import Panel, interval


def blend(knots, x):
    for low, high in pairwise(knots):
        if x <= high[0]:
            t = (x - low[0]) / (high[0] - low[0])
            return [a + (b - a) * t for a, b in zip(low[1:], high[1:])]
    return knots[-1][1:]


def peak(x, c, r):
    return exp(-(((x - c) / r) ** 2))


def breeches(d, side, rig, s, f):
    # With decreasing fullness at the knee, compression folds become
    # diagonal and terminate in short pleats caught inside the boot.
    p = Panel("thigh" + side, "Breeches")
    knee = rig.pose.bones["calf" + side].head * 100
    hip = rig.pose.bones["thigh" + side].head * 100
    rim = 40.5 if f else 43.5
    height = 79 if f else 72
    profile = [
        (-3, 5.53, 6.1),
        (0.3, 6.38, 6.82),
        (2.6, 7.2, 7.59),
        (5, 6.88, 7.54),
        (8.4, 6.38, 7.31),
        (12.5, 6.48, 7.7),
        (17, 7.1, 8.58),
        (23, 8.33, 9.35),
        (31, 9.44, 10.24),
        (42, 9.76, 10.33),
    ]

    def wool(a, z):
        t = (z - knee.z) / (hip.z - knee.z)
        axis = knee.lerp(hip, t)
        h = z - rim
        u = a * s
        radius, depth = blend(profile, h)
        # Two asymmetrical scarves of tension on the outside/front, plus
        # shorter horizontal pleats behind the flexor.
        bias = 1.32 * sin(u + 0.42 * s) + 0.83 * cos(2 * u - 0.28 * s)
        offset = 0.54 * s
        bulge = 0
        for pos, width, k, amp in [
            (1.5, 1.24, 0.64, 0.66),
            (4.4, 1.66, -1.08, 0.76),
            (8.17, 1.72, 0.95, 0.62),
            (11.5, 1.82, 0.68, 0.43),
            (16, 2.02, -1.59, 0.37),
            (23, 3.31, 0.87, 0.32),
        ]:
            v = h - pos - k * bias - offset
            bulge += (
                amp
                * (peak(v, 0, width) - 0.97 * peak(v, -width, 0.56 * width))
                * (0.76 + 0.43 * cos(2 * u + pos))
            )
        crease = 0.24 * sin(6 * u + 0.11 * z + 0.43 * s) + 0.19 * cos(9 * u - 0.17 * z)
        b = bulge + crease + 0.45 * peak(u, 0, 0.41) * peak(h, 8, 3)
        scale = (0.865 if f else 1) * (0.876 + 0.124 * max(0, min(1, (h + 0.1) / 1.7)))
        axis.y += 1.33 * max(0, min(1, (2 - h) / 2))
        return V((axis.x + (radius + b) * sin(a) * scale, axis.y - (depth + b) * cos(a) * scale, z))

    angles = interval(48, -pi, pi)[:-1]
    levels = interval(62, rim - 2.2, height)
    p.surface(d.linen, [[wool(a, z) for a in angles] for z in levels], True)
    for a in [-1.48, 1.48]:
        p.pipe(d.dark, [wool(a, z) for z in levels], 0.13)
    p.finish()


def shaft(d, side, rig, s, f):
    p = Panel("calf" + side, "Turned boot" if f else "Campaign boot")
    ankle = rig.pose.bones["calf" + side].tail * 100
    knee = rig.pose.bones["calf" + side].head * 100
    rim = 40.5 if f else 43.5
    # The low instep is biased forward. The back seam rolls outwards
    # over the calf. Only the ankle zone has compression folds.
    profile = [
        (4, 4.26, 6.84, -1.38),
        (7.35, 4.74, 6.42, -1.31),
        (11.5, 4.97, 5.81, -0.7),
        (14.4, 4.82, 5.63, -0.26),
        (19.2, 5.24, 6.07, 0.09),
        (25.54, 6.33, 6.87, 0.81),
        (30.42, 7.03, 7.64, 1.19),
        (35.43, 7.29, 8.05, 1.28),
        (39.4, 7.35, 8.1, 0.94),
        (43.5, 7.56, 8.43, 0.67),
    ]

    def pt(a, z, add=0):
        axis = ankle.lerp(knee, (z - ankle.z) / (knee.z - ankle.z))
        h = z * 43.5 / rim
        x, y, back = blend(profile, h)
        u = a * s
        rise = 1.26 * sin(u + 0.58 * s) + 0.71 * cos(2 * u - 0.51)
        b = 0.12 * cos(3 * u + z * 0.17) + 0.061 * cos(7 * u - 0.18 * z)
        for at, k, r, amp in [
            (10.32, -0.62, 1.35, 0.53),
            (13.66, 0.92, 1.17, 0.85),
            (16.57, -0.88, 1.31, 0.72),
            (20.2, 0.57, 1.31, 0.54),
            (23.72, 1.16, 1.5, 0.32),
        ]:
            v = h - at + k * rise - 0.36 * s
            b += (
                amp * (peak(v, 0, r) - 0.8 * peak(v, -r * 0.89, r * 0.59)) * (0.81 + 0.25 * sin(at + 2 * u))
            )
        if f:
            b *= 0.63
        scale = 0.871 if f else 1
        roll = (0.45 * sin(u - 0.29) + 0.16 * cos(3 * u)) * peak(h, 44, 6)
        return V(
            (
                axis.x + ((x + b) * scale + add) * sin(a),
                axis.y + back - ((y + b) * scale + add) * cos(a),
                z + roll,
            )
        )

    angles = interval(48, 0, tau)[:-1]
    levels = interval(61, 4.2, rim)
    p.surface(d.hide, [[pt(a, z) for a in angles] for z in levels], True)
    for a in [s * 1.47, -s * 1.44, pi]:
        p.pipe(d.dark, [pt(a, z) for z in levels], 0.158)
        p.pipe(d.seam, [pt(a - 0.042, z, 0.041) for z in levels], 0.079)
    p.pipe(d.seam, [pt(a, rim) for a in angles], 0.163, closed=True)
    p.surface(
        d.dark,
        [
            [pt(a, rim + v, r) for a in angles]
            for v, r in [(0, 0), (0.034, -0.64), (-1.31, -1.08), (-1.87, -3.61)]
        ],
        True,
    )
    if f:
        us = interval(53)

        def fold(u, t):
            gap = 0.105 * max(0, 1 - 1.54 * t) ** 1.25
            a = 0.28 * s + gap + (tau - 2 * gap) * u
            return pt(a, rim + 0.26 - 7.68 * (1 - t), 0.36 + 0.86 * (1 - t) ** 1.3)

        p.surface(d.hide, [[fold(u, t) for u in us] for t in interval(9)])
        for t in (0, 1):
            p.pipe(d.seam, [fold(u, t) for u in us], 0.155)
        for u in (0, 1):
            p.pipe(d.seam, [fold(u, t) for t in interval(9, 0, 0.67)], 0.143)
        p.surface(
            d.dark,
            [
                [fold(u, 0).lerp(pt(0.28 * s + u * tau, rim - 6.58, 0.0), t) for u in us]
                for t in [1, 0.14, 0]
            ],
        )
    for mid in [18.22, 26.59] if f else [37.8]:
        h = 1.31 if f else 2.21

        def tape(a, v, dep, mid=mid):
            return pt(a, mid + v + 0.33 * cos(a - 0.28), 0.49 + dep)

        p.surface(
            d.dark if f else d.oil,
            [
                [tape(a, v, e) for a in angles]
                for v, e in [
                    (-h + 0.12, -0.57),
                    (-h, -0.08),
                    (-h + 0.13, 0),
                    (0, 0.013),
                    (h - 0.13, 0),
                    (h, -0.08),
                    (h - 0.08, -0.56),
                ]
            ],
            True,
        )
        for v in (-h, h):
            p.pipe(d.seam, [tape(a, v, 0.0) for a in angles], 0.105, closed=True)
        offset = 0.89 * s

        def buckle(u, v, t, offset=offset):
            return tape(offset + u / (6.24 if f else 8.24), v, 0.16 + t)

        p.buckle(d, buckle, 2.94 if f else 4.28, 2 * h + 0.3, 0.245 if f else 0.342)
        for i in range(1, 4):
            p.stud(d.sole, tape(offset - i * 0.24 * s - 0.21 * s, 0, 0.05), 0.177)
    p.finish()


def shoe(d, side, rig, s, f):
    p = Panel("foot" + side, "Leather shoe")
    ankle = rig.pose.bones["foot" + side].head * 100
    factor = 0.887 if f else 1
    yaw = 0.123 * s

    def world(x, y, z):
        return V(
            (
                ankle.x + factor * (x * cos(yaw) - y * sin(yaw)),
                ankle.y + factor * (y * cos(yaw) + x * sin(yaw)),
                z * factor,
            )
        )

    # Plan sections follow the toe box, narrowed waist and compact heel.
    plan = [
        (-21.9, 0.3, 0.0, 1.22, 3.28),
        (-21.68, 1.71, 0.0, 1.09, 4.36),
        (-21.14, 2.95, 0.0, 0.72, 5.25),
        (-19.92, 4.27, 0.02, 0.38, 5.94),
        (-18, 5.22, 0.1, 0.15, 6.45),
        (-15.61, 5.67, 0.18, 0, 6.65),
        (-13.22, 5.72, 0.16, 0, 7.04),
        (-11.1, 5.5, 0.11, 0, 7.53),
        (-9.05, 5.11, 0.16, 0.23, 8.55),
        (-7, 4.89, 0.36, 0.94, 10.22),
        (-5.33, 4.56, 0.29, 1.46, 11.05),
        (-3, 4.47, 0.19, 1.82, 11.26),
        (0.02, 4.63, 0.1, 1.94, 11.35),
        (2.41, 4.67, 0.06, 1.95, 10.62),
        (4.17, 4.21, 0.0, 1.95, 9.5),
        (5.31, 3.36, 0.0, 1.95, 8.34),
        (5.98, 2.19, 0.0, 1.94, 7.26),
        (6.38, 0.31, 0.0, 1.94, 5.19),
    ]
    ylist = [r[0] for r in plan]

    def welt(k, y, z, add=0):
        w, c, b, _ = blend(plan, y)
        return world((w + add) * k + s * c, y, b + z)

    contour = [(1, y) for y in ylist] + [(-1, y) for y in reversed(ylist)]
    sole_profile = [
        (0.0, -0.07),
        (0.11, 0.13),
        (0.88, 0.15),
        (1.12, -0.05),
        (1.28, -0.05),
        (1.53, 0.16),
        (1.74, 0.07),
    ]
    p.surface(d.sole, [[welt(k, y, z, add) for k, y in contour] for z, add in sole_profile], True, True)
    p.pipe(d.seam, [welt(k, y, 1.55, 0.12) for k, y in contour], 0.153, closed=True)
    p.pipe(d.oil, [welt(k, y, 0.94, 0.11) for k, y in contour], 0.095, closed=True)
    heel = [(1, y) for y in ylist[-8:]] + [(-1, y) for y in reversed(ylist[-8:])]

    def lift(k, y, z, dep):
        w, c, _, _ = blend(plan, y)
        return world(k * (w - dep) + s * c, y, z)

    p.surface(
        d.sole,
        [
            [lift(k, y, z, dep) for k, y in heel]
            for z, dep in [(0, 0.24), (0.15, 0.06), (1.32, 0.08), (2, 0.02), (2.28, 0.0)]
        ],
        True,
        True,
    )
    p.pipe(d.dark, [lift(k, y, 1, 0.03) for k, y in heel], 0.105, closed=True)

    def vamp(a, y, r=0):
        w, c, b, t = blend(plan, y)
        wrinkle = 0.106 * sin(5.37 * y + 0.96 * sin(a)) * peak(y, -11.5, 1.71)
        return world(
            c * s + (w - 0.22 + r) * sin(a),
            y,
            b + 1.56 + (t - b - 1.56 + r + wrinkle) * abs(cos(a)) ** 0.78,
        )

    arc = interval(23, -pi / 2, pi / 2)
    p.surface(d.hide, [[vamp(a, y) for a in arc] for y in ylist], caps=True)
    for y in [-15.45, -14.93]:
        p.pipe(d.seam if y < -15 else d.dark, [vamp(a, y + 0.72 * sin(a) ** 2, 0.12) for a in arc], 0.125)
    for i in range(24):
        arc_segment = [pi * ((i + t) / 24 - 0.5) for t in (0.17, 0.84)]
        p.pipe(d.seam, [vamp(a, -15.88 + 0.72 * sin(a) ** 2, 0.094) for a in arc_segment], 0.068, 5)

    def strap(a, v):
        return vamp(a, -7.93 + v + 2.86 * sin(a) ** 2, 0.42)

    p.surface(d.oil, [[strap(a, v) for a in arc] for v in interval(6, -1.31, 1.31)])
    for v in [-1.31, 1.31]:
        p.pipe(d.seam, [strap(a, v) for a in arc], 0.144)
    p.finish()


def leg(d, rig, s, f):
    side = "_l" if s > 0 else "_r"
    breeches(d, side, rig, s, f)
    shaft(d, side, rig, s, f)
    shoe(d, side, rig, s, f)

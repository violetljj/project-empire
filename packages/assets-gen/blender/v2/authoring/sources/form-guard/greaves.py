"""Belt kit and parted livery draped after V2 posing. Local patterns in cm."""

from math import cos, pi, sin, tau

from mathutils import Vector as V

from greaves_boots import leg
from greaves_craft import Dyes, Panel, interval


def livery(d, f):
    # Shared two-panel cut. The ranger's broad concealed waistband sits under
    # the leather jerkin. The mail carrier has extra ease below the belt.
    top, drop = (94, 20) if f else (107, 37.8)

    def skirt(a, t, inset=0):
        z = top - drop * t
        rx, ry, cy = (
            (18.0 + 4.75 * t, 13.0 + 2.75 * t, -3.2 - 1.0 * t)
            if f
            else (17.62 + 7.25 * t, 12.52 + 4.57 * t, -4.2 + 1.55 * t)
        )
        g = a + sin(a * 3.0 + 0.28) * 0.054 * t
        drape = 0.46 * sin(9 * g + 1.3) + 0.30 * cos(14 * g + 0.92 * t) - 0.24 * cos(18 * g + 2.6)
        crease = 0.49 * sin(24 * g + 1.74 * t) * (0.4 + cos(6 * g) ** 2)
        ease = 0.85 if f else 0.5 + 0.56 * t
        tuck = sin(pi * t)
        fold = ease * (drape + crease * 0.58) + 0.32 * tuck
        if f:
            rx -= 0.74 * max(0, 1 - 2 * t)
            ry -= 0.74 * max(0, 1 - 2 * t)
        else:
            fold += 0.7 * crease * sin(3.19 * t) ** 0.5 if 0 < t < 0.97 else 0
            fold *= min(1, t * 6.0)
            ry += 0.82 * tuck
            rx += 0.98 * tuck
            cy += 0.87 * tuck
        z += (0.86 * sin(a) ** 2 + 0.43 * cos(5 * a + 0.3) + 0.4 * drape) * t
        s, c = sin(a), cos(a)
        return V(((rx + fold - inset) * s, cy - (ry + fold - inset) * c * (1 + 0.33 * t * s * s), z))

    base = Panel("pelvis", "Undercoat")

    def basepoint(a, t):
        p = skirt(a, t, 1.86 if not f else 1.22)
        p.z -= (4.3 if not f else -0.33) * t
        return p

    base.surface(
        d.linen if f else d.iron,
        [[basepoint(a, t) for a in interval(96, 0, tau)[:-1]] for t in interval(18, 1, 0)],
        True,
    )
    base.finish()
    if not f:
        from sentinel_mail import mail

        def mesh(name, ts, angles, closed):
            mail(
                "Lower | pelvis | " + name,
                [[basepoint(a, t) * 0.01 for a in angles] for t in ts],
                closed=closed,
            )

        mesh("Skirt links", interval(7, 1, 0.876), interval(111, 0, tau)[:-1], True)
        for a0, name in ((0, "Front"), (pi, "Back")):
            mesh(name + " links", interval(45, 0.859, 0.052), interval(10, a0 - 0.245, a0 + 0.245), False)

    coat = Panel("pelvis", "Parted tabard")
    braid = 1.23 if f else 1.58
    for panel in (0, 1):

        def edge(u, t, pad=0, panel=panel):
            slit = (0.015 + 0.129 * t) if f else (0.018 + 0.18 * t)
            return skirt(panel * pi + slit + u * (pi - 2 * slit), t, -pad)

        us = interval(88)
        ts = interval(42, 1, 0)
        coat.surface(d.blue, [[edge(u, t) for u in us] for t in ts])
        for side in (0, 1):

            def trim(v, t, side=side):
                return edge(side + (1 - 2 * side) * v * braid / ((18 + t * 6) * pi), t, 0.082)

            coat.surface(d.braid, [[trim(v, t) for v in interval(3)] for t in ts], reverse=bool(side))
            coat.pipe(d.braid, [trim(0, t) for t in ts], 0.134)
            coat.pipe(d.flax, [trim(0.99, t) for t in ts], 0.046)
        coat.surface(d.braid, [[edge(u, t, 0.096) for u in us] for t in interval(4, 1, 1 - braid / drop)])
        coat.pipe(d.braid, [edge(u, 1, 0.04) for u in us], 0.151)
        coat.pipe(d.flax, [edge(u, 1 - braid / drop, 0.095) for u in us], 0.052)
    coat.finish()


def belt(d, f):
    p = Panel("pelvis", "Garrison belt")
    x, y, cy, z = (15.9, 12.7, -5.5, 105.5) if f else (18.5, 13.4, -4.2, 107)
    h = 1.99 if f else 2.29

    def ring(a, v, depth):
        dip = (0.65 if f else 0.27) * sin(a + 0.3)
        return V(((x + depth - 0.12 * v) * sin(a), cy - (y + depth - 0.12 * v) * cos(a), z + v + dip))

    angles = interval(98, 0, tau)[:-1]
    outline = [
        (-h + 0.14, -0.99),
        (-h, -0.76),
        (-h, -0.10),
        (-h + 0.13, 0),
        (0, 0.065),
        (h - 0.13, 0),
        (h, -0.10),
        (h, -0.76),
        (h - 0.14, -0.99),
    ]
    p.surface(d.dark, [[ring(a, v, o) for a in angles] for v, o in outline + [outline[0]]], True)
    for s in (-1, 1):
        p.pipe(d.seam, [ring(a, s * (h - 0.17), 0.01) for a in angles], 0.09, closed=True)
        p.pipe(d.oil, [ring(a, s * (h - 0.46), 0.03) for a in angles], 0.056, closed=True)
    sig = 1 if f else -1

    def tongue(u, v):
        return ring(sig * u / x, v * (h - 0.28) * (1 - 0.18 * (max(0, u - 9) ** 2)), 0.455 - 0.16 * v * v)

    tgrid = interval(29, -2.45, 10.46)
    p.surface(d.oil, [[tongue(u, v) for u in tgrid] for v in interval(6, -1, 1)], reverse=not f)
    path = (
        [tongue(u, -1) for u in tgrid]
        + [tongue(tgrid[-1], v) for v in interval(8, -0.99, 0.99)]
        + [tongue(u, 1) for u in reversed(tgrid)]
    )
    p.pipe(d.seam, path, 0.103)
    p.pipe(d.dark, [v - V((0.0, -0.12, 0.0)) for v in path], 0.145)

    def buckle(u, v, t):
        return ring(u * sig / x, v, 0.43 + t)

    p.buckle(d, buckle, 5.99 if f else 6.78, 2 * h + 0.84, 0.382)
    for u in (4.6, 7.06, -5.05, -7.4, -9.75):
        offset = 0.45 if u > 0 else 0.09
        center = ring(sig * u / x, 0, offset)
        p.pipe(
            d.seam,
            [ring(sig * (u + 0.24 * cos(a)) / x, 0.24 * sin(a), offset) for a in interval(10, 0, tau)[:-1]],
            0.073,
            closed=True,
        )
        p.stud(d.sole, center, 0.2)
    for a in (sig * 8.56 / x, sig * 1.34, sig * 2.46, -sig * 2.07):
        width = 0.84
        dep = 0.93 if abs(a) < 0.9 else 0.53

        def loop(u, v, a=a, dep=dep):
            return ring(a + u / x, v, dep - 0.22 * u * u - 1.52 * max(0, abs(v) - h))

        heights = [-h - 1.32, -h - 0.47, -h - 0.11, 0, h + 0.07, h + 0.43, h + 1.23]
        strip = interval(4, -width, width)
        rows = []
        for v in heights:
            line = [loop(u, v) for u in strip]
            inset = [ring(a + u / x, v, -0.53 - 1.46 * max(0, abs(v) - h)) for u in reversed(strip)]
            rows.append(line + inset)
        p.surface(d.oil, rows, True, True)
        for u in (-width, width):
            p.pipe(d.seam, [loop(u, v) for v in heights], 0.109)
    for s in (-1, 1):
        for i in range(40):
            p.pipe(
                d.seam, [ring(0.063 * (i + t) - 1.26, s * (h - 0.49), 0.074) for t in (0.18, 0.79)], 0.07, 5
            )
    p.finish()


def satchel(d, f):
    p = Panel("pelvis", "Field pouch" if f else "Purse")
    a = -0.854 if f else 1.04
    centre = V((-13.74, -15.27, 98.42) if f else (16.41, -13.53, 98.33))

    def pt(u, v, depth):
        w = depth - v * (0.29 if f else 0.239)
        return centre + V((cos(a) * u + sin(a) * w, sin(a) * u - cos(a) * w, v + 0.057 * u))

    h, w = (5.54, 5.81) if f else (6.43, 6.05)

    def face(a, depth, rad=0):
        def soft(x):
            return (1 if x > 0 else -1) * abs(x) ** 0.44

        u, v = (w + rad) * soft(cos(a)), (h + rad) * soft(sin(a))
        return pt(u, v, depth)

    angles = interval(56, 0, tau)[:-1]
    steps = [
        (-3, -1),
        (-2.75, -0.25),
        (-2.41, -0.18),
        (-0.85, -0.42),
        (0.98, -0.11),
        (1.53, 0.01),
        (1.88, -0.21),
        (2.18, -0.82),
        (2.34, -2),
    ]
    p.surface(d.oil, [[face(a, t, r) for a in angles] for t, r in steps], True, True)
    for t, r in [(-2.5, -0.23), (1.6, 0)]:
        p.pipe(d.seam, [face(a, t, r) for a in angles], 0.15, closed=True)
    for s in (-1, 1):

        def brace(u, v, s=s):
            return pt(s * w * 0.54 + u, v, -0.96 - 0.78 * max(0, v - h))

        p.surface(d.oil, [[brace(u, v) for u in (-0.96, 0.96)] for v in [h - 2, h + 2.47]])
        p.pipe(d.dark, [brace(0, h - 2), brace(0, h + 2.47)], 0.5)

    def flap(u, t):
        v = (0.42 if f else 0.69) + (1.85 if f else 0.78) * abs(u) ** 3.6
        profile = [
            (v, 2.69),
            (v + 0.29, 2.73),
            (3.12, 2.81),
            (h - 0.52, 2.54),
            (h + 0.01, 2.17),
            (h + 0.27, 1.53),
            (h + 0.39, 0.1),
            (h + 0.27, -1.59),
            (h - 0.1, -2.57),
            (h - 1.53, -2.89),
        ]
        z, depth = profile[t]
        return pt((w + 0.24) * u * (1 - (0.079 if t == 0 else 0.0)), z - 0.48 * u**6, depth - 0.55 * u**4)

    us = interval(24, -1, 1)
    p.surface(d.hide, [[flap(u, t) for u in us] for t in range(10)])
    seam = (
        [flap(-1, t) for t in reversed(range(1, 10))]
        + [flap(u, 0) for u in us]
        + [flap(1, t) for t in range(1, 10)]
    )
    p.pipe(d.dark, seam, 0.228)
    p.pipe(d.seam, [v + V((0.14 * sin(a), -0.14 * cos(a), 0.0)) for v in seam], 0.082)

    # Linen whip stitches, spaced around the uneven flap rather than
    # projected in screen space.
    def stitch(u):
        return flap(0.937 * u, 0).lerp(flap(0.937 * u, 1), 0.91) + V((0.051 * sin(a), -0.051 * cos(a), 0))

    for i in range(19):
        p.pipe(d.flax, [stitch(-1 + 2 * (i + t) / 19) for t in (0.18, 0.84)], 0.064, 5)

    def band(u, v, offset=0):
        return pt(u, v, 2.65 + offset - 0.65 * max(0, (abs(v) - h + 0.9)))

    end = 1.12 if f else h + 0.26
    heights = interval(18, -h - 0.06, end)
    p.surface(d.dark, [[band(u, v, 0.17) for u in (-1.02, 1.02)] for v in heights])
    for u in (-1, 1):
        p.pipe(d.seam, [band(u, v, 0.19) for v in heights], 0.106)
    if f:
        p.stud(d.dark, pt(0, 0.88, 2.7), 1.07)
        p.stud(d.gold, pt(0, 0.88, 3.3), 0.74)
    else:
        p.buckle(d, lambda u, v, t: band(u, 0.17 + v, t + 0.29), 2.56, 2.18, 0.231)
        p.stud(d.gold, band(0, -2, 0.22), 0.22)
    p.finish()


def outfit(body, rig, female):
    d = Dyes(female)
    livery(d, female)
    belt(d, female)
    satchel(d, female)
    for s in (-1, 1):
        leg(d, rig, s, female)

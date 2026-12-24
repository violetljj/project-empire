"""Measure the tack from the courser's stations and the two fitted stirrup irons."""

from math import cos, exp, pi, sin

import destrier as horse
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, cloth, disk, dyes, insignia, seq


def strap(f, pts, width, n, studs=False):
    _blue, _ivory, braid, hide = cloth()
    _steel, _gold, _dark, bright = dyes()
    edge = []
    for i, p in enumerate(pts):
        tangent = pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]
        cross = tangent.cross(n).normalized()
        edge.append([p + cross * (width * u) for u in [-1, 0, 1]])
    f.panel(edge, hide, False)
    for j in [0, -1]:
        f.pipe([r[j] for r in edge], 0.002, braid)
    if studs:
        for j in range(3, len(pts), 8):
            f.stud(pts[j], 0.006, bright)


def bridle(hand):
    steel, gold, _dark, bright = dyes()
    _blue, _ivory, braid, hide = cloth()
    f = Forge()

    def at(d, a):
        return horse.face(d, a) + 0.011 * (horse.X * sin(a) + horse.N * cos(a))

    for h, span in [(0.068, 1.82), (0.383, pi)]:
        rows = [[at(d, a) for a in seq(94, -span, span)] for d in seq(5, h - 0.014, h + 0.014)]
        f.panel(rows, hide, False)
        for i in [0, -1]:
            f.pipe(rows[i], 0.0025, braid)
    for s in [1, -1]:

        def cheek(t, s=s):
            return at(0.004 + 0.506 * t, s * (1.797 + 0.36 * t + 0.08 * sin(t * pi)))

        rows = [[cheek(t) + horse.N * u for u in [-0.016, 0, 0.016]] for t in seq(48)]
        f.panel(rows, hide, False)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.0022, braid)
        for t in [0.122, 0.735]:
            disk(f, cheek(t), s * X, 0.029 if t < 0.5 else 0.018)
        for t in [0.26, 0.325, 0.39, 0.81, 0.895]:
            f.stud(cheek(t), 0.0045, bright)
        for t in [0.23, 0.66]:
            f.pipe(
                [
                    cheek(t + v) + horse.N * u + s * 0.005 * X
                    for u, v in [(-0.02, -0.026), (0.02, -0.026), (0.02, 0.026), (-0.02, 0.026)]
                ],
                0.003,
                gold,
                True,
            )
        p = cheek(1) - horse.N * 0.019
        f.pipe([p + 0.029 * (cos(a) * Y + sin(a) * Z) for a in angles(32)], 0.0055, gold, True)
        f.pipe([p, p - s * 0.109 * X], 0.007, steel)
        # Left and right reins rise to opposite ends of the same closed fist.
        start = p + 0.03 * Y
        end = hand + s * 0.052 * Z
        control = V((s * 0.31, -0.82, 1.55))
        pts = []
        for t in seq(72):
            q = start.lerp(control, t).lerp(control.lerp(end, t), t)
            q.x += s * 0.09 * sin(t * pi)
            if s < 0:
                q.x -= 0.161 * exp(-(((t - 0.679) / 0.18) ** 2)) * sin(t * pi)
            if s > 0:
                # Turn the leather over the index plate before dropping to the bit.
                q.z += 0.062 * exp(-(((t - 0.914) / 0.091) ** 2)) * min(1, (1 - t) * 26)
            pts.append(q)
        strap(f, pts, 0.012, X)
        for t in [0.04, 0.073]:
            f.stud(pts[round(72 * t)], 0.006, gold)
    from regalia import lathe

    lathe(f, hand, Z, [(-0.056, 0.001), (-0.055, 0.0123), (0.052, 0.0123), (0.055, 0.001)], hide, 20)
    for t in [-0.052, 0.052]:
        f.stud(hand + Z * t, 0.015, hide)
    f.finish("Bridle • curb, cheek buckles and split reins", 0.002)


def skirt():
    _steel, _gold, _dark, bright = dyes()
    blue, ivory, braid, _hide = cloth()
    for s in [-1, 1]:
        f = Forge()
        # Round the chest and rump with separate front and rear skirts.
        for front in [True, False]:

            def panel(t, v, d=0, front=front, s=s):
                u = sin(min(1, t / 0.446) * pi / 2)
                a = t * pi * 1.025
                low = 0.642 + 0.028 * sin(19 * t) + 0.012 * cos(37 * t + 2.4) + 0.027 * cos(t * 7)
                fold = (
                    0.017 * cos(28 * t + 3 * v) + 0.011 * sin(42 * t - 2 * v) + 0.007 * sin(13 * t)
                ) * (1.18 - v)
                if front:
                    y = -0.871 + 0.799 * t**1.5 + 0.066 * v * t - 0.038 * (1 - v) ** 2
                    x = 0.021 + (0.391 - 0.061 * v + fold) * u + 0.049 * (1 - v) ** 3 * (1 - u)
                    z = low + (1.312 + 0.247 * t - low) * v
                    high = horse.neck(1.33 + 0.223 * t, a)
                    high.x += 0.019 * u + 0.008
                    high.y -= 0.042 * cos(a)
                    high += V((0.191 * t**4, 0.251 * t**3, 0))
                    p = V((x, y, z)).lerp(high, v**6)
                else:
                    y = 1.135 - 0.95 * t**1.62 - 0.021 * v
                    x = 0.039 + (0.392 - 0.037 * v + fold) * u
                    z = low + (1.26 - low) * v
                    p = V((x, y, z))
                    k = v**4
                    p.x -= 0.045 * k * u + 0.041 * k * (1 - u)
                    p.y -= 0.02 * k * (1 - u)
                    p.z += 0.121 * k + 0.024 * k * sin(6 * t) - 0.043 * k * (1 - u)
                    p.x += 0.012 * (1 - u) + 0.006 * sin(t * 31) * v * v
                return V((s * (p.x + d * u), p.y + d * (1 - u) * (-1 if front else 1), p.z))

            ts = seq(112)
            rows = [[panel(t, v) for t in ts] for v in seq(46)]
            f.panel(rows, blue, False, (s < 0) == front)
            if not front:
                # Continue the same cut over the barrel to the dorsal seam.
                def cap(t, v):
                    p = panel(t, 1)
                    a = v * pi / 2
                    return V(
                        (
                            p.x * cos(a),
                            p.y - 0.064 * sin(a) * (1 - t),
                            p.z + (0.199 + 0.005 * sin(7 * t) - 0.058 * (1 - t) ** 5) * sin(a),
                        )
                    )

                f.panel([[cap(t, v) for t in ts] for v in seq(26)], blue, False, s > 0)
                f.pipe([cap(0, v) for v in seq(24)], 0.005, braid)
                # Folded tapes, set back from the piped edge.
                f.pipe([cap(0.081, v) for v in seq(26)], 0.009, braid)
                f.pipe([cap(0.85, v) for v in seq(26)], 0.012, braid)
            for i in [0, -1]:
                edge = [row[i] for row in rows]
                f.pipe(edge, 0.007, braid)
                if i == 0:
                    f.pipe(rows[i], 0.007, braid)
            for t in [0, 1]:
                f.panel(
                    [
                        [panel(t + (0.021 if t == 0 else -0.021) * u, v, 0.003) for u in [0, 1]]
                        for v in seq(42)
                    ],
                    braid,
                    False,
                )
            f.panel([[panel(t, v, 0.0035) for t in ts] for v in [0, 0.029]], braid, False)
            f.pipe([panel(t, 0.034, 0.005) for t in ts], 0.0019, bright)

            def mark(x, z, front=front):
                return panel((0.539 if front else 0.621) + x, 0.462 + z, 0.008)

            insignia(f, mark, 0.213, ivory, braid)
        f.finish("Barding • orphrey and split hem", 0.004)


def saddle(feet):
    _steel, gold, dark, bright = dyes()
    _blue, _ivory, braid, leather = cloth()
    f = Forge()

    # Saddle tree and flaps, then the rolled cantle.
    def seat(q, t):
        return V(
            (
                0.248 * q,
                0.087 + 0.285 * t,
                1.574 + 0.101 * t**4 - 0.033 * q * q + 0.028 * q**4 + 0.009 * cos(q * 6),
            )
        )

    rows = [[seat(q, t) for q in seq(56, -1, 1)] for t in seq(58, -1, 1)]
    f.panel(rows, leather, False)
    f.finish("Saddle • tree", 0.069)
    f = Forge()
    for i in [0, -1]:
        f.pipe(rows[i], 0.024, dark)
        f.pipe([p + 0.022 * Z for p in rows[i]], 0.004, gold)
    f.finish("Saddle • cantle and pommel")
    # Girth closes under the barrel, concealed on its sides by the flaps.
    f = Forge()
    f.panel(
        [
            [horse.barrel(y, a) + 0.023 * V((sin(a), 0, cos(a))) for a in angles(96)]
            for y in seq(8, -0.002, 0.113)
        ],
        dark,
    )
    for y in [-0.005, 0.116]:
        f.pipe(
            [horse.barrel(y, a) + 0.024 * V((sin(a), 0, cos(a))) for a in angles(96)],
            0.003,
            leather,
            True,
        )
    f.finish("Saddle • girth", 0.004)
    for s, foot in zip([1, -1], feet):
        f = Forge()

        def flap(t, v, s=s):
            return V(
                (
                    s * (0.248 + 0.165 * sin(v * pi / 2)),
                    0.054 + t * (0.338 - 0.076 * v),
                    1.576 - 0.506 * v + 0.055 * t * t,
                )
            )

        rows = [[flap(t, v) for t in seq(50, -1, 1)] for v in seq(32)]
        f.panel(rows, leather, False, s < 0)
        for j in [1, -2]:
            f.pipe([r[j] for r in rows], 0.002, gold)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.009, braid)
            f.pipe(rows[i], 0.008, braid)
        for t in seq(13, -1, 1):
            f.stud(flap(t, 0.975), 0.006, gold)
        f.finish("Saddle • skirt", 0.012)
        f = Forge()

        def hide(t, v, s=s):
            return V(
                (
                    s * (0.274 + 0.162 * sin(v * 1.6)),
                    0.068 + t * (0.337 - 0.07 * v),
                    1.59 - 0.403 * v + 0.033 * t * t,
                )
            )

        row = [[hide(t, v) for t in seq(34, -1, 1)] for v in seq(32)]
        f.panel(row, dark, False, s < 0)
        for i in [0, -1]:
            f.pipe([r[i] for r in row], 0.006, braid)
        f.pipe(row[-1], 0.006, braid)
        for t in seq(10, -1, 1):
            f.stud(hide(t, 0.94), 0.006, bright)

        # Tooled border and crossed leather keeper on each flap.
        def tooling(u, v, s=s, hide=hide):
            return hide(u, v) + s * 0.01 * X

        for t in [-0.914, 0.914]:
            f.pipe([tooling(t, v) for v in seq(33, 0.06, 0.914)], 0.0026, braid)
        f.pipe([tooling(t, 0.904) for t in seq(44, -0.914, 0.914)], 0.0026, braid)
        for j in range(7):
            p = 0.243 + 0.092 * j
            f.pipe([tooling(0.94, p), tooling(0.94, p + 0.046)], 0.0015, bright)
        strap(
            f, [tooling(0.44 + 0.055 * sin(t * 3.14), t) for t in seq(34, 0.05, 0.92)], 0.026, s * X, True
        )
        ring = tooling(0.49, 0.68) + X * s * 0.012
        f.pipe(
            [
                ring + V((0, y, z))
                for y, z in [(-0.033, -0.026), (0.033, -0.026), (0.033, 0.026), (-0.033, 0.026)]
            ],
            0.005,
            gold,
            True,
        )
        f.pipe([ring - Y * 0.029, ring + 0.009 * Y], 0.003, gold)
        f.finish("Saddle • sweat flap", 0.004)
        f = Forge()
        # The boot is wider at the ball. Sweep over it, not through it.
        base = foot + V((0.019 * s, -0.129, -0.1117))
        top = base + Z * 0.176
        f.pipe([base + V((0.106 * cos(a), 0, 0.176 * sin(a))) for a in seq(50, 0, pi)], 0.009, gold)
        for y in [-0.028, 0.028]:
            f.pipe([base + V((q, y, 0)) for q in [-0.109, 0.109]], 0.009, gold)
        for q in seq(10, -0.105, 0.105):
            f.pipe([base + V((q, -0.03, 0)), base + V((q, 0.03, 0))], 0.007, dark)
        ring = top + 0.024 * Z
        f.pipe([ring + 0.025 * (cos(a) * Y + sin(a) * Z) for a in angles(28)], 0.0055, bright, True)
        strap(
            f,
            [
                V((s * x, y, z))
                for x, y, z in [
                    horse.sample(
                        [
                            (0, abs(ring.x), ring.y, ring.z),
                            (0.12, 0.417, -0.224, 1.14),
                            (0.42, 0.379, -0.285, 1.286),
                            (0.68, 0.358, -0.317, 1.448),
                            (1, 0.274, -0.235, 1.593),
                        ],
                        t,
                    )
                    for t in seq(50)
                ]
            ],
            0.022,
            X,
            True,
        )
        f.finish("Stirrups • tread, bow and leather", 0.004)


def breast():
    f = Forge()
    start = V((0, -0.895, 1.31))
    for s in [-1, 1]:

        def arc(t, s=s):
            a = min(1, t * 1.49) * pi / 2
            return V((s * (0.337 * sin(a) + 0.016 * t), -0.895 + 0.63 * t**1.88, 1.31 + 0.225 * t * t))

        strap(f, [arc(t) for t in seq(68)], 0.031, V((s, -1, 0)), True)
        disk(f, arc(0.91), s * X, 0.033)
    disk(f, start, -Y, 0.092)
    insignia(f, lambda x, z: start + V((x, -0.021, z)), 0.068, cloth()[1])
    f.finish("Breast collar • latten badge", 0.003)


def build(hand, feet):
    bridle(hand)
    skirt()
    saddle(feet)
    breast()

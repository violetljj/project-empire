"""Hybrid horn stave, horn nocks, separate broad-mouthed lacquer case."""

from math import cos, pi, sin

import armory
from gong_kit import dyes, sun
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, lathe, paint, seq


def bow(grip):
    ink, gold, red, _, hide = dyes()
    horn = paint("Ox horn", (0.387, 0.187, 0.072), 0.06, 0.4, 451)
    flax = armory.surface("Bow · flax", (0.59, 0.39, 0.155))
    nock = V((0.18979, -0.200417, 1.04))
    back = nock - grip
    back.z = 0
    side = Z.cross(back).normalized()

    def center(t):
        u = abs(t)
        lift = 0.8428 if t > 0 else 0.91013
        # Short rigid forward hooks beyond the bridges; the full draw uses
        # the same bearing surfaces and nocking point as the string solver.
        f = (
            0.5
            - 0.5 * cos(u * pi)
            + 0.084 * sin(2 * pi * u) ** 2 * u
            - 0.63 * max(0, (u - 0.983) * 11) ** 2
        )
        f -= 0.134 * sin(u * pi) ** 2 * sin(2 * pi * u)
        return grip + back * f + Z * ((lift + 0.0029 * (1 if t > 0 else -1)) * t)

    def section(t, relief=0):
        u = abs(t)
        axis = side.cross((center(t + 0.0001) - center(t - 0.0001)).normalized())
        w = 0.013 + 0.012 * sin(pi * min(1, u)) ** 0.6 if u > 0.12 else 0.013
        v = 0.013 + 0.005 * sin(pi * min(1, u)) ** 0.6
        if u > 0.96:
            w = 0.018
        return [
            center(t) + axis * (w + relief) * cos(a) + side * (v + relief) * sin(a) for a in angles(24)
        ]

    def stripes(i, j):
        if abs(i - 198) > 169:
            return gold if j in (5, 6, 17, 18) else ink
        if j in (5, 6, 17, 18):
            return gold
        return red if 6 < j < 17 else horn

    c = armory.Cast()
    c.sheet([section(t) for t in seq(396, -1.056, 1.056)], stripes)
    armory.leather_grip(c, grip, 0.085, 0.0155, [hide, hide, red], 18)
    for s in (-1, 1):
        for u in (0.108, 0.127, 0.348, 0.361, 0.832, 0.856, 0.881, 0.979, 0.997, 1.043):
            c.sheet(
                [
                    section(s * u + t, h)
                    for t, h in [(-0.006, 0), (-0.004, 0.0026), (0.004, 0.0026), (0.006, 0)]
                ],
                gold if u != 0.856 else red,
            )
    c.line([nock - Z * 0.91013, nock + Z * 0.8428], 0.0019, flax, 12)
    c.line([nock - Z * 0.029, nock + Z * 0.073], 0.0025, hide)
    c.emit("Longbow • horn and yew", "prop_l")


def case():
    ink, gold, red, _team, hide = dyes()
    reed = paint("Reed", (0.34, 0.159, 0.046))
    plume = paint("Heron", (0.88, 0.75, 0.45))
    p = V((-0.037, 0.142, 0.947))
    d = V((0.407, 0.146, 0.909)).normalized()
    x = Y.cross(d).normalized()
    y = d.cross(x)
    f = Forge()
    lathe(
        f,
        p,
        d,
        [
            (0, 0.008),
            (0.002, 0.051),
            (0.45, 0.064),
            (0.471, 0.068),
            (0.48, 0.065),
            (0.479, 0.057),
            (0.34, 0.052),
        ],
        ink,
        68,
    )
    for h in (0.015, 0.065, 0.174, 0.371, 0.432, 0.464):
        r = 0.055 + 0.029 * h
        lathe(
            f,
            p + d * h,
            d,
            [(-0.009, r - 0.005), (-0.007, r), (0.007, r), (0.009, r - 0.005)],
            gold if h in (0.015, 0.174, 0.371) else red,
        )
    lathe(f, p, d, [(0.181, 0.059), (0.36, 0.064)], hide)
    sun(f, p + 0.275 * d + 0.066 * y, y, 0.052)
    for u in (0.079, 0.397):
        f.pipe([p + d * u - 0.047 * y - Y * t for t in seq(8, 0, 0.075)], 0.023, hide)
    f.finish("Yan / case")
    for i, a in enumerate(angles(8)):
        f = Forge()
        radial = x * cos(a) + y * sin(a)
        top = p + 0.344 * d + radial * 0.024
        axis = (d + 0.157 * radial).normalized()
        head = top + axis * (0.305 + 0.031 * sin(5 * i))
        lathe(f, head, axis, [(-0.32, 0.0049), (-0.015, 0.0049), (-0.008, 0.006), (0, 0.006)], reed, 12)
        for h in (-0.116, -0.022):
            lathe(f, head, axis, [(h - 0.006, 0.006), (h, 0.006)], red, 12)
        for angle in angles(3):
            out = axis.orthogonal().normalized()
            edge = out * cos(angle) + axis.cross(out) * sin(angle)

            def vane(t, u, edge=edge, head=head, axis=axis):
                return (
                    head
                    + axis * (-0.118 + 0.09 * t + 0.008 * u)
                    + edge * (0.004 + u * 0.014 * (1 - (1 - t) ** 4))
                )

            rows = [[vane(t, u) for u in seq(7)] for t in seq(21)]
            f.panel(rows, plume, False)
            for j in (6, 9, 12):
                f.pipe(rows[j], 0.0012, red)
        f.finish("Yan / flights", 0.001)

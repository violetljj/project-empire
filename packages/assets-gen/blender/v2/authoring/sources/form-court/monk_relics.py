"""Openwork shrine finial and a chaplet bound at the free palm."""

from math import cos, pi, sin, tau

from halberd import panel, rim, seq, stud
from mathutils import Vector as V


def relics(m):
    _wool, ivory, _blue, gold, dark, lining, stone = m
    joint = "prop_r"
    o = V((-0.36, -0.3492, 0))
    x = V((0.946, 0.324, 0))
    z = V((0, 0, 1))
    y = z.cross(x)

    def coord(a, r, h):
        return o + r * (x * cos(a) + y * sin(a)) + z * h

    def spindle(name, mat, rings):
        panel(
            name,
            joint,
            mat,
            [[coord(a, r, h) for a in seq(40, 0, tau)[:-1]] for h, r in rings],
            (len(rings), 13),
            True,
        )

    spindle(
        "Ash", dark, [(0, 0.018), (0.052, 0.019), (0.31, 0.015), (1.019, 0.017), (1.28, 0.017), (1.77, 0.019)]
    )
    spindle("Ferrule", gold, [(0, 0.019), (0.032, 0.022), (0.037, 0.022), (0.041, 0.018)])
    spindle(
        "Shrine",
        gold,
        [
            (1.702, 0.018),
            (1.73, 0.025),
            (1.738, 0.029),
            (1.745, 0.024),
            (1.782, 0.024),
            (1.798, 0.044),
            (1.815, 0.013),
        ],
    )
    for h in [0.046, 1.004, 1.009, 1.278, 1.29, 1.693, 1.72]:
        rim("Ring", joint, gold, [coord(a, 0.019, h) for a in seq(30, 0, tau)[:-1]], 0.003, 13, True)
    rim(
        "Binding",
        joint,
        lining,
        [coord(t * 18 * tau, 0.016, 1.028 + 0.238 * t) for t in seq(312)],
        0.0024,
        32,
    )
    crown = o + z * 1.894
    for r, rad in [(0.1, 0.01), (0.089, 0.0033)]:
        rim(
            "Halo",
            joint,
            gold,
            [crown + r * (x * sin(a) + z * cos(a)) for a in seq(84, 0, tau)[:-1]],
            rad,
            35,
            True,
            False,
        )
    for n in range(4):
        u = x * cos(n * pi / 2) + z * sin(n * pi / 2)
        v = x * sin(n * pi / 2) - z * cos(n * pi / 2)

        def bar(a, t, u=u, v=v):
            return crown + u * (0.004 + 0.074 * t) + v * (0.012 + 0.017 * t**4) * sin(a) + y * 0.012 * cos(a)

        panel(
            "Reliquary",
            joint,
            gold,
            [[bar(a, t) for a in seq(24, 0, tau)[:-1]] for t in seq(14)],
            (7, 12),
            True,
            thick=0.005,
        )
        stud("Pearl", joint, crown + u * 0.101, 0.014, ivory)
    for s in [-1, 1]:
        stud("Jewel", joint, crown + y * s * 0.013, 0.021, stone)
    for a in seq(12, 0, tau)[:-1]:
        stud("Boss", joint, crown + 0.1 * (x * sin(a) + z * cos(a)) - 0.008 * y, 0.0047, gold)

    def loop(a):
        return V((0.326 + 0.039 * sin(a), -0.077 - 0.046 * cos(a), 0.878 - 0.015 * cos(a)))

    rim("Rosary", "hand_l", gold, [loop(a) for a in seq(46, 0, tau)[:-1]], 0.003, 22, True)
    for i, a in enumerate(seq(14, 0, tau)[:-1]):
        stud("Bead", "hand_l", loop(a), 0.0105, dark if i % 3 else gold)

    def bead(a):
        return V((0.36 + 0.022 * sin(a * 0.5), -0.062 + 0.039 * sin(a), 0.798 + 0.077 * cos(a)))

    rim("Rosary", "hand_l", gold, [bead(a) for a in seq(47, 0, tau)], 0.0032, 26)
    for k, a in enumerate(seq(23, 0, tau)[:-1]):
        stud("Bead", "hand_l", bead(a), 0.009, dark if k % 5 else gold)
    p = bead(pi)
    rim("Pendant", "hand_l", gold, [p, p - z * 0.054], 0.006, 2)
    rim("Pendant", "hand_l", gold, [p - z * 0.024 - x * 0.017, p - z * 0.024 + x * 0.017], 0.005, 2)

"""The Martin. Laminated stave, a leather socket on the pack frame and split fly."""

from math import cos, pi, sin, tau

import armory
from ranger_kit import Maker, V, X, Y, Z, lin


def part(q, name, joint="spine_03"):
    ob = q.finish("Martin / " + name)
    ob["joint"] = joint
    return ob


def bow(m, grip):
    """Keep V2's two string seats and arrow shelf; carve a reflex outboard of each shoulder."""
    c = armory.Cast()
    draw = V((-0.91, 0.414, 0)).normalized()
    across = Z.cross(draw)
    flax = armory.surface("Bow · flax", (0.31, 0.15, 0.042))
    string = V((0.18979, -0.200417, 1.04))
    a, b = string - Z * 0.91013, string + Z * 0.8428

    def center(t):
        x = abs(t)
        # Deflex, then return the recurved tips ahead of the notches.
        r = 0.167 * x * x + 0.046 * sin(pi * x) ** 2 * x - 0.062 * x**17 * (x - 1) * 8
        return grip + draw * r + Z * ((b.z - grip.z if t > 0 else grip.z - a.z) * t)

    def ring(t, h=0):
        up = (center(t + 0.0001) - center(t - 0.0001)).normalized()
        side = across.cross(up)
        x = abs(t)
        w = (0.024 - 0.013 * x) * min(1, 0.56 + max(0, x - 0.096) * 8)
        v = (0.016 - 0.007 * x) * min(1, 0.77 + max(0, x - 0.096) * 6)
        return [
            center(t) + side * (w + h) * cos(j) + across * (v + h) * sin(j) for j in lin(24, 0, tau)[:-1]
        ]

    def stripe(i, j):
        if i < 18 or i >= 302:
            return m["ink"] if j not in [5, 6, 17, 18] else m["gilt"]
        if j in (5, 6, 17, 18):
            return m["brass"]
        return m["shaft"] if 6 < j < 17 else m["hide"]

    c.sheet([ring(t) for t in lin(320, -1.029, 1.029)], stripe)
    armory.leather_grip(c, grip, 0.086, 0.014, [m["burnt"], m["hide"], m["burnt"]], 19)
    gem = Maker(m)
    for s in [-1, 1]:
        for t in [0.105, 0.126, 0.302, 0.309, 0.829, 0.851, 0.866, 0.985, 1.004]:
            c.sheet(
                [
                    ring(s * t + u, h)
                    for u, h in [(-0.005, 0), (-0.003, 0.0025), (0.003, 0.0025), (0.005, 0)]
                ],
                m["gilt"],
            )
        for d in [-1, 1]:
            for i in range(4):
                gem.tube(
                    [
                        ring(s * (0.148 + 0.023 * i + 0.025 * x), 0.0013)[(6 * d + round(x * 3)) % 24]
                        for x in lin(12)
                    ],
                    0.0019,
                    "cream",
                )
    part(gem, "Herringbone", "prop_l")
    c.line([a, b], 0.0019, flax, 12)
    c.line([string - 0.036 * Z, string + 0.081 * Z], 0.0024, m["burnt"])
    c.emit("Longbow • martin ash", "prop_l")


def standard(m):
    origin = V((-0.021, 0.158, 0.952))
    shaft = V((-0.148, 0.095, 1))
    fly = V((-0.922, 0.387, 0))
    face = fly.cross(Z).normalized()

    def post(z):
        return origin + shaft * (z - origin.z)

    q = Maker(m)
    q.tube([post(z) for z in lin(29, 0.947, 2.308)], 0.016, "burnt", 24)
    part(q, "Staff")
    q = Maker(m)
    q.spin(
        origin,
        shaft,
        [(0, 0.018), (0.004, 0.034), (0.32, 0.031), (0.351, 0.038), (0.36, 0.034)],
        "hide",
        32,
    )
    for z in [0.976, 1.248, 1.285, 1.799, 1.829, 2.246, 2.282]:
        r = 0.038 if z < 1.4 else 0.022
        q.spin(
            post(z), shaft, [(-0.011, r * 0.88), (-0.009, r), (0.009, r), (0.011, r * 0.88)], "gilt", 24
        )
    for z in [1.033, 1.235]:
        q.tube(
            [post(z) + X * (0.102 * u) - Y * (0.028 + 0.066 * u * u) for u in lin(28, -1, 1)],
            0.021,
            "burnt",
            12,
        )
        for s in [-1, 1]:
            q.button(post(z) + X * (s * 0.071) - Y * 0.04, Y, 0.014, "brass")
    part(q, "Socket")
    q = Maker(m)
    q.spin(
        post(2.29),
        shaft,
        [(0, 0.021), (0.018, 0.037), (0.035, 0.019), (0.064, 0.053), (0.147, 0.001)],
        "gilt",
        8,
    )
    q.spin(post(2.293), shaft, [(0.013, 0.024), (0.018, 0.039), (0.023, 0.023)], "ink", 24)
    for s in [-1, 1]:
        q.button(post(2.355) + face * s * 0.043, s * face, 0.019, "wax")
    part(q, "Spearhead")

    # Warp coordinates stay continuous along both sides of the chevron cut.
    def point(u, v, h=0):
        x = 0.78 * u - 0.257 * u**4 * (1 - abs(v))
        z = 2.041 + 0.207 * v - 0.075 * x + 0.032 * sin(x * 9.5 + 0.28 * v) * min(1, x * 13)
        curl = 0.049 * sin(12 * x + v * 0.53) + 0.019 * sin(x * 17 - 1.3 * v)
        return post(z) + fly * (0.009 + x) + face * (h + curl * min(1, x * 9))

    for side in [1, -1]:

        def pt(u, v, h=0, side=side):
            return point(u, v, side * (0.003 + h))

        q = Maker(m)
        q.grid([[pt(u, v) for u in lin(108)] for v in lin(48, -1, 1)[::side]], "field")
        part(q, "Silk")
        q = Maker(m)
        for s in [-1, 1]:
            q.grid(
                [[pt(u, v * s, 0.001) for u in lin(80)] for v in lin(4, 0.916, 1)[:: s * side]], "brass"
            )
            q.tube([pt(u, s, 0.002) for u in lin(96)], 0.003, "gilt", 8)
            q.grid(
                [
                    [pt(u, v, 0.001) for u in lin(5, 0.5 - 0.112 * abs(v), 0.552 - 0.112 * abs(v))]
                    for v in lin(24, 0, s * 0.922)[:: s * side]
                ],
                "cream",
            )
        for u in [0.04, 0.067, 1]:
            q.tube([pt(u, v, 0.002) for v in lin(72, -1, 1)], 0.006, "gilt", 8)
        part(q, "Galloon")
        q = Maker(m)
        q.cross(lambda x, z, side=side: pt(0.266 + side * x, z, 0.006), 0.164, 0.591)
        part(q, "Cross")

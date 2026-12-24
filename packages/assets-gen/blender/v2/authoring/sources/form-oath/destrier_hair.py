"""Layered locks with a heavier sweep on the horse's near side."""

from math import cos, pi, sin, sqrt, tau
from random import Random

from destrier import FORE, HIND, NECK, N, axes, face, limb, sample
from destrier_mesh import Sculpt, material
from mathutils import Vector


def crest(t):
    # root of the mane along the poll and withers
    y, z = sample(
        [
            (0, -1.169, 2.127),
            (0.115, -1.054, 2.142),
            (0.26, -0.927, 2.071),
            (0.42, -0.800, 1.971),
            (0.71, -0.575, 1.75),
            (1, -0.369, 1.556),
        ],
        t,
    )
    return Vector((0, y, z))


def lockroot(z, y):
    w, front, back = sample(NECK, z)
    c = 1 - 2 * (y - front) / (back - front)
    return w * sqrt(max(0, 1 - c * c))


def crestlock(seed, t, s, dist, depth, phase, height):
    root = crest(seed)
    u = 1 - (1 - t) ** 2
    z = root.z + height * sin(pi * t) ** 0.78 * (1.0 - t) ** 3 - dist * t * t
    # An outward arc above the coat before the lock spills over the side.
    y = root.y + 0.067 * u + 0.05 * t + 0.004 * sin(phase + t * 10) - 0.033 * t * t
    landing = lockroot(z, y)
    taper = 0.9 + 0.1 * cos(t * tau * 2 + phase)
    x = landing + (0.012 + depth) * u * taper
    x = max(x, (0.079 + seed * 0.043) * sin(0.78 * pi * t))
    x += 0.009 * sin(phase + t * 8) * u + 0.002
    return Vector((s * x, y, z))


def mane(o, palette, rand):
    for s in [-1, 1]:
        count = 64 if s > 0 else 47
        for i in range(count):
            seed = (i + 0.5) / count
            # Undercoat, longer waves, outer flyaways.
            span = (
                0.23 + 0.073 * sin(seed * pi) - 0.079 * seed if s > 0 else 0.119 + 0.027 * sin(seed * 10)
            )
            for j, diameter in enumerate((0.023, 0.009, 0.0013)):
                phase = 4 * pi * seed + rand.uniform(-0.9, 0.9)
                dist = span * (0.97 + 0.134 * cos(39 * seed + phase) + rand.uniform(-0.09, 0.14))
                depth = [0.007, 0.021, 0.026][j] + rand.uniform(-0.003, 0.008)
                ht = 0.062 + 0.024 * sin(phase) + j * 0.018
                if j == 2:
                    dist *= rand.uniform(0.66, 1.23)
                pts = [crestlock(seed, t / 19, s, dist, depth, phase, ht) for t in range(20)]
                # Wind combed from the poll toward the withers.
                for k, p in enumerate(pts):
                    t = k / 19
                    p.y += 0.022 * t * sin(phase + t * 6) + seed * 0.024 * t + 0.021 * t * t
                m = palette[0] if j == 0 else rand.choice(palette)
                o.path(
                    pts,
                    lambda t, diameter=diameter: (
                        diameter * (0.009 + (0.96 + 0.104 * sin(3 * t)) * (1 - t**2.8) ** 0.89)
                    ),
                    m,
                    8 if j == 0 else 5,
                    (0, 1, 0),
                    0.77 if j == 0 else 0.52,
                )
    # Forelock split by the blaze.
    for i in range(38):
        u = rand.uniform(-1, 1)
        s = -1 if u < 0.17 else 1
        base = face(0.006, 1.012 * u)
        points = []
        size = rand.uniform(0.44, 1.07)
        for j in range(19):
            t = j / 18
            a = 0.65 * u + s * (0.24 * t + 0.13 * sin(t * 4.5) + 0.228 * t * t)
            d = -0.011 + 0.174 * size * t**1.7
            p = face(d, a) + N * (0.022 * sin(t * pi) ** 0.65 + 0.008)
            p.z += 0.032 * sin(t * pi) ** 1.33 * (1 - t) ** 1.8
            points.append(base.lerp(p, 1 - (1 - t) ** 6))
        rad = rand.uniform(0.002, 0.013)
        o.path(
            points,
            lambda t, rad=rad: rad * (1.01 - t**2.3),
            rand.choice(palette),
            7,
            (1, 0, 0),
            0.63,
        )


def tail(o, palette, rand):
    stem = [
        (0, 0, 0.918, 1.384, 0.057),
        (0.09, 0.001, 1.055, 1.342, 0.078),
        (0.21, 0.013, 1.143, 1.211, 0.085),
        (0.46, 0.025, 1.215, 0.854, 0.083),
        (0.68, 0.002, 1.217, 0.59, 0.08),
        (0.82, -0.033, 1.225, 0.371, 0.089),
        (1, -0.07, 1.165, 0.154, 0.066),
    ]
    for i in range(93):
        a = tau * (i % 31) / 31
        col = i // 31
        length = rand.uniform(0.875, 1.022)
        strand = rand.uniform(-0.8, 0.9)
        depth = [0.49, 0.87, 1.035][col] * rand.uniform(0.86, 1.086)
        pts = []
        for j in range(30):
            t = j / 29
            f = t * length
            x, y, z, w = sample(stem, f)
            bend = a + f * 0.39 + 0.076 * sin(a * 5.5 + t * 10)
            r = w * depth * (1 + 0.07 * sin(f * 14 + strand))
            r += col * 0.011 * t**5 * (1.1 + strand)
            xx = x + r * cos(bend) + 0.014 * sin(9 * f + a + strand) * t
            yy = y + r * sin(bend) * min(1, t * 5) + 0.016 * sin(13 * f + a + strand) * t * t
            zz = z + max(0, 1 - 6 * f) * r * sin(bend)
            pts.append(Vector((xx, yy, zz)))
        rad = [0.031, 0.015, 0.0027][col] * rand.uniform(0.8, 1.04)
        m = palette[0] if col == 0 else rand.choice(palette)
        o.path(
            pts,
            lambda t, rad=rad, col=col: rad * (1.016 - t ** (6 - col)) ** 0.91,
            m,
            7 if col < 2 else 5,
            (1, 0, 0),
            0.91,
        )


def feather(o, palette, rand):
    for s in [-1, 1]:
        for leg in [FORE, HIND]:
            for i in range(21):
                a = pi + (i - 10) * 0.157
                p = limb(leg, s, 0.226, a).lerp(axes(leg, s, 0.226)[0], 0.34)
                q = limb(leg, s, 0.181, a)
                end = limb(leg, s, 0.12, a)
                end.y += rand.uniform(0.026, 0.069)
                end.z -= rand.uniform(-0.027, 0.022)
                end.x += rand.uniform(-0.011, 0.011)
                pts = []
                for j in range(10):
                    t = j / 9
                    v = p * (1 - t) ** 2 + q * 2 * t * (1 - t) + end * t * t
                    v.y += 0.010 * sin(t * pi)
                    pts.append(v)
                rad = rand.uniform(0.003, 0.008)
                o.path(
                    pts,
                    lambda t, rad=rad: rad * (1.01 - t * t),
                    rand.choice(palette[:3]),
                    6,
                )


def build():
    palette = [
        material("Mane • " + name, c, 0.61, 0, 373)
        for name, c in [
            ("ebony", (0.007, 0.005, 0.005)),
            ("walnut", (0.012, 0.008, 0.007)),
            ("ash", (0.017, 0.012, 0.010)),
            ("chestnut", (0.034, 0.019, 0.014)),
        ]
    ]
    rand = Random(26801)
    for method, label in [
        (mane, "Mane & forelock"),
        (tail, "Switch"),
        (feather, "Fetlocks"),
    ]:
        ob = Sculpt()
        method(ob, palette, rand)
        ob.emit(label)

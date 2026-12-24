"""The Merlin. Raised hunting hood, paired feathers and scalloped shoulder wings."""

from math import cos, exp, pi, sin, tau

from greaves_craft import material
from mathutils import Vector as V
from ranger import profile
from ranger_kit import Maker, X, Y, lin


def fabrics():
    return {
        "azure": material("Falcon | field azure", (0.021, 0.049, 0.162), 0.74),
        "deep": material("Falcon | midnight", (0.007, 0.015, 0.044), 0.72),
        "cream": material("Falcon | pearl wool", (0.752, 0.659, 0.477), 0.71),
        "ivory": material("Falcon | ivory", (0.934, 0.837, 0.624), 0.74),
        "brass": material("Falcon | gilt bronze", (0.638, 0.321, 0.063), 0.31, 0.73),
        "gilt": material("Falcon | gilding", (0.968, 0.548, 0.125), 0.32, 0.56),
        "steel": material("Falcon | pewter", (0.246, 0.252, 0.273), 0.31, 0.76),
        "rust": material("Falcon | sealing wax", (0.366, 0.036, 0.013), 0.42, 0.21),
        "bark": material("Falcon | chestnut", (0.074, 0.021, 0.007), 0.53),
        "copper": material("Falcon | copper", (0.216, 0.057, 0.019), 0.47),
        "iron": material("Falcon | blued steel", (0.058, 0.067, 0.103), 0.33, 0.69),
    }


def done(q, name, bone):
    ob = q.finish("Merlin | " + name)
    ob["joint"] = bone
    return ob


def hood(colors):
    # z, width, depth, centreline, cheek opening. Lift the brow towards the centre.
    crown = [
        (0, 1.365, 0.099, 0.131, -0.021, 1.959),
        (0.16, 1.423, 0.076, 0.124, -0.025, 1.663),
        (0.255, 1.466, 0.083, 0.123, -0.028, 1.261),
        (0.39, 1.517, 0.097, 0.136, -0.030, 0.881),
        (0.56, 1.597, 0.099, 0.138, -0.032, 0.67),
        (0.68, 1.637, 0.096, 0.144, -0.028, 0.29),
        (0.754, 1.667, 0.084, 0.128, -0.019, 0),
        (0.825, 1.687, 0.069, 0.109, -0.005, 0),
        (0.903, 1.715, 0.045, 0.074, 0.019, 0),
        (0.978, 1.746, 0.013, 0.037, 0.053, 0),
        (1, 1.754, 0.002, 0.006, 0.074, 0),
    ]

    def hoodpoint(v, t, h=0):
        z, w, b, y, g = profile(crown, t)
        g = max(0, g) if t < 0.754 else 0
        a = g + v * (tau - 2 * g)
        crest = exp(-(((t - 0.735) / 0.139) ** 2))
        fold = (0.004 * sin(12 * a + 7 * t) + 0.002 * cos(17 * a - 4 * t) + 0.0031 * cos(8 * a - 5 * t)) * (
            1 - t
        ) ** 0.59
        r = h + fold
        return V(
            (
                (w + r) * sin(a),
                y - (b + r) * cos(a),
                z + 0.0072 * sin(4 * a + 1.28) * (1 - t) - crest * 0.012 * (1 - cos(a)),
            )
        )

    q = Maker(colors)
    ts = lin(69, 0, 1)

    def skin(depth, inside):
        q.grid(
            [[hoodpoint(v, t, depth) for v in lin(94)] for t in (ts[::-1] if inside else ts)],
            "deep" if inside else "azure",
        )

    skin(0, False)
    skin(-0.0036, True)
    done(q, "Cowl", "head")
    q = Maker(colors)
    for s in (-1, 1):

        def facing(u, t, s=s):
            w = 0.019 * (1 + 0.36 * exp(-(((t - 0.679) / 0.098) ** 2)))
            v = w * u
            return hoodpoint(v if s > 0 else 1 - v, t, 0.0028 + 0.001 * sin(u * pi))

        q.grid([[facing(u, t) for u in lin(5)] for t in lin(52, 0, 0.765)[::s]], "brass")
        for u, k, r in [(0, "gilt", 0.0023), (1, "gilt", 0.0018), (1.27, "deep", 0.0017)]:
            q.tube([facing(u, t) for t in lin(52, 0, 0.76)], r, k, 7)
        for t in lin(23, 0.07, 0.716):
            q.button(facing(0.48, t), V((s * 0.46, -1, 0.15)), 0.0026, "gilt")
    for a in [0.205, 0.494, 0.802]:
        q.tube([hoodpoint(a, t, 0.0011) for t in lin(51, 0.012, 0.934)], 0.0017, "deep", 8)
    done(q, "Chevrons", "head")
    # A shaped circlet frames the eyes, passing below the two feather stems.
    q = Maker(colors)

    def circ(a, t):
        return V(
            (
                0.109 * sin(a),
                -0.026 - 0.147 * cos(a),
                1.611 - 0.017 * abs(sin(a)) + 0.032 * max(0, cos(a)) ** 16 + t * 0.015 + 0.002 * sin(4 * a),
            )
        )

    aa = lin(132, 0, tau)[:-1]
    q.grid([[circ(a, t) for a in aa] for t in lin(5)], "brass", True)
    for h in [0, 1]:
        q.tube([circ(a, h) for a in aa], 0.0025, "gilt", 8, True)
    for a in lin(32, 0.1, tau - 0.1):
        q.button(circ(a, 0.5), V((sin(a), -cos(a), 0.09)), 0.003)
    for s in [-1, 1]:
        start = circ(0.064 * s, 0.61)
        for i in range(3):
            q.tube(
                [
                    start + V((s * t * (0.011 + 0.007 * i), -0.003, 0.023 * sin(t * 1.8) + 0.009 * i * t))
                    for t in lin(10)
                ],
                0.003,
                "gilt",
            )
    pin = circ(0, 0.5) - Y * 0.001
    q.button(pin, -Y, 0.015, "gilt")
    q.button(pin - Y * 0.006, -Y, 0.01, "rust")
    done(q, "Brow band", "head")
    q = Maker(colors)
    for j in range(4):
        a = (j - 1.5) * 0.031

        def curl(t, u, a=a):
            return V(
                (
                    a + 0.018 * t + 0.008 * cos(t * 4 + a * 104) + 0.007 * sin(u),
                    -0.143 - 0.005 * cos(t * 3 + a * 31) - 0.006 * cos(u),
                    1.646 - 0.059 * t + 0.0045 * sin(a * 39),
                )
            )

        q.grid([[curl(t, u) for u in lin(11, 0, tau)[:-1]] for t in lin(18, 1, 0)], "bark", True, True)
        for u in [-0.56, 0.29, 0.87]:
            q.tube([curl(t, u) for t in lin(16)], 0.00091, "copper")
    done(q, "Sidelocks", "head")


def plumage(colors):
    q = Maker(colors)
    root = V((-0.103, -0.052, 1.591))
    for i in range(2):

        def quill(t, i=i):
            return root + V(
                (
                    -0.125 * t**1.62 - 0.056 * i * t,
                    0.135 * t - 0.032 * i * t,
                    0.25 * t - 0.05 * t * t - 0.074 * i * t,
                )
            )

        def vane(x, t, i=i):
            width = (0.033 - 0.006 * i) * sin(pi * t) ** 0.71 * (1 + 0.133 * x)
            notch = 1 - 0.49 * sum(
                exp(-(((t - 0.03 * x - a) / 0.009) ** 2)) for a in (0.37, 0.39, 0.56, 0.719, 0.756, 0.817)
            )
            return quill(t) + V(
                (
                    x * width * notch,
                    -0.012 * x * x * notch * sin(pi * t),
                    x * width * (0.68 + 0.46 * i) - 0.006 * x * x,
                )
            )

        rows = lin(96, 0.004, 0.996)
        q.grid([[vane(u, t) for u in lin(8, -1, 1)] for t in rows], "ivory" if not i else "cream")
        q.grid([[vane(u, t) + Y * 0.0015 for u in lin(8, -1, 1)] for t in rows[::-1]], "cream")
        q.tube([quill(t) - Y * 0.002 for t in rows], 0.002, "gilt")
        for t in lin(35, 0.158, 0.926):
            for s in [-1, 1]:
                q.tube(
                    [vane(s * u, t + u * 0.053) - Y * 0.0007 for u in lin(5)],
                    0.00053,
                    "cream" if not i else "ivory",
                    5,
                )
    q.button(root, -X - Y, 0.026, "brass")
    q.button(root - 0.007 * (X + Y), -X - Y, 0.021, "gilt")
    q.button(root - 0.014 * (X + Y), -X - Y, 0.011, "rust")
    done(q, "Flight feathers", "head")


def mantle(colors):
    # Garment radii explicitly clear the right of the bowstring at full rest.
    def cut(a, t, h=0, under=False):
        s, c = sin(a), cos(a)
        w, b, z = profile(
            [
                (0, 0.063, 0.081, 1.432),
                (0.195, 0.139, 0.125, 1.411),
                (0.444, 0.215, 0.155, 1.379),
                (0.718, 0.268, 0.169, 1.317),
                (1, 0.307, 0.183, 1.244),
            ],
            t,
        )
        # Roll the open throat into the clavicle and expose the jaw/neck.
        plunge = max(0, 1 - t / 0.49) ** 1.4
        z -= plunge * (0.018 + 0.032 * max(0, 1 - abs(s) * 1.28) * max(c, 0))
        b -= 0.036 * max(0, 1 - t / 0.32) ** 1.72
        flare = abs(s)
        fold = (0.006 * sin(a * 10 + t * 2) + 0.0031 * sin(16 * a - 3 * t) + 0.0026 * cos(24 * a + t)) * t
        w += 0.016 * max(0, -s) * t
        b += 0.017 * max(c, 0) ** 9 * t
        b -= 0.024 * max(0, s) ** 1.3 * t
        z += 0.031 * s * s * t - 0.102 * t * t * flare**1.35 - 0.094 * max(0, -c) ** 3 * t * t
        z += 0.009 * sin(8 * a + 0.38) * t + 0.037 * t * t * (1 - abs(sin(3 * a))) ** 2
        if under:
            w += 0.001
            z -= 0.053 * t * t * (0.91 + 0.46 * cos(10 * a))
            h -= 0.009
        return V((s * (w + fold + h), -0.026 - c * (b + fold + h), z))

    aa = lin(168, 0, tau)[:-1]
    for under, name in [(True, "Snow wing"), (False, "Falcon mantle")]:
        q = Maker(colors)
        q.grid(
            [[cut(a, t, 0, under) for a in aa] for t in lin(49, 1, 0)], "cream" if under else "azure", True
        )
        q.grid([[cut(a, t, -0.0045, under) for a in aa] for t in lin(32)], "deep", True)
        q.grid([[cut(a, 1, h, under) for a in aa] for h in [-0.0045, 0]], "brass", True)
        done(q, name, "spine_03")
        q = Maker(colors)
        q.grid([[cut(a, t, 0.0018, under) for a in aa] for t in lin(3, 1, 0.967)], "brass", True)
        for t, r, m in [(1, 0.0031, "gilt"), (0.966, 0.0017, "gilt"), (0.94, 0.0011, "cream")]:
            q.tube([cut(a, t, 0.0021, under) for a in aa], r, m, 8, True)
        if not under:
            for a in lin(43, 0.18, tau - 0.18):
                q.button(cut(a, 0.898, 0.0018), V((sin(a), -cos(a), 0.29)), 0.0048, "brass")
        done(q, name + " edging", "spine_03")
    q = Maker(colors)
    for t, h, r, k in [(0.034, 0.004, 0.0056, "brass"), (0.08, 0.0031, 0.0024, "gilt")]:
        q.tube([cut(a, t, h) for a in aa], r, k, 8, True)
    done(q, "Collar", "spine_03")
    q = Maker(colors)
    q.cross(lambda x, z: cut(x, 0.66 - z, 0.007), 0.319, 0.223)
    done(q, "Pectoral cross", "spine_03")
    q = Maker(colors)
    for s in [-1, 1]:
        centre = cut(s * 0.92, 0.475, 0.004)
        axis = V((s * 0.66, -1, 0.29)).normalized()
        q.button(centre, axis, 0.027, "brass")
        q.button(centre + axis * 0.006, axis, 0.021, "deep")
        q.button(centre + axis * 0.014, axis, 0.009, "gilt")
        for j in range(3):
            q.tube(
                [
                    cut(s * (0.92 + t * 0.505), 0.475 + (0.15 + 0.071 * j) * sin(pi * t) + 0.118 * t, 0.005)
                    for t in lin(17)
                ],
                0.0022,
                "brass",
            )
    done(q, "Shoulder seals", "spine_03")


def train(colors):
    def cape(u, t, h=0):
        w = 0.128 + 0.13 * t
        drop = 1.276 - 0.232 * t - 0.35 * t**1.37
        fall = drop + t * t * (0.093 * abs(u) + 0.071 * abs(sin(u * 3 * pi / 2)))
        y = 0.083 + 0.14 * t - 0.049 * u * u + 0.011 * cos(13 * u + 0.61 * t) + 0.011 * cos(9 * u - 0.8 * t)
        return V((u * w, y + h, fall))

    q = Maker(colors)
    q.grid([[cape(u, t) for u in lin(86, -1, 1)] for t in lin(56)], "azure")
    q.grid([[cape(u, t, -0.006) for u in lin(86, -1, 1)] for t in lin(28, 1, 0)], "deep")
    done(q, "Pennon train", "spine_02")
    q = Maker(colors)
    for s in [-1, 1]:
        q.grid([[cape(u * s, t, 0.002) for u in lin(4, 0.949, 1)] for t in lin(48)[::s]], "brass")
        q.tube([cape(s, t, 0.003) for t in lin(55)], 0.004, "gilt")
    q.grid([[cape(u, t, 0.002) for u in lin(87, -1, 1)] for t in lin(4, 0.974, 1)], "brass")
    q.tube([cape(u, 1, 0.003) for u in lin(88, -1, 1)], 0.0048, "gilt")
    done(q, "Pennon hem", "spine_02")
    q = Maker(colors)
    q.cross(lambda x, z: cape(-x, 0.731 - z, 0.0078), 0.337, 0.116)
    done(q, "Train cross", "spine_02")

"""Winter Court / oath of the orb. Crown, sgraffito, silvered whiskers and staff."""

from math import cos, pi, sin, tau
from random import Random

from greaves_craft import material
from ranger_kit import Maker, V, Y, Z, lin


def palette():
    return {
        "blue": material("King | royal field", (0.018, 0.055, 0.18), 0.68),
        "azure": material("King | velvet", (0.008, 0.018, 0.069), 0.71),
        "red": material("King | garnet wool", (0.214, 0.019, 0.017), 0.66),
        "fur": material("King | miniver", (0.836, 0.743, 0.555), 0.83),
        "ivory": material("King | ivory", (0.911, 0.825, 0.665), 0.68),
        "jet": material("King | sable", (0.018, 0.013, 0.009), 0.69),
        "brass": material("King | warm gold", (0.689, 0.333, 0.063), 0.306, 0.77),
        "gold": material("King | burnished", (0.953, 0.568, 0.178), 0.263, 0.72),
        "ruby": material("King | balas ruby", (0.431, 0.009, 0.012), 0.194, 0.24),
        "steel": material("King | polished night", (0.108, 0.149, 0.224), 0.318, 0.786),
        "grey": material("King | pewter", (0.307, 0.328, 0.381), 0.31, 0.741),
        "root": material("King | ash brown", (0.067, 0.037, 0.027), 0.68),
        "lock": material("King | hazel grey", (0.161, 0.117, 0.086), 0.69),
        "silver": material("King | salt", (0.368, 0.302, 0.251), 0.65),
    }


def done(q, key, bone="head"):
    obj = q.finish("Regent | " + key)
    obj["joint"] = bone
    return obj


def crown(m):
    def pt(a, h, r=0):
        return V(((0.097 + r) * sin(a), -0.097 - (0.123 + r) * cos(a), 1.689 + h + 0.006 * cos(a)))

    ring = lin(165, 0, tau)[:-1]
    q = Maker(m)
    for u, v, mat in [(-0.005, 0.044, "brass"), (0.005, 0.034, "azure")]:
        q.grid([[pt(a, t, 0.001 if mat == "azure" else 0) for a in ring] for t in lin(5, u, v)], mat, True)
    for h, r in [(-0.005, 0.004), (0.004, 0.002), (0.034, 0.0025), (0.044, 0.0048)]:
        q.tube([pt(a, h, 0.002) for a in ring], r, "gold", 9, True)
    done(q, "Diadem")
    q = Maker(m)
    q.grid(
        [
            [pt(a, 0.036 + 0.059 * sin(t), -0.001 - 0.095 * (1 - cos(t))) for a in ring]
            for t in lin(24, 0, pi / 2)
        ],
        "red",
        True,
    )
    done(q, "Cap of maintenance")
    q = Maker(m)
    for i in range(8):
        a = i * pi / 4

        def leaf(u, t, a=a, i=i):
            return pt(
                a + u * (0.392 * (1 - t) ** 3 + 0.091 * sin(pi * t)),
                0.039 + t * (0.069 if i % 2 == 0 else 0.041),
                0.009 * t + 0.005 * cos(u * pi / 2),
            )

        q.grid([[leaf(u, t) for u in lin(14, -1, 1)] for t in lin(24)], "brass")
        for s in [-1, 1]:
            q.tube([leaf(s, t) for t in lin(19)], 0.0027, "gold")
        q.button(leaf(0, 1), Z, 0.006, "gold")
        q.button(leaf(0, 0.292), V((sin(a), -cos(a), 0.04)), 0.008, "ruby")
    done(q, "Lilies")
    q = Maker(m)
    for i in range(16):
        a = i * pi / 8
        n = V((sin(a), -cos(a), 0))
        p = pt(a, 0.018, 0.002)
        r = 0.022 if i == 0 else 0.012 if i % 2 == 0 else 0.007
        q.button(p, n, r, "gold")
        q.button(p + n * (0.43 * r), n, r * 0.746, "ruby" if i % 2 == 0 else "ivory")
        for s in [-1, 1]:
            q.button(pt(a + 0.156 * s, 0.019, 0.002), n, 0.0037, "gold")
    done(q, "Circlet jewels")


def groom(m):
    q = Maker(m)
    rng = Random(57)

    def locks(a, t):
        w = 0.067 + 0.022 * sin(pi * t) + 0.024 * t * t + 0.003 * sin(17 * a + 5 * t)
        return V(
            (
                w * sin(a),
                -0.094 - (w + 0.025) * cos(a),
                1.75 - t * (0.246 - 0.093 * max(0, cos(a + 0.11)) + 0.013 * cos(8 * a)),
            )
        )

    q.grid([[locks(a, t) for a in lin(97, 0.943, tau - 0.943)] for t in lin(39, 1, 0)], "root")
    done(q, "Mane")
    q = Maker(m)
    for a in lin(42, 0.958, tau - 0.958):
        path = [locks(a + 0.075 * sin(6 * t + a * 3), t) for t in lin(28, 0.087, rng.uniform(0.86, 1))]
        q.tube(path, 0.0096, rng.choice(["root", "lock", "lock"]), 8)
        for u in [-0.005, 0, 0.006]:
            q.tube(
                [p + V((0.009 * sin(a) + u * cos(a), -0.009 * cos(a) + u * sin(a), 0)) for p in path],
                0.0011,
                rng.choice(["silver", "root", "lock"]),
            )
    done(q, "Grey temples")

    def beard(u, t):
        v = abs(u)
        z = 1.569 + 0.063 * v**3 - (0.133 + 0.013 * v + 0.009 * cos(12 * u)) * t
        w = 0.076 * (1 - 0.646 * t**2)
        y = -0.207 + 0.101 * v**2.6 - 0.019 * sin(t * pi) - 0.030 * t - 0.077 * v**2 * t
        return V((w * u + 0.003 * sin(13 * t + 4 * u), y, z))

    q = Maker(m)
    q.grid([[beard(u, t) for u in lin(63, -1, 1)] for t in lin(31, 1, 0)], "root")
    done(q, "Beard")
    q = Maker(m)
    for i, u in enumerate(lin(48, -1, 1)):
        d = rng.uniform(0.83, 1.045)
        path = [beard(u + 0.024 * sin(t * 7 + u * 4), t) for t in lin(16, 0, d)]
        q.tube(path, 0.0057, rng.choice(["root", "lock", "lock", "silver"]), 7)
        for x in [-0.003, 0, 0.003]:
            q.tube(
                [p + V((x, -0.005, 0.001)) for p in path],
                rng.uniform(0.00055, 0.0012),
                rng.choice(["silver", "root", "lock"]),
            )
    done(q, "Waves")
    q = Maker(m)
    for s in [-1, 1]:
        for i in range(7):
            q.tube(
                [
                    V(
                        (
                            s * (0.005 + 0.047 * t),
                            -0.211 - 0.008 * sin(t * pi) + 0.003 * t * i,
                            1.598 - 0.0019 * i - 0.036 * t * t + 0.003 * sin(pi * t),
                        )
                    )
                    for t in lin(16)
                ],
                0.0044,
                rng.choice(["lock", "silver", "root"]),
            )
    done(q, "Moustache")


def staff(m, h):
    p = V((h.x, h.y, 0))
    q = Maker(m)
    q.spin(
        p,
        Z,
        [
            (0, 0.019),
            (0.064, 0.019),
            (0.069, 0.0155),
            (0.92, 0.0155),
            (1.059, 0.019),
            (1.247, 0.019),
            (1.259, 0.017),
            (1.517, 0.016),
            (1.533, 0.03),
        ],
        "azure",
        40,
    )
    done(q, "Baton", "prop_r")
    q = Maker(m)
    for z, r, w in [
        (0, 0.022, 0.078),
        (0.093, 0.018, 0.007),
        (0.984, 0.02, 0.012),
        (1.024, 0.025, 0.035),
        (1.25, 0.026, 0.044),
        (1.443, 0.024, 0.044),
        (1.476, 0.034, 0.048),
    ]:
        q.spin(p, Z, [(z, r * 0.91), (z + 0.003, r), (z + w - 0.003, r), (z + w, 0.89 * r)], "brass", 28)
        for t in [z + 0.003, z + w - 0.003]:
            q.spin(p, Z, [(t - 0.001, r), (t, r + 0.0015), (t + 0.001, r)], "gold", 28)
    for i in range(14):
        q.spin(
            p,
            Z,
            [
                (h.z - 0.09 + i * 0.013, 0.019),
                (h.z - 0.087 + i * 0.013, 0.021),
                (h.z - 0.079 + i * 0.013, 0.02),
            ],
            "root",
            20,
        )
    for a in lin(9, 0, tau)[:-1]:
        q.tube(
            [p + Z * t + V((0.016 * sin(a + t * 9), 0.016 * cos(a + t * 9), 0)) for t in lin(52, 0.05, 1)],
            0.0016,
            "gold",
        )
    done(q, "Ferrules", "prop_r")
    q = Maker(m)
    orb = p + Z * 1.579
    q.spin(orb, Z, [(0.063 * sin(t), 0.059 * cos(t)) for t in lin(32, -1.55, 1.55)], "ruby", 40)
    q.spin(orb, Z, [(-0.01, 0.061), (-0.006, 0.063), (0.006, 0.063), (0.01, 0.061)], "brass", 40)
    for a in lin(9, 0, tau)[:-1]:
        n = V((cos(a), sin(a), 0))
        q.tube(
            [orb + Z * (0.062 * sin(t)) + n * (0.06 * cos(t)) for t in lin(35, -1.49, 1.49)], 0.004, "gold"
        )
        q.button(orb + n * 0.063, n, 0.0069, "ivory")
    q.spin(orb, Z, [(0.051, 0.022), (0.064, 0.018), (0.076, 0.01)], "gold")
    done(q, "Orb", "prop_r")
    q = Maker(m)
    q.cross(lambda x, z: orb + V((x, -0.003, z + 0.115)), 0.042, 0.045)
    for side in [-1, 1]:
        q.spin(orb + Z * 0.115, V((side, 0, 0)), [(0, 0.009), (0.04, 0.015)], "gold", 6)
        q.spin(orb + Z * 0.115, Z * side, [(0, 0.009), (0.044, 0.015)], "gold", 6)
    q.button(orb + Z * 0.115 - Y * 0.01, -Y, 0.009, "ruby")
    done(q, "Cross of office", "prop_r")

"""Independent double-sided train, parted skirts, armour, ermine collar and order chain."""

from math import cos, pi, sin, tau
from random import Random

from king_head import done
from ranger import profile
from ranger_kit import Maker, V, Y, Z, lin


def cuirass(m):
    def p(a, t, r=0):
        w, b, y = profile(
            [
                (0, 0.166, 0.119, -0.04),
                (0.18, 0.171, 0.122, -0.045),
                (0.32, 0.166, 0.127, -0.05),
                (0.6, 0.203, 0.157, -0.043),
                (0.72, 0.211, 0.148, -0.038),
                (0.88, 0.211, 0.131, -0.031),
                (1, 0.087, 0.097, -0.076),
            ],
            t,
        )
        rib = 0.008 * max(0, cos(a)) ** 36 * sin(pi * t)
        z = 0.991 + 0.527 * t + 0.045 * abs(sin(a)) * (1 - t) ** 4
        return V(((w + r) * sin(a), y - (b + rib + r) * cos(a), z))

    aa = lin(135, 0, tau)[:-1]
    q = Maker(m)
    q.grid([[p(a, t) for a in aa] for t in lin(52)], "steel", True)
    done(q, "Cuirass", "spine_02")
    q = Maker(m)
    q.spin(
        V((0, -0.079, 1.418)),
        Z,
        [
            (0, 0.091),
            (0.053, 0.086),
            (0.074, 0.079),
            (0.078, 0.082),
            (0.087, 0.082),
            (0.092, 0.078),
            (0.12, 0.073),
        ],
        "azure",
        64,
    )
    q.spin(V((0, -0.079, 1.418)), Z, [(0.081, 0.082), (0.084, 0.083), (0.087, 0.082)], "brass", 64)
    done(q, "Standing collar", "spine_03")
    q = Maker(m)
    for j in range(3):
        t = 0.148 + 0.067 * j
        q.grid([[p(a, t + v * 0.073, 0.012 - 0.006 * v) for a in aa] for v in lin(5)], "steel", True)
        q.tube([p(a, t, 0.012) for a in aa], 0.0037, "gold", 8, True)
    for s in [-1, 1]:
        for k in range(4):
            q.tube(
                [
                    p(s * (0.14 * k + 0.031 + 0.39 * t + 0.08 * sin(t * pi)), 0.34 + 0.405 * t, 0.002)
                    for t in lin(28)
                ],
                0.0027,
                "brass" if k in (0, 3) else "grey",
            )
    done(q, "Chasing", "spine_02")
    q = Maker(m)
    q.grid([[p(a, t, 0.016) for a in aa] for t in lin(11, 0.048, 0.151)], "azure", True)
    for t in [0.049, 0.148]:
        q.tube([p(a, t, 0.017) for a in aa], 0.0032, "brass", 8, True)
    for a in lin(22, 0.266, tau - 0.266):
        q.button(p(a, 0.095, 0.017), V((sin(a), -cos(a), 0)), 0.007, "gold")
    for r, h, key in [(0.042, 0.016, "brass"), (0.034, 0.024, "gold"), (0.023, 0.034, "ruby")]:
        q.button(p(0, 0.093, h), -Y, r, key)
    done(q, "Girdle", "spine_02")
    q = Maker(m)

    # The oval and gold lattice hang from the underside of the fur, clear of the beard.
    def collar(a, t=0):
        return p(a, 0.46 + 0.279 * (abs(a) / 1.13) ** 1.46 + t, 0.021 + 0.068 * t)

    for h in [0.0, 0.067]:
        q.tube([collar(a, h) for a in lin(42, -1.13, 1.13)], 0.0043, "brass", 8)
    for a in lin(24, -1.13, 1.13):
        n = V((sin(a), -cos(a), 0.1))
        q.button(collar(a, 0.037), n, 0.0099, "gold")
        q.tube([collar(a, t) for t in [0, 0.07]], 0.0026, "gold")
    done(q, "Chain", "spine_03")
    q = Maker(m)
    pivot = collar(0) - Y * 0.006
    q.cross(lambda x, z: pivot + V((x, x * x * 2, z)), 0.065, 0.068)
    q.button(pivot - Y * 0.006, -Y, 0.027, "gold")
    q.button(pivot - Y * 0.017, -Y, 0.017, "ruby")
    done(q, "Order", "spine_03")


def mantle(m):
    def p(a, t, r=0):
        w, b, y, z = profile(
            [
                (0, 0.074, 0.089, -0.087, 1.466),
                (0.2, 0.125, 0.123, -0.063, 1.479),
                (0.46, 0.237, 0.174, -0.045, 1.478),
                (0.72, 0.321, 0.208, -0.035, 1.434),
                (1, 0.36, 0.211, -0.035, 1.311),
            ],
            t,
        )
        c, s = cos(a), sin(a)
        z += 0.013 * sin(a * 9 + 0.63) * t + 0.033 * abs(s) * t - 0.026 * max(0, -c) * t
        z -= (0.027 + 0.012 * (1 - t)) * max(0, c) ** 9
        z += 0.019 * max(0, c) ** 4 * t * t
        return V((s * (w + r), y - c * (b + r), z))

    aa = lin(142, 0, tau)[:-1]
    q = Maker(m)
    q.grid([[p(a, t) for a in aa] for t in lin(35, 1, 0)], "fur", True)
    q.grid([[p(a, t, -0.015) - Z * 0.019 for a in aa] for t in lin(29)], "azure", True)
    q.grid([[p(a, 1, -0.015 * t) - Z * 0.019 * t for a in aa] for t in [1, 0]], "fur", True)
    done(q, "Ermine", "spine_03")
    q = Maker(m)
    q.tube([p(a, 0.963, 0.0018) for a in aa], 0.0032, "gold", 8, True)
    q.tube([p(a, 0.995, 0.001) for a in aa], 0.004, "brass", 8, True)
    done(q, "Ermine welt", "spine_03")
    q = Maker(m)
    rng = Random(64)
    for row, t in enumerate([0.632, 0.822]):
        for a in lin(24, 0, tau)[:-1]:
            a += row * 0.114
            q.tube([p(a + 0.014 * sin(u * 3), t + 0.092 * u, 0.0021) for u in lin(7)], 0.0038, "jet", 6)
            q.button(p(a + 0.009, t + 0.071, 0.002), V((sin(a), -cos(a), 0.45)), 0.005, "jet")
    done(q, "Sable", "spine_03")
    q = Maker(m)
    for _ in range(6100):
        a = rng.random() * tau
        t = rng.uniform(0.2, 0.944)
        b = p(a, t)
        e = p(a, t + 0.042, 0.0025)
        u = V((cos(a), sin(a), 0))
        r = rng.uniform(0.0006, 0.00155)
        q.grid(
            [[b - r * u, b + r * u], [e - u * 0.0001, e + u * 0.0001]],
            "ivory" if rng.random() < 0.42 else "fur",
        )
    done(q, "Miniver pile", "spine_03")
    q = Maker(m)
    for s in [-1, 1]:
        a = s * 0.786
        n = V((sin(a), -cos(a), 0.26)).normalized()
        mid = p(a, 0.831, 0.002)
        for rad, h, key in [(0.038, 0, "brass"), (0.03, 0.018, "gold"), (0.021, 0.031, "ruby")]:
            q.button(mid + n * h, n, rad, key)
    done(q, "Clasps", "spine_03")


def train(m):
    def pt(u, t, r=0):
        width = 0.221 + 0.177 * t**1.31
        fold = 0.012 * cos(16 * u - 1.41 * t) + 0.009 * cos(27 * u + 1.55 * t) + 0.004 * sin(19 * u + 0.83)
        rise = 0.053 * u * u + 0.012 * cos(15 * u)
        y = 0.088 + 0.151 * t + 0.157 * t * t - (0.054 + 0.171 * t * t) * u * u + fold + r
        return V((u * width, y, 1.469 - 1.306 * t + rise * t * t))

    q = Maker(m)
    q.grid([[pt(u, t) for u in lin(118, -1, 1)] for t in lin(57)], "blue")
    q.grid([[pt(u, t, -0.008) for u in lin(118, -1, 1)] for t in lin(40, 1, 0)], "red")
    done(q, "Train", "spine_02")
    q = Maker(m)
    for side in [-1, 1]:
        q.grid([[pt(u * side, t, 0.003) for u in lin(4, 0.941, 1)] for t in lin(49)[::side]], "brass")
        q.tube([pt(side, t, 0.002) for t in lin(59)], 0.0051, "gold")
    for t in [0.948, 0.986]:
        q.grid([[pt(u, v, 0.004) for u in lin(98, -1, 1)] for v in lin(4, t, t + 0.011)], "gold")
        q.tube([pt(u, t, 0.005) for u in lin(99, -1, 1)], 0.0037, "brass")
    done(q, "Train braid", "spine_02")
    q = Maker(m)
    q.cross(lambda x, z: pt(-x, 0.472 - z, 0.007), 0.501, 0.152)
    done(q, "Train cross", "spine_02")


def surcoat(m):
    for s in (-1, 1):

        def panel(u, t, d=0, s=s):
            a = s * (0.031 + 0.163 * t * t + u * (pi - 0.077 - 0.219 * t * t))
            z = 1.071 - 0.535 * t + 0.071 * t * abs(sin(a)) - 0.013 * t * sin(8 * a)
            fold = 0.009 * sin(17 * a + t) + 0.007 * cos(9 * a - t * 2)
            w = 0.165 + 0.105 * t + 0.016 * sin(pi * t)
            b = 0.125 + 0.079 * t
            return V(((w + d + t * fold) * sin(a), -0.043 - (b + d + t * fold) * cos(a), z))

        q = Maker(m)
        q.grid([[panel(u, t) for u in lin(83)] for t in lin(44)[::-s]], "blue")
        q.grid([[panel(u, t, -0.006) for u in lin(83)] for t in lin(25)[::s]], "red")
        done(q, "Robe " + str(s), "pelvis")
        q = Maker(m)
        for u0 in (0.0, 0.247):
            q.grid([[panel(u, t, 0.003) for u in lin(5, u0, u0 + 0.032)] for t in lin(28)[::-s]], "brass")
            for u in [u0, u0 + 0.032]:
                q.tube([panel(u, t, 0.003) for t in lin(35)], 0.0022, "gold")
        q.grid([[panel(u, t, 0.003) for u in lin(79)] for t in lin(4, 0.943, 0.991)[::-s]], "brass")
        for t in [0.941, 0.993]:
            q.tube([panel(u, t, 0.0037) for u in lin(76)], 0.0033, "gold")
        done(q, "Braid " + str(s), "pelvis")
        q = Maker(m)
        q.cross(lambda x, z, s=s: panel(0.12 + x * s, 0.711 - z, 0.005), 0.049, 0.073)
        done(q, "Lapel " + str(s), "pelvis")

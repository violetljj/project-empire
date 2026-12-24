"""The nine falls of the mian; a salt-and-ink portrait and a ritual jade bi."""

from math import cos, exp, pi, sin, tau

from mathutils import Vector as V
from motion_arms import STAFF
from qiang_kit import sweep
from sentinel_mail import Forge, angles, paint


def palette():
    return {
        "silk": paint("Di | Team silk", (0.031, 0.135, 0.253), 0, 0.7),
        "gold": paint("Di | Chased gold", (0.76, 0.40, 0.09), 0.65, 0.47),
        "red": paint("Di | Cinnabar", (0.44, 0.038, 0.013), 0.06, 0.58),
        "ink": paint("Di | Indigo black", (0.014, 0.027, 0.047), 0, 0.74),
        "cloud": paint("Di | Damask", (0.047, 0.083, 0.113), 0, 0.66),
        "jade": paint("Di | Celadon", (0.26, 0.66, 0.49), 0.23, 0.35),
        "bone": paint("Di | Pearl", (0.88, 0.77, 0.52), 0.13, 0.36),
        "black": paint("Di | Ebony", (0.013, 0.008, 0.005), 0, 0.76),
        "salt": paint("Di | Frost", (0.177, 0.136, 0.099), 0, 0.75),
        "grey": paint("Di | Ink", (0.038, 0.025, 0.016), 0, 0.74),
        "leather": paint("Di | Buffalo", (0.032, 0.017, 0.011), 0, 0.47),
        "wood": paint("Di | Rosewood", (0.154, 0.021, 0.009), 0.08, 0.43),
    }


def seal(t, name, bone="head"):
    ob = t.finish("Di | " + name)
    ob["joint"] = bone


def seq(n):
    return [i / (n - 1) for i in range(n)]


def emperor(body, m):
    key = body.shape_key_add(name="Di · Lian", from_mix=False)
    key.value = 1
    for point, ref in zip(key.data, body.data.shape_keys.key_blocks["Basis"].data):
        x, y, z = ref.co
        if z < 1.52 or y > -0.05 or abs(x) > 0.09:
            continue
        cheek = exp(-(((abs(x) - 0.052) / 0.019) ** 2) - ((z - 1.624) / 0.023) ** 2)
        jaw = exp(-(((z - 1.568) / 0.036) ** 2))
        nose = exp(-((x / 0.018) ** 2) - ((z - 1.629) / 0.03) ** 2)
        point.co += V((x * (0.095 * jaw + 0.072 * cheek), 0.005 * nose - 0.004 * cheek, -0.006 * jaw))
    t = Forge()

    # Gather up the side locks under the lacquer cap. Salt concentrates at the temples.
    def hair(a, u):
        r = 0.083 + 0.01 * sin(pi * u)
        return V(
            (
                r * sin(a),
                -0.094 - (r + 0.029) * cos(a),
                1.74 - u * (0.204 - 0.093 * max(0, cos(a - 0.03)) + 0.009 * cos(7 * a)),
            )
        )

    t.panel(
        [[hair(1.02 + (tau - 2.04) * a, 1 - u) for a in seq(100)] for u in seq(31)], m["black"], False
    )
    for i in range(69):
        a = 1.02 + (tau - 2.04) * i / 68
        t.pipe(
            [hair(a - 0.121 * u * sin(a), u) for u in seq(21)],
            0.0031,
            m["salt" if i % 3 == 1 and cos(a) > 0.12 else "grey"],
        )
    seal(t, "Swept locks")
    # Three separate flows taper below the chin. Cover the roots on the V2 jaw itself.
    t = Forge()

    def strand(x, u):
        bend = 0.0025 * sin(13 * u + x * 5)
        return V(
            (
                x * (0.066 - 0.038 * u**2) + bend,
                -0.209 + 0.086 * abs(x) ** 2.2 * (1 - u) ** 2 - 0.027 * u - 0.006 * sin(u * pi),
                1.57 + 0.069 * abs(x) ** 2.7 - (0.148 - 0.018 * abs(x) + 0.009 * cos(11 * x)) * u,
            )
        )

    t.panel([[strand(2 * x - 1, 1 - u) for x in seq(79)] for u in seq(31)], m["black"], False)
    for i in range(69):
        x = i / 34 - 1
        path = [strand(x + 0.017 * sin(9 * u + 4 * x), u * (1 + 0.055 * sin(i * 71))) for u in seq(25)]
        t.pipe(path, 0.0035, m["grey" if i % 3 == 1 else "black"])
        t.pipe([p + V((0, -0.0034, 0.0003)) for p in path], 0.0006, m["salt" if i % 5 == 2 else "grey"])
    seal(t, "Long beard")
    t = Forge()
    for s in (-1, 1):
        for j in range(13):
            t.pipe(
                [
                    V(
                        (
                            s * (0.002 + 0.046 * u),
                            -0.209 + 0.022 * u**2 - 0.005 * sin(pi * u),
                            1.586 + 0.0009 * j - 0.014 * u - 0.029 * u**3,
                        )
                    )
                    for u in seq(23)
                ],
                0.0025,
                m["grey" if j % 3 == 0 else "black"],
            )
    seal(t, "Whiskers")


def mian(m):
    t = Forge()
    rows = sweep(
        t,
        [
            (1.687, 0.092, 0.121, -0.097),
            (1.697, 0.096, 0.124, -0.097),
            (1.728, 0.092, 0.119, -0.097),
            (1.784, 0.079, 0.106, -0.091),
            (1.814, 0.079, 0.105, -0.091),
            (1.824, 0.095, 0.112, -0.091),
        ],
        m["ink"],
    )
    for i in (0, 2, 4):
        t.pipe(rows[i], 0.004, m["gold"], True)
    for i in range(0, 64, 4):
        t.pipe([row[i] for row in rows[2:]], 0.0025, m["gold"])
        t.stud(rows[1][i], 0.0042, m["gold"])
    t.stud((0, -0.22, 1.713), 0.015, m["gold"])
    t.stud((0, -0.229, 1.713), 0.011, m["jade"])
    seal(t, "Silk cap")
    t = Forge()

    def deck(x, y, z):
        return V((x, y - 0.088, 1.834 + z + 0.105 * y))

    rim = []
    for a in angles(128):

        def edge(u):
            return (1 if u > 0 else -1) * abs(u) ** 0.21

        rim.append((edge(sin(a)) * 0.149, -edge(cos(a)) * 0.193))
    rows = [
        [deck(x * r, y * r, h) for x, y in rim]
        for r, h in [
            (0.0001, -0.011),
            (0.98, -0.011),
            (1, -0.009),
            (1, 0.009),
            (0.98, 0.011),
            (0.0001, 0.011),
        ]
    ]
    t.panel(rows, m["ink"])
    for i in (2, 3):
        t.pipe(rows[i], 0.0045, m["gold"], True)
    t.pipe([deck(x, y, 0) for x, y in rim], 0.006, m["red"], True)
    for a in angles(8):
        t.pipe(
            [deck(0.023 * sin(a), 0.023 * cos(a), 0.012), deck(0.101 * sin(a), 0.101 * cos(a), 0.012)],
            0.003,
            m["gold"],
        )
    t.pipe([deck(0.107 * sin(a), 0.107 * cos(a), 0.012) for a in angles(76)], 0.004, m["gold"], True)
    seal(t, "Lacquer board")
    t = Forge()
    for s in (-1, 1):
        for j in range(-4, 5):
            p = deck(0.031 * j, 0.182 * s, -0.009)
            # Continuous strand for the field silhouette; discrete drilled beads on the master.
            h = 0.092 + 0.005 * abs(j) + 0.029 * (1 + s)
            t.pipe([p, p - V((0, 0, h))], 0.0036, m["gold"])
            for i in range(9):
                t.stud(
                    p - V((0, 0, (i + 1) * h / 9)),
                    0.0063 if i != 8 else 0.009,
                    m["jade" if i == 8 else "bone" if i % 3 else "gold"],
                )
    seal(t, "Pearl falls")
    t = Forge()
    t.pipe([(-0.173, -0.089, 1.749), (0.173, -0.089, 1.749)], 0.007, m["gold"])
    for s in (-1, 1):
        p = V((s * 0.159, -0.089, 1.749))
        t.stud(p, 0.014, m["gold"])
        t.pipe([p, p - V((0, 0, 0.137))], 0.0045, m["red"])
        t.stud(p - V((0, 0, 0.137)), 0.013, m["jade"])
    seal(t, "Ear weights")


def disk(t, m, center, r, back=False):
    def point(a, rho, d):
        return V(center) + V((rho * sin(a), d * (1 if back else -1), rho * cos(a))) * r

    t.panel(
        [
            [point(a, rho, h) for a in angles(72)]
            for rho, h in [
                (0.002, -0.087),
                (0.95, -0.08),
                (1, 0),
                (0.986, 0.063),
                (0.90, 0.1),
                (0.001, 0.1),
            ]
        ],
        m["red"],
        True,
        not back,
    )
    t.pipe([point(a, 0.953, 0.083) for a in angles(64)], 0.055 * r, m["gold"], True)
    t.panel(
        [
            [
                point(a, (0.84 if i % 4 == 0 else 0.57 if i % 2 == 0 else 0.265) * rho, d)
                for i, a in enumerate(angles(16))
            ]
            for rho, d in [(1, 0.11), (0.87, 0.14), (0.14, 0.21), (0.01, 0.21)]
        ],
        m["gold"],
        True,
        not back,
    )
    t.stud(point(0, 0, 0.211), 0.098 * r, m["jade"])


def sceptre(m):
    t = Forge()
    x, y, _ = STAFF
    rows = sweep(
        t,
        [
            (h, r, r, y, x)
            for h, r in [
                (0.147, 0.002),
                (0.15, 0.021),
                (0.193, 0.023),
                (0.213, 0.018),
                (0.966, 0.018),
                (1.014, 0.018),
                (1.269, 0.018),
                (1.305, 0.023),
                (1.434, 0.023),
                (1.452, 0.041),
                (1.478, 0.036),
            ]
        ],
        m["wood"],
    )
    for j in [2, 3, 4, 5, 6, 7, 8, 9, 10]:
        t.pipe(rows[j], 0.005, m["gold"], True)
    for j in (1, 4, 7, 9):
        t.panel(
            [[V((x, y, v.z)) + (v - V((x, y, v.z))) * 1.02 for v in row] for row in rows[j : j + 2]],
            m["gold"],
        )
    seal(t, "Shaft", "prop_r")
    t = Forge()
    c = V((x, y, 1.558))
    for r, d, mat in [(0.086, 0.022, "jade"), (0.11, 0.005, "gold"), (0.061, 0.005, "gold")]:
        t.pipe([c + V((r * sin(a), 0, r * cos(a))) for a in angles(112)], d, m[mat], True, 16)
    for a in angles(24):
        t.stud(c + V((0.086 * sin(a), -0.021, 0.086 * cos(a))), 0.004, m["gold"])
    seal(t, "Bi ring", "prop_r")
    t = Forge()
    disk(t, m, c, 0.065)
    seal(t, "Bi heart", "prop_r")

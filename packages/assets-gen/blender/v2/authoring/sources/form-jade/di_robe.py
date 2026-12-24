"""Ceremonial Xuanyi and Xunshang. Folds are cut into the garment, not screen marks."""

from math import cos, pi, sin, tau

from di_crown import Forge, V, angles, disk, seal, seq, sweep
from motion_math import limbs


def cloud(t, m, surface, scale=1):
    for j, (x, y, r) in enumerate([(-0.58, 0.0, 0.2), (-0.12, 0.14, 0.34), (0.49, -0.01, 0.25)]):
        path = [
            surface(
                x + r * (1 - 0.6 * u) * cos(pi * 2.37 * u), y + r * (1 - 0.6 * u) * sin(pi * 2.37 * u)
            )
            for u in seq(29)
        ]
        t.pipe(path, 0.003 * scale, m["gold"])
    t.pipe(
        [surface(x * 2 - 1, -0.21 + 0.054 * sin(2 * pi * x)) for x in seq(34)], 0.003 * scale, m["gold"]
    )


def top(m):
    t = Forge()
    rows = sweep(
        t,
        [
            (0.999, 0.171, 0.142, -0.036),
            (1.08, 0.178, 0.144, -0.036),
            (1.109, 0.191, 0.153, -0.037),
            (1.126, 0.195, 0.154, -0.036),
            (1.148, 0.189, 0.149, -0.036),
            (1.22, 0.207, 0.16, -0.036),
            (1.353, 0.231, 0.165, -0.034),
            (1.405, 0.243, 0.152, -0.034),
            (1.45, 0.23, 0.139, -0.034),
            (1.475, 0.187, 0.11, -0.031),
            (1.495, 0.089, 0.086, -0.036),
        ],
        m["ink"],
        0.021,
        n=104,
    )
    for i in (0, 1, 2, 3, 4):
        t.pipe(rows[i], 0.0033, m["cloud"], True)
    seal(t, "Xuanyi", "spine_02")
    t = Forge()
    rows = sweep(
        t,
        [
            (1.369, 0.241, 0.172, -0.035),
            (1.391, 0.255, 0.166, -0.035),
            (1.449, 0.25, 0.151, -0.036),
            (1.485, 0.217, 0.134, -0.035),
            (1.52, 0.131, 0.101, -0.048),
            (1.548, 0.096, 0.094, -0.066),
        ],
        m["cloud"],
    )
    for i in (0, 4):
        t.pipe(rows[i], 0.008, m["red"], True)
    for i in (1, 5):
        t.pipe(rows[i], 0.0045, m["gold"], True)
    for a in angles(16):
        t.pipe([rows[1][round(a / tau * 64) % 64], rows[4][round(a / tau * 64) % 64]], 0.003, m["ink"])
    seal(t, "Yoke", "spine_03")
    for s in (-1, 1):
        t = Forge()
        for sign in (-1, 1):

            def face(x, y, sign=sign, s=s):
                return V(
                    (
                        sign * (0.139 + 0.066 * x),
                        -0.035 + s * (0.158 - 0.05 * x - 0.012 * x * x),
                        1.409 + 0.045 * y,
                    )
                )

            cloud(t, m, face)
        seal(t, "Ruyi", "spine_03")
        t = Forge()
        disk(t, m, (0, -0.035 + 0.172 * s, 1.271), 0.103, s > 0)
        seal(t, "Sun", "spine_02")
    t = Forge()
    rows = sweep(
        t,
        [
            (0.978, 0.207, 0.172, -0.028),
            (1, 0.204, 0.169, -0.028),
            (1.059, 0.198, 0.166, -0.028),
            (1.079, 0.195, 0.163, -0.028),
        ],
        m["wood"],
    )
    for i in (0, 1, 2, 3):
        t.pipe(rows[i], 0.005, m["gold" if i in (0, 3) else "red"], True)
    for j, a in enumerate(angles(16)):

        def face(x, y, d, a=a):
            b = a + 0.155 * x
            return V(((0.205 + d) * sin(b), -0.028 - (0.17 + d) * cos(b), 1.031 + 0.028 * y))

        edge = [
            face(x, y, 0.004)
            for x, y in [
                (-0.86, -1),
                (0.86, -1),
                (1, -0.8),
                (1, 0.8),
                (0.86, 1),
                (-0.86, 1),
                (-1, 0.8),
                (-1, -0.8),
            ]
        ]
        t.panel([edge, [p.lerp(face(0, 0, 0.012), 0.993) for p in edge]], m["jade"])
        t.pipe(edge, 0.004, m["gold"], True)
        t.stud(face(0, 0, 0.012), 0.006, m["gold"])
    seal(t, "Jade plaques", "pelvis")


def lower(m):
    t = Forge()

    def roundel(a, z, d=0):
        f = (1.032 - z) / 0.74
        r = 0.182 + 0.148 * f + 0.007 * f * cos(a * 25 + f) + 0.009 * f * sin(a * 14)
        return V(((r + d) * sin(a), -0.028 - (0.79 * r + d) * cos(a), z + 0.012 * f * cos(7 * a)))

    for nm, mat, h, d in [("Xunshang", "red", 0.284, 0), ("Silk skirt", "silk", 0.494, 0.015)]:
        rows = [[roundel(a, h + f * (1.016 - h), d) for a in angles(184)] for f in seq(51)]
        t.panel(rows, m[mat])
        t.pipe(rows[0], 0.01, m["ink"], True)
        for i in (1, 5, 7):
            t.pipe(rows[i], 0.0038, m["gold"], True)
        for j in (2, 4):
            t.pipe(
                [roundel(a, h + 0.039 + 0.013 * sin(a * 28 + j), d + 0.001) for a in angles(330)],
                0.003,
                m["gold"],
                True,
            )
        for i in range(16):
            a = i * tau / 16

            def tile(x, y, a=a, h=h, d=d):
                return roundel(a + 0.164 * x, h + 0.108 + 0.071 * y, d + 0.003)

            cloud(t, m, tile, 0.84)
        seal(t, nm, "pelvis")
        t = Forge()
    for s in (-1, 1):

        def apron(x, u, d=0, s=s):
            return V(
                (
                    x * (0.131 - 0.039 * u),
                    -0.028 + s * (0.276 - 0.106 * u - 0.014 * x * x + 0.0015 * cos(9 * x - 3 * u) + d),
                    0.398 + 0.619 * u + 0.034 * (1 - u) * abs(x),
                )
            )

        rows = [[apron(2 * x - 1, u) for x in seq(63)] for u in seq(61)]
        t.panel(rows, m["ink"], False, s > 0)
        for path in [rows[0], *[list(row) for row in list(zip(*rows))[::62]]]:
            t.pipe(path, 0.012, m["red"])
        for x in (-0.873, 0.873):
            t.pipe([apron(x, u, 0.001) for u in seq(60)], 0.004, m["gold"])
        for i in range(4):
            t.pipe(
                [
                    apron(x, 0.061 + i * 0.023 + 0.012 * cos(5 * pi * x), 0.002)
                    for x in [1.68 * j - 0.84 for j in seq(96)]
                ],
                0.004,
                m["jade" if i % 2 else "gold"],
            )
        for sign in (-1, 1):
            for j in range(3):
                path = [
                    apron(x * sign, u, 0.004)
                    for x, u in [
                        (0, 0.377 - j * 0.061),
                        (0.345, 0.221 - j * 0.042),
                        (0.488, 0.29 - j * 0.051),
                        (0.804, 0.167 - j * 0.02),
                    ]
                ]
                t.pipe(path, 0.005, m["gold" if j != 1 else "red"])
        cloud(t, m, lambda x, y: apron(0.73 * x, 0.451 + 0.091 * y, 0.003))
        cloud(t, m, lambda x, y: apron(0.73 * x, 0.852 + 0.091 * y, 0.003))
        seal(t, "Mountain", "pelvis")
        t = Forge()
        disk(t, m, apron(0, 0.634, 0.01), 0.07, s > 0)
        seal(t, "Knee star", "pelvis")
        t = Forge()


def arm(m, s):
    suffix = "_l" if s > 0 else "_r"
    shoulder, elbow, wrist = map(V, limbs(s, True)[0])
    for fore, p, q, spec in [
        (
            False,
            shoulder,
            elbow,
            [
                (-0.315, 0.004),
                (-0.272, 0.063),
                (-0.15, 0.102),
                (0.15, 0.117),
                (0.46, 0.11),
                (0.64, 0.109),
                (0.73, 0.122),
                (0.81, 0.119),
                (0.91, 0.109),
                (1.03, 0.123),
                (1.22, 0.104),
                (1.39, 0.049),
                (1.42, 0.001),
            ],
        ),
        (
            True,
            elbow,
            wrist,
            [
                (-0.21, 0.011),
                (-0.08, 0.088),
                (0.13, 0.116),
                (0.31, 0.121),
                (0.43, 0.116),
                (0.58, 0.109),
                (0.71, 0.106),
                (0.84, 0.102),
                (0.933, 0.101),
                (0.947, 0.076),
                (0.947, 0.044),
                (0.996, 0.042),
            ],
        ),
    ]:
        t = Forge()
        axis = (q - p).normalized()
        x = axis.cross(V((1, 0, 0))).normalized()
        y = axis.cross(x)

        def point(a, f, r, p=p, q=q, x=x, y=y, fore=fore):
            low = (1 + cos(a)) ** 1.58
            fold = 1 + 0.039 * cos(11 * a + 4 * f) + 0.021 * sin(16 * a - 8 * f)
            return (
                p.lerp(q, f)
                + (x * cos(a) + y * sin(a)) * r * fold
                + (x if s < 0 else -x) * r * 0.26 * low * int(fore)
            )

        rows = [[point(a, f, r) for a in angles(100)] for f, r in spec]
        t.panel(rows, m["silk"])
        if fore:
            t.pipe(rows[8], 0.011, m["red"], True)
            for j in (5, 6, 7, 10):
                t.pipe(rows[j], 0.005, m["gold"], True)
            for i in range(10):
                t.stud(rows[7][i * 10], 0.007, m["gold"])
        else:
            for j in (4, 6):
                t.pipe(rows[j], 0.006, m["gold" if j != 4 else "red"], True)
            for i in range(7):
                cloud(t, m, lambda a, b, i=i: point((i + 0.38 * a) * tau / 7, 0.284 + 0.27 * b, 0.115))
        name = "lowerarm" if fore else "upperarm"
        seal(t, "Cuff" if fore else "Sleeves", name + suffix)


def boots(m, s):
    suffix = "_l" if s > 0 else "_r"
    for name, bone, mat, spec in [
        (
            "Trouser",
            "thigh",
            "ink",
            [
                (0.401, 0.063, 0.07, -0.043),
                (0.512, 0.096, 0.108, -0.042),
                (0.689, 0.107, 0.119, -0.027),
                (0.97, 0.092, 0.123, -0.028),
            ],
        ),
        (
            "Boot",
            "calf",
            "leather",
            [
                (0.088, 0.061, 0.065, -0.031),
                (0.157, 0.062, 0.069, -0.026),
                (0.18, 0.067, 0.071, -0.025),
                (0.19, 0.063, 0.07, -0.026),
                (0.294, 0.076, 0.081, -0.03),
                (0.416, 0.084, 0.094, -0.036),
                (0.472, 0.094, 0.101, -0.04),
                (0.49, 0.081, 0.094, -0.04),
            ],
        ),
        (
            "Sole",
            "foot",
            "leather",
            [
                (0.002, 0.001, 0.001, -0.105),
                (0.002, 0.063, 0.152, -0.104),
                (0.018, 0.068, 0.154, -0.106),
                (0.025, 0.067, 0.154, -0.106),
                (0.058, 0.066, 0.15, -0.102),
                (0.077, 0.062, 0.139, -0.094),
                (0.102, 0.058, 0.102, -0.063),
                (0.143, 0.056, 0.069, -0.028),
                (0.164, 0.045, 0.054, -0.029),
            ],
        ),
    ]:
        t = Forge()
        rows = sweep(t, [(h, rx, ry, y, s * (0.144 - 0.037 * h)) for h, rx, ry, y in spec], m[mat], 0.02)
        if bone == "foot":
            t.pipe(rows[2], 0.006, m["bone"], True)
            sweep(
                t,
                [
                    (z, r, 0.026, -0.243, 0.145 * s)
                    for z, r in [(0.031, 0.05), (0.067, 0.048), (0.098, 0.041), (0.112, 0.004)]
                ],
                m[mat],
            )
        elif bone == "calf":
            t.pipe(rows[3], 0.009, m["red"], True)
            t.pipe(rows[4], 0.004, m["gold"], True)
        seal(t, name, bone + suffix)

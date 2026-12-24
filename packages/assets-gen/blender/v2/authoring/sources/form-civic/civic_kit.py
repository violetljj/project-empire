"""Close-fitting calf pieces, shoes and field tools on a common fitted grip."""

from math import cos, pi, sin, tau

from civic_cloth import bind, turn
from march_arms import forward, frame
from mathutils import Vector as V
from regalia import Forge, angles, paint, seq


def tools(c):
    _, _, wrist, grip, axis = forward(False)
    x, y, z = map(V, frame(axis, grip - wrist).T)
    origin = V(grip)
    wood = paint("Alder", (0.273, 0.116, 0.045), 0, 0.58, 241, 0.39)
    steel = paint("Blue iron", (0.17, 0.213, 0.231), 0.75, 0.375, 346)
    ash = paint("Cut ash", (0.535, 0.322, 0.117), 0, 0.65, 156)
    f = Forge()
    rings = [
        [origin + z * h + r * (x * cos(a) + y * sin(a)) for a in angles(36)]
        for h, r in [
            (-0.126, 0.001),
            (-0.121, 0.02),
            (-0.105, 0.022),
            (-0.068, 0.014),
            (-0.053, 0.0125),
            (0.051, 0.0125),
            (0.083, 0.016),
            (0.123, 0.017),
            (0.276, 0.019),
            (0.335, 0.02),
            (0.39, 0.016),
            (0.392, 0.001),
        ]
    ]
    f.panel(rings, wood)
    for j in [2, 6, 7, 8]:
        f.pipe(rings[j], 0.003, c.boot, True)
    for j in range(12):
        f.pipe(
            [origin + z * (0.224 + 0.005 * j) + 0.018 * (x * cos(a) + y * sin(a)) for a in angles(36)],
            0.003,
            ash,
            True,
            n=5,
        )
    bind(f, "handle", "prop_r")
    for slot, tag in enumerate(["axe", "mallet", "pick"]):
        # Parallel heads are spaced in bind only to avoid cross-projection during AO.
        f = Forge()
        o = origin + 0.344 * z + x * 0.181 * slot
        rows = []
        for t in seq(36):
            if slot == 0:
                r = 0.027 - 0.025 * t**2
                h = 0.044 + 0.054 * t**3
                cy = -0.057 + 0.198 * t
                cz = -0.038 * t**2
            elif slot == 1:
                r = 0.041 - 0.011 * (2 * t - 1) ** 18
                h = 0.054 - 0.012 * (2 * t - 1) ** 18
                cy = -0.112 + 0.224 * t
                cz = 0
            else:
                r = 0.027 - 0.026 * (2 * t - 1) ** 2
                h = 0.035 - 0.033 * (2 * t - 1) ** 2
                cy = -0.177 + 0.372 * t
                cz = -0.065 * (2 * t - 1) ** 2
            rows.append(
                [
                    o + y * cy + z * (cz + h * b) + x * r * a
                    for a, b in [
                        (-1, -0.8),
                        (-0.8, -1),
                        (0.8, -1),
                        (1, -0.8),
                        (1, 0.8),
                        (0.8, 1),
                        (-0.8, 1),
                        (-1, 0.8),
                    ]
                ]
            )
        rows = (
            [[p.lerp(sum(r, V()) / 8, 0.999) for p in r] for r in rows[:1]]
            + rows
            + [[p.lerp(sum(rows[-1], V()) / 8, 0.999) for p in rows[-1]]]
        )
        f.panel(rows, ash if slot == 1 else steel, True, True)
        for j in [5, 33] if slot == 1 else [10 if slot == 0 else 18]:
            f.pipe(rows[j], 0.005, c.boot if slot == 1 else c.bronze, True)
        bind(f, tag, "prop_r")


def leg(c, s, side):
    i = c.i
    f = Forge()
    loose = 0.012 if i in [1, 2, 6] else -0.004
    turn(
        f,
        [
            (
                h,
                r,
                r * 1.12,
                -0.037 + 0.067 * (h - 0.49),
                s * (0.119 - 0.035 * max(0, h - 0.64) / 0.33),
            )
            for h, r in [
                (0.39, 0.042),
                (0.413, 0.07),
                (0.443, 0.082),
                (0.468, 0.094),
                (0.491, 0.092),
                (0.508, 0.084),
                (0.564, 0.096 + loose),
                (0.64, 0.092 + loose),
                (0.752, 0.095 + loose),
                (0.862, 0.085),
                (0.969, 0.065),
            ]
        ],
        c.pants,
        0.049,
    )
    bind(f, "breeches", "thigh" + side)
    f = Forge()
    top = [0.325, 0.394, 0.399, 0.343, 0.253, 0.368, 0.414, 0.352][i]

    def point(a, t, d=0):
        r = 0.057 + 0.018 * t + 0.011 * sin(pi * t) ** 2 + 0.002 * sin(51 * t + 2 * a) + d
        return V(
            (
                s * (0.137 - 0.014 * t) + r * sin(a),
                -0.021 - 0.018 * t - r * 1.12 * cos(a),
                0.11 + 0.351 * t,
            )
        )

    f.panel([[point(a, t) for a in angles(64)] for t in seq(41)], c.pants)
    bind(f, "hose", "calf" + side)
    f = Forge()
    end = (top - 0.11) / 0.351
    rings = [[point(a, t * end, 0.005 + 0.003 * sin(17 * t)) for a in angles(64)] for t in seq(36)]
    f.panel(rings, c.boot if i not in [2, 4] else c.lining)
    for j in [2, 32, 36]:
        f.pipe(rings[j], 0.006, c.trim, True)
    if i in [1, 2, 4, 7]:
        for k in [1, -1]:
            f.panel(
                [
                    [
                        point(k * (a + tau * t * 1.37), t * end, 0.013 + 0.001 * k)
                        for a in seq(6, -0.22, 0.22)
                    ]
                    for t in seq(64, 0.075, 0.88)
                ],
                c.trim,
                False,
                k == -1,
            )
    elif i == 3:
        for a in [0, pi]:
            for t in seq(5, 0.21, 0.84):
                f.stud(point(a, t * end, 0.013), 0.007, c.bronze)
    else:
        for t in seq(4, 0.815, 1):
            f.pipe(
                [point(a, t * end, 0.016 + 0.002 * sin(31 * a)) for a in angles(64)],
                0.011,
                c.wool if i == 5 else c.lining,
                True,
            )
    bind(f, "boot cuff", "calf" + side)
    f = Forge()
    shoe = turn(
        f,
        [
            (h, r, d, y, s * 0.137)
            for h, r, d, y in [
                (0.002, 0.001, 0.001, -0.092),
                (0.002, 0.065, 0.146, -0.092),
                (0.022, 0.067, 0.149, -0.092),
                (0.052, 0.065, 0.143, -0.085),
                (0.07, 0.06, 0.129, -0.076),
                (0.09, 0.06, 0.098, -0.052),
                (0.116, 0.06, 0.08, -0.032),
                (0.164, 0.061, 0.076, -0.027),
            ]
        ],
        c.boot,
    )
    if i == 6:
        for p in f.v:
            p.z += 0.048 * max(0, (-p.y - 0.174) / 0.065) ** 2
    for j in [1, 2]:
        f.pipe(shoe[j], 0.004, c.lining if j == 1 else c.trim, True)
    for j in [-3, 0, 3]:
        f.pipe([shoe[3][j % 64], shoe[4][j % 64], shoe[5][j % 64]], 0.003, c.trim)
    bind(f, "shoes", "foot" + side)

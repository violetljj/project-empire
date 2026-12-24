"""Road kit. Hat, windy neck wrap, slashed sleeves, fitted buff boots and hanger."""

from math import cos, pi, sin

from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, cloth, disk, dyes, lathe, paint, seq
from scout_stations import ARMS, GRIP, HEAD


def hat():
    steel, gold, dark, bright = dyes()
    # Bare face; the lip curves up over the eyes and drops at the nape.
    f = Forge()

    def at(a, t, d=0):
        r = (1 - t**1.91) ** 0.68 * (1 + 0.018 * cos(6 * a))
        h = 0.140 * t + (0.148 + 0.014 * cos(a)) * (1 - t) + 0.15 * t
        return V(HEAD) + V(((0.092 * r + d) * sin(a), -(0.125 * r + d) * cos(a) + 0.008 * t, h))

    f.panel([[at(a, t) for a in angles(96)] for t in seq(42, 0, 0.9999)], steel)
    f.finish("Armet • road skull", 0.003)
    f = Forge()
    f.panel([[at(a, t, 0.0025) for a in angles(96)] for t in seq(6, 0, 0.113)], gold)
    for t in [0.002, 0.11]:
        f.pipe([at(a, t, 0.003) for a in angles(96)], 0.002, bright, True)
    for a in angles(6):
        f.pipe([at(a, t, 0.001) for t in seq(36, 0.11, 0.997)], 0.0024, gold)
    for a in angles(24):
        f.stud(at(a, 0.05, 0.004), 0.0024, bright)
    f.stud(at(0, 1), 0.008, gold)
    f.finish("Armet • circlet")
    for s in [-1, 1]:
        f = Forge()
        # Ears left exposed. Brown leather ties and hammered brass pivots.
        q = V(HEAD) + V((s * 0.089, -0.04, 0.144))
        k = V(HEAD) + V((s * 0.061, -0.058, 0.045))
        j = V(HEAD) + V((0, -0.079, -0.011))
        for i in range(3):
            f.pipe(
                [q.lerp(k, t) + s * X * 0.005 * sin(pi * t) + Y * 0.004 * i for t in seq(18)]
                + [
                    k.lerp(j, t) + Y * 0.004 * i - Z * 0.009 * sin(t * pi) for t in seq(12, 0.03, 1)
                ],
                0.003,
                dark,
            )
        disk(f, q, s * X, 0.0105)
        f.finish("Armet • chinstrap")


def neckwear():
    blue, _ivory, braid, _hide = cloth()
    _steel, _gold, _dark, _bright = dyes()
    f = Forge()
    for j in range(3):

        def collar(a, t, j=j):
            d = 0.179 - j * 0.029 + 0.005 * sin(4 * a) + 0.021 * cos(t) + 0.004 * cos(3 * t + a)
            z = (
                2.267
                + j * 0.03
                - (0.033 - 0.002 * j) * cos(a)
                + 0.028 * sin(t)
                + 0.007 * sin(2 * a + j)
            )
            return V((d * sin(a), -0.033 - d * cos(a) + 0.014 * (1 - j), z))

        rows = [[collar(a, t) for a in angles(76)] for t in seq(25, -2.5, 2.75)]
        f.panel(rows, blue)
        if j == 0:
            f.pipe(rows[7], 0.0021, braid, True)
    disk(f, V((0.096, -0.201, 2.232)), V((0.51, -0.86, 0)), 0.024)
    f.finish("Chest • wrapped cowl")
    # Two water-cut ends, uneven length. The bias follows the weave.
    for j in range(2):
        f = Forge()

        def silk(t, u, j=j):
            t = t * (1 - 0.049 * (1 - abs(u)))
            return V(
                (
                    0.069 + (0.13 - 0.145 * j) * t + 0.048 * sin(7 * t) + 0.024 * u,
                    0.04 + (0.67 - 0.196 * j) * t,
                    2.322
                    - 0.124 * t
                    - 0.078 * j * t
                    + 0.036 * sin(7 * t)
                    + 0.058 * u * (0.56 + 0.42 * t)
                    + 0.014 * sin(6 * u + 5 * t),
                )
            )

        rows = [[silk(t, u) for u in seq(24, -1, 1)] for t in seq(65)]
        f.panel(rows, blue, False)
        for k in [0, -1]:
            f.pipe([row[k] for row in rows], 0.0035, braid)
        f.pipe(rows[-1], 0.003, braid)
        f.finish("Panache • swallowtail scarf", 0.003)


def hose(f, lo, hi, profile, dye, grain=0.0):
    axis = (hi - lo).normalized()
    u = axis.cross(Y).normalized()
    v = axis.cross(u)

    def ring(t, w, d):
        return [
            lo.lerp(hi, t)
            + (u * w * cos(a) + v * d * sin(a))
            * (1 + grain * (cos(9 * a - 5 * t) + 0.85 * sin(22 * t + 3 * a) + sin(51 * t + 2 * a)))
            for a in angles(44)
        ]

    rows = [ring(*p) for p in profile]
    f.panel(rows, dye)
    return rows


def cuffs(f, p, k, stations, r):
    _steel, gold, dark, bright = dyes()
    for t in stations:
        rows = hose(f, p, k, [(t + j, r, r) for j in [-0.041, 0.041]], dark)
        for row in rows:
            f.pipe(row, 0.0024, gold, True)
        for i in (0, 11, 22, 33):
            f.stud(rows[0][i], 0.004, bright)


def suit():
    _steel, _gold, dark, _bright = dyes()
    blue, _ivory, braid, hide = cloth()
    suede = paint("Buff linen", (0.38, 0.176, 0.056), 0.01, 0.75, 410, 0.34)
    trouser = paint("Hickory", (0.068, 0.039, 0.023), 0, 0.76, 405)
    f = Forge()
    hose(
        f,
        V((0, 0.019, 1.55)),
        V((0, 0, 1.807)),
        [
            (0, 0.066, 0.059),
            (0.24, 0.164, 0.121),
            (0.52, 0.192, 0.162),
            (0.8, 0.175, 0.147),
            (1, 0.157, 0.115),
        ],
        trouser,
        0.018,
    )
    f.finish("Lower • saddle seat")
    for s in (-1, 1):
        f = Forge()

        def split(a, t, s=s):
            u = 0.05 + a * (pi - 0.1)
            d = 0.007 * t * sin(12 * u)
            return V(
                (
                    s * (0.175 + (0.068 + 0.021 * cos(u)) * t + d) * sin(u),
                    0.008 - (0.13 + 0.089 * t + d) * cos(u) - 0.014 * t,
                    1.781 - t * (0.14 + 0.021 * cos(2 * u)),
                )
            )

        rows = [[split(a, t) for a in seq(58)] for t in seq(23)]
        f.panel(rows, blue, False, s > 0)
        f.pipe(rows[-1], 0.0045, braid)
        for j in (0, -1):
            f.pipe([row[j] for row in rows], 0.0035, braid)
        f.finish("Skirts • split tails", 0.004)
        top, elbow, wrist = map(V, ARMS[s])
        f = Forge()
        rows = hose(
            f,
            elbow,
            top,
            [
                (t, r * 0.909, r * 0.978)
                for t, r in [
                    (-0.25, 0.018),
                    (-0.2, 0.055),
                    (-0.14, 0.072),
                    (-0.01, 0.076),
                    (0.06, 0.082),
                    (0.12, 0.079),
                    (0.19, 0.091),
                    (0.25, 0.087),
                    (0.35, 0.09),
                    (0.46, 0.095),
                    (0.62, 0.093),
                    (0.77, 0.1),
                    (0.87, 0.103),
                    (0.95, 0.095),
                    (1.07, 0.084),
                    (1.18, 0.069),
                    (1.26, 0.039),
                    (1.29, 0.001),
                ]
            ],
            suede,
            0.019,
        )
        for row in rows[9:12:2]:
            f.pipe(row, 0.005, hide, True)
        f.pipe(rows[10], 0.004, braid, True)
        sleeve = f.finish("Arm • padded linen")
        sleeve.modifiers.new("Soften the seam", "SUBSURF").levels = 1
        f = Forge()
        hose(
            f,
            wrist,
            elbow,
            [
                (t, r, r * 1.06)
                for t, r in [
                    (0.34, 0.039),
                    (0.59, 0.048),
                    (0.68, 0.055),
                    (0.75, 0.061),
                    (0.82, 0.071),
                    (0.92, 0.067),
                    (1.04, 0.072),
                    (1.16, 0.048),
                    (1.19, 0.006),
                ]
            ],
            suede,
            0.026,
        )
        hose(
            f,
            wrist,
            elbow,
            [
                (t, r, r)
                for t, r in [
                    (-0.09, 0.045),
                    (0.07, 0.044),
                    (0.25, 0.052),
                    (0.55, 0.069),
                    (0.759, 0.078),
                ]
            ],
            hide,
        )
        cuffs(f, wrist, elbow, [0.02], 0.048)
        cuffs(f, wrist, elbow, [0.692], 0.079)
        arm = f.finish("Forearm • field cuffs", 0.002)
        arm.modifiers.new("Ease the elbow", "SUBSURF").levels = 1
        hip, knee, heel = (
            V((s * 0.1115, 0.0598, 1.679)),
            V((s * 0.4003, -0.1566, 1.4254)),
            V((s * 0.459, -0.0494, 0.9968)),
        )
        f = Forge()
        hose(
            f,
            knee,
            hip,
            [
                (t, w, w * 1.09)
                for t, w in [
                    (-0.18, 0.012),
                    (-0.14, 0.061),
                    (-0.03, 0.085),
                    (0.12, 0.096),
                    (0.21, 0.102),
                    (0.29, 0.1),
                    (0.53, 0.109),
                    (0.75, 0.12),
                    (0.87, 0.124),
                    (1.17, 0.121),
                    (1.27, 0.097),
                    (1.33, 0.035),
                ]
            ],
            trouser,
            0.026,
        )
        f.finish("Cuisse • riding breeches")
        f = Forge()
        hose(
            f,
            heel,
            knee,
            [
                (t, r, r * 1.09)
                for t, r in [
                    (-0.09, 0.065),
                    (0.02, 0.063),
                    (0.09, 0.059),
                    (0.15, 0.066),
                    (0.2, 0.06),
                    (0.36, 0.063),
                    (0.52, 0.072),
                    (0.65, 0.079),
                    (0.83, 0.082),
                    (0.89, 0.081),
                    (0.99, 0.086),
                    (1.09, 0.096),
                ]
            ],
            hide,
            0.018,
        )
        cuff = hose(
            f,
            heel,
            knee,
            [
                (t, r, r * 1.07)
                for t, r in [
                    (0.82, 0.091),
                    (0.84, 0.096),
                    (0.98, 0.101),
                    (1.08, 0.102),
                    (1.09, 0.098),
                    (1.07, 0.093),
                ]
            ],
            dark,
        )
        f.pipe(cuff[1], 0.0035, braid, True)
        cuffs(f, heel, knee, [0.23], 0.067)
        cuffs(f, heel, knee, [0.71], 0.086)
        disk(f, heel.lerp(knee, 0.705) + X * (s * 0.087), X * s, 0.013)
        f.finish("Greave • folded boots", 0.003)
        f = Forge()

        def toe(a, t, s=s, heel=heel):
            m = sin(pi * t) ** 0.42
            return heel + V(
                (
                    (0.05 + 0.02 * t) * m * sin(a) + s * 0.029 * t,
                    0.071 - 0.298 * t,
                    -0.019 - 0.026 * t + (0.078 - 0.056 * t) * cos(a) * m,
                )
            )

        f.panel([[toe(a, t) for a in angles(48)] for t in seq(44)], hide, True, True)

        def sole(a, h, s=s, heel=heel):
            return heel + V(
                (sin(a) * 0.061 + 0.015 * s, -0.075 - 0.145 * cos(a), h + 0.005 * cos(a))
            )

        rows = [[sole(a, h) for a in angles(72)] for h in [-0.086, -0.066]]
        f.panel(rows, dark)
        f.panel([[V((heel.x, heel.y - 0.075, heel.z - 0.086))] * 72, rows[0]], dark)
        f.pipe(rows[1], 0.003, hide, True)
        f.finish("Sabatons • low heels")


def hanger():
    grip = V(GRIP)
    from scout_stations import BLADE, CURVE, EDGE, GUARD, LENGTH, SHAFT, SWEEP

    axis, edge = V(SHAFT), V(GUARD)
    flat = edge.cross(axis)
    steel, gold, dark, bright = dyes()
    f = Forge()
    lathe(
        f,
        grip,
        axis,
        [
            (-0.092, 0.002),
            (-0.086, 0.017),
            (-0.074, 0.017),
            (-0.068, 0.01515),
            (0.061, 0.01515),
            (0.072, 0.018),
            (0.075, 0.016),
        ],
        dark,
    )
    for s in [-1, 1]:
        lathe(
            f,
            grip,
            s * axis,
            [(0.062, 0.017), (0.065, 0.022), (0.073, 0.022), (0.077, 0.017)],
            bright,
        )
    f.stud(grip - 0.091 * axis, 0.024, gold)
    f.pipe(
        [
            grip + h * axis + d * edge
            for h, d in [
                (0.092, -0.058),
                (0.082, -0.047),
                (0.078, -0.027),
                (0.078, 0.062),
                (0.056, 0.079),
                (0.018, 0.086),
                (-0.036, 0.081),
                (-0.07, 0.058),
                (-0.089, 0.026),
                (-0.09, 0),
            ]
        ],
        0.0084,
        gold,
        False,
        14,
    )
    f.stud(grip + 0.092 * axis - 0.058 * edge, 0.013, gold)
    disk(f, grip + 0.076 * axis, axis, 0.036)
    f.finish("Lance • shaft and guard")
    f = Forge()

    def blade(t, u, d):
        r = (0.023 + 0.008 * sin(pi * t) + 0.013 * t**4) * (1 - t**15) ** 0.59
        return (
            grip
            + axis * 0.078
            + V(BLADE) * (LENGTH * t)
            + V(EDGE) * (r * u - CURVE * t * t - SWEEP * t**6)
            + flat * d * (1 - t**4)
        )

    profile = [
        (-1, 0),
        (-0.89, -0.005),
        (-0.61, -0.006),
        (-0.53, -0.004),
        (-0.31, -0.004),
        (-0.23, -0.007),
        (0.21, -0.007),
        (0.84, -0.003),
        (1, 0),
        (0.84, 0.003),
        (0.21, 0.007),
        (-0.23, 0.007),
        (-0.31, 0.004),
        (-0.53, 0.004),
        (-0.61, 0.006),
        (-0.89, 0.005),
    ]
    f.panel([[blade(t, u, d) for u, d in profile] for t in seq(96, 0, 0.99999)], steel, True, True)
    for s in (-1, 1):
        f.pipe([blade(t, -0.42, s * 0.0044) for t in seq(64, 0.01, 0.742)], 0.0018, bright)
    f.finish("Lance • shaft curved falchion")

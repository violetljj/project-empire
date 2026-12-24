"""Eight local cuts on one V2 shoulder/elbow/hip block. Coordinates in metres."""

from math import cos, exp, pi, sin

from civic_design import BOOK, TEAM
from march_arms import POINTS
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, paint, seq


def color(hexcode):
    return tuple((v / 255) ** 2.2 for v in bytes.fromhex(hexcode))


def bind(f, name, bone):
    label = "Head • " + name if bone == "head" else "Lower | " + bone + " | " + name
    f.finish(label)["joint"] = bone


def turn(f, profile, mat, fold=0.0, count=64):
    rings = []
    for k, (z, rx, ry, cy, cx) in enumerate(profile):
        rings.append(
            [
                V((cx + rx * sin(a) * r, cy - ry * cos(a) * r, z))
                for a in angles(count)
                for r in [1 + fold * (cos(13 * a + 0.62 * k) + 0.53 * sin(18 * a - 0.4 * k))]
            ]
        )
    f.panel(rings, mat)
    return rings


class Outfit:
    def __init__(self, key):
        self.info = c = BOOK[key]
        self.i = list(BOOK).index(key)
        self.base = paint("Road · cloth", color(c.cloth), 0, 0.79, 498, 0.3)
        self.lining = paint("Road · gusset", color(c.lining), 0, 0.74, 328)
        self.trim = paint("Road · embroidery", color(c.edging), 0, 0.6, 408)
        self.hair = paint("Road · locks", color(c.hair), 0, 0.58, 920)
        self.team = paint("Road · Team silk", color(TEAM), 0, 0.71, 660)
        self.boot = paint(
            "Road · hide",
            color(
                ["734529", "5F3C27", "3F4039", "492B1F", "975433", "62402D", "663823", "603423"][self.i]
            ),
            0,
            0.54,
            120,
            0.53,
        )
        self.wool = paint("Road · wool", color("ECD8B1"), 0, 0.89, 213, 0.61)
        self.bronze = paint("Road · brass", (0.51, 0.281, 0.095), 0.69, 0.36, 290)
        self.pants = paint(
            "Road · hose",
            color(
                ["58433D", "946643", "414649", "494233", "8C583A", "484538", "503634", "54463C"][self.i]
            ),
            0,
            0.76,
            410,
        )
        self.hem = c.length

    def point(self, a, t, d=0):
        i = self.i
        pleat = (0.003 + 0.0015 * (i in [0, 1, 5])) * cos(13 * a + 4 * t) + 0.0025 * sin(21 * a - 5 * t)
        seam = 0.004 * sin(49 * t + 3 * a) * max(0, 1 - t * 2)
        b = pleat + seam + d
        fit = [0, -0.006, -0.009, 0.003, -0.005, 0.007, 0, -0.005][i] * sin(pi * t)
        r = 0.166 + 0.05 * t + 0.021 * sin(pi * t) - 0.14 * t**12 + b + fit
        depth = 0.139 + 0.018 * sin(pi * t) - 0.072 * t**10 + b
        return V((r * sin(a), -0.029 - depth * cos(a), 1.003 + 0.5 * t - 0.014 * t * sin(a) ** 2))

    def bodice(self):
        f = Forge()
        rows = [[self.point(a, t) for a in angles(108)] for t in seq(54)]
        f.panel(rows, self.base)
        for a in angles(16):
            f.pipe([self.point(a, t, 0.0007) for t in seq(27, 0.03, 0.93)], 0.001, self.base, n=5)
        bind(f, "overblouse", "spine_02")
        f = Forge()
        neck = turn(
            f,
            [
                (z, r, r + 0.019, -0.041, 0)
                for z, r in [
                    (1.479, 0.099),
                    (1.498, 0.087),
                    (1.509, 0.086),
                    (1.521, 0.084),
                    (1.53, 0.079),
                    (1.532, 0.077),
                ]
            ],
            self.lining,
            0.026,
        )
        f.pipe(neck[-1], 0.004, self.trim, True)
        bind(f, "neckband", "spine_03")
        i = self.i
        if i == 5:
            self.mantle()
        elif i in (3, 4):
            self.apron()
        else:
            f = Forge()
            for s in [1, -1]:
                if i == 0:
                    spec = (s * 0.625, s * 0.77, 0.092, 0.928, 0.096)
                elif i in (2, 6):
                    spec = (
                        (-1.03, 1.04, 0.106, 0.991, 0.163)
                        if s == 1
                        else (0.05, -1.034, 0.65, 0.991, 0.162)
                    )
                elif i == 1:
                    spec = (s * 0.084, s * 0.28, 0.058, 0.975, 0.097)
                else:
                    spec = (s * 0.024, s * 0.390, 0.468, 0.973, 0.093)
                a, b, lo, hi, width = spec
                rows = [
                    [
                        self.point(
                            a + (b - a) * t + u * width * (1 + 0.7 * t**6),
                            lo + (hi - lo) * t,
                            0.011 + 0.003 * s + 0.0018 * cos(6 * u),
                        )
                        for u in seq(8, -1, 1)
                    ]
                    for t in seq(40)
                ]
                f.panel(rows, self.lining, False)
                for j in [0, -1]:
                    f.pipe([r[j] for r in rows], 0.00335, self.trim)
                if i in [0, 6]:
                    for j in range(2, 38, 4):
                        f.pipe([rows[j][1], rows[j + 1][4], rows[j][7]], 0.0029, self.trim)
                if i == 7:
                    for j in range(6, 34, 9):
                        f.pipe(
                            [
                                rows[j][4],
                                self.point(0, 0.495 + j * 0.0126, 0.019),
                                self.point(-s * 0.185, 0.527 + j * 0.0126, 0.014),
                            ],
                            0.0035,
                            self.boot,
                        )
                        f.stud(rows[j][4], 0.006, self.bronze)
            bind(f, "front facing", "spine_02")
        if i == 0:
            for s in [-1, 1]:
                f = Forge()
                disc = [
                    [
                        self.point(
                            s * 0.952 + r * 0.335 * cos(a),
                            0.802 + r * 0.105 * sin(a),
                            0.018 + 0.006 * (1 - r),
                        )
                        for a in angles(52)
                    ]
                    for r in seq(11, 1, 0.004)
                ]
                f.panel(disc, self.lining)
                for j in [0, 4]:
                    f.pipe(disc[j], 0.004, self.trim, True)
                f.stud(disc[-1][0], 0.014, self.bronze)
                bind(f, "roundel", "spine_02")

    def apron(self):
        i = self.i
        f = Forge()
        if i == 3:
            for s in [-1, 1]:
                rows = [
                    [self.point(s * 0.575 + u, 0.474 + t * 0.502, 0.012) for u in seq(5, -0.07, 0.07)]
                    for t in seq(22)
                ]
                f.panel(rows, self.boot, False)
            rows = [
                [
                    self.point(a * (0.762 + 0.199 * (1 - t)), 0.018 + 0.7 * t, 0.028)
                    for a in seq(39, -1, 1)
                ]
                for t in seq(27)
            ]
            f.panel(rows, self.lining, False)
            f.pipe(rows[-1], 0.006, self.boot)
            for k in [5, -6]:
                f.stud(rows[-3][k], 0.012, self.bronze)
        else:
            rows = [
                [self.point(a, 0.586 + t * 0.354, 0.012) for a in seq(40, -0.972, 0.972)] for t in seq(26)
            ]
            f.panel(rows, self.lining, False)
            for k in [0, 3, 6, 10]:
                f.pipe(rows[k], 0.006, self.trim if k != 3 else self.wool)
            for k in range(2, 37, 5):
                f.pipe(
                    [rows[j][l] for j, l in [(14, k), (18, k + 2), (14, k + 4), (10, k + 2), (14, k)]],
                    0.005,
                    self.wool,
                )
        bind(f, "chest insert", "spine_02")

    def mantle(self):
        f = Forge()
        rows = []
        for t in seq(28):
            row = []
            for a in angles(98):
                d = 0.008 * sin(19 * a + 2 * t) + 0.004 * sin(63 * a - 4 * t)
                r = 0.329 - 0.224 * t + 0.057 * sin(pi * t) + d
                row.append(
                    V(
                        (
                            r * sin(a),
                            -0.028 - (0.204 - 0.096 * t + d) * cos(a),
                            1.261
                            + 0.292 * t
                            + 0.028 * sin(2 * a) * (1 - t)
                            + 0.097 * sin(a) ** 2 * (1 - t**4),
                        )
                    )
                )
            rows.append(row)
        f.panel(rows, self.wool)
        for j in [0, 3, 7]:
            f.pipe(rows[j], 0.006, self.lining, True)
        f.stud(rows[8][7], 0.033, self.bronze)
        bind(f, "fur cape", "spine_03")

    def skirts(self):
        i = self.i

        def point(a, t, d=0):
            flare = (0.007 * sin(13 * a + t * 4) + 0.004 * sin(19 * a - 2 * t)) * (1 - 0.7 * t)
            r = 0.238 - 0.054 * t + flare + d + 0.014 * (i in [1, 6]) * (1 - t)
            split = 0.054 * exp(-(((a - 0.318) / 0.162) ** 2)) * (i in [1, 6])
            h = self.hem + (1.036 - self.hem) * t + (0.012 * sin(a) - 0.014 * cos(a) + split) * (1 - t)
            return V((r * sin(a), -0.019 - (r - 0.054) * cos(a), h))

        f = Forge()
        rows = [[point(a, t) for a in angles(100)] for t in seq(43)]
        f.panel(rows, self.base if i != 4 else self.lining)
        for j in [0, 3, 6] if i in [0, 4, 6] else [0, 3]:
            f.pipe(rows[j], 0.005, self.trim if j != 3 else self.lining, True)
        if i in [1, 2, 6]:
            f.pipe([point(0.318 - 0.91 * t, t, 0.001) for t in seq(28)], 0.008, self.lining)
        bind(f, "skirt", "pelvis")
        if i in (3, 4, 7):
            f = Forge()
            rows = [
                [
                    point(a * w, 1 - t, 0.029 if i == 4 else 0.019)
                    - Z * t**3 * (0.091 if i != 7 else 0.027)
                    for a in seq(40, -1, 1)
                ]
                for t in seq(32)
                for w in [0.713 if i != 4 else 0.402]
            ]
            f.panel(rows, self.boot if i == 3 else self.base, False, True)
            for j in [0, -1]:
                f.pipe([r[j] for r in rows], 0.004, self.trim)
            for j in [-1]:
                f.pipe(rows[j], 0.005, self.trim)
            if i in (3, 7):
                patch = [[p - Y * 0.011 for p in r[7:34]] for r in rows[7:25]]
                f.panel(patch, self.lining, False, True)
                f.pipe(patch[0], 0.008, self.trim)
            bind(f, "work flap", "pelvis")
        f = Forge()
        rows = []
        for t in seq(32):
            row = []
            for a in angles(84):
                r = 0.204 + 0.008 * sin(pi * t) + 0.003 * sin(19 * t + 2 * a) + 0.003 * cos(15 * a)
                if i == 3:
                    r += 0.012
                row.append(
                    V((r * sin(a), -0.03 - (r - 0.026) * cos(a), 0.966 + 0.112 * t + 0.013 * sin(a + i)))
                )
            rows.append(row)
        f.panel(rows, self.team)
        for j in [0, 4, -1]:
            f.pipe(rows[j], 0.004, self.trim, True)
        if i in [0, 3, 5, 7]:
            f.pipe(rows[12], 0.011, self.boot, True)
            f.pipe(
                [rows[j][k] - Y * 0.013 for j, k in [(6, 81), (6, 3), (18, 3), (18, 81), (6, 81)]],
                0.006,
                self.bronze,
            )
        else:
            f.stud(rows[13][8], 0.037, self.trim)
            for k in [7, 11]:
                f.pipe(
                    [
                        p + V((0.0, -0.022, 0.028))
                        for p in [point((k - 2) * 0.077, t, 0.01) for t in seq(18, 0.16, 1)]
                    ],
                    0.012,
                    self.team,
                )
        bind(f, "sash", "pelvis")

    def sleeve(self, s, side):
        f = Forge()
        a, e, w = map(V, POINTS[False, s][:3])
        rings = []
        for t, r in [
            (-0.295, 0.002),
            (-0.263, 0.038),
            (-0.149, 0.083),
            (0.04, 0.094),
            (0.21, 0.092),
            (0.31, 0.086),
            (0.51, 0.082),
            (0.661, 0.08),
            (0.79, 0.091),
            (0.85, 0.087),
            (0.93, 0.075),
            (0.974, 0.085),
            (1.10, 0.079),
            (1.21, 0.066),
            (1.28, 0.05),
            (1.29, 0.029),
        ]:
            d = (e - a).lerp(w - e, max(0, min(1, 3 * t - 2.44))).normalized()
            u = d.cross(Y).normalized()
            v = d.cross(u)
            p = a.lerp(e, t) if t < 1 else e.lerp(w, t - 1)
            size = 1 + 0.093 * (self.i in [1, 4, 6])
            rings.append(
                [
                    p
                    + size
                    * r
                    * (cos(b) * u + sin(b) * v)
                    * (1 + 0.047 * sin(13 * b + 6 * t) + 0.034 * cos(7 * b - 5 * t))
                    for b in angles(64)
                ]
            )
        f.panel(rings, self.base)
        bind(f, "sleeve", "upperarm" + side)
        for tag, j, h, mat in [
            ("armband", 4, 7, self.team),
            ("turnback", 10, 13, self.lining if self.i != 5 else self.wool),
        ]:
            f = Forge()
            rows = []
            for t in seq(16):
                row = [p.lerp(q, t) for p, q in zip(rings[j], rings[h])]
                center = sum(row, V()) / len(row)
                rows.append(
                    [
                        p + (p - center).normalized() * (0.009 + 0.003 * cos(17 * t + sin(b)))
                        for p, b in zip(row, angles(64))
                    ]
                )
            f.panel(rows, mat)
            for j in [0, -1]:
                f.pipe(rows[j], 0.004, self.trim, True)
            bind(f, tag, "upperarm" + side)

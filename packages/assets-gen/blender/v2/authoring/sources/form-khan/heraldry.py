"""Orkhon leather-covered shields, sacred mark and trade tools."""

from math import sin, cos, pi, tau
from mathutils import Vector as V
from march_arms import POINTS
from regalia import Forge, X, Y, Z, lathe, seq, angles
import steppe as k


def shield():
    # Preserve the stock hand cylinder: upper and lower knuckles now spread
    # the impact via two rawhide braces onto the inside of a wicker buckler.
    base = V(POINTS[True, 1][3]) - 0.193 * Y - 0.052 * Z

    def disk(a, r, d=0):
        return base + V((0.369 * r * sin(a), 0.086 * r * r - d, 0.391 * r * cos(a)))

    f = Forge()
    for face in (1, -1):
        f.panel(
            [[disk(a, r, face * 0.019) for a in angles(144)] for r in seq(60, 0.001, 1)],
            k.dark if face == 1 else k.hide,
            True,
            face < 0,
        )
    for i in range(13):
        rad = 0.27 + i * 0.053
        f.pipe([disk(a, rad, 0.02) for a in angles(120)], 0.003, k.hide if i % 2 else k.bark, True)
    for i in range(10):
        theta = i * tau / 10
        for side in (-1, 1):
            f.pipe(
                [
                    disk(theta + side * ang, rad, 0.026)
                    for ang, rad in [
                        (0, 0.25),
                        (0.229, 0.49),
                        (0.229, 0.674),
                        (0.117, 0.755),
                        (0.044, 0.684),
                        (0.111, 0.59),
                    ]
                ],
                0.009,
                k.felt,
            )
        f.pipe(
            [
                disk(theta + a, r, 0.026)
                for a, r in [(0, 0.75), (0.124, 0.85), (0, 0.963), (-0.124, 0.85)]
            ],
            0.01,
            k.bronze,
            True,
        )
        k.jewel(f, disk(theta, 0.85, 0.027), -Y, 0.0155)
    f.finish("Escutcheon • Beast")["joint"] = "prop_l"
    f = Forge()
    f.pipe([disk(a, 1) for a in angles(164)], 0.023, k.bark, True, n=18)
    for d in (0.019, -0.019):
        f.pipe([disk(a, 0.986, d) for a in angles(128)], 0.006, k.copper, True)
    f.finish("Escutcheon • vermilion rim")["joint"] = "prop_l"
    f = Forge()
    lathe(
        f,
        base,
        -Y,
        [(0, 0.106), (0.026, 0.113), (0.047, 0.093), (0.084, 0.064), (0.094, 0.018)],
        k.iron,
        80,
    )
    k.jewel(f, base - 0.091 * Y, -Y, 0.038)
    for i in range(18):
        f.stud(disk(i * tau / 18, 0.298, 0.027), 0.009, k.bronze)
    f.finish("Escutcheon • knocker")["joint"] = "prop_l"
    h = V(POINTS[True, 1][3])
    f = Forge()
    for s in (-1, 1):
        edge = h + Z * (s * 0.107)
        f.pipe([edge, edge - 0.118 * Y, edge - 0.162 * Y], 0.015, k.copper, n=16)
        f.pipe(
            [edge + X * x - Y * (0.161 - 0.62 * x * x) for x in seq(32, -0.304, 0.304)],
            0.018,
            k.bark,
            n=18,
        )
    f.pipe([h + Z * z for z in seq(28, -0.118, 0.118)], 0.0146, k.hide, n=24)
    f.pipe(
        [h + Z * (-0.103 + 0.00161 * a) + 0.0146 * (X * cos(a) + Y * sin(a)) for a in seq(482, 0, 127)],
        0.0012,
        k.felt,
    )
    f.finish("Escutcheon • grip")["joint"] = "prop_l"


def solar(court):
    # Paired ermine shoulders and a brass collar with a dog-tooth fringe for the
    # Khan; for the shaman, bone flutes suspended in three rows on crimson thongs.
    f = Forge()

    def cape(a, t):
        trim = 0.011 * sin(7 * a) + 0.004 * sin(39 * a + 3 * t)
        width = 0.285 if court else 0.263
        return V(
            (
                (width - (width - 0.124) * t) * sin(a),
                -0.052 - (0.174 + 0.029 * cos(a) - 0.086 * t) * cos(a),
                1.376 + 0.154 * t**0.713 + trim * (1 - t),
            )
        )

    rings = [[cape(a, t) for a in angles(144)] for t in seq(28)]
    f.panel(rings, k.sable if court else k.felt)
    for i in range(144):
        f.pipe([ring[i] for ring in rings], 0.0048, k.sable if court else k.cream)
    for t in (0.07, 0.24, 0.79):
        f.pipe([cape(a, t) for a in angles(144)], 0.0058, k.bronze if court else k.hide, True)
    for a in angles(32):
        pt = cape(a, 0.09)
        n = V((sin(a), -cos(a), 0))
        k.jewel(f, pt, n, 0.014)
        lathe(
            f,
            pt,
            -Z,
            [(0, 0.009), (0.014, 0.011), (0.046 if court else 0.098 + 0.026 * cos(9 * a), 0.002)],
            k.copper if court else k.cream,
            12,
        )
    k.done(f, "Ruff", "spine_03")
    f = Forge()
    for i, t in enumerate((0.106, 0.15, 0.183)):
        line = [
            V((0.191 * sin(a), -0.038 - 0.203 * cos(a), 1.432 - t * cos(a))) for a in seq(76, -1.34, 1.34)
        ]
        f.pipe(line, 0.006, k.bronze if court else k.rust)
        for pt in line[::4]:
            f.stud(pt, 0.009, k.turquoise if court else k.cream)
    k.jewel(f, V((0, -0.242, 1.244)), -Y, 0.043)
    k.done(f, "Khanate necklace", "spine_02")


def tamga():
    # Raise the double ram's horn over both windward and leeward cloth.
    from heraldpike_craft import mast

    for sign in (-1, 1):
        f = Forge()

        def weave(x, h):
            u = 0.50 + x / 0.553
            hub = mast(2.515)
            z = 2.283 + h
            t = (hub.z - z) / 0.643
            p = hub + V((1, 0.32, 0)) * (0.022 + 0.553 * u) + V((0.093 * (z - hub.z), 0, z - hub.z))
            p.y += (
                0.028 * (sin(10 * u + 2.3 * t) + 0.46 * sin(22 * u - 4.1 * t)) * t
                + 0.076 * t * t
                - 0.014 * sign
            )
            p.x += 0.022 * t * sin(7 * u + 2 * t)
            return p

        for side in (-1, 1):
            curve = [
                (0, -0.138),
                (0.018, -0.082),
                (0.032, -0.035),
                (0.095, 0.008),
                (0.108, 0.044),
                (0.096, 0.071),
                (0.063, 0.074),
                (0.042, 0.044),
                (0.061, 0.021),
            ]
            pts = []
            for (x1, y1), (x2, y2) in zip(curve, curve[1:]):
                for t in seq(6)[:-1]:
                    pts.append(weave(side * (x1 * (1 - t) + x2 * t), y1 * (1 - t) + y2 * t))
            f.pipe(pts, 0.013, k.cream, n=12)
        f.pipe([weave(0, h) for h in seq(26, -0.115, 0.117)], 0.011, k.cream, n=12)
        f.finish("Vigil / Tamga")["joint"] = "spine_03"


def nocks(obj):
    # Tighter recurve just below the string pads. The grip, nocks and
    # string guide are unchanged because the hand rig solves to those points.
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co
        dz = p.z - 1.04
        t = abs(dz) / (0.8428 if dz > 0 else 0.91013)
        if t < 0.38 or t > 0.98 or (p.x - 0.18979) ** 2 + (p.y + 0.200417) ** 2 < 0.00004:
            continue
        p += V((0.046, -0.022, 0)) * sin(pi * (t - 0.38) / 0.60) ** 2 * sin(2 * pi * (t - 0.38) / 0.60)
        v.co = obj.matrix_world.inverted() @ p
    for i, m in enumerate(obj.data.materials):
        if "Ox horn" in m.name:
            obj.data.materials[i] = k.cream
        if "lacquer" in m.name:
            obj.data.materials[i] = k.turquoise


def barrel():
    f = Forge()
    centre = V((0, -0.682, 1.182))
    for s in (-1, 1):
        f.pipe(
            [
                centre + V((x * s, 0.3 * x * x, y))
                for x, y in (
                    (0, -0.081),
                    (0.014, -0.032),
                    (0.05, 0.006),
                    (0.063, 0.026),
                    (0.055, 0.042),
                    (0.032, 0.045),
                    (0.026, 0.024),
                )
            ],
            0.009,
            k.copper,
            n=12,
        )
    k.jewel(f, centre, -Y, 0.023)
    f.finish("Sword • tamga")["joint"] = "prop_r"


def buckler():
    # On the small shield the captain's ten branches become four hooks.
    f = Forge()
    for spoke in angles(4):

        def face(a, r):
            x = r * sin(spoke + a)
            return V(POINTS[True, 1][3]) + V((x, -0.169 + 0.87 * r * r + 0.082 * x, r * cos(spoke + a)))

        f.pipe(
            [
                face(a, r)
                for a, r in (
                    (0, 0.059),
                    (0, 0.108),
                    (0.39, 0.164),
                    (0.05, 0.199),
                    (-0.32, 0.167),
                    (0, 0.144),
                )
            ],
            0.009,
            k.cream,
        )
        k.jewel(f, face(0.785, 0.15), -Y, 0.016)
    f.finish("Escutcheon • ram")["joint"] = "prop_l"


def carrier():
    f = Forge()
    # Sewn to the outside of the stake sheath, never to the flexible robe below.
    for s in (-1, 1):
        f.pipe(
            [
                V((x * s - 0.013, 0.346, h + 1.197))
                for x, h in (
                    (0, -0.104),
                    (0.031, -0.029),
                    (0.102, 0.047),
                    (0.087, 0.099),
                    (0.051, 0.103),
                    (0.036, 0.064),
                    (0.060, 0.047),
                )
            ],
            0.009,
            k.cream,
        )
    f.finish("Chest | pack ram")["joint"] = "spine_03"


def baldric():
    # Keep the doctor's baldric outside the chased lapel from shoulder to
    # ampulla; the arm itself swings clear of the outer edge.
    f = Forge()
    path = [
        (-0.113, -0.146, 1.459),
        (-0.133, -0.184, 1.401),
        (-0.103, -0.216, 1.337),
        (-0.052, -0.238, 1.282),
        (0.009, -0.234, 1.218),
        (0.083, -0.213, 1.137),
        (0.125, -0.185, 1.064),
    ]
    rows = []
    for a, b in zip(path, path[1:]):
        for t in seq(10)[:-1]:
            pt = V(a).lerp(V(b), t)
            h = pt.z
            u = max(0, min(1, (1.46 - h) / 0.15))
            cross = V((1, 0, u)).normalized()
            rows.append([pt + w * cross for w in seq(7, -0.024, 0.024)])
    f.panel(rows, k.hide, False, True)
    for j in (0, -1):
        f.pipe([row[j] for row in rows], 0.0038, k.copper)
    for i, row in enumerate(rows[3::7]):
        k.jewel(f, row[3], -Y, 0.009 if i % 2 == 0 else 0.006)
    f.finish("Watch / Baldric")["joint"] = "spine_03"


def scarf():
    # Soft folded mantle keeps the weapon-side shoulder seam covered on release.
    f = Forge()

    def point(a, t):
        w = 0.366 - (0.239 * t)
        hem = 1.269 + 0.074 * sin(a) ** 2 + 0.031 * sin(a)
        z = hem + (1.516 - hem) * t**0.64
        pleat = 0.008 * sin(19 * a + 2 * t) * sin(pi * t)
        return V(((w + pleat) * sin(a), -0.039 - (0.222 - 0.106 * t + pleat) * cos(a), z))

    rows = [[point(a, t) for a in angles(120)] for t in seq(24)]
    f.panel(rows, k.hide)
    for t in (0, 0.063, 0.9):
        f.pipe([point(a, t) for a in angles(120)], 0.005, k.felt if t else k.copper, True)
    for i in range(28):
        pt = point(i * tau / 28, 0.046)
        f.stud(pt, 0.006, k.bronze)
    k.jewel(f, point(0, 0.12), -Y, 0.031)
    f.finish("Head | Draped mantle")["joint"] = "neck_01"

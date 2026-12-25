"""Lombard flutes, copper seams, riveted buff leather. Metres, Z up."""

from math import cos, pi, sin

import shuo_kit as q
from ledger import kits
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def dyes():
    global linen, ox, steel, edge, black, russet, copper, wool, brass, field
    linen = paint("Hemp / chalk", (0.69, 0.582, 0.412), 0, 0.74, 328)
    steel = paint("Scale / fire blackened", (0.058, 0.069, 0.081), 0.738, 0.315, 293, 0.17)
    edge = paint("Bright quench", (0.284, 0.311, 0.325), 0.771, 0.323)
    brass = paint("Pinned brass", (0.68, 0.359, 0.102), 0.71, 0.36)
    copper = paint("Drawn copper", (0.566, 0.176, 0.061), 0.698, 0.408)
    black = paint("Coal / felt", (0.019, 0.015, 0.014), 0, 0.74, 360)
    russet = paint("Buff, waxed", (0.243, 0.081, 0.029), 0.03, 0.504, 312)
    ox = paint("Oxblood", (0.09, 0.023, 0.011), 0, 0.54, 410)
    wool = paint("Madder", (0.434, 0.037, 0.011), 0, 0.697, 472)
    field = paint("Guild · Field blue", (0.025, 0.107, 0.248), 0, 0.64, 380)
    q.lacquer, q.slate, q.red, q.vermilion, q.team, q.gilt, q.iron, q.hide, q.dark, q.hair = (
        steel,
        edge,
        wool,
        wool,
        field,
        copper,
        edge,
        russet,
        ox,
        black,
    )


def capsule(f, p, size, mat):
    x, y, z = size
    rows = []
    for dz, d in [(-z, 0.004), (-z, 0.91), (-z * 0.92, 1), (z * 0.92, 1), (z, 0.91), (z, 0.004)]:
        rows.append(
            [
                p + V((x * d * s, y * d * t, dz))
                for s, t in [
                    (1, -0.91),
                    (1, 0.91),
                    (0.91, 1),
                    (-0.91, 1),
                    (-1, 0.91),
                    (-1, -0.91),
                    (-0.91, -1),
                    (0.91, -1),
                ]
            ]
        )
    f.panel(rows, mat)


def stamp(name, bone, center, normal, r):
    n = normal.normalized()
    u = Z.cross(n).normalized()
    v = n.cross(u)
    f = Forge()
    lathe(
        f,
        center,
        n,
        [(-r * 0.181, 0.005), (-r * 0.121, r), (r * 0.008, r), (r * 0.064, r * 0.91), (r * 0.07, 0.003)],
        steel,
    )
    for t in [0, 0.84]:
        if t:
            f.pipe(
                [center + (u * cos(a) + v * sin(a)) * r * t + n * (r * 0.066) for a in angles(56)],
                r * 0.047,
                copper,
                True,
            )
    # Paired crossed hammers of the city assay.
    for s in (-1, 1):
        c = center + n * (r * (0.124 + 0.027 * s))
        axis = v * 0.76 + u * (0.649 * s)
        top = u * 0.76 - v * (0.649 * s)
        # Hammer handles follow the warped enamel instead of cutting straight through it.
        handle = [c - axis * r * 0.628, c + axis * r * 0.432]
        if name.startswith("Escutcheon • Daystar") and r > 0.16:
            handle = [c + axis * r * t for t in seq(17, -0.628, 0.432)]
        f.pipe(handle, 0.062 * r, russet)
        lathe(
            f,
            c + axis * r * 0.431,
            top,
            [
                (-0.255 * r, 0.02 * r),
                (-0.249 * r, 0.108 * r),
                (0.12 * r, 0.101 * r),
                (0.235 * r, 0.053 * r),
                (0.236 * r, 0.005 * r),
            ],
            brass,
            8,
        )
    return q.done(f, name, bone)


def head(tag, p, name="Spangenhelm • Border crown", root="Head • Crown roots"):
    style = kits[tag][3]
    m = style in ["ridge", "brim", "comb", "morion", "close", "sallet"]
    f = Forge()
    lathe(
        f,
        p + Y * 0.026,
        Z,
        [(-0.073, 0.06), (-0.021, 0.095), (0.041, 0.103), (0.082, 0.087), (0.102, 0.003)],
        black,
    )
    q.done(f, root, "head")
    f = Forge()
    if m:
        hard = style in ["close", "sallet"]
        high = 0.043 if style in ("morion", "comb") else 0.021 if hard else 0.008

        def dome(a, v):
            r = (0.111 if hard else 0.106) * cos(v * pi * 0.487)
            r *= 1 + (0.046 if hard else 0.018) * sin(16 * a) * sin(pi * v)
            return p + V(
                (
                    r * sin(a),
                    -0.002 - r * 1.183 * cos(a),
                    0.005 + (0.129 + high) * sin(v * pi * 0.5) - 0.027 * max(0, -cos(a)) ** 2,
                )
            )

        rows = [[dome(a, v) for a in angles(112)] for v in seq(30)]
        f.panel(rows, steel if hard or style == "comb" else edge)
        for i in [0, 3]:
            f.pipe(rows[i], 0.004, copper if i == 0 else steel, True)
        for u in seq(17, 0, 2 * pi):
            f.stud(dome(u, 0.066), 0.004, brass)
        if style in ("ridge", "comb", "morion"):
            f.pipe(
                [
                    dome(a, t) + Z * 0.005
                    for a, t in [(0, t) for t in seq(30)] + [(pi, t) for t in reversed(seq(30))]
                ],
                0.011,
                copper,
            )
        if style in ["brim", "morion", "ridge", "comb"]:
            r = 0.178 if style == "brim" else 0.157 if style == "morion" else 0.131

            def edgepoint(a, t):
                lift = (0.073 * abs(cos(a)) ** 5 - 0.028) if style == "morion" else -0.017
                return dome(a, 0).lerp(p + V((r * sin(a), -r * 1.126 * cos(a), lift)), t)

            rows = [[edgepoint(a, t) for a in angles(88)] for t in seq(9)]
            f.panel(rows, steel, True, True)
            f.pipe(rows[-1], 0.005, copper, True)
        if hard:
            # Locate the live pupil line in the fitted bind, not a fixed fraction of helmet height.
            import bpy

            bpy.context.view_layer.update()
            obj = bpy.data.objects["Iris"].evaluated_get(bpy.context.evaluated_depsgraph_get())
            iris = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
            sight = (min(iris) + max(iris)) * 0.5 - p.z

            # Horizontal slit, its brass upper roll and the lower beveled lip are separate sheets.
            def cheek(a, z):
                chin = max(0, min(1, (-z - 0.091) / 0.093))
                nose = max(0, 1 - abs(z + 0.064) / 0.102)
                mask = 1 - abs(sin(a))
                return p + V(
                    (
                        0.116 * (1 - 0.155 * chin) * sin(a),
                        -(0.131 - 0.031 * chin) * cos(a) - (0.016 + 0.019 * nose) * mask,
                        z - (0.027 - 0.096 * chin) * (1 - cos(a)) - 0.018 * mask * (1 - nose) * chin,
                    )
                )

            rows = [[cheek(a, z) for a in seq(73, -1.544, 1.544)] for z in seq(13, sight + 0.020, 0.013)]
            f.panel(rows, steel, False)
            f.pipe(rows[0], 0.004, brass)
            if style == "close":
                for side in (-1, 1):
                    hinge = [
                        [cheek(side * a, z) + X * 0.001 * side for a in seq(35, 1.091, 1.731)]
                        for z in seq(11, -0.084, 0.028)
                    ]
                    f.panel(hinge, steel, False, side < 0)
                    f.pipe([row[0] for row in hinge], 0.0034, copper)
                rows = [
                    [cheek(a, z) for a in seq(73, -1.60, 1.60)] for z in seq(15, -0.177, sight - 0.015)
                ]
                f.panel(rows, steel, False)
                for i in [0, -1]:
                    f.pipe(rows[i], 0.0036, copper)
                f.pipe([cheek(0, z) for z in seq(19, -0.168, sight - 0.017)], 0.005, edge)
                for s in [-1, 1]:
                    for j in range(5):
                        f.pipe(
                            [
                                cheek(s * (0.132 + j * 0.115), z) - Y * 0.002
                                for z in (sight - 0.071, sight - 0.034)
                            ],
                            0.004,
                            black,
                        )
            for s in [-1, 1]:
                lathe(
                    f,
                    p + X * 0.114 * s - Z * 0.045,
                    X * s,
                    [(-0.01, 0.019), (0.008, 0.021), (0.009, 0.006)],
                    brass,
                )
        if style == "comb":
            from plumage import crest

            crest(tag, p, wool, linen, copper)
    elif style == "hood":
        heavy = tag == "Kiln"

        # A leather fire hood with ear guards versus a loose arming cap and head wrap.
        def cloth(a, t):
            crown = 0.5 * pi * t
            r = (0.115 + 0.005 * cos(a * 12) * sin(crown) + 0.006 * sin(3 * a + t)) * cos(crown * 0.991)
            return p + V(
                (
                    r * sin(a) - (0.0 if heavy else 0.018) * t * t,
                    -0.002 - r * 1.152 * cos(a) + 0.041 * t * t,
                    -0.024 + 0.139 * sin(crown) - 0.018 * (1 - cos(a)) * (1 - t),
                )
            )

        f.panel([[cloth(a, t) for a in angles(96)] for t in seq(25)], ox if heavy else black)
        if heavy:
            for a in angles(6):
                f.pipe([cloth(a, t) + 0.002 * Z for t in seq(23, 0.025, 0.98)], 0.0035, copper)
            for s in (-1, 1):
                lathe(
                    f,
                    p + X * s * 0.108 - Z * 0.061 + Y * 0.023,
                    X * s,
                    [(-0.017, 0.038), (0.003, 0.056), (0.014, 0.057), (0.022, 0.038), (0.025, 0.005)],
                    russet,
                )
                lathe(
                    f,
                    p + X * s * 0.131 - Z * 0.061 + Y * 0.023,
                    X * s,
                    [(-0.004, 0.029), (0.001, 0.043), (0.007, 0.037), (0.009, 0.004)],
                    steel,
                )
        for i in range(1 if heavy else 3):
            rows = []
            for v in seq(8):
                row = []
                for a in angles(88):
                    r = 0.117 + 0.004 * i + 0.007 * sin(pi * v)
                    row.append(
                        p
                        + V(
                            (
                                r * sin(a),
                                -r * 1.117 * cos(a),
                                -0.027 + 0.019 * i + 0.036 * v + 0.012 * sin(a + i * 0.61),
                            )
                        )
                    )
                rows.append(row)
            f.panel(rows, russet if heavy else wool)
            f.pipe(rows[0], 0.0025, brass if heavy else ox, True)
        if not heavy:
            for i in [0, 1]:
                f.panel(
                    [
                        [
                            p
                            + V(
                                (
                                    0.03 + 0.017 * i + 0.022 * d,
                                    0.11 + 0.163 * t + 0.021 * i,
                                    -0.16 * t - 0.034 * i + 0.021 * sin(6 * t + d),
                                )
                            )
                            for d in seq(8, -1, 1)
                        ]
                        for t in seq(20)
                    ],
                    wool,
                    False,
                )
        for z in [0.012, 0.046]:
            f.stud(p + V((-0.067, -0.125, z)), 0.009, brass)
    else:
        c = linen if style == "white" else wool if style == "wool" else russet
        for i in range(3):
            lathe(
                f,
                p + Z * i * 0.023,
                Z + X * (0.113 * (i - 1)),
                [(-0.018, 0.107), (-0.006, 0.119), (0.02, 0.121), (0.036, 0.113), (0.045, 0.087)],
                c,
            )
        lathe(
            f,
            p + X * 0.025,
            Z + X * 0.146,
            [
                (0.055, 0.088),
                (0.082, 0.135 if style == "cap" else 0.109),
                (0.114, 0.097),
                (0.133, 0.023),
                (0.134, 0.001),
            ],
            c,
        )
        if style == "wool":
            lathe(f, p, Z, [(-0.019, 0.115), (-0.012, 0.123), (0.028, 0.123), (0.033, 0.11)], ox)
        if style == "cap":
            f.pipe(
                [
                    p + V((0.125 * sin(a), -0.121 * cos(a) - 0.026, 0.009 - 0.017 * cos(a)))
                    for a in seq(34, -1.48, 1.48)
                ],
                0.017,
                black,
            )
        f.stud(p + V((-0.061, -0.106, 0.022)), 0.013, brass)
    q.done(f, name, "head", 0.003)


def cuirass(name, bone, surface, metal="flute", loop=True, rev=False):
    f = Forge()
    tin = metal == "flute"

    def at(u, v, d=0):
        ribs = (
            (0.0038 if tin else 0.0014)
            * (1 + cos(2 * pi * (19 if tin else 27) * u)) ** 2
            * sin(v * pi) ** 0.48
        )
        return surface(u, v, ribs + d)

    rows = [[at(u, v) for u in (seq(160, 0, 159 / 160) if loop else seq(65))] for v in seq(39)]
    f.panel(
        rows, steel if tin else russet if metal == "hide" else ox if metal == "brig" else wool, loop, rev
    )
    for i in [1, -2]:
        f.pipe(rows[i], 0.004, copper, loop)
    if tin:
        for a in range(-5, 6):
            f.pipe([at((a / 19) % 1, v, 0.001) for v in seq(33, 0.125, 0.918)], 0.0032, edge)
    if metal in ("flute", "brig"):
        for j in range(1, 10, 2 if tin else 1):
            for i in range(22):
                f.stud(
                    at((i + (j % 2) * 0.5) / 22, j / 11, 0.001), 0.0045, brass if j in (1, 9) else copper
                )
    q.done(f, name, bone, 0.003)

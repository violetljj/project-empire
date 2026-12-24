"""Dress the V2 horseback rig: bound leather scales, asymmetrical deel and felt."""

from math import cos, pi, sin, tau

import bpy
import shuo_kit as k
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, paint, seq


def palette(unit):
    global cream, jade, blue, copper, wine, sable, pewter, accent, shell, roan
    k.palette()
    cream = paint("Ordos • sheep felt", (0.74, 0.585, 0.364), 0, 0.88, 367)
    jade = paint("Ordos • verdigris", (0.009, 0.163, 0.151), 0.05, 0.61, 403)
    blue = paint("Ordos • Field blue", (0.019, 0.087, 0.21), 0, 0.7, 388)
    copper = paint("Ordos • gold wash", (0.7, 0.353, 0.087), 0.65, 0.36, 231)
    wine = paint("Ordos • persimmon", (0.354, 0.044, 0.014), 0.04, 0.55, 310)
    sable = paint("Ordos • sable", (0.04, 0.02, 0.014), 0, 0.93, 425)
    pewter = paint("Ordos • hammered steel", (0.068, 0.103, 0.155), 0.58, 0.42)
    roan = paint("Ordos • red oak", (0.228, 0.072, 0.022), 0, 0.52)
    accent = {
        "Falcon": jade,
        "Lark": cream,
        "Gobi": roan,
        "Thunder": wine,
        "Kite": jade,
        "Wolf": wine,
        "Iron": pewter,
        "Swift": cream,
        "Eagle": copper,
        "Swallow": jade,
    }[unit.code]
    shell = [cream, roan, k.lacquer, pewter][unit.grade]
    k.lacquer = shell
    k.slate = [roan, k.hide, pewter, k.slate][unit.grade]
    k.team, k.red, k.gilt = blue, jade, copper
    return [pewter, k.iron, cream, wine, blue, copper, copper, sable, jade, k.hide]


def badge(c, n, r, label, bone="spine_03"):
    x = Z.cross(n).normalized()
    y = n.cross(x)
    f = Forge()
    rows = []
    for d, t in [(-0.60, 0.52), (-0.073, 1), (0.033, 1), (0.127, 0.912), (0.145, 0.03)]:
        rows.append(
            [
                c + r * (d * n + t * (x * u + y * v))
                for u, v in [(0, 1), (-1, 0), (0, -1), (1, 0)]
            ]
        )
    f.panel(rows, jade)
    f.pipe(rows[3], 0.063 * r, copper, True)
    for s in [1, -1]:
        f.pipe(
            [
                c + r * (0.187 * n + x * s * u + y * v)
                for u, v in [
                    (0, -0.334),
                    (0.373, 0.089),
                    (0.773, 0.594),
                    (1.142, 0.61),
                    (1.211, 0.178),
                    (0.935, 0.059),
                    (0.823, 0.26),
                ]
            ],
            0.067 * r,
            copper,
        )
    f.stud(c + 0.244 * n * r, r * 0.125, cream)
    k.done(f, label, bone)


def crown(unit):
    kind = unit.helm
    fur = kind in ("fur", "felt", "cap", "veil")
    height = {
        "fur": 0.142,
        "cap": 0.103,
        "plume": 0.191,
        "guard": 0.213,
        "cone": 0.185,
        "veil": 0.143,
        "felt": 0.222,
    }[kind]

    def cap(a, u):
        v = 0.08 if fur else 0.032
        r = 0.003 + (0.109 + (0.013 if fur else 0.003)) * (
            1 - u ** (1.9 if fur else 1.34)
        ) ** (0.72 if kind != "fur" else 0.48)
        return V(
            (
                r * sin(a),
                -0.003 - 1.122 * r * cos(a) + v * u**2,
                2.471 + height * u + 0.008 * cos(a) * (1 - u),
            )
        )

    f = Forge()
    rows = [[cap(a, t) for a in angles(64)] for t in seq(36)]
    f.panel(rows, accent if fur else pewter)
    f.pipe(rows[0], 0.011, copper, True)
    for i in range(8):
        f.pipe([row[8 * i] for row in rows], 0.0027, copper if not fur else jade)
    f.stud(rows[-1][0], 0.017, copper)
    k.done(f, "Armet • Crown", "head", 0.003)
    if fur:
        f = Forge()
        rows = []
        for i in seq(10):
            row = []
            for a in angles(112):
                h = (0.063 + 0.021 * cos(2 * a) + 0.018 * cos(3 * a)) * i
                r = 0.128 + 0.013 * sin(pi * i) + 0.005 * cos(21 * a + i)
                row.append(
                    V(
                        (
                            r * sin(a),
                            -1.145 * r * cos(a),
                            2.454
                            + h
                            - 0.012 * sin(a) ** 2
                            + (0.019 if kind == "veil" else 0),
                        )
                    )
                )
            rows.append(row)
        f.panel(rows, cream if kind in ("cap", "veil") else sable)
        for i in (0, -1):
            f.pipe(rows[i], 0.005, copper, True)
        k.done(f, "Armet • Felt turn", "head", 0.005)
    if kind not in ("cap", "veil"):

        def back(u, v, d):
            a = 0.82 + u * (tau - 1.64)
            r = 0.114 + 0.043 * (1 - v) + d
            return V(
                (
                    r * sin(a),
                    0.003 - r * 1.139 * cos(a),
                    2.462 - (1 - v) * (0.174 - 0.056 * cos(2 * a)),
                )
            )

        if unit.grade >= 2:
            k.field("Armet • Guard scales", "head", back, 13, 3)
        else:
            f = Forge()
            rows = [[back(u, v, 0) for u in seq(60)] for v in seq(14)]
            f.panel(rows, blue, False)
            f.pipe(rows[0], 0.005, copper)
            k.done(f, "Armet • Ear cover", "head", 0.006)
    if kind == "veil":
        f = Forge()
        for j in range(3):
            f.pipe(
                [
                    V(
                        (
                            0.103 * sin(a),
                            0.003 - 0.144 * cos(a),
                            2.342 + j * 0.022 - 0.012 * sin(a + j * 0.7),
                        )
                    )
                    for a in angles(54)
                ],
                0.025,
                cream,
                True,
            )
        k.done(f, "Armet • Sand veil", "head")
    if kind in ("plume", "fur", "cap"):
        f = Forge()
        p = cap(0, 1)
        scale = 0.91 if kind == "plume" else 0.73 if unit.tool == "sabre" else 0.41
        for j in range(13):
            a = tau * j / 13
            rows = []
            for t in seq(27):
                u = sin(t * pi) ** 0.64
                q = p + scale * V(
                    (
                        0.034 * u * cos(a),
                        0.359 * t * t,
                        0.13 * sin(t * pi) - 0.089 * t * t + 0.061 * u * sin(a),
                    )
                )
                rows.append(
                    [
                        q + (0.003 + 0.012 * u) * scale * (X * sin(b) - Z * cos(b))
                        for b in angles(9)
                    ]
                )
            f.panel(rows, accent if j % 4 else cream)
        k.done(f, "Panache • Falcon tail", "head")
    badge(V((0, -0.152 if fur else -0.129, 2.513)), -Y, 0.034, "Armet • Diadem", "head")
    f = Forge()
    for s in (-1, 1):
        for j in range(6):
            f.pipe(
                [
                    V(
                        (
                            s * (0.005 + 0.045 * t),
                            -0.135 + 0.035 * t * t - 0.002 * cos(j + 7 * t),
                            2.392 - 0.03 * t**2 + 0.0014 * j,
                        )
                    )
                    for t in seq(18)
                ],
                0.0022,
                sable,
                n=6,
            )
        if kind == "cap":
            f.pipe(
                [
                    V(
                        (
                            s * (0.089 + 0.018 * sin(t * pi)),
                            0.023 + 0.076 * t,
                            2.484 - 0.214 * t,
                        )
                    )
                    for t in seq(31)
                ],
                0.018,
                sable,
            )
    if unit.grade >= 2:
        for j in range(10):
            f.pipe(
                [
                    V(
                        (
                            0.004 * (j - 5) * (1 - 0.62 * t),
                            -0.126 - 0.019 * sin(t * pi) + 0.003 * cos(j),
                            2.358 - (0.094 + 0.013 * sin(j)) * t,
                        )
                    )
                    for t in seq(15)
                ],
                0.0033,
                sable,
                n=6,
            )
    k.done(f, "Armet • Braided beard", "head")


def jacket(unit):
    def robe(u, v, d):
        a = u * tau
        b = sin(v * pi)
        r = 0.172 + 0.024 * v + 0.033 * b + d + 0.007 * sin(7 * a + v) * b**3
        return V(
            (
                r * sin(a),
                0.021 - r * 0.82 * cos(a),
                1.74 + 0.516 * v + 0.014 * cos(2 * a) * v**4,
            )
        )

    if unit.grade >= 2:
        k.field("Chest | Scaled coat", "spine_03", robe, 25, 9, loop=True)
    else:
        f = Forge()
        rows = [[robe(i / 80, v, 0) for i in range(80)] for v in seq(35)]
        f.panel(rows, cream if not unit.grade else blue)
        for j in range(9, 29, 3):
            f.pipe(rows[j], 0.0024, jade if not unit.grade else roan, True)
        k.done(f, "Chest | Plain deel", "spine_03")
    for label, z, mat, profile in [
        (
            "Collar",
            2.198,
            cream if unit.helm in ("fur", "felt", "veil", "plume") else jade,
            [
                (0, 0.192),
                (0.037, 0.196),
                (0.075, 0.168),
                (0.099, 0.137),
                (0.117, 0.104),
            ],
        ),
        (
            "Waist",
            1.741,
            k.hide,
            [(0, 0.188), (0.017, 0.218), (0.078, 0.235), (0.114, 0.226)],
        ),
    ]:
        f = Forge()
        rows = [
            [
                V(
                    (
                        r * sin(a),
                        0.018 - r * 0.863 * cos(a),
                        z + t + 0.005 * sin(5 * a + t),
                    )
                )
                for a in angles(92)
            ]
            for t, r in profile
        ]
        f.panel(rows, mat)
        for i in [0, -1]:
            f.pipe(rows[i], 0.006, copper, True)
        for q in rows[1][::4]:
            f.stud(q, 0.005, copper)
        k.done(f, ("Chest | " if label == "Collar" else "Lower | ") + label)
    f = Forge()
    rows = [
        [
            robe(-0.074 + 0.275 * t + x, 0.996 - 0.754 * t, 0.017)
            for x in seq(7, -0.023, 0.023)
        ]
        for t in seq(44)
    ]
    f.panel(rows, jade, False, True)
    for j in [0, -1]:
        f.pipe([r[j] for r in rows], 0.0057, copper)
    k.done(f, "Chest | Diagonal lapel", "spine_03", 0.003)
    badge(V((0, -0.205, 1.792)), -Y, 0.044, "Lower | Latch", "pelvis")
    if unit.grade >= 2:
        badge(V((0, -0.184, 2.075)), -Y, 0.08, "Chest | Twin horn")
    for side in [-1, 1]:

        def cut(u, v, d, side=side):
            a = 0.142 + u * 2.856
            r = sin((1 - v) * pi * 0.5)
            return V(
                (
                    side * (0.187 + 0.354 * r + 0.033 * cos(a) * r + d) * sin(a),
                    0.018 - (0.164 + 0.18 * r + d) * cos(a) - 0.127 * sin(a) ** 2 * r,
                    1.777
                    - (0.299 + 0.037 * unit.grade - 0.129 * cos(a) ** 2) * (1 - v),
                )
            )

        if unit.grade >= 2:
            k.field("Skirts • Split plates", "pelvis", cut, 15, 5, side < 0)
        else:
            f = Forge()
            rows = [[cut(u, v, 0) for u in seq(42)] for v in seq(29)]
            f.panel(rows, blue, False, side < 0)
            for j in [0, 3]:
                f.pipe(rows[j], 0.006, cream if j == 0 else copper)
            k.done(f, "Skirts • Split deel", "pelvis", 0.004)


def clothe(unit, rig, body):
    mats = palette(unit)
    k.model(body)
    body.data.shape_keys.key_blocks["veteran"].value = [0.13, 0.28, 0.54, 0.74][
        unit.grade
    ]
    crown(unit)
    jacket(unit)
    # Keep the V2 elbow, wrist and heel landmarks for reins and stirrups.
    feet = [k.limb(rig, s, side) for s, side in [(1, "_l"), (-1, "_r")]]
    if unit.grade < 2:
        for o in bpy.data.objects:
            if o.name.startswith("Upper arm | Wing"):
                o.hide_render = True
                o.hide_set(True)
    return feet, mats

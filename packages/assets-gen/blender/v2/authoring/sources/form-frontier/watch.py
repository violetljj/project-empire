"""Frontier infantry: standing V2 frame, two shared palm sockets, seven field loadouts."""

from math import cos, pi, sin

import bpy
import finery
import fitting
import greaves
import greaves_boots
import shuo_kit as k
from border_grip import hands
from mathutils import Vector as V
from patterns import out
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def crown(role):
    f = Forge()
    # The veteran morph brings the brow forward; the brim follows the skull,
    # not a fixed world-space height that obscures the eyes.
    jaw = {
        "Gong": 0.210,
        "Ping": 0.185,
        "Li": 0.188,
        "Biao": 0.169,
        "Yan": 0.182,
        "Lei": 0.189,
        "Yao": 0.198,
    }[role]
    p = V((0, 0.106 - jaw, 1.704 if role in ("Biao", "Lei", "Yao") else 1.699))
    lathe(
        f,
        p,
        Z,
        [
            (-0.077, 0.066),
            (-0.03, 0.093),
            (0.005, 0.108),
            (0.067, 0.098),
            (0.109, 0.061),
            (0.112 if role in ["Lei", "Biao"] else 0.133, 0.003),
        ],
        k.hair,
    )
    lathe(
        f,
        p + 0.049 * Y,
        Y,
        [(-0.051, 0.062), (0.023, 0.088), (0.065, 0.081), (0.093, 0.033), (0.093, 0.001)],
        k.hair,
    )
    k.done(f, "Head • Crown roots", "head")
    f = Forge()
    if role == "Gong":
        lathe(
            f,
            p,
            Z,
            [(0, 0.245), (0.014, 0.249), (0.038, 0.211), (0.131, 0.077), (0.154, 0.011)],
            straw,
            80,
        )
        for j in range(12):
            r = 0.239 - 0.015 * j
            f.pipe(
                [p + r * (X * sin(a) + Y * cos(a)) + Z * (0.023 + j * 0.0101) for a in angles(56)],
                0.0024,
                k.hide,
                True,
            )
        for a in angles(24):
            f.pipe(
                [
                    p + z * Z + r * (X * sin(a) + Y * cos(a))
                    for z, r in [(0.018, 0.24), (0.133, 0.077), (0.154, 0.006)]
                ],
                0.0021,
                k.gilt,
            )
    elif role in ["Yan", "Ping"]:
        rows = [
            [
                p
                + V(
                    (
                        0.116 * sin(a) * cos(1.49 * t),
                        -0.143 * cos(a) * cos(1.49 * t),
                        -0.018 + 0.157 * sin(1.49 * t) + 0.019 * abs(cos(a)) ** 3,
                    )
                )
                for a in angles(72)
            ]
            for t in seq(29)
        ]
        f.panel(rows, k.lacquer)
        f.pipe(rows[0], 0.009, k.gilt, True)
        for j in range(0, 72, 6):
            f.pipe([q[j] for q in rows], 0.003, k.gilt)
        for j in range(0, 72, 3):
            f.stud(rows[3][j], 0.005, k.red)

        def veil(u, v, d):
            a = 0.744 + u * (2 * pi - 1.488)
            r = 0.16 - 0.049 * v + d
            return p + V(
                (r * sin(a), -1.08 * r * cos(a), -0.156 + 0.165 * v - 0.029 * (1 - v) * sin(a) ** 2)
            )

        k.field("Spangenhelm • Neck tiles", "head", veil, 18, 4)
        k.sun("Head • Daystar", "head", p - 0.144 * Y + 0.046 * Z, -Y, 0.031)
        if role == "Ping":
            for a in angles(13):
                f.pipe(
                    [
                        p
                        + Z * (0.146 + 0.063 * sin(pi * t) - 0.092 * t * t)
                        + Y * (0.231 * t + 0.014 * cos(a))
                        + X * 0.029 * sin(a)
                        for t in seq(20)
                    ],
                    0.012,
                    k.vermilion if cos(a) > -0.5 else k.red,
                )
    elif role == "Li":
        lathe(
            f,
            p,
            Z,
            [
                (-0.01, 0.114),
                (0.035, 0.123),
                (0.049, 0.11),
                (0.147, 0.094),
                (0.158, 0.081),
                (0.16, 0.001),
            ],
            k.hair,
            56,
        )
        for s in [-1, 1]:
            f.panel(
                [
                    [
                        p
                        + V(
                            (
                                s * (0.094 + 0.225 * t),
                                0.01 + 0.099 * t,
                                0.012 + 0.067 * t * t + u * 0.017 * (0.38 + sin(t * 2.37)),
                            )
                        )
                        for u in [-1, 1]
                    ]
                    for t in seq(35)
                ],
                k.hair,
                False,
                s > 0,
            )
        k.sun("Head • Daystar", "head", p - 0.12 * Y + 0.029 * Z, -Y, 0.019)
    else:
        cloth = ivory if role == "Yao" else k.red
        for i in range(3):
            lathe(
                f,
                p + Z * (i * 0.027),
                Z + X * ((i - 1) * 0.146),
                [(-0.02, 0.104), (-0.008, 0.122), (0.018, 0.123), (0.046, 0.082)],
                cloth,
            )
        if role == "Lei":
            lathe(f, p, Z, [(-0.011, 0.117), (-0.007, 0.13), (0.042, 0.128), (0.045, 0.119)], k.gilt)
            for a in angles(14):
                f.stud(p + Z * 0.015 + 0.128 * (X * sin(a) + Y * cos(a)), 0.004, k.lacquer)
        if role == "Biao":
            lathe(
                f,
                p,
                Z,
                [(0.095, 0.042), (0.127, 0.033), (0.149, 0.056), (0.186, 0.04), (0.189, 0.005)],
                k.hair,
            )
            f.pipe([p + Z * 0.134 - X * 0.1, p + Z * 0.141 + X * 0.1], 0.005, k.gilt)
        if role == "Yao":
            lathe(f, p, Z, [(0.075, 0.11), (0.123, 0.10), (0.163, 0.057), (0.169, 0.001)], ivory)
            f.stud(p + 0.174 * Z, 0.014, jade)
    k.done(f, "Spangenhelm • Border crown", "head", 0.003)
    if role in ["Li", "Gong", "Yan", "Ping"]:
        f = Forge()
        for s in [-1, 1]:
            for j in range(12):
                f.pipe(
                    [
                        V(
                            (
                                s * (0.003 + t * (0.04 + 0.003 * sin(j))),
                                -0.003 - jaw + 0.018 * t * t + 0.001 * sin(13 * j),
                                1.601 - 0.017 * t**1.5 - 0.0009 * j,
                            )
                        )
                        for t in seq(15)
                    ],
                    0.0018,
                    k.hair,
                )
        k.done(f, "Head • Sable whiskers", "head")


def dress(role, rig):
    hard = role in ["Yan", "Ping"]
    civilian = role in ["Li", "Yao"]
    over = jade if role == "Li" else ivory if role == "Yao" else k.team

    def wrap(u, v, d=0):
        a = u * 2 * pi
        fold = 0.005 * sin(13 * a + 3 * v) + 0.003 * sin(8 * a - 4 * v)
        # Turn the top two inches inward behind the padded gorget.
        tuck = max(0.0, (v - 0.802) / 0.198) ** 1.85
        r = 0.163 - 0.048 * tuck + 0.043 * v + 0.026 * sin(v * pi) + fold + d
        return V(
            (
                r * sin(a),
                -0.021 - (0.126 - 0.042 * tuck + 0.025 * sin(v * pi) + fold + d) * cos(a),
                1.023 + 0.445 * v - 0.042 * tuck + 0.018 * v * abs(cos(a)),
            )
        )

    if hard:
        k.field("Chest | East scale", "spine_03", wrap, 27, 7, loop=True)
    else:
        f = Forge()
        f.panel([[wrap(i / 112, v) for i in range(112)] for v in seq(50)], k.team)
        k.done(f, "Chest | East scale", "spine_03", 0.003)
    f = Forge()
    for s in [1, -1]:
        band = [
            [
                wrap(
                    (s * (0.106 - 0.256 * t) + d) % 1,
                    0.991 - t * (0.85 if s > 0 else 0.36),
                    0.012 + 0.003 * s,
                )
                for d in seq(8, -0.019, 0.019)
            ]
            for t in seq(54)
        ]
        f.panel(band, k.hide if role == "Gong" else k.red if s > 0 else ivory, False, True)
        for i in [0, -1]:
            f.pipe([r[i] for r in band], 0.0031, k.gilt)
    k.done(f, "Chest | Bright binding", "spine_03", 0.002)
    f = Forge()
    profile = [
        (1.397, 0.177),
        (1.413, 0.216),
        (1.445, 0.234),
        (1.485, 0.165),
        (1.53, 0.113),
        (1.539, 0.09),
    ]
    rows = [
        [V((r * sin(a), -0.026 - r * 0.81 * cos(a), z - 0.023 * cos(a) ** 2)) for a in angles(76)]
        for z, r in profile
    ]
    f.panel(rows, over if civilian else k.red if hard else k.hide)
    for i in [1, 3, -1]:
        f.pipe(rows[i], 0.005, k.gilt, True)
    k.done(f, "Head | Envoy collar", "neck_01", 0.003)
    if hard:
        k.sun("Chest | Daystar", "spine_03", V((0, -0.195, 1.302)), -Y, 0.076)
    for s, side in [(1, "_l"), (-1, "_r")]:
        a, b, c = [rig.pose.bones[j + side].head for j in ["upperarm", "lowerarm", "hand"]]
        k.cover(
            "Arm • Silk sleeve",
            "upperarm" + side,
            a,
            b,
            [
                (-0.163, 0.019),
                (-0.099, 0.052),
                (0.16, 0.093),
                (0.31, 0.09),
                (0.45, 0.094),
                (0.485, 0.085),
                (0.56, 0.09),
                (0.605, 0.083),
                (0.7, 0.095),
                (0.79, 0.087),
                (0.86, 0.091),
                (0.9, 0.082),
                (0.97, 0.084),
                (1.08, 0.078),
                (1.156, 0.067),
                (1.2, 0.018),
            ],
            over,
        )
        k.cover(
            "Forearm | Bracer",
            "lowerarm" + side,
            b,
            c,
            [
                (-0.19, 0.022),
                (-0.103, 0.063),
                (0.143, 0.077),
                (0.347, 0.069),
                (0.54, 0.075 if civilian else 0.062),
                (0.821, 0.071 if civilian else 0.053),
                (0.919, 0.054),
                (0.999, 0.044),
                (1.031, 0.034),
            ],
            over if civilian else k.lacquer if hard else k.hide,
            True,
        )
        finery.shoulders(role, a, b, s, side, ivory)
        finery.knee(role, rig, side)
    d = greaves.Dyes(False)
    d.blue = k.team
    d.braid = k.gilt
    for s in [-1, 1]:
        greaves_boots.leg(d, rig, s, False)
    # The shared breeches end at .72 m. A short coat must tuck at least
    # a hand's width of wool underneath even at the peak of a stride.
    if role in ["Gong", "Biao", "Yan", "Lei"]:
        for o in bpy.context.scene.objects:
            if o.name.startswith("Lower | thigh"):
                for v in o.data.vertices:
                    w = max(0.0, min(1.0, (v.co.z - 0.635) / 0.085))
                    v.co.z += 0.188 * w
                    v.co.y += 0.018 * w
                    v.co.x *= 1 - 0.033 * w
    greaves.belt(d, False)
    if role in ["Gong", "Biao", "Yan", "Lei"]:
        for o in bpy.context.scene.objects:
            if "Garrison belt" in o.name:
                for v in o.data.vertices:
                    if v.co.z < 1.045:
                        v.co.z = 1.045 + (v.co.z - 1.045) * 0.314
    f = Forge()
    length = {
        "Li": 0.582,
        "Yao": 0.518,
        "Biao": 0.317,
        "Gong": 0.311,
        "Ping": 0.408,
        "Yan": 0.38,
        "Lei": 0.349,
    }[role]

    def hem(v, a):
        r = 0.173 + 0.091 * (1 - v) + 0.009 * sin(15 * a - 3 * v) * (1 - v) + 0.005 * sin(6 * a)
        return V(
            (
                r * sin(a),
                -0.026 - 0.752 * r * cos(a),
                1.087 - length * (1 - v) + 0.017 * sin(4 * a) * (1 - v),
            )
        )

    rows = [[hem(v, a) for a in angles(112)] for v in seq(45)]
    f.panel(rows, k.team if role != "Gong" else k.hide)
    for i in [0, 2, 4]:
        f.pipe(rows[i], 0.005, k.gilt if i in [0, 4] else k.red, True)
    for a in [0.43, 3.15]:
        f.pipe([hem(v, a) for v in seq(39)], 0.006, k.red if role != "Yao" else ivory)
    k.done(f, "Lower | pelvis | Frontier hem", "pelvis", 0.003)
    finery.tassets(role, hem)


def build(role, stage):
    global ivory, jade, straw
    body, rig, grip = fitting.prepare(out.parent / "Form2", "M")
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        ob = bpy.data.objects[name]
        ob.hide_render = True
        ob.hide_set(True)
    hands(body, rig, grip, role, stage)
    body.data.shape_keys.key_blocks["veteran"].value = {
        "Li": 0.53,
        "Yao": 0.7,
        "Yan": 0.39,
        "Lei": 0.55,
        "Biao": 0.09,
        "Gong": 0.96,
        "Ping": 0.46,
    }[role]
    before = set(bpy.data.objects)
    k.palette()
    ivory = paint("Moon silk", (0.71, 0.584, 0.425), 0, 0.738, 419)
    jade = paint("Glazed tag", (0.041, 0.215, 0.16), 0.32, 0.263)
    straw = paint("Rushes", (0.35, 0.191, 0.064), 0, 0.76, 537)
    crown(role)
    dress(role, rig)
    from devices import tools

    tools(role, ivory, jade)
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    from forge import configure

    configure(bpy.context.scene, role)

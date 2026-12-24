"""Fit guards, folk and physicians differently, right down to the knee rolls."""

from math import cos, pi, sin

import shuo_kit as k
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq


def knee(role, rig, side):
    # The javelin throw rotates the whole breech into the stride. Its
    # dart solver disables separate Warden knee channels.
    if role == "Biao":
        return
    hard = role in ["Yan", "Ping"]
    f = Forge()
    center = rig.pose.bones["calf" + side].head
    if hard:
        rows = [
            [
                center + V((sin(a) * r, -cos(a) * r * (1 + 0.065 * cos(a) ** 6), z + 0.016 * cos(a)))
                for a in angles(64)
            ]
            for z, r in [
                (-0.079, 0.069),
                (-0.068, 0.079),
                (-0.048, 0.082),
                (0.01, 0.089),
                (0.046, 0.083),
                (0.068, 0.078),
            ]
        ]
        f.panel(rows, k.lacquer)
        for i in (1, 4):
            f.pipe(rows[i], 0.004, k.gilt, True)
        for p in rows[3][::7]:
            f.stud(p, 0.004, k.gilt)
    else:
        # Taper the cuff beneath the tunic; do not draw a separate knee ball.
        lathe(
            f,
            center,
            0.09 * Y + Z,
            [(-0.061, 0.065), (-0.042, 0.073), (0.008, 0.077), (0.066, 0.074)],
            k.dark,
        )
        for s in [-1, 1]:
            f.pipe(
                [
                    center + V((0.078 * sin(a), -0.078 * cos(a), 0.035 * s * sin(a + 0.914)))
                    for a in angles(64)
                ],
                0.004,
                k.hide,
                True,
            )
    k.done(f, "Field • winged roll", "calf" + side)


def tassets(role, hem):
    if role in ["Ping", "Yan"]:
        for s in [-1, 1]:

            def patch(u, v, d, s=s):
                a = s * (0.139 + u * 1.884)
                w = 0.183 + 0.674 * v + 0.04 * abs(2 * u - 1) ** 2
                return hem(w, a) + (X * sin(a) - Y * cos(a)) * (0.012 + d)

            k.field("Lower | pelvis | Jade tiles", "pelvis", patch, 10, 4, s < 0)
    elif role in ["Li", "Yao"]:
        f = Forge()
        for side in [-1, 1]:
            for a in [0.075, 0.29]:
                f.pipe([hem(v, side * a) - Y * 0.006 for v in seq(46, 0.067, 0.86)], 0.004, k.gilt)
            for v in [0.13, 0.25, 0.37, 0.49, 0.61, 0.73]:
                f.pipe(
                    [
                        hem(v + 0.027 * sin(pi * u), side * (0.086 + 0.118 * u)) - Y * 0.006
                        for u in seq(24)
                    ],
                    0.003,
                    k.red,
                )
        k.done(f, "Lower | pelvis | Cloud border", "pelvis")
    elif role == "Gong":
        f = Forge()
        for u in [-0.37, 0.52]:
            line = [hem(v, u - 0.177 * v) + V((0.021 * u, -0.009, 0)) for v in seq(28, 0.053, 0.807)]
            f.pipe(line, 0.013, k.dark)
            for q in line[::8]:
                f.stud(q - Y * 0.013, 0.006, k.gilt)
        k.done(f, "Lower | pelvis | Apron tie", "pelvis")


def shoulders(role, a, b, s, side, ivory):
    hard = role in ["Yan", "Ping"]
    f = Forge()
    radius = 1.0 if hard else 0.94
    swing = Z.rotation_difference((a - b).normalized())

    def sleeve(r, z, u):
        return swing @ V((s * r * radius * sin(u) * 1.04, -r * radius * cos(u) * 1.04, z * 0.87))

    rows = [
        [a + sleeve(r, z, u) for u in seq(56, -0.628, 3.765)]
        for z, r in [
            (-0.123, 0.098),
            (-0.079, 0.123),
            (-0.048, 0.128),
            (0.024, 0.104),
            (0.06, 0.06),
            (0.07, 0.005),
        ]
    ]
    fabric = {"Li": k.team, "Yao": ivory, "Biao": k.hide, "Gong": k.dark, "Lei": k.hide}
    f.panel(rows, fabric.get(role, k.lacquer), False, s < 0)
    for i in [0, 1, 3] if hard else [0, 1]:
        f.pipe(rows[i], 0.004, k.gilt if i != 1 else k.red)
    if hard:
        for q in rows[2][::4]:
            f.stud(q, 0.004, k.gilt)
    k.done(f, "Upper arm | Scales", "upperarm" + side, 0.003)

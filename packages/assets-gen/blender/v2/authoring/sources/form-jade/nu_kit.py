"""Fuhu armour. Imperial issue boots, split robe and wrist splints; new officer's kit above."""

from math import cos, pi, sin

import bpy
import numpy as np
from gong_kit import sun
from lian_kit import dyes
from lian_kit import skirt as base_skirt
from lian_kit import sleeves as base_sleeves
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from regalia import Forge, X, Y, Z, angles, finish, lathe, paint, seq


def portrait(body):
    body.data.shape_keys.key_blocks["veteran"].value = 0.79
    key = body.shape_key_add(name="伏虎 • Ke / square jaw", from_mix=False)
    p = np.empty((len(key.data), 3), "f")
    key.data.foreach_get("co", p.ravel())
    x, y, z = p.T.copy()
    _, depth, eye = (p[6785] + p[13370]) / 2

    def at(cx, cz, w, h, d=0):
        return np.exp(
            -(
                ((abs(x) * 1000 - cx) / w) ** 2
                + ((1000 * (z - eye) - cz) / h) ** 2
                + ((1000 * (y - depth) - d) / 45) ** 2
            )
        )

    p[:, 0] += np.sign(x) * (
        0.005 * at(49, -20, 24, 18) + 0.009 * at(47, -68, 32, 26, 40) + 0.003 * at(10, -39, 12, 16)
    )
    p[:, 1] += (
        0.005 * at(0, -24, 16, 20)
        - 0.004 * at(46, -21, 20, 16)
        - 0.005 * at(14, -99, 27, 19)
        - 0.0016 * at(30, 13, 27, 8)
    )
    p[:, 2] += 0.0015 * at(45, 0, 10, 7) - 0.0012 * at(22, 9, 18, 5)
    key.data.foreach_set("co", p.ravel())
    key.value = 1
    for v in bpy.data.objects["Brow"].data.vertices:
        v.co.z += 0.009 * (abs(v.co.x) / 0.054 - 0.55)
    for i, m in enumerate(bpy.data.objects["Iris"].data.materials):
        if m.name.startswith("Iris / rays"):
            c = (0.022 + i * 0.003, 0.011 + i * 0.001, 0.006, 1)
            m.diffuse_color = c
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c


def groom(body):
    black = paint("Shan • sable", (0.011, 0.008, 0.009), 0, 0.53, 320, 0.25)
    silver = paint("Shan • ash", (0.071, 0.063, 0.055), 0, 0.57)
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    f = Forge()

    def strand(p, tip, r, tint, curve=0.008):
        f.panel(
            [
                [
                    p.lerp(tip, t)
                    - Y * (curve * sin(t * pi))
                    + (X * cos(a) - Y * sin(a)) * r * (1 - t**1.8)
                    for a in angles(12)
                ]
                for t in seq(16, 0, 0.998)
            ],
            tint,
        )

    for s in (1, -1):
        for pick in ("lip", "chin", "temple"):
            for k, t in enumerate(seq(49)):
                if pick == "lip":
                    x, z, dx, dz = (
                        0.003 + 0.03 * t,
                        1.599 - 0.008 * t * t,
                        0.024,
                        0.012 + 0.023 * t,
                    )
                elif pick == "chin":
                    x, z, dx, dz = (
                        0.02 * t,
                        1.559 - 0.009 * t,
                        -0.013 * t,
                        0.058 - 0.013 * t,
                    )
                else:
                    x, z, dx, dz = 0.063 + 0.011 * t, 1.714, 0.003, 0.092 - 0.014 * t
                q, _, _, _ = tree.ray_cast(V((s * x, -0.29, z)), Y, 0.205)
                if q is None:
                    continue
                p = q + Y * 0.002
                tip = p + V((s * dx, -0.006 if pick == "chin" else 0.002, -dz - 0.003 * sin(k)))
                strand(p, tip, 0.0034, black if k % 13 else silver)
    f.finish("Head • silk hairs")
    # Continuous masses remain after strand transfer.
    for side in (-1, 1):
        f = Forge()

        def tuft(t, a, side=side):
            p = V(
                (
                    side * (0.002 + 0.049 * t),
                    -0.186 + 0.02 * t * t,
                    1.593 - 0.031 * t * t,
                )
            )
            return p + (Z * cos(a) + Y * sin(a)) * (0.006 + 0.006 * sin(t * pi)) * (1 - t**6)

        f.panel(
            [[tuft(t, a) for a in angles(24)] for t in seq(32, 0, 0.999)],
            black,
            True,
            side > 0,
        )
        f.finish("Head • whisker")
    f = Forge()
    f.panel(
        [
            [
                V((0, -0.17 - 0.018 * t, 1.556 - 0.071 * t))
                + (0.027 * X * cos(a) - 0.019 * Y * sin(a)) * (1 - t * t)
                for a in angles(34)
            ]
            for t in seq(28, 0, 0.998)
        ],
        black,
    )
    f.finish("Head • chin tuft")


def mirror(f, p, n, r):
    ink, gold, red, _, _ = dyes()
    lathe(
        f,
        p,
        n,
        [
            (r * h, r * b)
            for h, b in [
                (-0.17, 0.12),
                (-0.15, 1),
                (0.08, 1),
                (0.12, 0.94),
                (0.12, 0.01),
            ]
        ],
        gold,
    )
    lathe(
        f,
        p,
        n,
        [(r * h, r * b) for h, b in [(0.11, 0.89), (0.16, 0.88), (0.18, 0.79), (0.18, 0.01)]],
        ink,
    )
    lathe(
        f,
        p,
        n,
        [(r * h, r * b) for h, b in [(0.16, 0.74), (0.20, 0.68), (0.20, 0.01)]],
        red,
    )
    sun(f, p + n * (r * 0.21), n, r * 0.67)
    u = Z.cross(n).normalized()
    v = n.cross(u)
    for a in angles(16):
        f.stud(p + r * (0.17 * n + 0.83 * (u * cos(a) + v * sin(a))), 0.041 * r, gold)


def helm():
    ink, gold, red, team, hide = dyes()
    f = Forge()

    def point(a, t, r=0):
        fl = 1 - t
        w = fl**0.69 + 0.11 * sin(t * pi) + 0.008 * cos(a * 8)
        return V(
            (
                (0.116 * w + r) * sin(a),
                -0.064 - (0.152 * w + r) * cos(a),
                1.669 + 0.207 * t + 0.052 * fl * cos(a) - 0.007 * fl * cos(2 * a),
            )
        )

    f.panel([[point(a, t) for a in angles(120)] for t in seq(48, 0, 0.999)], ink)
    for a in angles(8):
        f.pipe([point(a, t, 0.002) for t in seq(38, 0, 0.974)], 0.003, gold)
    f.finish("Head • iron peak", 0.005)
    f = Forge()
    rows = [[point(a, t, 0.006) for a in angles(112)] for t in seq(12, 0.01, 0.216)]
    f.panel(rows, team)
    for row in [rows[0], rows[-1]]:
        f.pipe(row, 0.005, gold, True)
    for a in angles(24):
        f.stud(point(a, 0.104, 0.008), 0.005, gold)
    mirror(f, point(0, 0.16, 0.015), -Y, 0.039)
    f.finish("Head • temple band", 0.004)
    f = Forge()
    for j in range(4):

        def curtain(u, t, j=j):
            h = 0.04 * j + 0.044 * t
            a = 0.693 + 0.072 * h + u * (2 * pi - 1.386 - 0.144 * h)
            d = 0.016 * h + 0.01 * (1 - t) + 0.005 * cos(26 * a)
            return V(
                (
                    (0.109 + d) * sin(a),
                    -0.051 - (0.136 + d) * cos(a),
                    1.678 + 0.037 * cos(a) - h - 0.024 * sin(a) ** 2 * h / 0.16,
                )
            )

        rows = [[curtain(u, t) for u in seq(152)] for t in seq(11, 1, 0)]
        f.panel(rows, ink, False)
        f.pipe(rows[0], 0.0038, red)
        for i in (0, -1):
            f.pipe([r[i] for r in rows], 0.004, gold)
        for p in rows[4][4::8]:
            f.stud(p, 0.004, gold)
    f.finish("Head • long cheek", 0.004)
    f = Forge()
    foot = V((0, -0.064, 1.851))
    lathe(
        f,
        foot,
        Z,
        [
            (0, 0.032),
            (0.011, 0.034),
            (0.019, 0.021),
            (0.048, 0.022),
            (0.059, 0.032),
            (0.062, 0.001),
        ],
        gold,
    )
    lathe(f, foot, Z, [(0.023, 0.022), (0.036, 0.026), (0.044, 0.023)], red)
    f.finish("Head • plume socket")
    f = Forge()
    # Thick forward-breaking lock, separated, tapering fibres at the crest.
    for i in range(32):
        ph = i * 2.39996

        def crest(t, a, i=i, ph=ph):
            u = t * (1 - 0.011 * i)
            w = (0.014 + 0.038 * sin(t * pi) ** 0.76) * (1 - t**4)
            r = w * (0.155 if i else 1)
            spread = (0.965 * w + 0.011 * t**2) if i else 0
            c = V(
                (
                    0.061 * u * u,
                    -0.064 - 0.074 * sin(u * pi) + 0.282 * u**2.7,
                    1.898 + 0.168 * sin(u * 2.32),
                )
            )
            angle = 2.24 * u - 0.36
            d = Y * cos(angle) - Z * sin(angle)
            return c + (X * cos(ph) + d * sin(ph)) * spread + (X * cos(a) + d * sin(a)) * r

        f.panel([[crest(t, a) for a in angles(11)] for t in seq(54, 0, 0.998)], red)
    f.finish("Head • tiger tail")


def coat():
    ink, gold, red, team, hide = dyes()

    def shell(a, t, d=0):
        w = 0.177 + 0.045 * sin(t * 1.85) ** 2 - 0.069 * max(0, (t - 0.82) / 0.18) ** 2
        h = 0.119 + 0.047 * sin(2.5 * t) ** 2 - 0.019 * t**7
        return V(((w + d) * sin(a), -0.042 + 0.012 * t - (h + d) * cos(a), 1.049 + 0.451 * t))

    f = Forge()
    f.panel([[shell(a, t) for a in angles(105)] for t in seq(48)], team)
    f.finish("Chest | jerkin")
    for j in range(7):
        f = Forge()

        def lamella(a, u, j=j):
            h = 0.054 + 0.123 * j + 0.147 * u - 0.021 * cos(2 * a) - 0.018 * cos(a * 15) * (1 - u)
            return shell(a, h, 0.009 + 0.011 * (1 - u) + 0.004 * cos(30 * a))

        rows = [[lamella(a, u) for a in angles(240)] for u in seq(12)]
        f.panel(rows, ink)
        f.pipe(rows[0], 0.0036, red, True)
        for a in angles(30):
            f.stud(lamella(a, 0.34), 0.0048, gold)
            for s in (-1, 1):
                f.pipe(
                    [lamella(a + pi / 30 + s * v * 0.051, v) for v in seq(4, 0.24, 0.79)],
                    0.002,
                    hide,
                )
        f.finish("Chest | fish lamella", 0.003)
    f = Forge()
    for j in range(3):

        def collar(a, t, j=j):
            r = 0.156 - 0.017 * j + 0.012 * cos(t) + 0.008 * sin(4 * a + j)
            return V(
                (
                    r * sin(a),
                    -0.051 - r * cos(a),
                    1.452
                    + 0.031 * j
                    + 0.024 * sin(t)
                    - 0.069 * cos(a) ** 3
                    - 0.028 * cos(a + 1.14),
                )
            )

        rows = [[collar(a, t) for a in angles(112)] for t in seq(32, -2.712, 2.68)]
        f.panel(rows, team)
        f.pipe(rows[4], 0.0036, red, True)
    lathe(
        f,
        V((0, -0.06, 1.497)),
        Z,
        [(-0.056, 0.099), (0.021, 0.104), (0.048, 0.079), (0.061, 0.051)],
        team,
    )
    f.finish("Head | sea collar")
    for s in (-1, 1):
        f = Forge()
        n = V((s * 0.361, -1, 0.012)).normalized()
        mirror(f, shell(0.389 * s, 0.678, 0.026), n, 0.078)
        f.finish("Chest | tiger heart")
    # Hard quiver mounted diagonally between the shoulders.
    f = Forge()
    axis = V((0.51, 0, 1)).normalized()
    base = V((-0.149, 0.156, 1.04))
    across = Y.cross(axis)
    lathe(
        f,
        base,
        axis,
        [
            (-0.001, 0.002),
            (0, 0.057),
            (0.022, 0.061),
            (0.411, 0.079),
            (0.421, 0.078),
            (0.422, 0.002),
        ],
        hide,
    )
    for t, r in [(0.013, 0.061), (0.076, 0.065), (0.339, 0.078), (0.412, 0.08)]:
        lathe(
            f,
            base + axis * t,
            axis,
            [(-0.011, r), (-0.007, r + 0.003), (0.008, r + 0.003), (0.012, r)],
            gold,
        )
    mirror(f, base + axis * 0.235 + Y * 0.069, Y, 0.059)
    f.finish("Chest | case")
    for i, u in enumerate(seq(4, -1, 1)):
        f = Forge()
        start = base + axis * 0.385 + across * (u * 0.054) + Y * (0.017 * (-1) ** i)
        v = (axis + across * (u * 0.138)).normalized()
        end = start + v * (0.229 + 0.019 * (-1) ** i)
        lathe(f, end, v, [(-0.23, 0.007), (0, 0.007), (0.003, 0.001)], gold, 12)
        for sign in (-1, 1):
            f.panel(
                [
                    [end - v * t + across * h * sign for t in [a, b]]
                    for a, b, h in [(0.021, 0.124, 0.006), (0.009, 0.116, 0.024)]
                ],
                red if i % 2 else team,
                False,
            )
        f.finish("Chest | fletch", 0.001)


def sleeves(rig):
    base_sleeves(rig)
    ink, gold, red, _, _ = dyes()
    for s, side in [(1, "_l"), (-1, "_r")]:
        a = rig.pose.bones["upperarm" + side].head.copy()

        def wing(a=a, s=s):
            f = Forge()

            def flare(u, t):
                r = 0.121 + 0.027 * t
                return a + V(
                    (
                        s * (r * cos(u) + 0.008 * t),
                        r * sin(u),
                        0.003 + 0.08 * t - 0.047 * t * sin(u) ** 2 + 0.012 * sin(u) ** 2,
                    )
                )

            rows = [[flare(u, t) for u in seq(58, -1.58, 1.58)] for t in seq(23)]
            f.panel(rows, ink, False, s < 0)
            f.pipe(rows[-1], 0.0047, gold)
            f.pipe(rows[1], 0.005, red)
            for p in rows[9][2::6]:
                f.stud(p, 0.005, gold)
            n = V((s * 0.69, -0.724, 0.04)).normalized()
            mirror(f, flare(-0.81, 0.41) + 0.004 * n, n, 0.05)
            f.finish("Upper arm | wing", 0.005)

        finish("upperarm" + side, wing)


def skirt(rig):
    base_skirt(rig)
    _, gold, red, _, _ = dyes()
    for s, side in [(1, "_l"), (-1, "_r")]:
        bone = rig.pose.bones["calf" + side]
        f = Forge()
        for sense in (-1, 1):

            def tape(t, h, sense=sense, bone=bone):
                z = 0.209 + t * 0.139 + h
                center = bone.tail.lerp(bone.head, (z - bone.tail.z) / (bone.head.z - bone.tail.z))
                r = 0.054 + 0.02 * t + 0.005 * sin(t * pi)
                u = sense * 2 * pi * (t - 0.25)
                return center + V((r * sin(u), 0.006 - (r + 0.004) * cos(u), 0))

            rows = [[tape(t, h) for t in seq(90)] for h in [-0.009, 0, 0.009]]
            f.panel(rows, red, False, sense < 0)
            f.pipe(rows[0], 0.0018, gold)
        f.finish("Lower | calf" + side + " | braided", 0.003)

"""Shuo • dome, laced cheek lames, tassets, sleeves, boots and ash spear.
World space, +Z up; the outside of each lamellar field is its (u,v) cross."""

from math import cos, exp, pi, sin, tau

import bpy
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def palette():
    global lacquer, slate, red, vermilion, team, gilt, iron, hide, dark, hair
    lacquer = paint("Shuo · black lacquer", (0.033, 0.057, 0.076), 0.44, 0.37)
    slate = paint("Shuo · blued scales", (0.069, 0.103, 0.128), 0.46, 0.42)
    red = paint("Shuo · lip", (0.50, 0.043, 0.012), 0.09, 0.5)
    vermilion = paint("Shuo · tassel", (0.68, 0.055, 0.016), 0, 0.61, 530)
    team = paint("Shuo · Field blue", (0.032, 0.142, 0.30), 0, 0.69, 420)
    gilt = paint("Shuo · bronze", (0.64, 0.355, 0.101), 0.57, 0.49)
    iron = paint("Shuo · edge", (0.55, 0.611, 0.66), 0.75, 0.32)
    hide = paint("Shuo · hide", (0.119, 0.035, 0.011), 0, 0.58)
    dark = paint("Shuo · oiled cord", (0.04, 0.018, 0.013), 0, 0.69)
    hair = paint("Shuo · sable", (0.017, 0.008, 0.006), 0, 0.79)


def done(f, name, bone="spine_03", thick=0):
    ob = f.finish(name, thick)
    ob["joint"] = bone
    return ob


def model(body):
    """New shape key: square jaw, cheek planes, lower brow & flattened bridge."""
    body.data.shape_keys.key_blocks["veteran"].value = 0.42
    key = body.shape_key_add(name="朔骑 · 颧骨与下颌", from_mix=False)
    for m in list(body.modifiers)[1:]:
        m.show_viewport = False
    bpy.context.view_layer.update()
    posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    for i, v in enumerate(posed.data.vertices):
        x, y, z = posed.matrix_world @ v.co
        if z < 2.315 or y > -0.028:
            continue

        def point(h, w, j, b, x=x, z=z):
            return exp(-(((z - h) / w) ** 2) - ((abs(x) - j) / b) ** 2)

        d = 0.005 * point(2.408, 0.032, 0.055, 0.035) + 0.008 * point(2.365, 0.04, 0.048, 0.031)
        key.data[i].co += V(
            (
                d if x > 0 else -d,
                0.006 * point(2.428, 0.034, 0, 0.014) - 0.003 * point(2.41, 0.018, 0.043, 0.018),
                -0.002 * point(2.47, 0.018, 0.021, 0.018),
            )
        )
    for m in list(body.modifiers)[1:]:
        m.show_viewport = True
    key.value = 1
    bpy.context.view_layer.update()


def field(name, bone, at, cols, tiers, rev=False, loop=False):
    # The continuous backing carries the silhouette after relief transfer.
    f = Forge()

    def row(v, d=0):
        return [at(k / 96, v, d) for k in range(96 if loop else 97)]

    f.panel([row(v) for v in seq(36)], lacquer, loop, rev)
    for j in range(tiers):
        for i in range(cols):

            def scale(u, v, d=0, i=i, j=j):
                return at(
                    (i + 0.5 + 0.477 * u) / cols,
                    (j + 0.024 + 0.96 * v + 0.13 * u * u * (1 - v)) / tiers,
                    0.007 - 0.0028 * u * u - 0.002 * v + d,
                )

            f.panel(
                [[scale(u, v) for u in seq(8, -1, 1)] for v in (0, 0.08, 0.28, 0.78, 0.96, 1)],
                slate if (i + j) % 3 else lacquer,
                False,
                rev,
            )
            f.stud(scale(0, 0.74), 0.0044, gilt)
            for s in [-1, 1]:
                f.pipe([scale(0.68 * s, 0.22), scale(0.38 * s, 0.38)], 0.0021, red, n=5)
    for v, d, r, mat in [
        (0, 0.004, 0.009, red),
        (0.029, 0.008, 0.0026, gilt),
        (1, 0.004, 0.006, gilt),
    ]:
        f.pipe(row(v, d), r, mat, loop)
    if not loop:
        for u in (0, 1):
            f.pipe([at(u, v, 0.004) for v in seq(36)], 0.007, red)
    return done(f, name, bone, 0.0015)


def sun(name, bone, center, normal, radius):
    f = Forge()
    normal = normal.normalized()
    x = Z.cross(normal).normalized()
    z = normal.cross(x)

    def p(a, r, d):
        return center + radius * (d * normal + r * (x * cos(a) + z * sin(a)))

    lathe(
        f,
        center,
        normal,
        [
            (d * radius, r * radius)
            for d, r in [(-0.32, 0.13), (-0.19, 1), (0.01, 0.98), (0.028, 0.89), (0.035, 0.01)]
        ],
        dark,
    )
    f.pipe([p(a, 0.96, 0) for a in angles(64)], 0.057 * radius, gilt, True)
    ring = [0.86 if i % 4 == 0 else 0.65 if i % 2 == 0 else 0.31 for i in range(16)]
    f.panel(
        [
            [p(a, r * k, d) for a, r in zip(angles(16), ring)]
            for k, d in [(1, 0.037), (0.92, 0.081), (0.26, 0.158), (0.012, 0.16)]
        ],
        gilt,
    )
    f.stud(p(0, 0, 0.154), radius * 0.135, red)
    done(f, name, bone)


def helm():
    f = Forge()

    def cap(a, v):
        r = cos(v * 1.52) * (0.107 - 0.008 * v + 0.0025 * cos(8 * a))
        return V(
            (
                r * sin(a),
                -0.004 - 1.19 * r * cos(a),
                2.486 + 0.133 * sin(v * 1.55) - 0.019 * (1 - v) * sin(a) ** 2,
            )
        )

    rows = [[cap(a, v) for a in angles(96)] for v in seq(36)]
    f.panel(rows, lacquer)
    f.pipe(rows[0], 0.007, gilt, True)
    f.pipe(rows[3], 0.003, red, True)
    for a in angles(8):
        f.pipe([cap(a, v) for v in seq(26, 0.085, 0.97)], 0.0028, gilt)
        f.stud(cap(a, 0.064), 0.005, gilt)
    brim = [
        [
            cap(a, 0.018) + V((sin(a) * 0.012, -0.049 * cos(a), 0.014 * cos(a) ** 4 - 0.006)) * v
            for a in seq(64, -1.65, 1.65)
        ]
        for v in seq(8)
    ]
    f.panel(brim, slate, False, True)
    f.pipe(brim[-1], 0.004, gilt)
    lathe(
        f,
        2.607 * Z,
        Z,
        [(0, 0.05), (0.018, 0.049), (0.027, 0.033), (0.055, 0.023), (0.065, 0.026)],
        gilt,
    )
    done(f, "Armet • Cloud brow", "head", 0.003)
    sun("Armet • Daystar", "head", V((0, -0.126, 2.54)), -Y, 0.034)

    def cheek(u, v, d):
        a = 0.674 + u * (tau - 1.348)
        r = 0.135 - 0.032 * v + 0.009 * cos(2 * a) * (1 - v) + d
        return V(
            (r * sin(a), 0.006 - 1.25 * r * cos(a), 2.299 + 0.202 * v + 0.032 * cos(a) * (1 - v))
        )

    field("Armet • Cheek lames", "head", cheek, 14, 4)
    f = Forge()
    for s in [-1, 1]:
        for j in range(11):
            f.pipe(
                [
                    V(
                        (
                            s
                            * (0.002 + (0.037 + 0.005 * sin(j * 13.4) + 0.004 * cos(j * 7.5)) * t),
                            -0.133 + 0.021 * t**1.6 + 0.00029 * j - 0.001 * sin(2.45 * j + t),
                            2.395 - (0.015 + 0.006 * sin(3 * j)) * t**1.7 - 0.001 * j,
                        )
                    )
                    for t in seq(20)
                ],
                0.0015,
                hair,
                n=6,
            )
    for j in range(15):
        f.pipe(
            [
                V(
                    (
                        (j - 7) * 0.0024 * (1 - 0.67 * t) + 0.001 * sin(j + 4 * t),
                        -0.127 - 0.014 * sin(t * pi * 0.73) + 0.0018 * cos(6 * t + j),
                        2.35 - 0.065 * t + 0.012 * cos(3 * j) * t + 0.003 * sin(j),
                    )
                )
                for t in seq(12)
            ],
            0.0023,
            hair,
            n=5,
        )
    done(f, "Armet • Sable whiskers", "head")
    f = Forge()
    for j in range(19):
        a = tau * j / 19

        def tuft(t, j=j, a=a):
            r = (0.015 + 0.039 * sin(t * pi) ** 0.7) * (0.14 if not j else 1)
            return V(
                (
                    r * cos(a) + 0.018 * sin(4 * t),
                    0.339 * t**1.4 - 0.019 * sin(pi * t),
                    2.65 + 0.132 * sin(pi * t**0.72) - 0.145 * t * t + r * sin(a),
                )
            )

        rows = []
        for t in seq(35):
            direction = (tuft(min(1, t + 0.005)) - tuft(max(0, t - 0.005))).normalized()
            across = direction.cross(X).normalized()
            radius = 0.006 + 0.015 * sin(pi * t) ** 0.58
            rows.append([tuft(t) + radius * (X * cos(b) + across * sin(b)) for b in angles(10)])
        f.panel(rows, vermilion if j % 4 else red)
    done(f, "Panache • Vermilion cascade", "head")


def torso():
    def ribs(u, v, d):
        a = tau * u
        b = sin(pi * v)
        return V(
            (
                (0.171 + 0.029 * v + 0.035 * b + d) * sin(a),
                0.019 - (0.151 - 0.026 * v + 0.039 * b + d) * cos(a),
                1.735 + 0.527 * v + 0.016 * cos(a * 2) * v,
            )
        )

    field("Chest | Lamellar", "spine_03", ribs, 26, 9, loop=True)
    sun("Chest | Sun mirror", "spine_03", V((0, -0.174, 2.086)), -Y, 0.103)
    sun("Chest | Rear mirror", "spine_03", V((0, 0.21, 2.086)), Y, 0.092)
    for name, h, mat, profile in [
        (
            "Chest | Cross collar",
            2.211,
            red,
            [(0, 0.215), (0.057, 0.194), (0.083, 0.139), (0.119, 0.112)],
        ),
        ("Lower | Girdle", 1.755, hide, [(0, 0.2), (0.019, 0.21), (0.078, 0.208), (0.102, 0.197)]),
    ]:
        f = Forge()
        rows = [
            [
                V((r * sin(a), 0.018 - r * 0.89 * cos(a), h + t + 0.004 * sin(3 * a + t * 15)))
                for a in angles(72)
            ]
            for t, r in profile
        ]
        f.panel(rows, mat)
        for j in [0, -1]:
            f.pipe(rows[j], 0.006, gilt, True)
        if mat == hide:
            for p in rows[2][::3]:
                f.stud(p, 0.006, gilt)
        else:
            f.pipe(rows[1], 0.005, hide, True)
            f.pipe(rows[2], 0.003, gilt, True)
        done(f, name)
    sun("Lower | Clasp", "pelvis", V((0, -0.178, 1.801)), -Y, 0.055)
    for s in [-1, 1]:

        def skirt(u, v, d, s=s):
            a = 0.061 + u * 3.028
            r = sin((1 - v) * pi * 0.5)
            w = 0.185 + (0.361 - 0.052 * u) * r + 0.032 * cos(a) * r + d
            return V(
                (
                    s * w * sin(a),
                    0.012 - (0.163 + 0.192 * r + d) * cos(a) - 0.133 * sin(a) ** 2 * r,
                    1.382 + 0.384 * v + 0.131 * (1 - v) * cos(a) ** 2,
                )
            )

        field("Skirts • Apron", "pelvis", skirt, 17, 5, s < 0)


def cover(name, bone, p, q, profile, mat, corded=False):
    f = Forge()
    axis = (q - p).normalized()
    x = axis.orthogonal().normalized()
    y = axis.cross(x)
    rows = [
        [
            p.lerp(q, v) + (x * cos(a) + y * sin(a)) * r * (1 + 0.026 * sin(9 * a + 7 * v))
            for a in angles(56)
        ]
        for v, r in profile
    ]
    f.panel(rows, mat)
    if corded:
        for j in [2, 4, -3]:
            f.pipe(rows[j], 0.006, gilt if j != 4 else red, True)
        for j in range(0, 56, 4):
            f.pipe([r[j] for r in rows[2:-2]], 0.003, slate)
            f.stud(rows[3][j], 0.004, gilt)
    done(f, name, bone)


def limb(rig, s, suffix):
    def joint(b):
        return rig.matrix_world @ rig.pose.bones[b + suffix].head

    a, b, c = [joint(k) for k in ("upperarm", "lowerarm", "hand")]
    cover(
        "Arm • Brocade",
        "upperarm" + suffix,
        a,
        b,
        [
            (-0.27, 0.004),
            (-0.16, 0.079),
            (0.19, 0.094),
            (0.67, 0.093),
            (0.91, 0.081),
            (1.17, 0.073),
            (1.26, 0.02),
        ],
        team,
    )

    def wing(u, v, d):
        t = -0.92 + u * (pi + 1.84)
        r = 0.128 + 0.025 * sin(pi * v) - 0.112 * v**3 + d
        return a.lerp(b, 0.71 - 0.98 * v) + V(
            (s * r * sin(t), -1.07 * r * cos(t), 0.026 * sin(t) * (1 - v) + 0.045 * v)
        )

    field("Upper arm | Wing", "upperarm" + suffix, wing, 14, 4, s < 0)
    cover(
        "Forearm | Splint",
        "lowerarm" + suffix,
        b,
        c,
        [
            (-0.19, 0.012),
            (-0.12, 0.061),
            (0.09, 0.077),
            (0.24, 0.076),
            (0.41, 0.071),
            (0.61, 0.065),
            (0.86, 0.058),
            (0.95, 0.052),
            (1.04, 0.034),
        ],
        lacquer,
        True,
    )
    hip, knee, foot = [joint(k) for k in ("thigh", "calf", "foot")]
    cover(
        "Cuisse • Trousers",
        "thigh" + suffix,
        hip,
        knee,
        [(-0.18, 0.064), (0.12, 0.108), (0.54, 0.115), (0.84, 0.099), (1.11, 0.091), (1.25, 0.02)],
        dark,
    )
    cover(
        "Greave • Bound gaiter",
        "calf" + suffix,
        foot,
        knee,
        [
            (-0.09, 0.038),
            (0, 0.066),
            (0.105, 0.063),
            (0.24, 0.061),
            (0.40, 0.072),
            (0.62, 0.082),
            (0.87, 0.086),
            (0.98, 0.081),
            (1.12, 0.04),
        ],
        lacquer,
        True,
    )
    f = Forge()
    rows = [
        [
            foot + V((s * 0.011 + r * sin(a), y - d * cos(a), z + 0.032 * max(0, cos(a)) ** 12))
            for a in angles(64)
        ]
        for z, r, d, y in [
            (-0.104, 0.071, 0.146, -0.079),
            (-0.094, 0.076, 0.155, -0.078),
            (-0.071, 0.074, 0.156, -0.078),
            (-0.034, 0.072, 0.145, -0.073),
            (0.002, 0.063, 0.118, -0.049),
            (0.051, 0.055, 0.066, -0.009),
        ]
    ]
    f.panel(rows, hide)
    for j in [1, 4]:
        f.pipe(rows[j], 0.005, gilt if j == 4 else dark, True)
    f.panel(
        [[(p.lerp(foot + V((0, -0.08, -0.104)), t)) for p in rows[0]] for t in (0, 0.999)],
        dark,
        True,
        True,
    )
    done(f, "Sabatons • Turned boot", "foot" + suffix)
    return foot


def rider(rig):
    from shuo_spear import spear

    helm()
    torso()
    spear()
    return [limb(rig, s, k) for s, k in [(1, "_l"), (-1, "_r")]]

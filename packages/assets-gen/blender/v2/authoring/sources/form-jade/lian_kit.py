"""Cloud and Thunder. Tailored to Form II; positions in Blender metres."""

from math import cos, pi, sin, tau

import greaves_boots
import numpy as np
import sentinel_arm as arm
from greaves_craft import Dyes
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, finish, lathe, paint, seq


def dyes():
    return (
        paint("Ink lacquer", (0.039, 0.055, 0.08), 0.48, 0.32, 282, 0.22),
        paint("Sun pins", (0.65, 0.351, 0.103), 0.55, 0.43, 357, 0.18),
        paint("Cinnabar cords", (0.42, 0.035, 0.015), 0.1, 0.51, 380, 0.29),
        paint("Field blue", (0.023, 0.116, 0.202), 0, 0.68, 646, 0.32),
        paint("Charred hide", (0.048, 0.022, 0.015), 0, 0.57, 232, 0.31),
    )


def model_face(body):
    # Preserve orbital geometry, carve the individual canthus folds, zygoma,
    # nose bridge and wide mandible into the rig with a distinct editable key.
    key = body.shape_key_add(name="Lian • Yun", from_mix=False)
    data = np.empty((len(key.data), 3), "f")
    key.data.foreach_get("co", data.ravel())
    x, y, z = data.T.copy()
    _, depth, eye = (data[6785] + data[13370]) / 2

    def carve(cx, cz, rx, rz, dx, dy, dz=0, cy=depth):
        mask = np.exp(
            -(
                ((abs(x) * 1000 - cx) / rx) ** 2
                + (((z - eye) * 1000 - cz) / rz) ** 2
                + ((y - cy) / 0.045) ** 2
            )
        )
        data[:] += (
            0.001 * mask[:, None] * np.column_stack((dx * np.sign(x), dy + 0 * x, dz + 0 * x))
        )

    carve(48, -19, 25, 17, 4, -4, 1)
    carve(36, -42, 26, 24, 5, -2)
    carve(0, -29, 15, 22, 1.5, 6, 1)
    carve(7, 4, 11, 15, -0.3, 1, -1)
    carve(24, 14, 20, 7, 0, 1.6)
    carve(55, -66, 25, 28, 4, -1, -1, depth + 0.052)
    key.data.foreach_set("co", data.ravel())
    key.value = 1


def sun(f, p, normal, radius):
    ink, gold, red, _, _ = dyes()
    lathe(
        f,
        p,
        normal,
        [
            (radius * d, radius * r)
            for d, r in [(-0.18, 0.01), (-0.11, 1), (0.03, 1), (0.10, 0.88), (0.11, 0.01)]
        ],
        gold,
        4,
    )
    lathe(
        f,
        p,
        normal,
        [
            (0.1 * radius, 0.60 * radius),
            (0.18 * radius, 0.53 * radius),
            (0.2 * radius, 0.01 * radius),
        ],
        red,
    )
    lathe(
        f,
        p,
        normal,
        [
            (0.18 * radius, 0.25 * radius),
            (0.23 * radius, 0.20 * radius),
            (0.25 * radius, 0.01 * radius),
        ],
        gold,
    )


def helm():
    ink, gold, red, team, hide = dyes()

    def dome(a, t, d=0):
        w = cos(pi * 0.5 * t)
        return V(
            (
                (0.112 * w + d) * sin(a),
                -0.071 - (0.139 * w + d) * cos(a),
                1.684 + 0.151 * sin(t * pi * 0.5) + 0.047 * w * cos(a),
            )
        )

    f = Forge()
    f.panel([[dome(a, t) for a in angles(108)] for t in seq(44, 0, 0.9999)], ink)
    for a in angles(8):
        f.pipe([dome(a, t, 0.001) for t in seq(28, 0, 0.99)], 0.0027, gold)
    f.finish("Head • mountain dome", 0.004)
    f = Forge()

    # A doubled return at the brim keeps its underside readable in the field mesh.
    def lip(a, t, z=0):
        return dome(
            a, 0.014, t * (0.09 + 0.016 * sin(a) ** 2 - 0.06 * max(0, cos(a + 0.36)) ** 3)
        ) - Z * (0.035 * t**0.67 - 0.012 * t**3 + z)

    rows = [[lip(a, t) for a in angles(124)] for t in seq(20, 1, 0)]
    f.panel(rows, ink)
    f.panel([[lip(a, t, 0.006) for a in angles(124)] for t in seq(20)], red)
    f.pipe(rows[0], 0.0053, gold, True)
    for a in angles(24):
        f.stud(lip(a, 0.21), 0.0046, gold)
    f.finish("Head • flying brim")
    f = Forge()
    f.panel([[dome(a, t, 0.003) for a in angles(108)] for t in seq(8, 0.01, 0.143)], team)
    for t in [0.012, 0.136]:
        f.pipe([dome(a, t, 0.004) for a in angles(100)], 0.003, gold, True)
    sun(f, dome(0, 0.105, 0.01), -Y, 0.033)
    f.finish("Head • sun diadem")
    f = Forge()
    for j in range(3):

        def point(u, t, j=j):
            a = 0.816 + 0.061 * j + u * (tau - 1.632 - 0.122 * j)
            h = 0.048 * j + 0.051 * t
            d = 0.017 - 0.005 * t + 0.003 * cos(24 * a) + 0.052 * h
            return V(
                ((0.095 + d) * sin(a), -0.067 - (0.132 + d) * cos(a), 1.695 + 0.021 * cos(a) - h)
            )

        rows = [[point(u, t) for u in seq(126)] for t in seq(7, 1, 0)]
        f.panel(rows, ink, False)
        f.pipe(rows[0], 0.0033, red)
        for i in (0, -1):
            f.pipe([r[i] for r in rows], 0.0033, gold)
        for u in seq(16, 0.02, 0.98):
            f.stud(point(u, 0.66), 0.004, gold)
    f.finish("Head • nape curtain", 0.004)
    f = Forge()
    p = V((0, -0.071, 1.828))
    lathe(
        f,
        p,
        Z,
        [(-0.003, 0.039), (0.008, 0.039), (0.02, 0.025), (0.051, 0.021), (0.052, 0.008)],
        gold,
    )
    lathe(f, p, Z, [(0.023, 0.024), (0.028, 0.025), (0.031, 0.024)], red)
    f.finish("Head • plume socket")
    # Swept silk bundle around a continuous spine, with tapered loose ends.
    f = Forge()
    for i in range(13):
        ph = i * 2.4

        def plume(t, a, i=i, ph=ph):
            s = t * (1 - 0.015 * i)
            width = (0.014 + 0.044 * sin(pi * t) ** 0.7) * (1 - t**3)
            r = width * (1 if i == 0 else 0.19)
            spread = width * (0 if i == 0 else 0.91) + 0.013 * t**3
            x = 0.05 * s**2 + spread * cos(ph) + r * cos(a)
            y = -0.071 + 0.356 * s**1.41 + 0.018 * sin(ph) * s
            z = 1.867 + 0.135 * sin(s * 3.48) - 0.13 * s**2 + spread * sin(ph) - r * sin(a)
            return V((x, y, z))

        f.panel([[plume(t, a) for a in angles(14)] for t in seq(62, 0, 0.999)], red)
    f.finish("Head • crimson swell")


def coat():
    ink, gold, red, team, hide = dyes()

    def skin(a, t, d=0):
        w = 0.176 + 0.048 * sin(t * 1.86) ** 2 - 0.074 * max(0, (t - 0.83) / 0.17) ** 2
        h = 0.119 + 0.047 * sin(2.5 * t) ** 2 - 0.021 * t**7
        return V(((w + d) * sin(a), -0.042 + 0.012 * t - (h + d) * cos(a), 1.047 + 0.452 * t))

    f = Forge()
    f.panel([[skin(a, t) for a in angles(92)] for t in seq(40)], hide)
    f.finish("Chest | jerkin")
    for j in range(6):
        f = Forge()

        def lamella(a, v, j=j):
            return skin(
                a,
                0.058 + 0.139 * j + 0.157 * v + 0.01 * abs(sin(16 * a)),
                0.011 + 0.009 * (1 - v) + 0.004 * cos(32 * a),
            )

        rows = [[lamella(a, v) for a in angles(224)] for v in seq(11)]
        f.panel(rows, ink)
        f.pipe(rows[0], 0.0036, red, True)
        f.pipe(rows[1], 0.0014, gold, True)
        for a in angles(32):
            f.stud(lamella(a, 0.34), 0.0046, gold)
            f.pipe([lamella(a + pi / 32, t) for t in [0.06, 0.85]], 0.0019, hide)
        f.finish("Chest | wave scales", 0.003)
    f = Forge()
    for j in range(3):

        def wrap(a, t, j=j):
            w = 0.151 - 0.019 * j + 0.012 * cos(t)
            d = 0.151 - 0.013 * j + 0.016 * cos(t)
            h = 1.459 + 0.027 * j - 0.012 * cos(a) - 0.031 * cos(a - 0.26 * j) ** 5
            return V((w * sin(a), -0.052 - d * cos(a), h + 0.024 * sin(t) + 0.01 * sin(3 * a + j)))

        rows = [[wrap(a, t) for a in angles(98)] for t in seq(24, -2.7, 2.65)]
        f.panel(rows, team)
        f.pipe(rows[6], 0.0035, red, True)
    lathe(
        f,
        V((0, -0.064, 1.492)),
        Z,
        [(-0.043, 0.086), (0.012, 0.103), (0.051, 0.084), (0.063, 0.052)],
        team,
    )
    f.finish("Head | sea collar")
    f = Forge()
    for s in (1, -1):
        rows = []
        for t in seq(46):
            u = 0.54 + 0.44 * t if s > 0 else 0.68 + 0.3 * t
            rows.append(
                [
                    skin(
                        s * (1.5 * t - 0.57) + a,
                        u,
                        0.028 + 0.007 * (s < 0) + 0.005 * sin(a * 18 + 4 * t),
                    )
                    for a in seq(20, -0.247, 0.247)
                ]
            )
        f.panel(rows, team, False)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.0037, red)
    f.finish("Chest | crossed ribbons", 0.004)


def sleeves(rig):
    ink, gold, red, team, hide = dyes()
    for s, side in [(1, "_l"), (-1, "_r")]:
        a, b, c = [rig.pose.bones[k + side].head.copy() for k in ("upperarm", "lowerarm", "hand")]

        def upper(a=a, b=b, s=s):
            f = Forge()
            axis, ray = arm.frame(a, b, s)
            rows = [
                [b - axis * 0.081 * sin(t) + ray(u) * (0.081 * cos(t)) for u in angles(84)]
                for t in seq(16, 1.56, 0.02)
            ]
            for t in seq(42, 0, 0.99):
                rows.append(
                    [
                        b.lerp(a, t)
                        + ray(u)
                        * (0.081 + 0.019 * sin(pi * t) + 0.005 * sin(33 * t + 4 * cos(3 * u)))
                        for u in angles(84)
                    ]
                )
            f.panel(rows, team)
            for i in [22, 25]:
                f.pipe(rows[i], 0.0037, red, True)
            f.finish("Arm • silk")
            up = axis.lerp(Z, 0.74).normalized()
            front = -Y
            out = up.cross(front).normalized() * s
            front = out.cross(up) * s
            for j in range(4):
                f = Forge()

                def cap(u, t, j=j):
                    h = 0.054 * t - 0.039 * j - 0.018 + 0.038 * u * u
                    r = 0.134 - 0.004 * j - 0.012 * t + 0.004 * cos(u * 28)
                    if not j:
                        h += 0.046 * sin(t * pi * 0.5) - 0.038 * u * u * t
                        r *= cos(t * 1.558)
                    return a + r * (out * cos(u * 2.08) + front * sin(u * 2.08)) + up * h

                rows = [[cap(u, t) for u in seq(80, -1, 1)] for t in seq(16)]
                f.panel(rows, ink, False, s > 0)
                f.pipe(rows[0], 0.0042, red if j else gold)
                for u in seq(12, -0.92, 0.92):
                    f.stud(cap(u, 0.32), 0.0049, gold)
                f.finish(f"Upper arm | rain guards {j}", 0.0036)
            f = Forge()
            sun(f, a + out * 0.139 - Z * 0.036, out, 0.041)
            f.finish("Upper arm | daystar")

        finish("upperarm" + side, upper)

        def wrist(b=b, c=c, s=s):
            f = Forge()
            axis, ray = arm.frame(b, c, s)

            def tube(t, u):
                w = 0.045 + 0.024 * t + 0.012 * sin(pi * t) + 0.003 * cos(10 * u)
                return c.lerp(b, t) + w * ray(u)

            rows = [[tube(t, u) for u in angles(80)] for t in seq(34, -0.058, 1.03)]
            f.panel(rows, ink)
            for i in (2, 8, 27):
                f.pipe(rows[i], 0.005, red, True)
                f.pipe(rows[i + 1], 0.0026, gold, True)
            for u in angles(10):
                for t in (0.23, 0.78):
                    f.stud(tube(t, u), 0.004, gold)
            f.finish("Forearm | bamboo splints", 0.005)

        finish("lowerarm" + side, wrist)


def skirt(rig):
    ink, gold, red, team, hide = dyes()
    d = Dyes(False)
    d.hide = hide
    d.linen = paint("Graphite linen", (0.051, 0.059, 0.078), 0, 0.76)
    for s in (-1, 1):
        greaves_boots.leg(d, rig, s, False)
        side = "_l" if s > 0 else "_r"
        bone = rig.pose.bones["calf" + side]
        f = Forge()
        for t, w, h in [(0.176, 0.061, 0.07), (0.375, 0.081, 0.081)]:
            mid = bone.tail.lerp(bone.head, (t - bone.tail.z) / (bone.head.z - bone.tail.z))
            ring = [mid + V((w * sin(a), -h * cos(a) + 0.004, 0)) for a in angles(60)]
            f.panel([[p + Z * z for p in ring] for z in [-0.012, 0.012]], red)
            f.pipe(ring, 0.0027, gold, True)
        f.finish("Lower | calf" + side + " | bindings", 0.004)

    def hem(a, t, d=0):
        wave = 0.008 * sin(13 * a + 1.94 * t) + 0.004 * cos(23 * a - 3 * t)
        w = 0.182 + 0.078 * t + d + wave * t
        h = 0.131 + 0.057 * t + d + wave * t
        return V(
            (w * sin(a), -0.042 + 0.018 * t - h * cos(a), 1.09 - 0.427 * t + 0.017 * sin(6 * a) * t)
        )

    f = Forge()
    f.panel([[hem(a, t, -0.016) for a in angles(124)] for t in seq(20, 1.02, 0)], hide)
    f.finish("Lower | pelvis | under robe")
    for s in (-1, 1):
        f = Forge()
        rows = [
            [hem(s * (0.018 + 0.14 * t + u * (pi - 0.036 - 0.28 * t)), t) for u in seq(92)]
            for t in seq(45, 1, 0)
        ]
        f.panel(rows, team, False, s < 0)
        f.pipe(rows[0], 0.006, red)
        f.pipe(rows[1], 0.0027, gold)
        for i in (0, -1):
            f.pipe([r[i] for r in rows], 0.005, red)
        f.finish("Lower | pelvis | split silk", 0.005)
        for k in range(4):
            f = Forge()
            rows = [
                [
                    hem(
                        s * (0.41 + 2.28 * u),
                        0.096 + k * 0.18 + 0.198 * v,
                        0.012 + 0.004 * sin(56 * u) + 0.007 * v,
                    )
                    for u in seq(112)
                ]
                for v in seq(9, 1, 0)
            ]
            f.panel(rows, ink, False, s < 0)
            f.pipe(rows[0], 0.0037, red)
            for p in rows[3][5::8]:
                f.stud(p, 0.0047, gold)
            f.finish("Lower | pelvis | flank scales", 0.003)
    f = Forge()
    rows = [[hem(a, t, 0.025) for a in angles(110)] for t in seq(14, 0.166, -0.01)]
    f.panel(rows, hide)
    for r in [rows[0], rows[-1]]:
        f.pipe(r, 0.0046, red, True)
    for i in range(15):
        a = tau * i / 15
        sun(f, hem(a, 0.079, 0.031), V((sin(a), -cos(a), 0)), 0.027 if i else 0.052)
    f.finish("Lower | pelvis | sun belt", 0.008)

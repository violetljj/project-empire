"""V2 F • 燕回. Indigo right-overlap jacket, half pauldron, crested chignon."""

from math import cos, pi, sin

import bpy
import greaves_boots
import numpy as np
import sentinel_arm
from greaves_craft import Dyes
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def dyes():
    return (
        paint("Ink lacquer", (0.039, 0.055, 0.08), 0.48, 0.32, 282, 0.22),
        paint("Sun pins", (0.65, 0.351, 0.103), 0.55, 0.43, 357, 0.18),
        paint("Cinnabar cords", (0.42, 0.035, 0.015), 0.1, 0.51, 380, 0.29),
        paint("Field blue", (0.023, 0.116, 0.202), 0, 0.68, 646, 0.32),
        paint("Charred hide", (0.048, 0.022, 0.015), 0, 0.57, 232, 0.31),
    )


def portrait(body):
    key = body.shape_key_add(name="Yan • high cheek and long canthus", from_mix=False)
    p = np.empty((len(key.data), 3), "f")
    key.data.foreach_get("co", p.ravel())
    x, y, z = p.T.copy()
    z = (z - 1.553) * 1000
    dx = abs(x) * 1000

    def patch(cx, cz, w, h):
        return np.exp(-(((dx - cx) / w) ** 2 + ((z - cz) / h) ** 2 + ((y + 0.136) / 0.052) ** 2))

    # Broader cheek arch, lower bridge, tapered chin and upturned canthi.
    p[:, 0] += np.sign(x) * (
        0.0034 * patch(51, -28, 24, 24) - 0.003 * patch(43, -80, 21, 20) + 0.0012 * patch(10, -38, 9, 9)
    )
    p[:, 1] += (
        0.0048 * patch(1, -22, 13, 21) - 0.004 * patch(44, -28, 21, 15) + 0.003 * patch(0, -93, 22, 17)
    )
    p[:, 2] += 0.0022 * patch(48, 0, 9, 8) - 0.0017 * patch(29, 7, 17, 6) + 0.001 * patch(18, -2, 8, 8)
    key.data.foreach_set("co", p.ravel())
    key.value = 1
    for v in bpy.data.objects["Brow"].data.vertices:
        v.co.z += 0.007 * (abs(v.co.x) / 0.053 - 0.46) - 0.002
    for i, mat in enumerate(
        m for m in bpy.data.objects["Iris"].data.materials if m.name.startswith("Iris / rays")
    ):
        brown = (0.018 + 0.008 * i, 0.007 + 0.0034 * i, 0.003 + 0.0018 * i, 1)
        mat.diffuse_color = brown
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = brown
    glaze = body.data.color_attributes["Glaze"].data
    tone = np.empty((len(glaze), 4), "f")
    glaze.foreach_get("color", tone.ravel())
    tone[:, :3] *= [1.04, 0.98, 0.89]
    tone[:, :3] *= (
        1
        - patch(43, -29, 23, 10)[:, None] * [-0.08, 0.22, 0.14]
        - patch(2, -70, 15, 5)[:, None] * [-0.04, 0.5, 0.41]
    )
    tone[:, :3] *= 1 - 0.78 * patch(32, 34, 3, 3)[:, None] * (x > 0)[:, None]
    glaze.foreach_set("color", tone.ravel())


def sun(f, p, n, r):
    _ink, gold, red, *_ = dyes()
    u = Z.cross(n).normalized()
    v = n.cross(u)

    def point(i, t, h):
        a = i * pi / 8
        return p + r * (h * n + t * (0.42 if i % 2 else 0.78 if i % 4 else 1) * (u * cos(a) + v * sin(a)))

    f.panel(
        [
            [point(i, t, h) for i in range(16)]
            for t, h in [(1, -0.1), (1, 0), (0.89, 0.095), (0.02, 0.23)]
        ],
        gold,
    )
    lathe(f, p, n, [(0.1 * r, 0.31 * r), (0.21 * r, 0.295 * r), (0.27 * r, 0.04 * r)], red)
    f.stud(p + n * r * 0.262, 0.14 * r, gold)


def hair():
    _, gold, red, _, _ = dyes()
    black = paint("Raven", (0.012, 0.009, 0.014), 0, 0.39, 434, 0.28)
    gloss = paint("Raven • comb marks", (0.028, 0.019, 0.022), 0, 0.34, 602, 0.2)

    def sweep(a, t, h=0):
        hairline = 1.526 + 0.084 * cos(a) - 0.012 * cos(a * 3 + 0.36) + 0.011 * sin(2 * a)
        q = (1 - t) * (0.81 - 0.72 * cos(a))
        angle = a + 0.23 * t
        start = (hairline - 1.578) / 0.125
        phi = (1 - t) * np.arcsin(max(-0.77, start)) + t * 1.568
        w = cos(phi)
        r = (0.094 + 0.004 * sin(16 * a + 3 * t) + 0.002 * cos(41 * a)) * w + h
        return V(
            (
                r * sin(angle),
                -0.052
                - (r + 0.026 * w + 0.027 * (1 - t) ** 2 * max(0, -cos(a))) * cos(angle)
                + 0.064 * t**2,
                1.578 + 0.125 * sin(phi) + 0.009 * q + 0.004 * (1 - t),
            )
        )

    f = Forge()
    f.panel([[sweep(a, t) for a in angles(164)] for t in seq(57)], black)
    for i, a in enumerate(angles(97)):
        f.pipe(
            [sweep(a, t, 0.00045) for t in seq(44, 0.007, 0.93)], 0.0011, gloss if i % 4 == 0 else black
        )
    f.finish("Yan / crown", 0.002)
    f = Forge()

    def bun(a, t):
        b = a + 1.84 * t
        r = (0.055 + 0.019 * sin(pi * t) + 0.004 * cos(10 * a)) * cos(1.569 * t)
        return V(
            (
                r * sin(b),
                0.022 + 0.022 * t - r * cos(b),
                1.697 + 0.123 * sin(1.57 * t) + 0.007 * sin(2 * b) * r / 0.063,
            )
        )

    f.panel([[bun(a, t) for a in angles(103)] for t in seq(48, -0.19, 0.999)], black)
    for a in angles(48):
        f.pipe([bun(a, t) for t in seq(31, 0, 0.96)], 0.0015, gloss)
    f.finish("Yan / chignon")
    f = Forge()
    for i in range(3):
        f.pipe(
            [
                V((0.064 * sin(a), 0.019 - 0.073 * cos(a), 1.681 + 0.009 * i + 0.008 * sin(a + i)))
                for a in angles(73)
            ],
            0.008,
            red,
            True,
        )
    p = V((0, 0.008, 1.708))
    f.pipe([p + s * (X + 0.21 * Z) for s in seq(25, -0.13, 0.129)], 0.0052, gold)
    sun(f, p + 0.116 * (X + 0.21 * Z), -Y, 0.033)
    f.finish("Yan / hairpin")
    for s in (-1, 1):
        f = Forge()

        def tail(t, u, s=s):
            w = t * (0.275 + 0.046 * s)
            return V(
                (
                    -0.042 - 0.057 * sin(w * 6) + s * 0.028 * sin(11 * w) + u * 0.019,
                    0.047 + 0.41 * w + 0.015 * u + 0.012 * sin(17 * w + u),
                    1.691 - w + 0.023 * t**6 * (1 - abs(u)),
                )
            )

        rows = [[tail(t, u) for u in seq(12, -1, 1)] for t in seq(68)]
        f.panel(rows, red, False)
        f.panel([[p - Y * 0.003 for p in row] for row in rows], red, False, True)
        f.pipe([q[0] for q in rows], 0.0019, gold)
        f.finish("Yan / falls")
        f = Forge()
        for i in range(5):
            f.pipe(
                [
                    V(
                        (
                            s * (0.067 + 0.006 * sin(3 * t + i * 0.04) + 0.001 * i),
                            -0.117 + 0.045 * t + 0.003 * i,
                            1.595 - 0.076 * t + 0.003 * i,
                        )
                    )
                    for t in seq(28)
                ],
                0.0031,
                black,
            )
        f.finish("Yan / temple")


def cuirass():
    ink, gold, red, team, hide = dyes()

    def body(a, t, d=0):
        r = 0.14 + 0.04 * sin(pi * t * 0.99) ** 2 + 0.017 * t - 0.077 * t**10 + d
        h = 0.095 + 0.047 * sin(pi * t * 0.87) ** 2 - 0.025 * t**8 + d
        return V(
            (r * sin(a), -0.027 - h * cos(a), 0.936 + 0.477 * t - 0.024 * t**5 * cos(a) + 0.024 * t**5)
        )

    f = Forge()
    f.panel([[body(a, t, 0.003 * sin(15 * a + t * 8)) for a in angles(112)] for t in seq(52)], team)
    lathe(
        f,
        V((0, -0.027, 1.382)),
        Z,
        [(-0.041, 0.079), (0.022, 0.082), (0.052, 0.067), (0.054, 0.045)],
        team,
    )
    f.finish("Yan / jacket")
    for s in [-1, 1]:
        f = Forge()

        def collar(t, u, s=s):
            return body(
                s * (2.25 * t - 0.782) + u,
                0.593 + 0.416 * t,
                0.018 + 0.009 * (s > 0) - 0.014 * t**6 + 0.003 * cos(u * 23),
            )

        rows = [[collar(t, u) for u in seq(21, -0.183, 0.183)] for t in seq(45)]
        f.panel(rows, red, False)
        for j in (0, -1):
            f.pipe([r[j] for r in rows], 0.0038, gold)
        f.finish("Yan / lapel", 0.003)
    for i in range(6):
        f = Forge()

        def band(a, t, i=i):
            return body(
                a,
                0.052
                + 0.109 * i
                + 0.124 * t
                + 0.008 * abs(sin(15 * a))
                - 0.046 * (i / 5) ** 2 * cos(a) ** 6,
                0.013 + 0.009 * (1 - t) + 0.003 * cos(30 * a),
            )

        rows = [[band(a, t) for a in angles(210)] for t in seq(10)]
        f.panel(rows, ink)
        f.pipe(rows[0], 0.0038, red, True)
        f.pipe(rows[1], 0.0016, gold, True)
        for a in angles(30):
            f.stud(band(a, 0.36), 0.0047, gold)
            f.pipe([band(a + pi / 30, t) for t in [0.1, 0.84]], 0.0016, hide)
        f.finish("Yan / lacquer", 0.003)


def sleeves(rig):
    ink, gold, red, team, hide = dyes()
    for s, side in ((1, "_l"), (-1, "_r")):
        a, b, c = [rig.pose.bones[k + side].head.copy() for k in ("upperarm", "lowerarm", "hand")]
        up, ray = sentinel_arm.frame(a, b, s)
        f = Forge()
        rows = [
            [b + ray(u) * (0.065 * cos(t)) + up * (0.065 * sin(t)) for u in angles(72)]
            for t in seq(15, -1.565, -0.01)
        ]
        for t in seq(46):
            rows.append(
                [
                    b.lerp(a, t)
                    + ray(u) * (0.066 + 0.015 * sin(t * pi) + 0.005 * sin(t * 31 + 3 * cos(3 * u)))
                    for u in angles(72)
                ]
            )
        rows += [
            [a + ray(u) * (0.066 * cos(t)) + up * 0.064 * sin(t) for u in angles(72)]
            for t in seq(15, 0.01, 1.564)
        ]
        f.panel(rows, team)
        for i in (23, 26, 55):
            f.pipe(rows[i], 0.0033, red, True)
            f.pipe(rows[i + 1], 0.0017, gold, True)
        f.finish("Yan / sleeves")["joint"] = "upperarm" + side
        if s < 0:
            for j in range(3):
                f = Forge()

                def cap(u, t, j=j, a=a, up=up, ray=ray):
                    r = 0.109 - 0.006 * j - 0.011 * t + 0.003 * cos(20 * u)
                    h = -0.024 - 0.041 * j + 0.054 * t + 0.026 * u * u
                    if not j:
                        r *= cos(t * 1.566)
                        h += (0.052 - 0.026 * u * u) * t
                    return a + up * h + ray(1.95 * u) * r

                rows = [[cap(u, t) for u in seq(78, -1, 1)] for t in seq(15)]
                f.panel(rows, ink, False)
                f.pipe(rows[0], 0.004, red)
                for u in seq(12, -0.9, 0.9):
                    f.stud(cap(u, 0.32), 0.0047, gold)
                f.finish("Yan / shoulder", 0.003)["joint"] = "upperarm" + side
        f = Forge()
        up, ray = sentinel_arm.frame(b, c, s)
        rows = []
        for t in seq(37, -0.045, 1.035):
            rows.append(
                [
                    c.lerp(b, t)
                    + ray(u) * (0.039 + 0.018 * t + 0.011 * sin(pi * t) + 0.0027 * cos(10 * u))
                    for u in angles(76)
                ]
            )
        f.panel(rows, ink if s > 0 else hide)
        for i in (3, 9, 29, 34):
            f.pipe(rows[i], 0.0042, red, True)
            f.pipe(rows[i + 1], 0.0025, gold, True)
        for r in [rows[12], rows[26]]:
            for point in r[::8]:
                f.stud(point, 0.0036, gold)
        f.finish("Yan / bracer", 0.004)["joint"] = "lowerarm" + side


def skirts(rig):
    ink, gold, red, team, hide = dyes()
    d = Dyes(True)
    d.linen = paint("Slate", (0.051, 0.056, 0.067), 0, 0.72)
    d.hide = hide
    d.seam = red
    for s, side in ((1, "_l"), (-1, "_r")):
        greaves_boots.leg(d, rig, s, True)
        b = rig.pose.bones["calf" + side]
        f = Forge()
        for z, w, h in [(0.154, 0.055, 0.058), (0.348, 0.065, 0.064)]:
            p = b.tail.lerp(b.head, (z - b.tail.z) / (b.head.z - b.tail.z))
            row = [p + V((w * sin(a), -h * cos(a) + 0.003, 0)) for a in angles(67)]
            f.panel([[q + u * Z for q in row] for u in (-0.009, 0.009)], red)
            f.pipe(row, 0.0024, gold, True)
        f.finish("Yan / wraps", 0.003)["joint"] = "calf" + side

    def hem(a, t, r=0):
        r += t * (0.006 * cos(17 * a + 3 * t) + 0.005 * sin(10 * a - t))
        return V(
            (
                (0.153 + 0.075 * t + r) * sin(a),
                -0.025 - (0.112 + 0.049 * t + r) * cos(a),
                0.991 - 0.371 * t - 0.018 * t * cos(4 * a),
            )
        )

    f = Forge()
    f.panel([[hem(a, t, -0.009) for a in angles(110)] for t in seq(31, 0.964, 0)], hide)
    f.finish("Yan / lining")
    for s in (-1, 1):
        f = Forge()
        rows = [
            [hem(s * (0.012 + 0.137 * t + u * (pi - 0.022 - 0.274 * t)), t) for u in seq(90)]
            for t in seq(38, 1, 0)
        ]
        f.panel(rows, team, False, s < 0)
        f.pipe(rows[0], 0.005, red)
        f.pipe(rows[1], 0.0025, gold)
        for j in (0, -1):
            f.pipe([r[j] for r in rows], 0.004, red)
        f.finish("Yan / riding skirts", 0.004)
        for i in range(4):
            f = Forge()
            rows = [
                [
                    hem(
                        s * (0.52 + u * 2.14),
                        0.159 + i * 0.165 + t * 0.18,
                        0.011 + 0.006 * t + 0.003 * cos(28 * pi * u),
                    )
                    for u in seq(97)
                ]
                for t in seq(10, 1, 0)
            ]
            f.panel(rows, ink, False, s < 0)
            f.pipe(rows[0], 0.0036, red)
            for p in rows[3][3::7]:
                f.stud(p, 0.0043, gold)
            f.finish("Yan / flanks", 0.003)
    f = Forge()
    rows = [[hem(a, t, 0.022) for a in angles(111)] for t in seq(14, 0.177, -0.024)]
    f.panel(rows, hide)
    for r in [rows[0], rows[-1]]:
        f.pipe(r, 0.0038, red, True)
    for a in angles(18):
        f.stud(hem(a, 0.077, 0.025), 0.006, gold)
    f.finish("Yan / belt", 0.006)
    f = Forge()
    sun(f, hem(0, 0.076, 0.034), -Y, 0.052)
    f.finish("Yan / daystar")

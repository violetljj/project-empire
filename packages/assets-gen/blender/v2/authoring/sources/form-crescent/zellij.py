"""Enamel, gilt knots, cloth wraps. All head stations measured on the evaluated V2 brow."""

from math import cos, pi, sin

import bpy
import workshop as w
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq

BASE = w.dyes


def dyes(r, role):
    BASE(role)
    rgb = tuple((int(r.color[i : i + 2], 16) / 255) ** 2.11 for i in (1, 3, 5))
    w.wine = paint("Qamar • madder dye " + r.emblem, rgb, 0, 0.68, 319)
    w.under = paint("Qamar • indigo backing", (0.019, 0.048, 0.073), 0.07, 0.66, 246)
    w.brass = paint("Qamar • gold wash", (0.654, 0.311, 0.052), 0.69, 0.382, 157)
    w.bright = paint("Qamar • polished trim", (0.907, 0.579, 0.149), 0.81, 0.276)
    w.ochre = paint(
        "Qamar • blue-green enamel", (0.018, 0.232, 0.222), 0.262, 0.31, 222
    )
    if r.helm == "knot":
        w.wine = paint("Qamar • russet braid", (0.167, 0.022, 0.013), 0, 0.673)
    if r.node == "Archer":
        w.wine = paint("Qamar • indigo broadcloth", (0.031, 0.071, 0.13), 0, 0.74, 392)
    if r.code == "Hilal":
        w.tin = paint("Qamar • copper lamella", (0.512, 0.262, 0.065), 0.707, 0.38, 170)
    if r.code == "Naqa":
        w.tin = paint("Qamar • boiled hide", (0.199, 0.061, 0.021), 0.094, 0.62, 309)


def badge(name, bone, center, normal, radius):
    n = V(normal).normalized()
    x = (Z.cross(n) if abs(Z.dot(n)) < 0.91 else X.cross(n)).normalized()
    z = n.cross(x)
    f = Forge()

    def at(a, k, d):
        return V(center) + radius * (k * (x * cos(a) + z * sin(a)) + n * d)

    lathe(
        f,
        V(center),
        n,
        [
            (a * radius, b * radius)
            for a, b in [
                (-0.27, 0.025),
                (-0.12, 0.97),
                (-0.025, 1),
                (0.104, 1),
                (0.137, 0.915),
                (0.114, 0.766),
                (0.059, 0.022),
            ]
        ],
        w.brass,
        40,
    )
    f.panel(
        [
            [at(a, k, d) for a in angles(48)]
            for k, d in [(0.005, 0.156), (0.79, 0.129), (0.855, 0.106)]
        ],
        w.ochre,
    )
    for a in angles(8):
        loop = [
            at(a - 0.3927, 0.334, 0.17),
            at(a, 0.778, 0.147),
            at(a + 0.3927, 0.334, 0.17),
            at(a, 0.194, 0.172),
        ]
        f.pipe(loop, 0.037 * radius, w.bright, True, 6)
        f.stud(at(a + 0.393, 0.919, 0.129), 0.047 * radius, w.ivory)
    f.stud(V(center) + 0.15 * n * radius, 0.23 * radius, w.wine)
    return w.done(f, name, bone)


def crescent(f, c, x, z, size):
    # The gilded points taper at both ends; enamel inset sits in the open field.
    c, x, z = V(c), V(x), V(z)
    n = x.cross(z)

    def at(t, u):
        a = pi * (0.329 + 1.349 * t)
        beam = 0.071 + 0.364 * sin(pi * t) ** 0.97
        return c + size * (
            (1 + 0.5 * beam * cos(u)) * (x * cos(a) + z * sin(a))
            + 0.46 * n * beam * sin(u)
        )

    f.panel([[at(t, a) for a in angles(12)] for t in seq(46)], w.brass)
    f.pipe([at(t, 1.45) for t in seq(38)], size * 0.033, w.bright)
    p = c + size * 0.518 * x
    f.stud(p, size * 0.273, w.ochre)
    if size < 0.066:
        f.pipe([at(0, 0), p, at(1, 0)], size * 0.042, w.brass)
    for u in angles(8):
        f.pipe(
            [p, p + size * 0.476 * (x * cos(u) + z * sin(u))], size * 0.031, w.bright
        )


def wrap(r, center, labels):
    c = V(center)
    if not r.mounted:
        body = bpy.data.objects.get("M.Body") or bpy.data.objects.get("F.Body")
        if body:
            bpy.context.view_layer.update()
            mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            pts = [mesh.matrix_world @ v.co for v in mesh.data.vertices]
            band = [v.y for v in pts if abs(v.z - c.z) < 0.007 and abs(v.x) < 0.106]
            if band:
                c.y = (min(band) + max(band)) / 2
    cap, skirt, tip = labels
    scale = 0.817 if r.node == "Archer" else 1
    h = {"spire": 0.203, "dome": 0.149, "royal": 0.184, "scholar": 0.161}.get(
        r.helm, 0.134
    )
    metal = r.helm in ("spire", "dome", "nose")
    fabric = w.wine if r.helm in ("nose", "dome", "veil") else w.ivory

    def dome(a, t):
        width = (
            0.108
            * (1 - t ** (1.46 if metal else 2.74))
            ** (0.88 if r.helm == "spire" else 0.57)
            + 0.003
        )
        return c + scale * V(
            (
                width * sin(a),
                -0.008 - width * 1.15 * cos(a) + 0.013 * t * t,
                t * h + 0.008 * cos(a) * (1 - t),
            )
        )

    f = Forge()
    rings = [[dome(a, t) for a in angles(100)] for t in seq(37)]
    f.panel(
        rings, w.tin if metal else fabric if r.helm in ("royal", "scholar") else w.wine
    )
    if metal:
        for k in range(0, 100, 10):
            f.pipe([row[k] for row in rings], 0.0037, w.brass)
        for row in rings[6:13:6]:
            f.pipe(row, 0.003, w.bright, True)
        for p in rings[10][::5]:
            f.stud(p, 0.0043, w.brass)
    layers = {
        "royal": 6,
        "scholar": 7,
        "spire": 3,
        "dome": 2,
        "nose": 2,
        "trail": 5,
        "knot": 4,
        "leaf": 3,
        "veil": 5,
    }[r.helm]
    if r.node == "Archer":
        layers = 0
        # The narrow band is sewn onto the cap, not a separate loose scarf
        # that could shadow the cheek or enter the path of the bowstring.
        for i in (3, 5, 9):
            f.pipe(rings[i], 0.0027, w.brass if i != 5 else w.ivory, True)
        for j in range(0, 100, 10):
            f.pipe([row[j] for row in rings[9:]], 0.0016, w.wine)
        for q in rings[7][::5]:
            f.stud(q, 0.0032, w.brass)
    for j in range(layers):

        def coil(a, t, j=j):
            rad = 0.112 + (0.007 if j > 0 else 0) + 0.009 * sin(pi * t) - 0.0014 * j
            z = (
                0.004
                + j * 0.016
                + 0.029 * t
                + (1 if j % 2 == 0 else -1) * 0.014 * sin(a)
                + 0.004 * sin(3 * a + j)
            )
            return c + scale * V((rad * sin(a), -0.005 - 1.146 * rad * cos(a), z))

        rows = [[coil(a, t) for a in angles(94)] for t in seq(12)]
        f.panel(rows, fabric)
        f.pipe(
            rows[0],
            0.0038,
            w.brass if j == 0 or r.helm == "royal" and j == 3 else fabric,
            True,
        )
        f.pipe(rows[-1], 0.0039, fabric, True)
        if j % 2:
            f.pipe(rows[3], 0.0015, w.ochre if r.helm == "royal" else w.nut, True)
    dome_mesh = w.done(f, cap, "head", 0.003)
    if r.node == "Archer":
        for v in dome_mesh.data.vertices:
            point = v.co - c
            if point.x < 0 and point.y < 0:
                clear = (
                    min(1, -point.x / 0.037)
                    * min(1, -point.y / 0.05)
                    * max(0, 1 - (point.z / 0.105) ** 2)
                )
                v.co.y += 0.008 * clear
                v.co.x += 0.005 * clear
        dome_mesh.data.update()
    f = Forge()
    if metal:
        lathe(
            f,
            c + scale * Z * (h - 0.018),
            Z,
            [
                (-0.015, 0.022),
                (0.003, 0.024),
                (0.01, 0.016),
                (0.025, 0.009),
                (0.05 if r.helm == "spire" else 0.031, 0.001),
            ],
            w.brass,
            24,
        )
    if r.helm == "royal":
        for a in angles(10):
            q = c + V((0.127 * sin(a), -0.005 - 0.149 * cos(a), 0.075))
            f.stud(q, 0.015, w.brass)
            f.stud(q + 0.009 * V((sin(a), -cos(a), 0)), 0.011, w.ochre)
        crescent(f, c + Z * 0.201, X, Z, 0.048)
    if r.helm == "nose":
        f.pipe(
            [
                c + V((0, -0.153, 0.034)),
                c + V((0, -0.155, -0.043)),
                c + V((0, -0.157, -0.068)),
            ],
            0.009,
            w.brass,
        )
    for j in range(3):
        u = 0.925 + 0.082 * j
        root = c + scale * V((0.121 * sin(u), -0.145 * cos(u), 0.019))
        f.pipe(
            [
                root + V((0.012 * t, 0.047 * t, -0.027 * t + 0.012 * sin(pi * t)))
                for t in seq(11)
            ],
            0.007,
            w.brass,
        )
    if r.helm in ("royal", "spire", "leaf"):
        front = c + scale * V((0, -0.145, 0.032))
        f.stud(front, 0.026 * scale, w.brass)
        f.stud(front - 0.012 * Y, 0.017 * scale, w.ochre)
    if r.helm == "knot":
        p = c + V((0.083, 0.087, 0.021))
        f.stud(p, 0.031, w.wine)
        for j in (0, 1):
            strips = [
                [
                    p
                    + V(
                        (
                            0.026 * t + 0.031 * u,
                            0.028 * u + 0.071 * t + 0.018 * j,
                            -0.167 * t + 0.029 * j * t + 0.008 * cos(t * 13 + u),
                        )
                    )
                    for u in seq(12, -1, 1)
                ]
                for t in seq(35)
            ]
            f.panel(strips, w.wine if j == 1 else w.ivory, False)
            for k in (-1, 0):
                f.pipe([line[k] for line in strips], 0.003, w.brass)
    w.done(f, tip, "head")
    f = Forge()

    if r.node == "Archer":
        # The drawing hand anchors on the right jaw. Only trail cloth behind the occiput.
        rear = [
            [
                c
                + V(
                    (
                        0.096 * sin(a),
                        -0.004 - 0.123 * cos(a) + 0.013 * t,
                        0.029 - 0.131 * t + 0.018 * sin(a * 5) * t,
                    )
                )
                for a in seq(50, 1.862, 4.422)
            ]
            for t in seq(25)
        ]
        f.panel(rear, w.under, False, True)
        for k in (0, -1):
            f.pipe([row[k] for row in rear], 0.004, w.ivory)
        w.done(f, skirt, "head", 0.003)
        return

    def edge(a, v):
        wv = 0.103 + 0.024 * v + 0.004 * sin(7 * a + v)
        return c + scale * V(
            (
                wv * sin(a),
                0.007 - 1.078 * wv * cos(a) + 0.047 * v * v,
                0.025 - v * (0.147 if metal else 0.191) - 0.019 * v * cos(a * 7),
            )
        )

    cloth = [[edge(a, v) for a in seq(67, 1.047, 5.235)] for v in seq(23)]
    f.panel(cloth, w.tin if metal else fabric, False, True)
    for i in [0, -1]:
        f.pipe([row[i] for row in cloth], 0.004, w.brass if metal else fabric)
    if metal:
        for j in range(2, 23, 4):
            f.pipe(cloth[j], 0.005, w.brass if j == 22 else w.nut)
            for p in cloth[j][::5]:
                f.stud(p, 0.004, w.bright)
    if r.helm == "veil":
        veil = [
            [
                c
                + scale
                * V(
                    (
                        0.113 * sin(a),
                        -0.014 - (0.145 - 0.022 * v) * cos(a),
                        -0.069 - 0.121 * v + 0.006 * cos(a * 6 - v),
                    )
                )
                for a in seq(69, -1.53, 1.53)
            ]
            for v in seq(23)
        ]
        f.panel(veil, fabric, False, True)
        for j in [0, 5, 21]:
            f.pipe(veil[j], 0.003, w.brass if not j else fabric)
    w.done(f, skirt, "head", 0.003)

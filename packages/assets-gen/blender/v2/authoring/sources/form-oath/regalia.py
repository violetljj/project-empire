"""Workshop patterns shared by the foot guard and the mounted retinue. Metres, Z up."""

from math import cos, exp, pi, sin

import sentinel_arm as arm
from mathutils import Vector as V
from sentinel import finish
from sentinel_mail import Forge, angles, paint

X, Y, Z = [V(p) for p in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]]


def seq(n, a=0, b=1):
    return [a + (b - a) * i / n for i in range(n + 1)]


def dyes():
    return (
        paint("Watered plate", (0.33, 0.317, 0.326), 0.85, 0.355, 293, 0.38),
        paint("Chased gold", (0.46, 0.228, 0.055), 0.78, 0.36),
        paint("Russet lining", (0.043, 0.021, 0.013), 0.01, 0.65, 280),
        paint("Rolled brass", (0.745, 0.465, 0.154), 0.82, 0.26),
    )


def cloth():
    return (
        paint("Field blue", (0.016, 0.032, 0.114), 0, 0.69, 660, 0.35),
        paint("Ivory damask", (0.83, 0.69, 0.46), 0.03, 0.57, 460),
        paint("Silk piping", (0.51, 0.279, 0.089), 0.35, 0.42, 370),
        paint("Saddle leather", (0.109, 0.039, 0.016), 0.02, 0.46, 240, 0.4),
    )


def insignia(f, point, r, mat, edge=None):
    # Flaring arms with concave ends. Map the patch to the underlying curved surface.
    h = 0.145 * r
    us = seq(16, -1, 1)
    f.panel([[point(h * u, h * v) for u in us] for v in us], mat, False)
    for a in angles(4):

        def tab(t, u, a=a):
            x = (h + 0.257 * r * t**2.42) * u
            z = h + r * (0.775 * t + 0.08 * t**3 * u * u)
            return point(x * cos(a) - z * sin(a), z * cos(a) + x * sin(a))

        rows = [[tab(t, u) for u in us] for t in seq(28)]
        f.panel(rows, mat, False)
        if edge:
            f.pipe([p[0] for p in rows] + rows[-1][1:] + [p[-1] for p in rows[-2::-1]], 0.0013, edge)


def lathe(f, p, ax, profile, m, n=40):
    w = ax.normalized()
    u = w.orthogonal().normalized()
    v = w.cross(u)
    f.panel([[p + t * w + r * (cos(a) * u + sin(a) * v) for a in angles(n)] for t, r in profile], m)


def disk(f, p, normal, r):
    _steel, gold, _dark, bright = dyes()
    lathe(
        f,
        p,
        normal,
        [
            (t * r, b * r)
            for t, b in [(-0.18, 0.1), (-0.15, 1), (0, 1), (0.1, 0.95), (0.2, 0.86), (0.2, 0.01)]
        ],
        gold,
    )
    lathe(
        f,
        p,
        normal,
        [(t * r, b * r) for t, b in [(0.12, 0.88), (0.21, 0.89), (0.25, 0.82), (0.19, 0.8)]],
        bright,
    )


def segment(f, base, top, radii, mat, front=-Y, coverage=pi):
    _steel, gold, _dark, bright = dyes()
    axis = (top - base).normalized()
    x = axis.cross(front).normalized()
    y = x.cross(axis)

    def at(a, i):
        t, w, d = radii[i]
        return base.lerp(top, t) + x * (w * sin(a)) + y * (d * cos(a) + 0.006 * exp(-abs(a) * 13))

    rows = [[at(a, i) for a in seq(52, -coverage, coverage)] for i in range(len(radii))]
    f.panel(rows, mat, False)
    for i in [0, -1]:
        f.pipe(rows[i], 0.0037, gold)
    if coverage < pi:
        for j in [0, -1]:
            f.pipe([row[j] for row in rows], 0.0024, bright)
    for i in [1, -2]:
        for a in [-0.79, 0.79]:
            f.stud(at(a, i), 0.0035, bright)


def articulation(p, normal, r, label):
    steel, gold, _dark, bright = dyes()
    n = normal.normalized()
    x = Z.cross(n).normalized()
    z = n.cross(x)
    f = Forge()

    def at(t, a):
        u = cos(a) * sin(t)
        v = sin(a) * sin(t)
        return p + r * (
            x * u
            + z * (v * (1.18 - 0.24 * abs(u)))
            + n * (0.98 * cos(t) + 0.13 + 0.10 * exp(-abs(u) * 10))
        )

    rows = [[at(t, a) for a in angles(64)] for t in seq(22, 0.006, 1.71)]
    f.panel(rows, steel, True, True)
    f.pipe(rows[-1], 0.004, gold, True)
    f.pipe(rows[-2], 0.0013, bright, True)
    for t in [-1, 1]:
        f.stud(at(1.28, pi if t < 0 else 0), 0.006, bright)
    f.finish(label, 0.003)


def harness(rig, mounted):
    steel, _gold, dark, _bright = mat = dyes()
    for s, side in [(1, "_l"), (-1, "_r")]:
        bones = rig.pose.bones
        a, b, c = [bones[k + side].head.copy() for k in ["upperarm", "lowerarm", "hand"]]
        finish("upperarm" + side, arm.pauldrons, a, b, s, mat)
        finish("lowerarm" + side, arm.cuff, b, c, s, mat, dark)

        def sleeve(a=a, b=b, s=s):
            f = Forge()
            if mounted:
                segment(
                    f,
                    b,
                    a,
                    [
                        (-0.12, 0.07, 0.067),
                        (0, 0.075, 0.073),
                        (0.12, 0.085, 0.084),
                        (0.6, 0.09, 0.086),
                        (0.89, 0.079, 0.076),
                    ],
                    steel,
                )
                articulation(b, V((s, 0.36, 0)), 0.086, "Elbow • couter")
            else:
                from sentinel_mail import mail

                _, ray = arm.frame(a, b, s)

                def row(t, a=a, b=b):
                    return [
                        b.lerp(a, t) + ray(q) * (0.08 + 0.014 * t + 0.003 * sin(24 * t + 2 * sin(q * 3)))
                        for q in angles(45)
                    ]

                rows = [row(t) for t in seq(32, -0.148, 0.93)]
                f.panel(rows, dark)
                mail("Arm • riveted hauberk", rows[:22])
            f.finish("Arm • rerebrace", 0.003)

        finish("upperarm" + side, sleeve)

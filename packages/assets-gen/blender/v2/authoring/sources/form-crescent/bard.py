"""Cut the rider for either a forward dromedary pack saddle or a light cavalry seat."""

from math import cos, pi, sin
from unittest.mock import patch

import bpy
import deel as d
import equites
import shuo_kit as k
import workshop as w
import zellij
from mathutils import Vector as V
from regalia import Forge, Y, angles, lathe, seq


def robe(r):
    d.jacket(r)
    for o in list(bpy.data.objects):
        if o.name.startswith("Chest | Diagonal lapel"):
            bpy.data.objects.remove(o, do_unlink=True)
    # Cross-body belt with cast eyelets under a woollen folded burnous.
    f = Forge()
    rows = []
    for t in seq(49):
        u = 0.123 + 0.802 * t
        radius = (
            0.172 + 0.024 * u + 0.033 * sin(pi * u) + (0.035 if r.grade >= 2 else 0.018)
        )
        line = []
        for x in seq(12, -1, 1):
            a = 0.801 - 1.538 * t + 0.161 * x
            line.append(
                V((radius * sin(a), 0.014 - 0.829 * radius * cos(a), 1.74 + 0.518 * u))
            )
        rows.append(line)
    f.panel(rows, w.nut if r.grade < 2 else w.wine, False)
    for j in (0, -1):
        f.pipe([row[j] for row in rows], 0.004, w.brass)
    for row in rows[::4]:
        f.stud(row[2], 0.004, w.bright)
    w.done(f, "Chest | Cashmere baldric", "spine_03", 0.003)
    f = Forge()

    def cowl(a, v):
        flare = 0.194 if r.grade == 3 else 0.16 if r.grade == 1 else 0.115
        xrad = 0.106 + flare * (1 - v)
        yrad = 0.091 + 0.116 * (1 - v)
        pleat = 0.011 * sin(10 * a + 3 * v) + 0.006 * sin(17 * a + 2 * v)
        return V(
            (
                (xrad + pleat) * sin(a),
                0.021 - (yrad + pleat) * cos(a),
                2.115
                + 0.209 * v
                + 0.066 * sin(a) ** 2 * (1 - v)
                + 0.025 * sin(2 * a - 3 * v),
            )
        )

    folds = [[cowl(a, v) for a in angles(101)] for v in seq(28)]
    f.panel(folds, w.wine)
    for j in [0, 3, 15, 22, 27]:
        f.pipe(folds[j], 0.006, w.brass if j in (0, 3) else w.wine, True)
    if r.grade > 0:
        for point in folds[2][::4]:
            f.stud(point, 0.007, w.bright)
    w.done(f, "Chest | Cashmere shoulder", "spine_03", 0.004)
    zellij.badge(
        "Chest | Daystar",
        "spine_03",
        cowl(0.28, 0.204) + V((0.006, -0.011, 0)),
        -Y,
        0.039,
    )
    if r.grade == 3 or r.grade == 1:
        f = Forge()
        principal = r.grade == 3

        def tail(t, u):
            widen = 0.202 + 0.084 * t if principal else 0.045 + 0.038 * t
            return V(
                (
                    u * widen + (0.019 * t if principal else 0.124 + 0.043 * t),
                    0.136 + t * (0.729 if principal else 0.493) - 0.052 * (u * u),
                    2.209
                    - 0.287 * t * t
                    + 0.059 * sin(7 * t + 3 * u) * t
                    + 0.008 * sin(13 * u + 3 * t)
                    - 0.057 * u * u,
                )
            )

        rows = [[tail(t, u) for u in seq(43, -1, 1)] for t in seq(46)]
        f.panel(rows, w.field if principal else w.wine, False)
        for j in (0, -1):
            f.pipe([l[j] for l in rows], 0.007, w.brass if principal else w.ivory)
        for j in (-1, -4):
            f.pipe(rows[j], 0.006, w.bright)
        if principal:
            for v in seq(9, -0.89, 0.89):
                f.pipe(
                    [
                        tail(a, v + u)
                        for a, u in [
                            (0.863, 0),
                            (0.938, -0.07),
                            (0.988, 0),
                            (0.938, 0.07),
                            (0.863, 0),
                        ]
                    ],
                    0.004,
                    w.bright,
                )
        w.done(f, "Chest | Wolf tails", "spine_03", 0.005)


def arms(r, rig):
    feet = [k.limb(rig, s, side) for s, side in [(1, "_l"), (-1, "_r")]]
    for obj in bpy.data.objects:
        if obj.name.startswith("Upper arm | Wing") and r.grade < 2:
            obj.hide_set(True)
            obj.hide_render = True
        if obj.name.startswith("Skirts • Split"):
            for vertex in obj.data.vertices:
                p = vertex.co
                load = max(0, 1 - ((p.z - 1.56) / 0.195) ** 2) * min(
                    1, max(0, (0.12 - p.y) / 0.213)
                )
                p.y -= 0.032 * load
                p.x *= 1 + 0.044 * load
                p.z += 0.028 * load
            obj.data.update()
    from falchion import A, P, W, curved

    curved(r.grade > 1)
    # Horn pommel, forged rings and a swept gilt knuckle hook. Keep the grip axis fixed.
    f = Forge()
    lathe(
        f,
        P - A * 0.112,
        A,
        [(-0.035, 0.009), (-0.031, 0.021), (-0.009, 0.027), (0.009, 0.019)],
        w.ivory,
    )
    for a in [-0.067, 0.069]:
        lathe(f, P + A * a, A, [(-0.006, 0.017), (0.007, 0.019)], w.bright)
    if r.grade == 3:
        f.pipe(
            [
                P + A * (0.091 - 0.145 * t) - W * (0.086 + 0.041 * sin(pi * t))
                for t in seq(34)
            ],
            0.008,
            w.brass,
        )
        f.stud(P - A * 0.054 - W * 0.086, 0.013, w.ochre)
    w.done(f, "Lance • shaft sabre Cashmere", "hand_r")
    return feet


def fit(r):
    import fitting
    import shuo
    from works import collect

    body, rig = shuo.pose()
    body.data.shape_keys.key_blocks["veteran"].value = {
        "Hilal": 0.791,
        "Naqa": 0.449,
        "Rih": 0.189,
    }[r.code]
    with (
        patch.object(w, "dyes", lambda role: zellij.dyes(r, role)),
        patch.object(w, "medallion", zellij.badge),
    ):
        mats = equites.pigments(r)
        d.jade = w.wine
        k.lacquer = w.tin if r.grade == 3 else w.leather
        k.iron = zellij.paint("Wootz • sword", (0.461, 0.442, 0.41), 0.822, 0.289, 348)
        before = set(bpy.data.objects)
        zellij.wrap(
            r,
            (0, -0.003, 2.485),
            (
                "Armet • Crescent vault",
                "Armet • Cheek lames",
                "Panache • Crescent point",
            ),
        )
        robe(r)
        feet = arms(r, rig)
        clothes = set(bpy.data.objects) - before
        fitting.attach(list(clothes), rig)
        collect("01 • " + r.title, clothes)
        start = set(bpy.data.objects)
        import textiles

        textiles.mount(r, feet, mats)
        collect("02 • " + r.emblem, set(bpy.data.objects) - start)

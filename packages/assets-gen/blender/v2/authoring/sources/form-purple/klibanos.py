"""Kataphraktoi • fit new harness to the 071 raised-seat / Cavalier palm coordinates."""

from math import cos, pi, sin, tau

import bpy
import destrier
import fitting
import shuo
import shuo_barding
import shuo_kit as kit
import workshop as w
from cavalier_motion import GRIP, SHAFT
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq
from works import collect


def kontarion():
    p, axis = V(GRIP), V(SHAFT)
    x = Z.cross(axis).normalized()
    y = axis.cross(x)
    f = Forge()
    lathe(
        f,
        p,
        axis,
        [
            (-1.123, 0.005),
            (-1.08, 0.021),
            (-0.153, 0.020),
            (-0.115, 0.0158),
            (0.112, 0.0158),
            (0.183, 0.022),
            (1.03, 0.018),
            (1.647, 0.016),
        ],
        w.leather,
    )
    for h in (-1.11, -0.153, 0.143, 0.21, 1.42, 1.45, 1.54):
        lathe(
            f,
            p,
            axis,
            [(h, 0.021), (h + 0.004, 0.026), (h + 0.017, 0.025), (h + 0.023, 0.019)],
            w.brass,
        )
    for h in seq(22, -0.112, 0.113):
        f.pipe(
            [p + axis * h + 0.016 * (x * cos(a) + y * sin(a)) for a in angles(28)],
            0.0019,
            w.nut,
            True,
        )
    w.done(f, "Lance • shaft of ash", "prop_r")
    f = Forge()
    shape = [
        (1.562, 0.022, 0.022),
        (1.633, 0.025, 0.022),
        (1.69, 0.017, 0.015),
        (1.715, 0.043, 0.011),
        (1.752, 0.05, 0.012),
        (1.89, 0.038, 0.009),
        (2.06, 0.001, 0.001),
    ]
    f.panel(
        [
            [p + axis * h + x * r * cos(a) + y * d * sin(a) for a in angles(4)]
            for h, r, d in shape
        ],
        w.tin,
    )
    lathe(
        f,
        p,
        axis,
        [(1.599, 0.023), (1.605, 0.03), (1.62, 0.029), (1.63, 0.025)],
        w.bright,
    )
    w.done(f, "Lance • shaft spearhead", "prop_r")
    f = Forge()
    for i, a in enumerate(angles(10)):
        rows = []
        for t in seq(17):
            off = y * cos(a) - x * sin(a)
            center = p + axis * (1.527 - (0.19 + 0.064 * sin(3 * a)) * t)
            center += (0.022 + 0.033 * t) * (x * cos(a) + y * sin(a)) + Y * (
                0.083 * t * t
            )
            rows.append([center + off * 0.011 * u for u in seq(4, -1, 1)])
        f.panel(rows, w.crimson if i % 2 else w.field, False)
    w.done(f, "Lance • shaft streamers", "prop_r", 0.002)


def cuirass():
    def barrel(u, v, d):
        a = tau * u
        return V(
            (
                (0.174 + 0.023 * v + 0.034 * sin(pi * v) + d) * sin(a),
                0.016 - (0.149 - 0.021 * v + 0.038 * sin(pi * v) + d) * cos(a),
                1.746 + 0.524 * v - 0.028 * v * cos(a) ** 2,
            )
        )

    w.scales("Chest | Lamellar", "spine_03", barrel, 27, 10, loop=True)
    f = Forge()
    for s in (-1, 1):

        def band(t, b, s=s):
            return barrel(
                s * (0.12 - 0.22 * t + 0.022 * b), 0.936 - 0.62 * t, 0.014 + 0.003 * s
            )

        rows = [[band(t, b) for b in seq(7, -1, 1)] for t in seq(36)]
        f.panel(rows, w.wine, False, s < 0)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.004, w.bright)
        for t in seq(11):
            f.stud(band(t, 0), 0.008, w.brass)
    w.done(f, "Chest | Cross collar", "spine_03", 0.005)
    w.medallion("Chest | Sun mirror", "spine_03", V((0, -0.171, 2.067)), -Y, 0.078)
    f = Forge()
    rows = [
        [
            V((r * sin(a), 0.019 - 0.855 * r * cos(a), h + 0.008 * sin(2 * a)))
            for a in angles(72)
        ]
        for r, h in [(0.217, 2.196), (0.197, 2.235), (0.123, 2.288), (0.106, 2.311)]
    ]
    f.panel(rows, w.field)
    for i in [0, 1, 3]:
        f.pipe(rows[i], 0.006, w.brass, True)
    w.done(f, "Chest | Brocade", "spine_03", 0.003)
    f = Forge()
    rows = [
        [V((r * sin(a), 0.016 - 0.88 * r * cos(a), h)) for a in angles(72)]
        for r, h in [(0.214, 1.746), (0.208, 1.79), (0.2, 1.852)]
    ]
    f.panel(rows, w.nut)
    for i in [0, -1]:
        f.pipe(rows[i], 0.005, w.brass, True)
    for pt in rows[1][::3]:
        f.stud(pt, 0.008, w.bright)
    w.done(f, "Lower | Girdle", "pelvis", 0.006)
    w.medallion("Lower | Clasp", "pelvis", V((0, -0.169, 1.79)), -Y, 0.054)
    for s in [-1, 1]:

        def split(u, v, d, s=s):
            a = 0.082 + u * (pi - 0.16)
            b = sin((1 - v) * pi / 2)
            return V(
                (
                    s
                    * (0.191 + (0.353 - 0.054 * u) * b + 0.023 * cos(a) * b + d)
                    * sin(a),
                    0.017 - (0.16 + 0.19 * b + d) * cos(a) - 0.13 * sin(a) ** 2 * b,
                    1.384 + 0.369 * v + 0.133 * (1 - v) * cos(a) ** 2,
                )
            )

        w.scales("Skirts • Apron", "pelvis", split, 12, 4, s < 0)


def saddle():
    for s in (-1, 1):

        def at(u, v, d=0, s=s):
            y = 0.18 + 0.388 * u + (1 - v) * (0.25 - 0.18 * u)
            x = (
                0.492
                - 0.216 * max(0, (v - 0.817) / 0.183) ** 1.65
                + 0.011 * sin(5 * v + 15 * u)
            )
            return V(
                (
                    s * (x + d),
                    y,
                    0.755 + 0.871 * v + 0.193 * (1 - v) * abs(u - 0.5) ** 1.28,
                )
            )

        f = Forge()
        rows = [[at(u, v) for u in seq(52)] for v in seq(40)]
        f.panel(rows, w.field, False, s < 0)
        for u in (0.0, 1.0):
            f.pipe([at(u, v, 0.004) for v in seq(32)], 0.009, w.bright)
        for v, r, m in [
            (0, 0.011, w.brass),
            (0.052, 0.009, w.wine),
            (0.094, 0.006, w.bright),
        ]:
            f.pipe([at(u, v, 0.008) for u in seq(42)], r, m)
        for u in seq(8):
            f.stud(at(u, 0.052, 0.016), 0.012, w.bright)
        w.done(f, "Barding • Silk drop", "", 0.004)
        w.medallion("Barding • Daystar", "", at(0.5, 0.44, 0.026), s * X, 0.101)


def dress():
    body, rig = shuo.pose()
    w.dyes("Klibanos")
    body.data.shape_keys.key_blocks["veteran"].value = 0.74
    # Preserve the dimensions at the six arm stations and both stirrups.
    kit.lacquer, kit.slate, kit.red, kit.team = w.tin, w.brass, w.wine, w.field
    kit.gilt, kit.iron, kit.dark, kit.hide = w.bright, w.tin, w.nut, w.leather
    kit.field, kit.sun = w.scales, w.medallion
    before = set(bpy.data.objects)
    w.crown(
        "Klibanos",
        (0, -0.004, 2.48),
        ("Armet • Cloud brow", "Armet • Cheek lames", "Panache • Vermilion cascade"),
    )
    cuirass()
    kontarion()
    feet = [kit.limb(rig, s, k) for s, k in [(1, "_l"), (-1, "_r")]]
    costume = set(bpy.data.objects) - before
    fitting.attach(list(costume), rig)
    collect("Klibanos · 骑枪与鳞甲", costume)
    before = set(bpy.data.objects)
    destrier.build()
    collect("Klibanos · 坐骑", set(bpy.data.objects) - before)
    before = set(bpy.data.objects)
    shuo_barding.tack(feet)
    # Remove the stock rectangular saddle flaps, retaining girths, seat and attachment bones.
    for obj in set(bpy.data.objects) - before:
        if obj.name.startswith(("Barding • Daystar", "Barding • Silk drop")):
            bpy.data.objects.remove(obj, do_unlink=True)
    saddle()
    collect("Klibanos · 金鳞马铠", set(bpy.data.objects) - before)

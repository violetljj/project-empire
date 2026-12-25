"""Civilian appointments. Mantle, banner and crescent use the actual carried frame."""

from math import cos, pi, sin
from unittest.mock import patch

import bpy
import workshop as w
import zellij
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, seq


def standard():
    from foot import clear
    from march_arms import POINTS

    clear("Sword • swallowtail Medicine", "Chest | Daystar")
    # Keep the under-collar for the neck rig, tucked under the outer cloth.
    neck = bpy.data.objects["Head | Envoy collar"]
    for v in neck.data.vertices:
        delta = min(1, max(0, (1.534 - v.co.z) / 0.07))
        v.co.x *= 1 - 0.193 * delta
        v.co.y = -0.026 + (v.co.y + 0.026) * (1 - 0.346 * delta)
    neck.data.update()
    zellij.badge("Chest | Daystar", "spine_03", V((0, -0.25, 1.344)), -Y, 0.037)
    # The teal shoulder stole also carries the field colour channel on both sides.
    f = Forge()

    def folds(t, a):
        r = 0.121 + 0.211 * (1 - t**1.47) + 0.009 * sin(10 * a + 3 * t) * (1 - t)
        return V(
            (
                r * sin(a),
                -0.029 - (0.103 + 0.119 * (1 - t)) * cos(a),
                1.334
                + t * 0.191
                + 0.112 * sin(a) ** 2 * (1 - t)
                + 0.043 * sin(a) ** 2 * sin(pi * t)
                + 0.012 * sin(7 * a) * (1 - t),
            )
        )

    fabric = [[folds(t, a) for a in angles(96)] for t in seq(34)]
    f.panel(fabric, w.field)
    for j in [0, 3, 6, -1]:
        f.pipe(fabric[j], 0.004, w.brass if j != 3 else w.ivory, True)
    for p in fabric[9][::5]:
        f.stud(p, 0.005, w.bright)
    w.done(f, "Chest | Cashmere stole", "spine_03", 0.004)
    _, _, _, point, axis = POINTS[True, -1]
    z = -V(axis).normalized()
    x = z.cross(-Y).normalized()
    y = x.cross(z)

    def pos(u, v, d=0):
        t = abs(2 * u - 1)
        scallop = (0.103 * t * t + 0.037 * sin(3 * pi * u) ** 2) * (1 - v) ** 4
        return (
            V(point)
            + z * (0.566 + 0.612 * v + scallop)
            - x * (0.034 + 0.383 * u)
            + y * (0.018 * sin(8 * u + 1.37 * v) + d)
        )

    f = Forge()
    rows = [[pos(u, v) for u in seq(76)] for v in seq(54)]
    f.panel(rows, w.ivory, False)
    for j in [0, 3, 8, -4, -1]:
        f.pipe(rows[j], 0.005, w.wine if j in [0, 8, -1] else w.brass)
        f.pipe([line[j] for line in rows], 0.004, w.wine if j in [0, -1] else w.brass)
    for u in [0.025, 0.5, 0.97]:
        f.pipe([pos(u, 1), pos(u, 1.043)], 0.009, w.leather)
    # Project the crescent onto the waving linen. Separate appliqué on either face.
    for sign in (-1, 1):

        def at(t, u, sign=sign):
            a = 0.768 + 4.747 * t
            d = 0.303 - 0.142 * u * sin(t * pi) ** 0.755
            return pos(0.504 + d * cos(a), 0.542 + 0.625 * d * sin(a), 0.007 * sign)

        crescent = [[at(t, u) for u in seq(14)] for t in seq(56)]
        f.panel(crescent, w.crimson, False, sign > 0)
        for k in (0, -1):
            f.pipe([row[k] for row in crescent], 0.002, w.brass)
        star = [
            pos(0.581 + 0.137 * cos(a), 0.542 + 0.084 * sin(a), 0.007 * sign)
            for a in angles(8)
        ]
        for p in star:
            f.pipe([pos(0.581, 0.542, 0.007 * sign), p], 0.006, w.wine)
    w.done(f, "Sword • swallowtail Medicine", "prop_r", 0.003)
    f = Forge()
    for i in range(3):
        ring = []
        for j in range(21):
            t = j / 20
            ring.append(
                [
                    V(
                        (
                            0.206 + 0.051 * sin(a),
                            -0.014 - 0.066 * i - 0.045 * cos(a),
                            0.881 + 0.133 * t,
                        )
                    )
                    for a in angles(32)
                ]
            )
        f.panel(ring, w.nut)
        for j in [0, 13, 19]:
            f.pipe(ring[j], 0.006, w.brass, True)
        f.stud(V((0.206, -0.014 - 0.066 * i, 1.017)), 0.042, w.leather)
    w.done(f, "Lower | pelvis | Reserve physic", "pelvis")


def sovereign(r):
    import king_head
    import palace
    from ranger_kit import Maker

    base = king_head.staff

    def seal(self, place, width, height):
        for i in range(8):

            def shape(a, t, i=i):
                k = 0.46 + 0.52 * t
                theta = pi * i / 4 + a * (0.252 - 0.221 * t)
                return place(k * width * cos(theta), k * height * sin(theta))

            self.grid([[shape(a, t) for a in seq(9, -1, 1)] for t in seq(12)], "gold")
        self.tube(
            [
                place(0.403 * width * cos(a), 0.403 * height * sin(a))
                for a in seq(29, 0, 2 * pi)
            ],
            0.003,
            "brass",
        )

    def sceptre(m, h):
        base(m, h)
        bpy.data.objects.remove(
            bpy.data.objects["Regent | Cross of office"], do_unlink=True
        )
        f = Forge()
        p = V((h.x, h.y, 1.693))
        zellij.crescent(f, p, X, Z, 0.051)
        f.pipe([p - 0.060 * Z, p - 0.036 * Z], 0.009, w.brass)
        w.done(f, "Regent | Cross of office", "prop_r")

    def coronation():
        center = V((0, -0.093, 1.69))
        zellij.wrap(
            r,
            center,
            (
                "Regent | Cap of maintenance",
                "Regent | Lilies",
                "Regent | Circlet jewels",
            ),
        )
        f = Forge()

        def ring(t, a):
            radius = 0.127 + 0.003 * sin(t * pi)
            return center + V(
                (
                    radius * sin(a),
                    -0.006 - radius * 1.16 * cos(a),
                    0.059 + 0.016 * sin(a) + t * (0.037 + 0.029 * cos(10 * a) ** 6),
                )
            )

        rows = [[ring(t, a) for a in angles(132)] for t in seq(16)]
        f.panel(rows, w.brass)
        for j in (0, -1):
            f.pipe(rows[j], 0.004, w.bright, True)
        for a in angles(10):
            n = V((sin(a), -cos(a), 0))
            f.stud(ring(0.61, a) + n * 0.004, 0.012, w.ochre)
        w.done(f, "Regent | Diadem", "head", 0.003)

    def collar():
        f = Forge()

        def edge(t, a):
            radius = 0.119 + 0.219 * (1 - t**1.47) + 0.012 * sin(8 * a) * (1 - t)
            return V(
                (
                    radius * sin(a),
                    -0.046 - radius * 0.731 * cos(a),
                    1.276
                    + 0.222 * t
                    + 0.138 * sin(a) ** 2 * (1 - t)
                    + 0.074 * sin(a) ** 2 * sin(pi * t)
                    + 0.014 * cos(11 * a) * (1 - t),
                )
            )

        mantle = [[edge(t, a) for a in angles(106)] for t in seq(40)]
        f.panel(mantle, w.wine)
        w.done(f, "Regent | Ermine", "spine_03", 0.005)
        f = Forge()
        for j in [0, 3, 6, -1]:
            f.pipe(mantle[j], 0.005, w.brass if j != 3 else w.ochre, True)
        for i in range(4):
            f.pipe(mantle[13 + i * 7], 0.002, w.bright, True)
        w.done(f, "Regent | Ermine welt", "spine_03")
        f = Forge()
        for side in (-1, 1):
            lines = []
            for t in seq(29):
                row = []
                for u in seq(13, -1, 1):
                    x = 0.132 - 0.139 * t + 0.026 * u
                    row.append(
                        V(
                            (
                                side * x,
                                -0.251 + 0.041 * t * t + 0.045 * abs(x),
                                1.313 - 0.223 * t + 0.023 * u,
                            )
                        )
                    )
                lines.append(row)
            f.panel(lines, w.brass, False, side == 1)
            for j in (0, -1):
                f.pipe([row[j] for row in lines], 0.004, w.bright)
            for row in lines[::4]:
                f.stud(row[6] - 0.004 * Y, 0.007, w.ochre)
        w.done(f, "Regent | Clasps", "spine_03", 0.004)

    with (
        patch.object(king_head, "staff", sceptre),
        patch.object(Maker, "cross", seal),
        patch.object(palace, "dome", coronation),
        patch.object(palace, "loros", collar),
    ):
        palace.emperor()


def fit(r, stage):
    with (
        patch.object(w, "dyes", lambda role: zellij.dyes(r, role)),
        patch.object(w, "medallion", zellij.badge),
    ):
        if r.node == "Regent":
            sovereign(r)
        elif r.node == "Friar":
            import scholar

            scholar.fit(stage)
        else:
            import crests
            import foot

            with (
                patch.object(foot, "cross", standard),
                patch.object(crests, "headpiece", zellij.wrap),
            ):
                foot.dress(r, stage, "Yao")


def review(r, stage):
    import station

    station.stance(r._replace(code="Ambrosia"), stage)

"""Carved ship's head and a pilgrim's solwheel. One carries the land, one the calendar."""

from math import cos, pi, sin, tau

import bpy
import nap as n
from mathutils import Vector as V
from regalia import Y, Z, angles, seq
from roll import out


def court(tag, stage):
    if tag == "Rune":
        return pilgrim(stage)
    import king
    import king_head
    import king_robes
    from ranger_kit import Maker

    orig = king_head.palette

    def paint():
        n.dyes(tag)
        m = orig()
        m.update(
            azure=n.kelp,
            red=n.clay,
            fur=n.snow,
            ivory=n.cream,
            brass=n.amber,
            steel=n.iron,
            grey=n.bright,
            ruby=n.blue,
            lock=n.ash,
            root=n.old,
        )
        return m

    def circlet(m):
        q = Maker(m)

        def at(a, t, d=0):
            width = 0.1 + d + 0.009 * t
            return V(
                (width * sin(a), -0.094 - (width + 0.025) * cos(a), 1.691 + 0.058 * t + 0.004 * cos(a))
            )

        q.grid([[at(a, v) for a in angles(104)] for v in seq(9)], "brass", True)
        for t in [0.01, 0.24, 0.97]:
            q.tube([at(a, t, 0.002) for a in angles(104)], 0.004, "gold", 9, True)
        king_head.done(q, "Diadem")
        q = Maker(m)
        q.grid(
            [
                [at(a, 0.844 + 0.794 * sin(t), -0.111 * (1 - cos(t))) for a in angles(90)]
                for t in seq(20, 0, pi * 0.5)
            ],
            "azure",
            True,
        )
        king_head.done(q, "Cap of maintenance")
        q = Maker(m)
        for j in range(8):
            a = tau * j / 8

            def peak(t, u, a=a, j=j):
                return at(
                    a + u * (0.368 - 0.349 * t),
                    0.78 + t * (1.645 if j % 2 == 0 else 0.966),
                    0.003 + 0.017 * t - 0.005 * abs(u),
                )

            q.grid([[peak(t, u) for u in seq(11, -1, 1)] for t in seq(18)], "brass")
            for u in (-1, 1):
                q.tube([peak(t, u) for t in seq(17)], 0.003, "gold")
            q.button(peak(0.395, 0), V((sin(a), -cos(a), 0)), 0.012, "ruby")
        king_head.done(q, "Lilies")

    def mantle(m):
        n.cape(tag, "Regent | Ermine", "spine_03", 1.559, 0.388, 0.225)
        q = Maker(m)
        for t in (0, 0.024):
            q.tube(
                [
                    V((0.23 * u, -0.046 - 0.169 * cos(1.12 * u), 1.39 + 0.082 * u * u - t))
                    for u in seq(62, -1, 1)
                ],
                0.006,
                "gold",
            )
        king_head.done(q, "Chain", "spine_03")
        n.ring("Regent | Clasps", "spine_03", V((0, -0.215, 1.369)), -Y, 0.046)

    def carved(m, h):
        q = Maker(m)
        root = V((h.x, h.y, 0))
        q.spin(
            root,
            Z,
            [
                (0, 0.017),
                (0.043, 0.021),
                (0.418, 0.015),
                (1.067, 0.018),
                (1.261, 0.018),
                (1.567, 0.022),
                (1.634, 0.032),
                (1.654, 0.005),
            ],
            "root",
            32,
        )
        king_head.done(q, "Baton", "prop_r")
        q = Maker(m)
        for z in [0.03, 0.052, 0.786, 1.017, 1.263, 1.511, 1.57, 1.594]:
            q.spin(
                root,
                Z,
                [(z - 0.013, 0.017), (z - 0.009, 0.027), (z + 0.009, 0.027), (z + 0.012, 0.019)],
                "gold",
                16,
            )
        king_head.done(q, "Ferrules", "prop_r")
        q = Maker(m)

        # Sea raven, folded wing on the lee side. Curved beak and lapis eye.
        def plumage(x, y, z):
            return root + V((x, y, 1.67 + z))

        for col, rows in [
            (
                "brass",
                [
                    (-0.071, -0.028, 0.026, 0.024),
                    (0.01, -0.05, 0.034, 0.059),
                    (0.085, -0.031, 0.066, 0.053),
                    (0.124, -0.018, 0.05, 0.033),
                    (0.143, 0.008, 0.016, 0.004),
                ],
            ),
            (
                "gold",
                [
                    (0.046, 0.122, 0.131, 0.003),
                    (0.071, 0.037, 0.136, 0.017),
                    (0.097, 0.019, 0.096, 0.029),
                    (0.11, 0.031, 0.066, 0.013),
                ],
            ),
            (
                "steel",
                [
                    (-0.04, -0.04, -0.008, 0.015),
                    (0.018, -0.119, 0.004, 0.045),
                    (0.136, -0.15, -0.076, 0.037),
                    (0.214, -0.16, -0.123, 0.012),
                    (0.238, -0.147, -0.144, 0.002),
                ],
            ),
        ]:
            q.grid(
                [
                    [plumage((a + b) / 2 + 0.5 * (b - a) * cos(u), r * sin(u), t) for u in angles(24)]
                    for t, a, b, r in rows
                ],
                col,
                True,
            )
        for s in (-1, 1):
            q.button(plumage(0.034, 0.055 * s, 0.085), Y * s, 0.012, "ruby")
            for j in range(3):
                q.tube(
                    [
                        plumage(
                            -0.059 - 0.073 * t + 0.015 * j,
                            s * (0.039 - 0.021 * t),
                            0.012 + j * 0.015 + 0.156 * t,
                        )
                        for t in seq(32)
                    ],
                    0.003,
                    "gold",
                )
        king_head.done(q, "Orb", "prop_r")

    def rune(self, center, w, h):
        for a, b in [
            ((0, -0.96), (0, 0.93)),
            ((-0.728, 0.186), (0, 0.93)),
            ((0.728, 0.186), (0, 0.93)),
            ((-0.6, -0.254), (0, 0.247)),
            ((0.6, -0.254), (0, 0.247)),
        ]:
            self.grid(
                [
                    [
                        center((a[0] + (b[0] - a[0]) * t + u) * w, (a[1] + (b[1] - a[1]) * t) * h)
                        for u in seq(6, -0.089, 0.089)
                    ]
                    for t in seq(20)
                ],
                "ivory",
            )

    Maker.cross = rune
    king_head.palette = paint
    king_head.crown = circlet
    king_head.staff = carved
    king_robes.mantle = mantle
    king.build(out.parent / "Form2", stage, stage)


def pilgrim(stage):
    import monk
    from halberd import rim, stud

    def robe(m):
        n.dyes("Rune")
        m[0], m[1], m[3], m[4], m[5], m[6] = n.clay, n.cream, n.amber, n.old, n.kelp, n.snow
        old(m)
        for d in [0.01, 0.02, 0.03]:
            rim(
                "Cord",
                "pelvis",
                n.fiber,
                [
                    V((0.203 * sin(a), -0.029 - 0.188 * cos(a), 1.034 + d + 0.029 * sin(a)))
                    for a in angles(72)
                ],
                0.007,
                19,
                True,
                False,
            )

    original = monk.panel

    def applique(label, bone, material, rows, *args, **kwargs):
        if label == "Hood":
            from regalia import paint

            material = paint("Dusk indigo", (0.061, 0.106, 0.143), 0, 0.786, 411)
        elif label == "Flory":
            # Re-weave the patch on the local tangent plane. Tapered saltire
            # ends echo the field medic without borrowing the crown's cross.
            center = rows[0][0].lerp(rows[0][-1], 0.5)
            far = rows[-1][0].lerp(rows[-1][-1], 0.5)
            x = far - center
            y = (rows[-1][-1] - rows[-1][0]).normalized() * x.length
            a = (x + y) * 0.627
            b = (y - x) * 0.68
            rows = [
                [
                    center + a * t + b * u * (0.213 + 0.126 * sin(pi * t) - 0.15 * t**3)
                    for u in seq(len(rows[0]) - 1, -1, 1)
                ]
                for t in seq(len(rows) - 1)
            ]
        return original(label, bone, material, rows, *args, **kwargs)

    monk.panel = applique
    old = monk.habit
    relic = monk.relics

    def sol(m):
        relic(m)
        z = V((-0.36, -0.3492, 1.894))
        u = V((0.946, 0.324, 0))
        for sign in [-1, 1]:
            rim(
                "Lamp",
                "prop_r",
                n.snow,
                [z + 0.096 * t * (u + Z * sign) * 0.707 for t in seq(28, -1, 1)],
                0.011,
                14,
                False,
                False,
            )
        stud("Lamp eye", "prop_r", z, 0.024, n.amber)
        for a in angles(8):
            ray = u * cos(a) + Z * sin(a)
            rim("Notch", "prop_r", n.bright, [z + ray * t for t in [0.093, 0.115]], 0.007, 2)

    monk.habit = robe
    monk.relics = sol
    import monk_relics

    oldrim = monk_relics.rim

    def sun(label, bone, mat, points, *args, **kwargs):
        if label == "Pendant":
            u = points[-1] - points[0]
            if u.length < 0.048:
                return
            v = Y.cross(u).normalized() * 0.021
            points = [points[0] + u * (0.5 - 0.5 * cos(a)) + v * sin(a) for a in seq(42, 0, tau)]
            args = (0.004, 14)
        return oldrim(label, bone, mat, points, *args, **kwargs)

    monk_relics.rim = sun
    monk.main(out.parent / "Guard", stage)
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(("Watch / Reliquary", "Watch / Jewel", "Watch / Pearl", "Watch / Boss")):
            ob.hide_render = True
        if ob.name.startswith(("Watch / Hood", "Watch / Shadow", "Watch / Piping")):
            for v in ob.data.vertices:
                factor = max(0, (v.co.z - 1.63) / 0.242)
                v.co.y += 0.083 * factor
                v.co.z += 0.043 * factor * factor

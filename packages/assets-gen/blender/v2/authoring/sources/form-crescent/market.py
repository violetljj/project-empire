"""Crescent guilds. Use the six calibrated grip stations, not the old meshes."""

from math import cos, pi, sin, tau
from unittest.mock import patch

import bpy
import infantry
import workshop as w
import zellij
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def gate():
    """Hammered octagon with recessed blue-green panels and a raised gilt star."""
    from march_arms import POINTS

    c = V(POINTS[True, 1][3]) - Y * 0.163 - Z * 0.067

    def pt(a, t, d=0):
        k = t * cos(pi / 8) / cos((a + pi / 8) % (pi / 4) - pi / 8)
        return c + V((0.255 * k * cos(a), 0.064 * k * k - d, 0.339 * k * sin(a)))

    f = Forge()
    for mat, inner, d in [(w.ochre, True, 0), (w.leather, False, -0.026)]:
        f.panel(
            [[pt(a, r, d) for a in angles(112)] for r in seq(30, 0.004, 1)],
            mat,
            True,
            inner,
        )
    for i, a in enumerate(angles(8)):
        rows = []
        for t in seq(23):
            line = []
            for v in seq(14, -1, 1):
                u = 0.38 + 0.456 * t + 0.119 * (1 - abs(v)) * (t - 0.51)
                line.append(pt(a + pi / 8 + v * (0.245 - 0.194 * t * t), u, 0.014))
            rows.append(line)
        f.panel(rows, w.field if i % 2 else w.wine, False, True)
        for j in [0, -1]:
            f.pipe([row[j] for row in rows], 0.004, w.bright)
        f.pipe([pt(a, u, 0.012) for u in seq(19, 0.247, 0.923)], 0.008, w.brass)
        f.stud(pt(a, 0.757, 0.013), 0.019, w.brass)
        f.stud(pt(a, 0.757, 0.022), 0.012, w.bright)
    w.done(f, "Escutcheon • Beast", "prop_l")
    f = Forge()
    for t, d, r, m in [
        (1, -0.013, 0.019, w.brass),
        (0.971, 0.004, 0.007, w.bright),
        (0.884, 0.005, 0.005, w.brass),
        (0.36, 0.006, 0.007, w.brass),
    ]:
        f.pipe([pt(a, t, d) for a in angles(128)], r, m, True)
    for a in angles(32):
        f.stud(pt(a, 0.928, 0.004), 0.008, w.bright)
    for j in [0, 1]:
        outline = []
        for i, a in enumerate(angles(16)):
            outline.append(
                pt(a, (0.675 if i % 2 == 0 else 0.367) - 0.048 * j, 0.02 - 0.005 * j)
            )
        f.pipe(outline, 0.006 if j else 0.011, w.bright if j else w.brass, True)
    w.done(f, "Escutcheon • vermilion rim", "prop_l")
    zellij.badge("Escutcheon • knocker", "prop_l", c - 0.019 * Y, -Y, 0.108)
    f = Forge()
    grip = V(POINTS[True, 1][3])
    for s in (-1, 1):
        p = grip + 0.113 * s * Z
        q = p - (0.136 if s < 0 else 0.122) * Y
        f.pipe([p, p - 0.052 * Y, q], 0.014, w.brass, n=16)
        f.stud(q, 0.025, w.nut)
    f.pipe([grip + t * Z for t in seq(22, -0.117, 0.117)], 0.0145, w.nut, n=24)
    f.pipe(
        [
            grip + t * Z + 0.0145 * (X * cos(574 * t) + Y * sin(574 * t))
            for t in seq(346, -0.107, 0.107)
        ],
        0.0012,
        w.bright,
    )
    w.done(f, "Escutcheon • grip", "prop_l")


HARNESS = infantry.harness


def lance(heavy):
    """Split indigo apron, star cutouts and short falcon-feather flanges on the socket."""
    from motion_arms import STAFF

    HARNESS(heavy)
    f = Forge()
    for s in [-1, 1]:
        rows = []
        for v in seq(32):
            row = []
            for t in seq(27):
                a = 0.064 + 0.776 * t
                low = 0.619 + 0.079 * t + 0.016 * cos(t * tau)
                row.append(
                    V(
                        (
                            s * (0.296 - 0.067 * v) * sin(a),
                            -0.029
                            - (0.238 - 0.051 * v + 0.007 * sin(6 * a + v)) * cos(a),
                            low + (1.034 - low) * v,
                        )
                    )
                )
            rows.append(row)
        f.panel(rows, w.under, False, s < 0)
        for j in [0, 2, 6]:
            f.pipe(rows[j], 0.004, w.brass if j != 2 else w.ochre)
        for k in [0, -1]:
            f.pipe([row[k] for row in rows], 0.005, w.brass)
        for j in [9, 16, 23, 30]:
            f.pipe(
                [rows[j][1], rows[j + 1][3], rows[j][5], rows[j - 1][3]],
                0.003,
                w.bright,
                True,
            )
    w.done(f, "Q · Zellij apron", "pelvis", 0.004)
    f = Forge()
    c = V((STAFF[0], STAFF[1], 2.121))
    lathe(
        f,
        c,
        Z,
        [
            (-0.128, 0.019),
            (-0.119, 0.023),
            (-0.106, 0.022),
            (-0.013, 0.021),
            (0.014, 0.025),
        ],
        w.brass,
        32,
    )
    f.pipe(
        [
            c + V((0.022 * sin(a), 0.022 * cos(a), -0.106 + 0.00233 * a))
            for a in seq(143, 0, 39)
        ],
        0.003,
        w.ochre,
    )
    for s in [-1, 1]:
        f.panel(
            [
                [
                    c
                    + V(
                        (
                            s * (0.02 + 0.019 * t + 0.014 * t * t)
                            + 0.012 * sin(t * pi) * cos(a),
                            0.005 * sin(a),
                            0.027 + 0.081 * t,
                        )
                    )
                    for a in angles(16)
                ]
                for t in seq(13)
            ],
            w.brass,
        )
    w.done(f, "Q · Zellij Branch ferrule", "prop_r")


def scarf():
    f = Forge()
    for row in range(2):

        def point(a, t, row=row):
            flare = (1 - t) * (0.091 - 0.008 * row)
            return V(
                (
                    (0.118 + flare + 0.007 * sin(a * 6 + t)) * sin(a),
                    -0.044
                    - (0.113 + 0.693 * flare + 0.006 * cos(a * 5 - 0.46)) * cos(a),
                    1.306
                    + 0.116 * t
                    + 0.015 * row
                    + 0.057 * (1 - t) * sin(a + 0.87) ** 2
                    + 0.009 * sin(3 * a + 4 * t),
                )
            )

        cloth = [[point(a, t) for a in angles(108)] for t in seq(20)]
        f.panel(cloth, w.wine if row else w.under)
        f.pipe(cloth[0], 0.005, w.brass, True)
        f.pipe(cloth[-1], 0.005, w.ivory, True)
        for p in cloth[2][::6]:
            f.stud(p, 0.004, w.bright)
    w.done(f, "Yan / shoulder", "spine_02", 0.003)


def fit(r, stage):
    # Keep the role's bone labels even on names shared with another culture.
    from contextlib import ExitStack

    with ExitStack() as stack:

        def replace(obj, name, fn):
            stack.enter_context(patch.object(obj, name, fn))

        def cap(_, center, names):
            zellij.wrap(r, center, names)
            if r.node == "Archer":
                scarf()

        replace(w, "crown", cap)
        replace(w, "dyes", lambda role: zellij.dyes(r, role))
        replace(w, "medallion", zellij.badge)
        if r.code == "Rumh":
            replace(infantry, "harness", lance)
        elif r.code == "Turs":
            import swords

            replace(swords, "shield", gate)
        elif r.code == "Suq":
            import guild

            guild.install(replace)
        elif r.code == "Qand":
            import guild

            guild.gunsmith(replace)
        elif r.code == "Harba":
            import guild

            guild.saddler(replace)
        infantry.make(r.base, stage)
        if r.code == "Qaws":
            horn = bpy.data.materials.get("Ox horn")
            if horn:
                for o in bpy.data.objects:
                    if o.name.startswith("Longbow"):
                        for slot in o.material_slots:
                            if slot.material == horn:
                                slot.material = paint(
                                    "Qamar • recurved ibex",
                                    (0.672, 0.46, 0.272),
                                    0.05,
                                    0.399,
                                    381,
                                )

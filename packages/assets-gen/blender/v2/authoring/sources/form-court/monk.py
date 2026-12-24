"""Ash and gold • fit a split cistercian habit to the male V2 master.
blender -b -t 3 --factory-startup --python-exit-code 1 -P monk.py -- GUARD STAGE
"""

import json
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

here = Path(__file__).parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-crown"), str(here.parent / "form-guard")]
from extract import extract
from forge import configure, package, view
from halberd import cuts, panel, rim, seq, stud
from halberd_fit import conceal, posture, stride, tilt
from sentinel_mail import paint

from monk_relics import relics


def habit(m):
    wool, ivory, blue, gold, dark, lining = m[:6]
    angles = seq(144, -pi, pi)[:-1]

    def alb(a, t):
        # Bloused linen falling into the belt, drawn in towards the neck.
        fold = (
            0.006 * cos(16 * a + 0.25 * sin(t * 9))
            + 0.003 * sin(7 * a + t * 8)
            + 0.006 * sin(37 * t + 3 * sin(5 * a)) * (1 - t)
        )
        f = sin(t * 2.84)
        return V(
            (
                (0.166 + 0.047 * f - 0.095 * t**9 + fold) * sin(a),
                -0.024 - (0.125 + 0.024 * f - 0.048 * t**9 + fold) * cos(a),
                1.035 + 0.43 * t,
            )
        )

    panel(
        "Alb", "spine_03", wool, [[alb(a, t) for a in angles] for t in seq(52)], (19, 54), True, thick=0.004
    )

    def hem(a, t, e=0):
        # Hem follows the calf and opens over the lead toe, not a conical bell.
        fall = 1 - t
        pleat = 0.013 * cos(17 * a + 0.52 * sin(5 * t + 2 * a)) + 0.005 * cos(29 * a + sin(7 * a + 3 * t))
        flutter = 0.006 * cos(a * 7 + t * 5)
        w = 0.157 + 0.098 * fall**0.62 + 0.023 * sin(pi * fall**0.59) + pleat + e
        r = 0.121 + 0.078 * fall**0.77 + 0.021 * sin(pi * fall) + pleat + e
        x = w * sin(a)
        y = -0.022 + 0.054 * fall**2 - (r + 0.036 * fall * max(cos(a), 0)) * cos(a) - 0.103 * fall * sin(a)
        return V((x, y, 0.18 + 0.903 * t + fall**4 * (flutter + 0.035 * abs(cos(a)) ** 5)))

    panel(
        "Inner",
        "skirt",
        lining,
        [[hem(a, t, -0.017) - V((0, 0, 0.021 * (1 - t))) for a in angles] for t in seq(29)],
        (13, 41),
        True,
        thick=0.005,
    )
    for side in [-1, 1]:

        def flap(u, t, side=side):
            gap = 0.016 + 0.10 * (1 - t) ** 3
            a = side * (gap + u * (pi - 2 * gap))
            return hem(a, t)

        panel(
            "Leaf",
            "skirt",
            ivory,
            [[flap(u, t) for u in seq(110)] for t in seq(55)],
            (22, 46),
            flip=side < 0,
            thick=0.006,
        )
        for t in [0.008, 0.038]:
            rim("Weft", "skirt", wool, [flap(u, t) for u in seq(92)], 0.0045, 39)
        for e in (0, 1):
            rim("Weft", "skirt", wool, [flap(e, t) for t in seq(53)], 0.004, 19)

        def stole(u, t, side=side):
            a = side * (0.031 + 0.28 * t + 0.40 * u)
            p = hem(a, t, 0.012)
            p.z += 0.074 * (1 - t) ** 3
            return p

        panel(
            "Stole",
            "skirt",
            blue,
            [[stole(u, t) for u in seq(30)] for t in seq(47)],
            (19, 11),
            flip=side < 0,
            thick=0.003,
        )
        for u in [0, 1]:
            rim("Orphrey", "skirt", gold, [stole(u, t) for t in seq(44)], 0.0048, 23)
        for t in [0.012, 0.04, 0.183]:
            rim("Orphrey", "skirt", gold, [stole(u, t) for u in seq(32)], 0.005, 9)
        for j in range(4):
            for q in [-1, 1]:
                rim(
                    "Fret",
                    "skirt",
                    gold,
                    [stole(0.5 + q * 0.35 * sin(pi * w), 0.245 + 0.112 * (j + w)) for w in seq(18)],
                    0.0017,
                    6,
                )

        def embroidery(t, u, side=side, stole=stole):
            p = stole(u, t)
            return p + V((side * 0.004, -0.005, 0))

        for k in range(4):

            def emblem(t, u, k=k, embroidery=embroidery):
                x = 0.035 * t
                y = u * (0.008 + 0.007 * t**3)
                b = k * pi / 2
                return embroidery(
                    0.112 + (x * sin(b) + y * cos(b)) / 0.705, 0.5 + (x * cos(b) - y * sin(b)) / 0.098
                )

            panel(
                "Flory",
                "skirt",
                ivory,
                [[emblem(t, u) for u in seq(6, -1, 1)] for t in seq(10)],
                (4, 4),
                flip=side > 0,
                thick=0.002,
            )

        def strip(u, t, side=side):
            a = side * (0.325 + 0.374 * u + 0.08 * sin(pi * t))
            return alb(a, t) + V((0.009 * sin(a), -0.012 * cos(a), 0))

        panel(
            "Scarf",
            "spine_03",
            blue,
            [[strip(u, t) for u in seq(25)] for t in seq(47, 0, 0.9)],
            (14, 9),
            flip=side < 0,
            thick=0.003,
        )
        for u in [0, 1]:
            rim("Orphrey", "spine_03", gold, [strip(u, t) for t in seq(32, 0, 0.9)], 0.004, 16)

    def belt(a, t):
        return V(
            (
                (0.209 + 0.003 * cos(t * 6)) * sin(a),
                -0.022 - (0.173 + 0.021 * max(0, -cos(a)) + 0.003 * cos(t * 6)) * cos(a),
                1.02 + 0.066 * t + 0.012 * sin(a + 0.68),
            )
        )

    panel(
        "Girdle", "pelvis", dark, [[belt(a, t) for a in angles] for t in seq(12)], (5, 44), True, thick=0.005
    )
    for t in [0.1, 0.9]:
        rim("Thread", "pelvis", wool, [belt(a, t) for a in angles], 0.0017, 40, True)
    rim(
        "Buckle",
        "pelvis",
        gold,
        [V((0.043 * x, -0.203, 1.062 + 0.035 * z)) for x, z in [(-1, -1), (1, -1), (1, 1), (-1, 1)]],
        0.006,
        4,
        True,
    )
    for a in [-0.42, 0.42, -0.73, 0.73]:
        stud("Nail", "pelvis", belt(a, 0.5), 0.006, gold)
    for s in [-1, 1]:
        elbow, wrist = map(
            V,
            [[0.2589, 0.0099, 1.1797], [0.3125, -0.0501, 0.9242]]
            if s > 0
            else [[-0.2729, -0.0003, 1.1827], [-0.3697, -0.2484, 1.1542]],
        )
        shoulder = V((s * 0.1939, -0.0201, 1.4296))
        side = "_l" if s > 0 else "_r"
        for top, a, b in [(True, shoulder, elbow), (False, elbow, wrist)]:
            axis = (b - a).normalized()
            x = axis.orthogonal().normalized()
            y = axis.cross(x)

            def sleeve(r, t, a=a, b=b, top=top, x=x, y=y, axis=axis):
                radius = (
                    0.070
                    + 0.009 * sin(pi * t)
                    + 0.003 * cos(9 * r + 4 * t)
                    + 0.004 * sin(26 * t + 2 * cos(3 * r + t * 4))
                )
                if top:
                    radius *= 0.38 + 0.51 * min(1, t * 2.85) + 0.11 * t**3
                if not top:
                    radius += 0.005 - 0.035 * t**5
                return (
                    a.lerp(b, t)
                    + axis * ((0.026 if top else -0.048) * (1 - t) + (0.061 if top else 0.022) * t)
                    + radius * (x * cos(r) + y * sin(r))
                )

            group = ("upperarm" if top else "lowerarm") + side
            panel(
                "Sleeve",
                group,
                wool,
                [[sleeve(r, t) for r in angles] for t in seq(55)],
                (16, 26),
                True,
                thick=0.005,
            )
            if not top:

                def cuff(r, t, sleeve=sleeve, x=x, y=y):
                    return sleeve(r, t) + (x * cos(r) + y * sin(r)) * 0.005

                panel(
                    "Cuff",
                    group,
                    blue,
                    [[cuff(r, t) for r in angles] for t in seq(10, 0.79, 0.973)],
                    (5, 24),
                    True,
                    thick=0.004,
                )
                for t in [0.80, 0.956]:
                    rim("Orphrey", group, gold, [cuff(r, t) for r in angles], 0.004, 20, True)


def cowl(m):
    wool, ivory, blue, gold, _dark, lining = m[:6]
    angles = seq(128, -pi, pi)[:-1]

    def cape(a, t):
        f = (1 - t) ** 0.43
        pleat = 0.006 * cos(13 * a + 2 * t) + 0.003 * sin(27 * a)
        return V(
            (
                (0.112 + 0.25 * f + pleat + 0.017 * sin(pi * f)) * sin(a),
                -0.024
                + 0.055 * f * abs(sin(a)) ** 2
                - (
                    0.095
                    + 0.111 * f
                    + 0.049 * f * max(-cos(a), 0) * abs(sin(a))
                    + 0.008 * sin(pi * f)
                    + pleat
                )
                * cos(a),
                1.226
                + 0.27 * t
                + 0.048 * abs(cos(a)) * f
                - 0.044 * max(0, -cos(a)) ** 3 * f
                + 0.008 * sin(5 * a + 0.7) * f,
            )
        )

    panel(
        "Mantilla",
        "spine_03",
        blue,
        [[cape(a, t) for a in angles] for t in seq(41)],
        (16, 55),
        True,
        thick=0.008,
    )
    for t, r, mat in [(0.018, 0.006, gold), (0.061, 0.003, ivory)]:
        rim("Cape hem", "spine_03", mat, [cape(a, t) for a in angles], r, 47, True)
    for j in [0, pi]:

        def badge(t, u, j=j):
            p = cape(j + u / 0.297, t)
            p.y -= 0.011 * cos(j)
            return p

        for i in range(4):

            def cross(t, u, badge=badge, i=i):
                x = 0.047 * t
                y = (0.011 + 0.01 * t**3) * u
                b = i * pi / 2
                return badge(0.314 + (x * sin(b) + y * cos(b)) * 4.13, x * cos(b) - y * sin(b))

            panel(
                "Flory",
                "spine_03",
                ivory,
                [[cross(t, u) for u in seq(8, -1, 1)] for t in seq(19)],
                (5, 6),
                flip=True,
                thick=0.003,
            )

    def hood(a, t):
        # Open pear-shaped visor rolling over the brow into a folded cowl.
        r = sin(t * pi) ** 0.69
        w = (0.082 + 0.061 * r + 0.011 * (1 - cos(a)) + 0.005 * cos(9 * a + 5 * t)) * (1 - 0.995 * t**5)
        h = (0.124 + 0.071 * r + 0.004 * sin(a * 11)) * (1 - 0.998 * t**5)
        return V(
            (
                w * sin(a),
                -0.139
                + 0.297 * t
                - 0.046 * max(cos(a), 0) ** 3 * (1 - t) ** 2
                + 0.012 * sin(a * 4 + t * 9) * r,
                1.626 - 0.041 * t + h * cos(a) + 0.012 * r * max(cos(a), 0),
            )
        )

    panel("Hood", "head", ivory, [[hood(a, t) for a in angles] for t in seq(64)], (21, 45), True, thick=0.006)
    for t, r, mat in [(0, 0.008, wool), (0.023, 0.0031, gold), (0.058, 0.0028, wool)]:
        rim("Piping", "head", mat, [hood(a, t) for a in angles], r, 42, True)

    def edge(a, t):
        p = hood(a, 0)
        return p.lerp(V((0.06 * sin(a), -0.082, 1.639 + 0.094 * cos(a))), t)

    panel(
        "Shadow",
        "head",
        lining,
        [[edge(a, t) for a in angles] for t in seq(13)],
        (5, 42),
        True,
        flip=True,
        thick=0.002,
    )
    for k in range(3):

        def shawl(a, t, k=k):
            f = sin(pi * t)
            w = 0.141 + 0.025 * f + 0.017 * k + 0.017 * max(-cos(a), 0)
            return V(
                (
                    w * sin(a),
                    -0.026 - (w + 0.012 + 0.002 * cos(13 * a)) * cos(a),
                    1.493 + 0.060 * t - 0.018 * k - 0.031 * max(cos(a), 0) ** 4 + 0.024 * sin(a + k),
                )
            )

        panel(
            "Fold",
            "neck_01",
            ivory,
            [[shawl(a, t) for a in angles] for t in seq(24)],
            (8, 41),
            True,
            thick=0.006,
        )
        rim("Piping", "neck_01", wool, [shawl(a, 0.1) for a in angles], 0.004, 37, True)
    stud("Morse", "neck_01", V((0.157, -0.176, 1.441)), 0.031, gold)


def main(source, stage):
    bpy.ops.wm.open_mainfile(filepath=str(source / "Spear.blend"))
    scene = bpy.context.scene
    for o in list(scene.objects):
        if (
            o.type == "MESH"
            and not o.hide_render
            and not (
                o.name in ("M.Body", "Brow", "Iris", "Head | cropped beard")
                or "Leather shoe" in o.name
                or "Breeches" in o.name
                or "Campaign boot" in o.name
            )
        ):
            bpy.data.objects.remove(o, do_unlink=True)
    m = [
        paint("Monastic linen", (0.504, 0.372, 0.214), 0, 0.82, 500),
        paint("Vellum", (0.814, 0.714, 0.533), 0, 0.76, 600),
        paint("Marian blue", (0.025, 0.069, 0.221), 0, 0.62, 490),
        paint("Aureole", (0.812, 0.431, 0.081), 0.82, 0.302, 275),
        paint("Bog oak", (0.133, 0.041, 0.015), 0, 0.57, 310),
        paint("Habit lining", (0.157, 0.092, 0.053), 0, 0.84),
        paint("Lapis", (0.014, 0.136, 0.224), 0.45, 0.196),
    ]
    body = bpy.data.objects["M.Body"]
    for p in body.data.polygons:
        p.material_index = 0
    rig = bpy.data.objects["M.Rig"]
    posture(scene.objects)
    package("06 • Friar", rig, lambda: (habit(m), cowl(m), relics(m)))
    stride(scene.objects)
    tilt(rig)
    conceal(body)
    configure(scene, "Monk")
    view(scene, (-0.066, -0.09, 1.002), 26, 3, 2.197, 840, 1230)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / "Monk.blend"), compress=True)
    extract(stage, stage, "Monk")
    for ext in [".npz", ".json"]:
        (stage / ("MonkSource" + ext)).replace(stage / ("SpearSource" + ext))
    (stage / "cut.json").write_text(json.dumps(cuts))


if __name__ == "__main__":
    main(*map(Path, sys.argv[sys.argv.index("--") + 1 :]))

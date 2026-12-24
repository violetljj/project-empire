"""Crown atelier • engraved axe, fluted cuirass and a horsehair sallet.
Blender -b -t 4 --factory-startup --python-exit-code 1 -P halberd.py -- <Guard> <output> <stage>
"""

import json
import sys
from math import cos, exp, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "form-guard"))
from extract import extract
from forge import configure, package
from sentinel_mail import Forge, mail, paint

sys.path.insert(0, str(Path(__file__).parent))
from halberd_fit import conceal, posture, stride, tilt
from halberd_panoply import panoply

steel = gold = dark = blue = linen = blade = azure = None
cuts = {}


def seq(n, lo=0, hi=1):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def panel(name, joint, mat, rows, size, loop=False, flip=False, thick=0, trim=False):
    data = Forge().panel(rows, mat, loop, flip)
    part = data.finish("Watch / " + name, thick)
    rig = (
        "upperarm_" + joint[-1] if joint.startswith("pauldron") else ("pelvis" if joint == "skirt" else joint)
    )
    part["joint"] = rig
    cuts[part.name] = (joint, len(rows[0]), size, loop, trim)
    return part


def rim(name, joint, mat, path, radius, segments, loop=False, trim=True):
    data = Forge()
    data.pipe(path, radius, mat, loop)
    part = data.finish("Watch / " + name)
    part["joint"] = (
        "upperarm_" + joint[-1] if joint.startswith("pauldron") else ("pelvis" if joint == "skirt" else joint)
    )
    cuts[part.name] = (joint, 8, (segments + 1, 4), True, trim)
    return part


def stud(name, joint, q, r=0.005, mat=None):
    data = Forge()
    data.stud(q, r, mat or gold)
    part = data.finish("Watch / " + name)
    part["joint"] = joint if joint != "skirt" else "pelvis"
    cuts[part.name] = (joint, 12, (4, 5), True, True)


def weapon():
    # The spindle axis is exactly the one passing through the curled right hand.
    o = V((-0.3600, -0.3492, 2.055))
    x = V((-0.957, 0.29, 0))
    y = V((-0.29, -0.957, 0))
    z = V((0, 0, 1))

    def line(t, u, s):
        # Two separate curved fullers and a honed edge.
        h = t * 0.233
        a = 0.012 + 0.113 * (1 - exp(-13 * t * t))
        b = 0.236 - 0.112 * t * t
        d = 0.001 + (0.016 - 0.009 * t * t) * (1 - u**3) * (1 - 0.29 * exp(-(((u - 0.24) / 0.1) ** 2)))
        return o + x * (a + (b - a) * u) + z * h + y * s * d

    for side in (-1, 1):
        for left, right, material in [(0, 0.735, steel), (0.735, 1, blade)]:
            panel(
                "Luna",
                "prop_r",
                material,
                [[line(t, u, side) for u in seq(14, left, right)] for t in seq(80, -0.999, 0.999)],
                (29, 5 if left == 0 else 3),
                flip=side > 0,
            )
        for u, r in [(0.125, 0.0025), (0.647, 0.002)]:
            rim("Damascene", "prop_r", gold, [line(t, u, side) for t in seq(68, -0.931, 0.931)], r, 21)
        for t in (-0.54, -0.32, 0, 0.32, 0.54):
            stud("Rosette", "prop_r", line(t, 0.4, side), 0.006)

        # The back hook has a scalloped heel and a point just below the strike axis.
        def beak(t, u, side=side):
            return (
                o
                - x * (0.008 + 0.142 * t)
                + y * side * (0.013 * (1 - t) + 0.0004) * sin(u * pi)
                + z * (0.028 * sin(t * pi) - 0.043 * t**4 + (u - 0.5) * 0.066 * (1 - 0.998 * t))
            )

        panel(
            "Raven", "prop_r", steel, [[beak(t, u) for u in seq(10)] for t in seq(29)], (12, 5), flip=side > 0
        )
        rim("Beak chase", "prop_r", gold, [beak(t, 0.5) for t in seq(31, 0, 0.78)], 0.0023, 9)
    panel(
        "Luna return",
        "prop_r",
        dark,
        [[line(t, 0, s) for t in seq(80, -0.999, 0.999)] for s in [-1, 1]],
        (2, 29),
    )
    for height, radius in [(1.972, 0.027), (2.004, 0.025), (2.091, 0.024)]:
        rim(
            "Ferrule",
            "prop_r",
            gold,
            [o + V((radius * cos(a), radius * sin(a), height - o.z)) for a in seq(40, 0, tau)[:-1]],
            0.004,
            14,
            True,
        )
    panel(
        "Collar",
        "prop_r",
        dark,
        [
            [o + V((r * cos(a), r * sin(a), h)) for a in seq(48, 0, tau)[:-1]]
            for h, r in [
                (-0.09, 0.019),
                (-0.08, 0.027),
                (-0.06, 0.027),
                (-0.04, 0.023),
                (0.04, 0.025),
                (0.057, 0.02),
            ]
        ],
        (6, 16),
        True,
    )
    for s in [-1, 1]:
        stud("Pin", "prop_r", o + y * 0.024 * s, 0.012)


def helmet():
    angles = seq(96, -pi, pi)[:-1]

    def casque(a, t):
        r = cos(1.563 * t)
        flare = max(0, -cos(a))
        ridge = 0.007 * exp(-((a / 0.078) ** 2)) + 0.0019 * cos(12 * a)
        return V(
            (
                (0.102 + ridge) * r * sin(a),
                -0.045 - (0.134 + 0.012 * flare**2 * (1 - t) ** 5 + ridge) * cos(a) * r,
                1.648
                + 0.165 * sin(t * pi * 0.5)
                + r
                * (
                    0.031 * cos(a)
                    + 0.012 * max(0, cos(a)) ** 3
                    + 0.019 * exp(-abs(a) * 6)
                    - 0.043 * flare**2 * (1 - t) ** 3
                ),
            )
        )

    panel(
        "Sallet",
        "head",
        steel,
        [[casque(a, t) for a in angles] for t in seq(50)],
        (15, 42),
        True,
        thick=0.005,
    )
    for t, r, m in [(0, 0.0052, gold), (0.027, 0.002, dark)]:
        rim("Sallet edge", "head", m, [casque(a, t) for a in angles], r, 42, True)
    for a in [0, -0.91, 0.91, -2.01, 2.01]:
        rim("Helmet rib", "head", gold, [casque(a, t) for t in seq(38)], 0.006 if a == 0 else 0.003, 12)
    for a in seq(15, -1.5, 1.5):
        stud("Pin", "head", casque(a, 0.053), 0.0033)

    # An open armet. A curved hinge follows each cheek without closing over
    # the chin; a separate chain standard protects the throat.
    def cheek(t, u):
        a = 0.796 + 0.175 * t + (tau - 2 * (0.796 + 0.175 * t)) * u
        r = 0.082 + 0.016 * t
        return V(
            (
                r * sin(a),
                -0.056 - (0.104 + 0.014 * t) * cos(a),
                1.574
                + 0.024 * cos(a)
                + 0.100 * t
                - 0.038 * exp(-(((abs(a - pi) - 2.2) / 0.365) ** 2)) * (1 - t),
            )
        )

    panel("Bevor", "head", steel, [[cheek(t, u) for u in seq(72)] for t in seq(24)], (7, 30), thick=0.004)
    rim("Visor edge", "head", gold, [cheek(0, u) for u in seq(72)], 0.0032, 24)
    for u in [0, 1]:
        rim("Visor edge", "head", gold, [cheek(t, u) for t in seq(20)], 0.0036, 8)
        stud("Hinge", "head", cheek(0.68, 0.081 + u * 0.838), 0.010)

    def collar(a, t):
        r = 0.089 + 0.116 * (1 - t) ** 1.38
        # Repousse pocket over the rear tabard seam; do not widen the collar at the neck.
        backing = 0.012 * max(0, -cos(a)) ** 4 * (1 - t) ** 1.5
        return V(
            (
                r * sin(a),
                -0.023 - 0.012 * t - (r - (0.041 + 0.028 * max(-cos(a), 0)) * (1 - t)) * cos(a) + backing,
                1.358 + 0.138 * t + (1 - t) * 0.083 * abs(sin(a)),
            )
        )

    panel(
        "Gorget",
        "neck_01",
        steel,
        [[collar(a, t) for a in angles] for t in seq(28)],
        (8, 39),
        True,
        thick=0.004,
    )
    for t, r in [(0, 0.004), (0.077, 0.0024), (1, 0.004)]:
        rim("Gorget edge", "neck_01", gold, [collar(a, t) for a in angles], r, 36, True)

    def throat(a, t):
        return V(
            (
                (0.084 - 0.014 * sin(t * pi)) * sin(a),
                -0.024 - 0.023 * t - (0.079 - 0.007 * sin(t * pi) + 0.004 * t) * cos(a),
                1.452 + 0.131 * t,
            )
        )

    panel(
        "Throat",
        "neck_01",
        dark,
        [[throat(a, t) for a in angles] for t in seq(26)],
        (6, 26),
        True,
        thick=0.003,
    )
    rings = mail("Throat links", [[throat(a, t) for a in seq(44, 0, tau)[:-1]] for t in seq(14, 0.26, 0.986)])
    rings["joint"] = "neck_01"
    # A swept blue crest of overlapping, tapered locks, socketed in a gilded torse.
    for j in range(16):
        angle = tau * j / 16

        def point(t, u, angle=angle):
            f = sin(pi * t) ** 0.57
            w = (0.011 + 0.030 * f) * (1 - 0.948 * t**6)
            drift = 0.009 * sin(7 * t + angle)
            return V(
                (
                    0.006 + 0.091 * t + w * sin(angle + u * 0.6) + drift * f,
                    -0.063 + 0.299 * t**1.52 + (w * cos(angle + u * 0.6)) * cos(pi * t),
                    1.814
                    + 0.125 * sin(t * 3.08)
                    + w * cos(angle + u * 0.6) * sin(pi * t)
                    + 0.026 * t * sin(3 * angle),
                )
            )

        panel(
            "Plume",
            "head",
            azure if j % 3 == 0 else blue,
            [[point(t, u) for u in seq(8, -1, 1)] for t in seq(38)],
            (17, 4),
            flip=True,
            thick=0.001,
        )
        for side in (-0.44, 0, 0.44):
            path = [
                point(t, side)
                + V(
                    (
                        0.0019 * sin(angle),
                        0.0019 * cos(angle) * cos(pi * t),
                        0.0019 * cos(angle) * sin(pi * t),
                    )
                )
                for t in seq(39, 0.032, 0.956)
            ]
            data = Forge()
            data.pipe(path, 0.00128, blue if j % 2 else azure)
            part = data.finish("Feather / filament")
            part["joint"] = "head"
    stud("Torse", "head", V((0, -0.06, 1.816)), 0.031)


def build(source, out, stage):
    global steel, gold, dark, blue, linen, blade, azure
    bpy.ops.wm.open_mainfile(filepath=str(source / "Spear.blend"))
    scene = bpy.context.scene
    for o in list(scene.objects):
        if "cropped beard" in o.name:
            continue
        if o.name.startswith(("Chest |", "Head |", "Spear • cross", "Spear • swallowtail")) or any(
            part in o.name for part in ("Purse", "Campaign boot")
        ):
            bpy.data.objects.remove(o, do_unlink=True)
    steel = paint("Crown iron", (0.33, 0.35, 0.416), 0.84, 0.355, 281, 0.21)
    gold = paint("Crown brass", (0.655, 0.336, 0.069), 0.8, 0.32, 335, 0.23)
    dark = paint("Blued iron", (0.043, 0.048, 0.062), 0.71, 0.446, 273)
    blue = paint("Torse", (0.018, 0.039, 0.151), 0, 0.73, 782, 0.21)
    azure = paint("Aster", (0.04, 0.08, 0.196), 0, 0.73, 800)
    linen = paint("Crown ivory", (0.82, 0.75, 0.559), 0.10, 0.49, 370, 0.17)
    blade = paint("Lunar edge", (0.8, 0.82, 0.88), 0.79, 0.23, 400, 0.12)
    posture(scene.objects)
    package(
        "05 • Crown",
        bpy.data.objects["M.Rig"],
        lambda: (
            weapon(),
            helmet(),
            panoply((panel, rim, stud, seq), (steel, gold, dark, blue, linen, blade)),
        ),
    )
    # Scale the skull and its fitted steel equally; do not scale the hands or shaft.
    stride(scene.objects)
    tilt(bpy.data.objects["M.Rig"])
    bpy.context.view_layer.update()
    conceal(bpy.data.objects["M.Body"])
    configure(scene, "Halberd")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Halberd.blend"), compress=True)
    extract(out, stage, "Halberd")
    from halberd_grip import fitted

    fitted(stage)
    for ext in [".npz", ".json"]:
        (stage / ("HalberdSource" + ext)).replace(stage / ("SpearSource" + ext))
    (stage / "cut.json").write_text(json.dumps(cuts))


if __name__ == "__main__":
    build(*map(Path, sys.argv[sys.argv.index("--") + 1 :]))

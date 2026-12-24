"""Winged Spring · tailor Form2/M.blend, not the legacy Hospitaller.

Blender -b -t 2 --factory-startup --python-exit-code 1 -P order.py -- Form2 Banner scratch
"""

import json
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

here = Path(__file__).parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-crown")]
import fitting
from extract import extract
from forge import configure, package, view
from greaves import Dyes, leg
from halberd import cuts, panel, rim, seq, stud
from halberd_fit import conceal, posture, stride, tilt
from order_kit import dispensary, standard
from sentinel import beard, finish
from sentinel_mail import paint

A = seq(128, 0, tau)[:-1]


def dress(m):
    clay, white, blue, gold, hide, dark, aqua = m

    def jacket(a, t, extra=0):
        bias = (
            0.006 * sin(14 * a + 2 * t)
            + 0.003 * sin(23 * a + t * 7)
            + 0.003 * cos(27 * t + 2 * sin(4 * a))
        )
        r = 0.174 + 0.047 * sin(2.34 * t) - 0.117 * t**6 + extra + bias
        return V((r * sin(a), -0.021 - (0.758 * r - 0.005) * cos(a), 1.012 + 0.472 * t))

    panel(
        "Gown",
        "spine_03",
        clay,
        [[jacket(a, t) for a in A] for t in seq(58)],
        (17, 47),
        True,
        thick=0.005,
    )
    for s in (-1, 1):

        def half(u, t, s=s, extra=0):
            a = s * (0.004 + u * (pi - 0.008))
            pleat = 0.009 * cos(15 * a + 0.84 * sin(t * 4 + a)) + 0.004 * cos(25 * a + 3 * t)
            w = 0.179 + 0.072 * (1 - t) ** 0.68 + pleat + extra
            x = sin(a) * w
            y = -0.028 - w * 0.849 * cos(a) - (1 - t) * (0.046 * sin(a) + 0.033)
            z = 0.644 + 0.426 * t + (1 - t) ** 4 * (0.038 * cos(3 * a + 1) - 0.016 * cos(7 * a))
            return V((x, y, z))

        panel(
            "Coat",
            "skirt",
            clay,
            [[half(u, t) for u in seq(82)] for t in seq(50)],
            (14, 39),
            flip=s < 0,
            thick=0.007,
        )
        for t in (0.018, 0.076):
            rim("Welt", "skirt", dark, [half(u, t) for u in seq(84)], 0.004, 36)

        def bib(u, t, half=half):
            v = 0.274 + 0.034 * t
            a = u * v + 0.024 * (1 - t) ** 3
            p = half(a, t, extra=0.011)
            p.z += (0.026 + 0.043 * (1 - u) ** 5) * (1 - t) ** 2
            return p

        panel(
            "Linen",
            "skirt",
            white,
            [[bib(u, t) for u in seq(47)] for t in seq(38)],
            (12, 17),
            flip=s < 0,
            thick=0.003,
        )
        for t in (0.043, 0.067):
            rim("Orphrey", "skirt", clay, [bib(u, t) for u in seq(52)], 0.0035, 17)

    def belt(a, t):
        return V((0.219 * sin(a), -0.021 - 0.189 * cos(a), 0.995 + 0.092 * t - 0.009 * sin(a)))

    panel("Belt", "pelvis", dark, [[belt(a, t) for a in A] for t in seq(8)], (4, 37), True, thick=0.005)
    for t in (0.093, 0.88):
        rim("Rib", "pelvis", hide, [belt(a, t) for a in A], 0.004, 38, True)
    for a in seq(15, 0, tau)[:-1]:
        stud("Nail", "pelvis", belt(a, 0.5), 0.006, gold)

    def cape(a, t):
        f = (1 - t) ** 0.57
        wave = 0.008 * sin(13 * a + 3 * t) + 0.004 * cos(22 * a - 2 * t)
        return V(
            (
                (0.106 + f**0.62 * 0.247 + wave) * sin(a),
                -0.016 - (0.108 + f**0.78 * 0.137 + wave) * cos(a),
                1.505 - f * (0.18 + 0.078 * abs(cos(a)) ** 4 + 0.012 * sin(4 * a)),
            )
        )

    panel(
        "Yoke", "spine_03", blue, [[cape(a, t) for a in A] for t in seq(46)], (12, 51), True, thick=0.008
    )
    for t, c, r in [(0.01, gold, 0.006), (0.071, white, 0.003)]:
        rim("Orphrey", "spine_03", c, [cape(a, t) for a in A], r, 49, True)
    for j in (0, pi):

        def strap(u, t, j=j):
            a = j + cos(j) * (0.672 - 1.392 * t + 0.129 * u)
            p = jacket(a, t, 0.027 + 0.021 * t)
            b = cape(a, max(0, min(1, (t - 0.512) * 1.83)))
            if t > 0.37:
                p = p.lerp(b + V((0, -0.017 * cos(j), 0)), min(1, (t - 0.37) * 6.25))
            return p

        panel(
            "Baldric",
            "spine_03",
            hide,
            [[strap(u, t) for u in seq(15, -1, 1)] for t in seq(63)],
            (23, 5),
            flip=j > 0,
            thick=0.005,
        )
        for u in (-0.86, 0.86):
            rim("Whipstitch", "spine_03", gold, [strap(u, t) for t in seq(72)], 0.002, 23)
    for k in range(3):

        def fold(a, t, k=k):
            r = 0.113 + 0.046 * k + 0.018 * sin(pi * t) + 0.006 * cos(9 * a + 1.1 * t)
            return V(
                (
                    r * sin(a),
                    -0.024 - r * cos(a),
                    1.482 + 0.059 * t - 0.018 * k - 0.041 * max(cos(a), 0) ** 3 + 0.015 * sin(a + k),
                )
            )

        panel(
            "Tippet",
            "neck_01",
            white,
            [[fold(a, t) for a in A] for t in seq(25)],
            (7, 35),
            True,
            thick=0.006,
        )
        rim("Selvedge", "neck_01", hide, [fold(a, 0.1) for a in A], 0.0027, 34, True)
    stud("Brooch", "neck_01", V((-0.093, -0.220, 1.431)), 0.032, gold)
    stud("Cabochon", "neck_01", V((-0.103, -0.245, 1.431)), 0.018, aqua)


def sleeves(m, rig):
    clay, white, blue, gold, hide, dark, _aqua = m
    for s in ("_l", "_r"):
        for upper in (True, False):
            j = ("upperarm" if upper else "lowerarm") + s
            bone = rig.pose.bones[j]
            v = bone.vector.normalized()
            u = v.orthogonal().normalized()
            w = v.cross(u)

            def sleeve(a, t, extra=0, upper=upper, bone=bone, v=v, u=u, w=w):
                r = (
                    0.073
                    + 0.006 * cos(10 * a + 2 * t) * sin(pi * t)
                    + 0.005 * sin(34 * t + 2 * cos(2 * a + t))
                )
                if upper:
                    r *= 0.11 + 0.68 * min(1, 2.77 * t) + 0.19 * sin(t * pi) + 0.12 * t
                else:
                    r *= 0.77 + 0.31 * sin(pi * t) - 0.19 * t**3
                offset = (0.001 if upper else -0.05) * (1 - t) + (0.044 if upper else 0.018) * t
                return (
                    bone.head.lerp(bone.tail, t) + offset * v + (r + extra) * (u * cos(a) + w * sin(a))
                )

            panel(
                "Doublet",
                j,
                clay,
                [[sleeve(a, t) for a in A] for t in seq(54)],
                (15, 22),
                True,
                thick=0.005,
            )
            if upper:
                for k in range(2):

                    def lame(a, t, k=k, sleeve=sleeve):
                        return sleeve(a, 0.558 + 0.10 * k + t * 0.128, 0.008 - k * 0.003)

                    panel(
                        "Jack",
                        j,
                        hide,
                        [[lame(a, t) for a in A] for t in seq(16)],
                        (5, 22),
                        True,
                        thick=0.006,
                    )
                    rim("Welt", j, dark, [lame(a, 1) for a in A], 0.006, 23, True)
                    for a in seq(8, 0, tau)[:-1]:
                        stud("Nail", j, lame(a, 0.68), 0.005, gold)
            else:
                for a, b, c in [(0.58, 0.81, white), (0.79, 0.974, blue)]:
                    panel(
                        "Guard" if c == blue else "Wrap",
                        j,
                        c,
                        [[sleeve(i, t, 0.006) for i in A] for t in seq(15, a, b)],
                        (6, 21),
                        True,
                        thick=0.004,
                    )
                    rim("Welt", j, gold, [sleeve(i, b, 0.008) for i in A], 0.0036, 18, True)


def headgear(m):
    clay, white, _blue, gold, _hide, _dark, aqua = m

    def bonnet(a, t):
        r = (0.118 + 0.023 * sin(t * pi) ** 0.54 + 0.007 * cos(13 * a + 1.7 * t)) * (1 - 0.999 * t**6)
        return V(
            (
                r * sin(a) - 0.054 * t,
                -0.028 - 1.138 * r * cos(a) + 0.032 * t,
                1.721 + 0.132 * t + 0.012 * sin(a - 0.87) * cos(pi * t) - 0.033 * (1 - cos(a)) * (1 - t),
            )
        )

    panel(
        "Caul", "head", white, [[bonnet(a, t) for a in A] for t in seq(56)], (15, 41), True, thick=0.006
    )

    def sash(a, t):
        p = bonnet(a, t * 0.286)
        return p + V((0.005 * sin(a), -0.005 * cos(a), -0.004))

    panel(
        "Galloon", "head", clay, [[sash(a, t) for a in A] for t in seq(23)], (6, 40), True, thick=0.009
    )
    for t in (0.04, 0.93):
        rim("Rib", "head", gold, [sash(a, t) for a in A], 0.0038, 38, True)
    pin = sash(0.91, 0.61)
    stud("Badge", "head", pin, 0.031, gold)
    stud("Enamel", "head", pin + V((0.019, -0.017, 0)), 0.017, aqua)


def grip(rig):
    from mathutils import Matrix

    fingers = {
        "thumb": (-0.03, 0.01, 0.04),
        "index": (-0.090, -0.31, -0.19),
        "middle": (-0.074, -0.328, -0.17),
        "ring": (-0.020, -0.284, -0.26),
        "pinky": (-0.256, -0.443, -0.38),
    }
    for name, turns in fingers.items():
        last = 0.0
        for k, angle in enumerate(turns, 1):
            b = rig.pose.bones[f"{name}_0{k}_r"]
            b.matrix = (
                Matrix.Translation(b.head)
                @ Matrix.Rotation(angle - last, 4, "Z")
                @ b.matrix.to_3x3().to_4x4()
            )
            bpy.context.view_layer.update()
            last = angle


def main(base, out, stage):
    body, rig, centre = fitting.prepare(base, "M")
    scene = bpy.context.scene
    for key in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        ob = bpy.data.objects[key]
        ob.hide_set(True)
        ob.hide_render = True
    grip(rig)
    fitting.glove(body, rig, False)
    for p in body.data.polygons:
        p.material_index = 0
    package("01 • Moustache", rig, lambda: finish("head", beard, body))
    dye = Dyes(False)
    package("02 • Campaign boots", rig, lambda: [leg(dye, rig, s, False) for s in (-1, 1)])
    posture(scene.objects)
    m = [
        paint("Madder", (0.623, 0.143, 0.036), 0, 0.79, 535),
        paint("Linen", (0.889, 0.758, 0.539), 0, 0.77, 488),
        paint("Order blue", (0.024, 0.098, 0.216), 0, 0.64, 488),
        paint("Gilt", (0.842, 0.455, 0.094), 0.78, 0.33),
        paint("Chestnut", (0.232, 0.065, 0.024), 0, 0.47, 375),
        paint("Oiled walnut", (0.087, 0.023, 0.011), 0, 0.49),
        paint("Verdigris glaze", (0.021, 0.236, 0.228), 0.29, 0.19),
    ]
    package("03 • Field dress", rig, lambda: (dress(m), sleeves(m, rig), headgear(m)))
    package("04 • Dispensary", rig, lambda: dispensary(m))
    package("05 • Winged spring", rig, lambda: standard(m))
    stride(scene.objects)
    tilt(rig)
    conceal(body)
    configure(scene, "Order")
    view(scene, (-0.237, -0.085, 1.25), 14, 4, 2.74, 980, 1460)
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Order.blend"), compress=True)
    extract(out, stage, "Order")
    for ext in (".json", ".npz"):
        (stage / ("OrderSource" + ext)).replace(stage / ("SpearSource" + ext))
    (stage / "cut.json").write_text(json.dumps(cuts))
    print("Winged spring", centre)


if __name__ == "__main__":
    main(*map(Path, sys.argv[sys.argv.index("--") + 1 :]))

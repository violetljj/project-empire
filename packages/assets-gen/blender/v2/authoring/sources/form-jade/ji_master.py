"""Blender -b -t 3 --factory-startup -P ji_master.py -- <Form2> <Jade> <stage>."""

import sys
from math import cos, exp, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import qiang_kit as dye
from fitting import attach, glove, prepare
from forge import view
from ji_blades import pole
from ji_harness import coat
from motion_arms import STAFF
from qiang_kit import lamellar, seal, sweep
from sentinel_mail import Forge, angles, paint


def features(body):
    key = body.shape_key_add(name="Jade · Jian Yue", from_mix=False)
    key.value = 1
    for pt, ref in zip(key.data, body.data.shape_keys.key_blocks["Basis"].data):
        x, y, z = ref.co
        if z < 1.514 or abs(x) > 0.108 or y > -0.058:
            continue

        def bell(a, h, z=z):
            return exp(-(((z - a) / h) ** 2))

        cheek = bell(1.62, 0.029) * exp(-(((abs(x) - 0.047) / 0.023) ** 2))
        jaw = bell(1.57, 0.032)
        nose = bell(1.625, 0.034) * exp(-((x / 0.017) ** 2))
        pt.co = ref.co + V(
            (
                x * (0.134 * jaw + 0.091 * cheek + 0.09 * nose),
                0.006 * nose - 0.004 * cheek - 0.002 * jaw,
                -0.005 * jaw,
            )
        )
    t = Forge()
    for s in [-1, 1]:
        for i in range(9):
            t.pipe(
                [
                    V(
                        (
                            s * (0.00014 + u * 0.047),
                            -0.17 + 0.022 * u**2 + 0.0014 * sin(i),
                            1.594 + 0.0014 * i - 0.011 * u - 0.017 * u**3,
                        )
                    )
                    for u in (j / 19 for j in range(20))
                ],
                0.0023,
                dye.hair,
            )
    seal(t, "Arrow beard", "head")


def helm():
    def curtain(a, v, d):
        return V(
            (
                (0.141 - 0.041 * v + d) * sin(a),
                -0.045 - (0.151 - 0.028 * v + d) * cos(a),
                1.476 + 0.213 * v + (0.043 * cos(a) + 0.032 * cos(2 * a)) * (1 - v),
            )
        )

    lamellar("Cheek curtains", "head", curtain, 18, 4, 0.669, tau - 0.669)
    t = Forge()
    rows = sweep(
        t,
        [
            (1.682, 0.103, 0.135, -0.052),
            (1.688, 0.129, 0.152, -0.06),
            (1.697, 0.122, 0.143, -0.057),
            (1.729, 0.111, 0.125, -0.05),
            (1.764, 0.097, 0.111, -0.047),
            (1.798, 0.073, 0.079, -0.037),
            (1.812, 0.055, 0.063, -0.032),
            (1.824, 0.047, 0.053, -0.023),
        ],
        dye.ink,
    )
    for j in (1, 3, 7):
        t.pipe(rows[j], 0.006 if j != 3 else 0.003, dye.gilt, True)
    for j in range(0, 64, 4):
        t.stud(rows[2][j], 0.0048, dye.red)
        if j % 8 == 0:
            t.pipe([row[j] for row in rows[3:]], 0.0048, dye.gilt)
    seal(t, "Peak helm", "head")
    t = Forge()
    rows = [
        [
            V(
                (
                    sin(a) * r * 0.04,
                    -0.179 + 0.046 * cos(a) * r - d,
                    1.742 + cos(a) * r * 0.067,
                )
            )
            for a in angles(4)
        ]
        for r, d in [(1, -0.017), (1, 0.001), (0.78, 0.007), (0.012, 0.017)]
    ]
    t.panel(rows, dye.gilt, True, True)
    t.stud(V((0, -0.192, 1.742)), 0.012, dye.red)
    seal(t, "Brow diamond", "head")
    # A loose knot pulled through the open crown, held with a bronze transverse pin.
    t = Forge()
    rows = sweep(
        t,
        [
            (1.796, 0.03, 0.042, -0.023),
            (1.825, 0.048, 0.049, -0.023),
            (1.843, 0.068, 0.073, -0.014),
            (1.867, 0.072, 0.074, -0.006),
            (1.891, 0.054, 0.056, -0.012),
            (1.9, 0.031, 0.038, -0.016),
            (1.905, 0.001, 0.001, -0.02),
        ],
        dye.hair,
        0.047,
    )
    strand = paint("Ji · Mahogany", (0.046, 0.021, 0.011), 0, 0.6)
    for j in range(0, 64, 2):
        t.pipe(
            [row[(j + 2 * k) % 64] for k, row in enumerate(rows)],
            0.0028,
            strand if j % 6 == 0 else dye.hair,
        )
    t.pipe([(-0.093, -0.022, 1.835), (0.093, -0.022, 1.835)], 0.0062, dye.gilt)
    for s in (-1, 1):
        t.stud(V((s * 0.094, -0.022, 1.835)), 0.009, dye.gilt)
    seal(t, "Hairknot", "head")
    for s in [-1, 1]:
        t = Forge()
        rows = []
        for i in range(69):
            u = i / 68
            c = V(
                (
                    s * (0.072 + 0.155 * u),
                    -0.056 + 0.428 * u**1.54,
                    1.745 + 0.672 * u - 0.627 * u**2,
                )
            )
            x = V((s * (1.254 * u - 0.672), -0.092, 0.155)).normalized()
            y = V((s * 0.155, 0.659 * u**0.54, 0.672 - 1.254 * u)).cross(x).normalized()
            width = 0.006 * (1 - u) + 0.018 * (4 * u * (1 - u)) ** 0.68 * (
                1 - 0.17 * (i % 3 == 0)
            )
            rows.append(
                [
                    c + x * width * cos(a) + y * 0.006 * sin(a) * (1 - 0.93 * u)
                    for a in angles(16)
                ]
            )
        t.panel(rows, dye.red)
        t.m.extend([dye.vermilion, dye.hair])
        for j in range(len(t.indices)):
            i = j // 16
            t.indices[j] = 2 if i % 9 < 5 else 1 if i % 9 == 6 else 0
        for k in [4, 12]:
            t.pipe([row[k] for row in rows], 0.0017, dye.gilt)
        seal(t, "Crest", "head")


if __name__ == "__main__":
    base, output, stage = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    body, rig, center = prepare(base, "M")
    assert (center - V(STAFF)).length < 0.001
    for name in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        obj = bpy.data.objects[name]
        obj.hide_set(True)
        obj.hide_render = True
    glove(body, rig, False)
    dye.hues()
    features(body)
    helm()
    coat()
    pole()
    scene = bpy.context.scene
    scene.name = "玄曜皇朝 · 双月长戟"
    attach([o for o in scene.objects if o.name.startswith("Q · ")], rig)
    view(scene, (-0.068, -0.123, 1.342), 17, 5, 2.83, 1072, 1920)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 3
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Ji.blend"), compress=True)
    from extract import extract
    from spear_cast import fitted

    extract(output, stage, "Ji")
    for ext in ("npz", "json"):
        (stage / f"JiSource.{ext}").replace(stage / f"SpearSource.{ext}")
    import numpy as np

    with np.load(stage / "SpearSource.npz") as mesh:
        print(
            "Ji evaluated source",
            sum(len(mesh[key]) for key in mesh.files if key.startswith("t")),
        )
    fitted(stage)

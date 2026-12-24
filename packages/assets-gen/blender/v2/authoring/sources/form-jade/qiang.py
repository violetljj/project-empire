"""Blender -b --factory-startup -P qiang.py -- <Form2> <Jade> <stage>.
An original Xuanyao infantry cut on the V2 M bind. Dimensions in metres.
"""

import sys
from pathlib import Path
from math import sin, cos, pi, tau, exp
import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from fitting import attach, glove, prepare
from forge import view
from sentinel_mail import Forge, paint, angles
from qiang_kit import cuirass, hues, lamellar, limbwear, seal, sweep
from motion_arms import STAFF


def portrait(body):
    from qiang_kit import gilt, hair, ink, red, vermilion

    key = body.shape_key_add(name="Jade · Jian", from_mix=False)
    key.value = 1.0
    for point, ref in zip(key.data, body.data.shape_keys.key_blocks["Basis"].data):
        x, y, z = ref.co
        if z < 1.51 or abs(x) > 0.106 or y > -0.061:
            continue

        def bell(center, spread):
            return exp(-(((z - center) / spread) ** 2))

        nose = exp(-((x / 0.019) ** 2)) * bell(1.628, 0.029)
        cheek = bell(1.624, 0.031) * exp(-(((abs(x) - 0.052) / 0.024) ** 2))
        point.co = ref.co + V(
            (
                x * (0.073 * bell(1.577, 0.04) + 0.065 * cheek),
                0.006 * nose - 0.004 * cheek,
                -0.005 * bell(1.548, 0.021),
            )
        )
    t = Forge()
    for s in [-1, 1]:
        for i in range(11):
            t.pipe(
                [
                    V(
                        (
                            s * (0.002 + 0.037 * u),
                            -0.168 + 0.016 * u**2,
                            1.596 + i * 0.0011 - 0.012 * u - 0.012 * u**4,
                        )
                    )
                    for u in [k / 10 for k in range(11)]
                ],
                0.002,
                hair,
            )
    sweep(
        t,
        [
            (1.506, 0.004, 0.004, -0.149),
            (1.523, 0.014, 0.008, -0.153),
            (1.552, 0.021, 0.012, -0.163),
            (1.566, 0.016, 0.006, -0.165),
        ],
        hair,
        0.15,
    )
    seal(t, "Forked beard", "head")

    def neck(a, v, d):
        return V(
            (
                (0.132 - 0.031 * v + d) * sin(a),
                -0.047 - (0.149 - 0.027 * v + d) * cos(a),
                1.483 + 0.208 * v + 0.069 * (1 - v) * cos(a),
            )
        )

    lamellar("Cheek curtains", "head", neck, 17, 4, 0.628, tau - 0.628)
    t = Forge()
    rows = sweep(
        t,
        [
            (1.677, 0.117, 0.139, -0.053),
            (1.681, 0.129, 0.165, -0.061),
            (1.689, 0.122, 0.15, -0.055),
            (1.712, 0.107, 0.129, -0.053),
            (1.74, 0.102, 0.12, -0.053),
            (1.774, 0.089, 0.106, -0.053),
            (1.8, 0.067, 0.078, -0.053),
            (1.827, 0.03, 0.033, -0.053),
            (1.838, 0.014, 0.016, -0.053),
        ],
        ink,
    )
    for i in [1, 3, 7]:
        t.pipe(rows[i], 0.006, gilt, True)
    for i in range(0, 64, 4):
        if i % 8 == 0:
            t.pipe([row[i] for row in rows[3:]], 0.005, gilt)
        t.stud(rows[2][i], 0.0046, gilt)
    t.stud(V((0, -0.053, 1.841)), 0.024, gilt)
    seal(t, "Phoenix helm", "head")
    plume = Forge()
    for j, a in enumerate(angles(29)):
        rows = []
        for i in range(22):
            u = i / 21
            r = 0.039 * sin(pi * u) ** 0.63 + 0.013 * (1 - u)
            cy = -0.053 + (0.16 + 0.021 * cos(j * 5)) * u**1.56
            cz = 1.849 + 0.244 * u - 0.194 * u**2 + 0.022 * sin(j * 4) * u
            rows.append(
                [
                    V(
                        (
                            r * cos(a) + 0.007 * cos(b) * (1 - u * 0.9),
                            cy + 0.011 * sin(a),
                            cz + r * sin(a) + 0.013 * sin(b) * (1 - 0.86 * u),
                        )
                    )
                    for b in angles(10)
                ]
            )
        plume.panel(rows, red if j % 4 == 0 else vermilion, True, True)
    seal(plume, "Crest", "head")


def weapon():
    from qiang_kit import gilt, red, steel, vermilion

    x, y = STAFF[:2]
    t = Forge()
    profile = [
        (0.005, 0.018),
        (0.012, 0.023),
        (0.055, 0.023),
        (0.067, 0.0178),
        (0.212, 0.0178),
        (0.23, 0.0178),
        (1.036, 0.0178),
        (1.27, 0.0178),
        (1.83, 0.0178),
        (1.96, 0.0178),
        (2.201, 0.019),
        (2.248, 0.014),
    ]
    rows = sweep(t, [(z, r, r, y, x) for z, r in profile], paint("Q · Rosewood", (0.25, 0.065, 0.021)))
    for i in (1, 2, 4, 5, 8, 9, 10):
        t.pipe(rows[i], 0.0039, gilt, True)
    seal(t, "Shaft", "prop_r")
    t = Forge()
    sweep(
        t,
        [
            (z, r, r, y, x)
            for z, r in [
                (2.118, 0.022),
                (2.157, 0.031),
                (2.187, 0.02),
                (2.205, 0.02),
                (2.219, 0.026),
                (2.239, 0.016),
            ]
        ],
        gilt,
    )
    for a in angles(22):
        t.stud((x + 0.03 * cos(a), y + 0.03 * sin(a), 2.157), 0.004, red)
    seal(t, "Socket", "prop_r")
    t = Forge()
    t.panel(
        [
            [
                V((x + r * i, y + w * j, z))
                for i, j in [
                    (1, 0),
                    (0.86, 0.27),
                    (0.13, 0.85),
                    (0, 1),
                    (-0.13, 0.85),
                    (-0.86, 0.27),
                    (-1, 0),
                    (-0.86, -0.27),
                    (-0.13, -0.85),
                    (0, -1),
                    (0.13, -0.85),
                    (0.86, -0.27),
                ]
            ]
            for z, r, w in [
                (2.205, 0.012, 0.012),
                (2.253, 0.038, 0.012),
                (2.294, 0.042, 0.012),
                (2.322, 0.038, 0.011),
                (2.41, 0.022, 0.008),
                (2.55, 0.0006, 0.001),
            ]
        ],
        steel,
    )
    seal(t, "Willow edge", "prop_r")
    t = Forge()
    for j, a in enumerate(angles(26)):
        rows = []
        for i in range(22):
            u = i / 21
            r = 0.021 + 0.052 * u + 0.012 * sin(2.9 * u + 3 * a) * u
            h = 2.151 - u * (0.217 + 0.029 * cos(7 * a))
            rows.append(
                [
                    V(
                        (
                            x + r * cos(a) + 0.011 * (1 - u * 0.93) * cos(b),
                            y + r * sin(a) + 0.011 * (1 - u * 0.93) * sin(b) + 0.037 * u**1.8,
                            h,
                        )
                    )
                    for b in angles(9)
                ]
            )
        t.panel(rows, red if j % 3 == 0 else vermilion, True, True)
    seal(t, "Tassel", "prop_r")


if __name__ == "__main__":
    base, output, stage = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    body, rig, center = prepare(base, "M")
    assert (center - V(STAFF)).length < 0.001
    for key in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        obj = bpy.data.objects[key]
        obj.hide_set(True)
        obj.hide_render = True
    glove(body, rig, False)
    hues()
    portrait(body)
    cuirass()
    for side in [-1, 1]:
        limbwear(side)
    weapon()
    scene = bpy.context.scene
    scene.name = "玄曜皇朝 · 羽林长枪"
    attach([o for o in scene.objects if o.name.startswith("Q · ")], rig)
    view(scene, (-0.065, -0.15, 1.253), 21, 4, 2.707, 1024, 1880)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 7
    scene.cycles.max_bounces = 3
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Qiang.blend"), compress=True)
    from extract import extract
    from spear_cast import fitted

    extract(output, stage, "Qiang")
    for ext in ("npz", "json"):
        (stage / f"QiangSource.{ext}").replace(stage / f"SpearSource.{ext}")
    fitted(stage)
    print(
        "Qiang master: ",
        sum(
            len(o.data.loop_triangles)
            for o in bpy.context.scene.objects
            if o.type == "MESH" and not o.hide_render
        ),
    )

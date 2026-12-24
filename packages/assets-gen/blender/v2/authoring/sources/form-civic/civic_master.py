"""Blender -b --factory-startup -t 3 --python-exit-code 1 -P civic_master.py -- atelier work culture"""

import sys
from math import cos, exp, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
import itertools

import fitting
import foregrip
import grasp
import levy
from civic_cloth import Outfit, bind, color, turn
from civic_kit import leg, tools
from extract import extract
from forge import view
from regalia import Forge, X, Y, Z, angles, seq


def portrait(c, body):
    i = c.i
    body.data.shape_keys.key_blocks["veteran"].value = c.info.veteran
    k = body.shape_key_add(name="Roads · " + c.info.title, from_mix=False)
    k.value = 1
    for vertex, ref in zip(k.data, body.data.shape_keys.key_blocks["Basis"].data):
        x, y, z = ref.co
        if z < 1.495 or y > -0.06 or abs(x) > 0.11:
            continue
        cheek = exp(-(((abs(x) - 0.05) / 0.034) ** 2) - ((z - 1.62) / 0.028) ** 2)
        chin = exp(-(((abs(x) - 0.033) / 0.043) ** 2) - ((z - 1.557) / 0.033) ** 2)
        nose = exp(-((x / 0.018) ** 2) - ((z - 1.618) / 0.049) ** 2)
        vertex.co += V(
            (
                x * (0.089 * cheek * sin(i - 0.6) + 0.117 * chin * cos(i * 1.83)),
                0.004 * nose * sin(i * 1.37) - 0.003 * cheek,
                -0.004 * chin * cos(i),
            )
        )
    # Trim two isolated skin scraps at the shoulder cuts before subdivision.
    stack = list(body.modifiers)[1:]
    for m in stack:
        m.show_viewport = False
    bpy.context.view_layer.update()
    bare = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    stray = [v.index for v in bare.data.vertices if 1.47 < v.co.z < 1.535 and abs(v.co.x) > 0.081]
    group = next(m.vertex_group for m in stack if m.type == "MASK")
    body.vertex_groups[group].add(stray, 1, "REPLACE")
    for m in stack:
        m.show_viewport = True
    bpy.context.view_layer.update()
    rgb = color(c.info.skin)
    for sample in body.data.color_attributes["Glaze"].data:
        sample.color = (
            *[v * (rgb[j] / (0.56, 0.257, 0.151)[j]) ** 0.65 for j, v in enumerate(sample.color[:3])],
            1,
        )
    f = Forge()
    rows = []
    for j, (z, w, d) in enumerate(
        [
            (1.606, 0.086, 0.107),
            (1.64, 0.095, 0.126),
            (1.679, 0.095, 0.13),
            (1.717, 0.097, 0.127),
            (1.759, 0.084, 0.107),
            (1.787, 0.061, 0.078),
            (1.803, 0.002, 0.002),
        ]
    ):
        rows.append(
            [
                V((w * r * sin(a), -0.044 - d * r * cos(a), z + lift * max(0, 1 - j / 3)))
                for a in angles(96)
                for lift, r in [(0.093 * cos(a) + 0.012 * sin(4 * a + i), 1 + 0.016 * sin(23 * a + j))]
            ]
        )
    f.panel(rows, c.hair)
    for j in range(96):
        f.pipe([r[j] for r in rows], 0.0016, c.hair, n=4)
    bind(f, "hairline", "head")
    f = Forge()
    for s in [-1, 1]:
        turn(
            f,
            [
                (1.581, 0.005, 0.006, -0.091, 0.075 * s),
                (1.611, 0.014, 0.016, -0.091, 0.08 * s),
                (1.658, 0.019, 0.028, -0.083, 0.08 * s),
                (1.689, 0.017, 0.033, -0.079, 0.078 * s),
            ],
            c.hair,
            0.072,
            32,
        )
        if i == 4:
            f.stud((s * 0.092, -0.059, 1.595), 0.012, c.trim)
            f.stud((s * 0.092, -0.059, 1.581), 0.007, c.bronze)
    bind(f, "temple", "head")
    if i not in [0, 1, 3, 5, 6]:
        return
    f = Forge()
    length = [0.024, 0.055, 0, 0.032, 0, 0.081, 0.015, 0][i]
    rows = []
    for t in seq(19):
        row = []
        for a in seq(66, -1.48, 1.48):
            b = cos(a)
            r = 0.002 * cos(34 * a + t * 4)
            z = 1.601 - 0.035 * b**3 - (1 - t) * (0.046 + length * b) + 0.008 * sin(6 * a)
            row.append(
                V(
                    (
                        (0.072 + 0.012 * t + r) * sin(a),
                        -0.081 - (0.086 + 0.009 * t + r) * b + 0.018 * (1 - t) ** 4,
                        z,
                    )
                )
            )
        rows.append(row)
    f.panel(rows, c.hair, False)
    for k in range(1, 66, 2):
        f.pipe([r[k] for r in rows], 0.002, c.hair, n=5)
    for s in [-1, 1]:
        f.pipe(
            [V((s * (0.004 + 0.037 * t), -0.173 + 0.023 * t * t, 1.594 - 0.022 * t)) for t in seq(12)],
            0.009,
            c.hair,
            n=9,
        )
    if i == 5:
        for j in range(3):
            f.pipe(
                [
                    V(
                        (
                            0.013 * sin(t * 14 + j * tau / 3),
                            -0.167 + 0.011 * cos(t * 14 + j * tau / 3),
                            1.517 - 0.123 * t,
                        )
                    )
                    for t in seq(48)
                ],
                0.012,
                c.hair,
                n=10,
            )
        f.pipe(
            [V((0.0, -0.167, 1.412)) + 0.021 * (X * cos(a) + Y * sin(a)) for a in angles(32)],
            0.006,
            c.bronze,
            True,
        )
    bind(f, "beard", "head")


def hat(c):
    i = c.i
    f = Forge()
    if i in [2, 7]:
        # Two shells, including the concave side of the reed weave.
        profile = (
            [
                (1.677, 0.237),
                (1.692, 0.216),
                (1.709, 0.176),
                (1.756, 0.112),
                (1.81, 0.039),
                (1.822, 0.006),
            ]
            if i == 2
            else [
                (1.676, 0.204),
                (1.681, 0.181),
                (1.698, 0.114),
                (1.7, 0.106),
                (1.751, 0.098),
                (1.779, 0.082),
                (1.788, 0.051),
                (1.789, 0.002),
            ]
        )
        rows = []
        for z, r in profile:
            rows.append(
                [
                    V(
                        (
                            r * sin(a),
                            -0.045 - (r + 0.019 * r / 0.2) * cos(a),
                            z + r * (0.078 * cos(a) + 0.026 * sin(4 * a + i)),
                        )
                    )
                    for a in angles(92)
                ]
            )
        f.panel(rows, c.trim)
        f.panel([[p - 0.006 * Z for p in row] for row in reversed(rows)], c.base)
        f.pipe(rows[0], 0.006, c.lining, True)
        for j in range(0, 92, 4):
            f.pipe([r[j] for r in rows], 0.002, c.base, n=5)
        for a, b in itertools.pairwise(rows):
            for t in seq(4):
                f.pipe([p.lerp(q, t) for p, q in zip(a, b)], 0.001, c.trim, True, n=4)
        if i == 7:
            f.panel([[p + 0.062 * (p + Y * 0.045 - Z * 1.7) for p in r] for r in rows[3:5]], c.team)
        bind(f, "straw brim", "head")
        return
    if i == 5:
        rows = []
        for t in seq(42):
            row = []
            for a in angles(89):
                u = cos(a)
                r = 0.149 + 0.003 * sin(a * 13 + t) - 0.023 * t - 0.125 * t**8
                base = 1.478 + 0.232 * max(0, u) ** 2 - 0.016 * sin(a) ** 2
                row.append(
                    V((r * sin(a), -0.033 - (1.26 * r) * u + 0.022 * t**5, base + (1.86 - base) * t))
                )
            rows.append(row)
        f.panel(rows, c.lining)
        for j in [0, 2]:
            f.pipe(rows[j], 0.008, c.wool, True)
        bind(f, "hood", "head")
        return
    profile = {
        0: [
            (1.673, 0.093, 0.13, 0),
            (1.703, 0.115, 0.142, 0),
            (1.725, 0.143, 0.148, -0.009),
            (1.76, 0.127, 0.136, -0.016),
            (1.788, 0.094, 0.112, -0.029),
            (1.811, 0.053, 0.072, -0.032),
            (1.817, 0.002, 0.002, -0.039),
        ],
        1: [
            (1.676, 0.094, 0.13, 0),
            (1.696, 0.118, 0.143, 0),
            (1.762, 0.127, 0.147, 0.005),
            (1.809, 0.091, 0.113, 0.0),
            (1.822, 0.041, 0.077, 0.0),
            (1.823, 0.003, 0.003, 0),
        ],
        3: [
            (1.674, 0.101, 0.133, 0),
            (1.707, 0.106, 0.139, 0),
            (1.738, 0.103, 0.135, 0),
            (1.792, 0.071, 0.088, 0),
            (1.808, 0.024, 0.063, 0),
            (1.811, 0.002, 0.002, 0),
        ],
        4: [
            (1.751, 0.046, 0.052, 0),
            (1.79, 0.032, 0.035, 0.0),
            (1.813, 0.033, 0.034, 0.0),
            (1.829, 0.067, 0.064, 0.0),
            (1.869, 0.054, 0.052, 0),
            (1.889, 0.039, 0.032, 0),
            (1.89, 0.003, 0.004, 0),
        ],
        6: [
            (1.684, 0.101, 0.131, 0),
            (1.746, 0.115, 0.141, 0),
            (1.781, 0.089, 0.109, 0),
            (1.813, 0.065, 0.083, 0),
            (1.86, 0.02, 0.025, 0),
            (1.873, 0.003, 0.003, 0),
        ],
    }[i]
    rows = turn(
        f,
        [(z, w, d, -0.04, x) for z, w, d, x in profile],
        {0: c.lining, 1: c.base, 3: c.lining, 4: c.hair, 6: c.trim}[i],
        0.014,
    )
    for j in range(0, 64, 4):
        f.pipe(
            [r[j] for r in rows], 0.002, c.trim if i in [0, 3, 6] else (c.hair if i == 4 else c.wool), n=6
        )
    if i == 6:
        f.stud((0, -0.04, 1.866), 0.015, c.lining)
    if i == 4:
        for j in [1, 2]:
            f.pipe(rows[j], 0.009, c.lining, True)
    bind(f, "crown", "head")
    f = Forge()
    for layer in range(3 if i == 1 else 1):
        rings = []
        for t in seq(14):
            row = []
            for a in angles(70):
                r = 0.108 + 0.009 * sin(t * pi) + 0.002 * cos(14 * t + 2 * a)
                if i == 1:
                    r += 0.016 + 0.005 * layer
                z = 1.67 + 0.046 * t + 0.013 * cos(a) + 0.008 * sin(a + 0.3 * i)
                if i == 1:
                    z += 0.024 * layer + 0.036 * sin(a) * (-1) ** layer + 0.009
                row.append(V((r * sin(a), -0.042 - (r + 0.031) * cos(a), z)))
            rings.append(row)
        mat = (
            c.team
            if i in [0, 4] or (i == 1 and layer == 0)
            else c.wool
            if i == 1
            else c.lining
            if i == 6
            else c.boot
        )
        f.panel(rings, mat)
        for j in [0, -1]:
            f.pipe(rings[j], 0.004, c.trim, True)
        if i == 4:
            for j in range(0, 70, 3):
                f.stud(rings[7][j], 0.01, c.trim)
    bind(f, "hatband", "head")
    if i == 1:
        f = Forge()
        rows = turn(
            f,
            [
                (1.461, 0.129, 0.141, -0.044, 0),
                (1.498, 0.12, 0.134, -0.045, 0),
                (1.532, 0.108, 0.119, -0.043, 0),
                (1.547, 0.083, 0.098, -0.033, 0),
            ],
            c.lining,
            0.041,
        )
        f.pipe(rows[1], 0.008, c.trim, True)
        bind(f, "neck veil", "spine_03")


def make(root, stage, name):
    dest = root / "Civic"
    body, rig, h, axis = levy.pose(root / "Form2")
    cap = bpy.data.objects["Chestnut | cap"]
    cap.hide_set(True)
    cap.hide_render = True
    h += axis.cross(V((1, 0.21, 0))).normalized() * 0.00187
    grasp.close("Levy", rig, "r", h, axis)
    foregrip.fit("Levy")
    scene = bpy.context.scene
    start = set(scene.objects)
    c = Outfit(name)
    portrait(c, body)
    hat(c)
    c.bodice()
    c.skirts()
    for s, side in [(1, "_l"), (-1, "_r")]:
        c.sleeve(s, side)
        leg(c, s, side)
    tools(c)
    fitting.attach(set(scene.objects) - start, rig)
    scene.name = c.info.realm + " · " + c.info.title
    view(scene, (-0.032, -0.08, 0.948), -21, 5, 2.056, 865, 1230)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 6
    scene.cycles.max_bounces = 3
    scene.cycles.device = "CPU"
    scene.render.use_persistent_data = False
    output = dest / (name + ".blend")
    scene.render.filepath = str(dest / (name + ".png"))
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    extract(dest, stage, name)
    for ext in ["npz", "json"]:
        (stage / (name + "Source." + ext)).replace(stage / ("CivicSource." + ext))
    # Finger flexion belongs to the source rig: bake two correspondences, never
    # leave the worker holding a cylindrical hole when no tool is equipped.
    import json

    import numpy as np
    from inspect_guard import read

    bones = bpy.data.objects["M.Rig"].pose.bones
    for digit, slope in [("index", -0.024), ("middle", 0.013), ("ring", 0.033), ("pinky", 0.065)]:
        for j, bend in enumerate([0.104, 0.35, 0.59], 1):
            fitting.aim(bones[f"{digit}_0{j}_r"], (bend + slope, -0.231 + slope, -1))
    for j, d in enumerate([(0.83, -0.76, -0.39), (0.5, -0.51, -0.73), (0.18, -0.32, -0.9)], 1):
        fitting.aim(bones[f"thumb_0{j}_r"], d)
    bpy.context.view_layer.update()
    live = bpy.data.objects["M.Body"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    body_id = next(
        j
        for j, row in enumerate(json.loads((stage / "CivicSource.json").read_text("utf8")))
        if row[0] == "M.Body"
    )
    points = read(live.data.vertices, "co", 3)
    normals = read(live.data.vertices, "normal", 3)
    closed = np.load(stage / "CivicSource.npz")["p" + str(body_id)]
    palm = (closed[:, 0] < -0.18) & (closed[:, 2] < 1.1)
    assert np.max(np.linalg.norm((closed - points)[~palm], axis=1)) < 0.001
    np.savez(stage / "Open.npz", p=closed[palm], d=(points - closed)[palm], n=normals[palm])
    for ob in bpy.context.scene.objects:
        if ob.parent_bone == "prop_r":
            ob.hide_set(True)
            ob.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    if "render" in sys.argv:
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    root, stage, name = sys.argv[-3:]
    make(Path(root), Path(stage), name)

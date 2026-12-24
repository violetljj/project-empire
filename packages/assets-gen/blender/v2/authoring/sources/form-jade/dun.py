"""Dun / Form II. Blender -b -P dun.py -- <Atelier> <stage>."""

import sys
from math import cos, exp, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [
    str(here),
    str(here.parent / "form-guard"),
    str(here.parent / "form-oath"),
]
import dun_arms
import fitting
import foregrip
import grasp
import qiang_kit as q
from extract import extract
from forge import view
from march_arms import POINTS
from regalia import Forge, X, Y, Z, angles, finish, seq


def hands(body, rig, h):
    """Use the calibrated bare V2 hands, not any of the Oath costume."""
    wrist = rig.pose.bones["hand_r"]
    prev = wrist.matrix.copy()
    fitting.aim(rig.pose.bones["lowerarm_r"], (-0.18, -0.42, -1))
    axis = V((0.36, 0.24, 0.916)).normalized()
    rot = Z.rotation_difference(axis).to_matrix().to_4x4()
    wrist.matrix = Matrix.Translation(wrist.head) @ rot @ prev.to_3x3().to_4x4()
    bpy.context.view_layer.update()
    grip = wrist.matrix @ prev.inverted() @ h
    left = fitting.pose(rig, True)
    grasp.close("Warden", rig, "r", grip, axis)
    grasp.close("Warden", rig, "l", left, Z)
    fitting.glove(body, rig, False)
    foregrip.fit("Warden")
    assert (left - V(POINTS[True, 1][3])).length < 0.0001


def portrait(body):
    body.data.shape_keys.key_blocks["veteran"].value = 0.47
    key = body.shape_key_add(name="Dun · stone gate", from_mix=False)
    key.value = 1
    for ref, point in zip(body.data.shape_keys.key_blocks["Basis"].data, key.data):
        x, y, z = ref.co
        if y > -0.065 or z < 1.507 or abs(x) > 0.105:
            continue

        def bell(cx, cz, w, h, x=x, z=z):
            return exp(-(((abs(x) - cx) / w) ** 2) - ((z - cz) / h) ** 2)

        jaw = bell(0.048, 1.564, 0.046, 0.039)
        nose = bell(0, 1.633, 0.017, 0.043)
        ridge = bell(0.052, 1.633, 0.026, 0.021)
        point.co = ref.co + V(
            (
                x * (0.109 * jaw + 0.082 * ridge),
                0.0063 * nose - 0.006 * ridge - 0.003 * jaw,
                -0.004 * jaw,
            )
        )

    def curtain(a, v, d):
        return V(
            (
                (0.157 - 0.051 * v + d) * sin(a),
                -0.052 - (0.153 - 0.015 * v + d) * cos(a),
                1.465 + 0.23 * v + 0.05 * (1 - v) * cos(a),
            )
        )

    q.lamellar("Nape", "head", curtain, 19, 5, 0.603, tau - 0.603)
    f = Forge()
    rows = q.sweep(
        f,
        [
            (1.67, 0.103, 0.126, -0.059),
            (1.685, 0.144, 0.18, -0.059),
            (1.692, 0.136, 0.172, -0.059),
            (1.712, 0.106, 0.134, -0.057),
            (1.745, 0.098, 0.119, -0.056),
            (1.785, 0.074, 0.088, -0.052),
            (1.809, 0.044, 0.05, -0.052),
            (1.819, 0.033, 0.036, -0.051),
        ],
        q.ink,
    )
    for i in [1, 3, 6]:
        f.pipe(rows[i], 0.005, q.gilt, True)
    for k in range(0, 64, 4):
        f.stud(rows[2][k], 0.0045, q.gilt)
        if k % 8 == 0:
            f.pipe([r[k] for r in rows[3:]], 0.0034, q.gilt)
    f.stud(rows[2][0], 0.011, q.red)
    f.finish("Spangenhelm • open crown")
    f = Forge()
    profile = [
        (1.778, 0.022, 0.024, -0.054),
        (1.816, 0.031, 0.034, -0.053),
        (1.848, 0.036, 0.04, -0.039),
        (1.861, 0.056, 0.058, -0.022),
        (1.894, 0.059, 0.064, -0.015),
        (1.922, 0.042, 0.049, -0.014),
        (1.931, 0.002, 0.002, -0.021),
    ]
    rows = q.sweep(f, profile, q.hair, 0.045)
    for i in range(64):
        f.pipe([r[i] for r in rows], 0.0017, q.hair, n=5)
    for i in seq(5, 0, 0.019):
        f.pipe([v + Z * i for v in rows[1]], 0.005, q.red, True)
    f.pipe(
        [V((x, -0.034, 1.849 + 0.073 * x)) for x in seq(18, -0.094, 0.094)],
        0.005,
        q.gilt,
        n=16,
    )
    f.stud((0.094, -0.034, 1.856), 0.010, q.gilt)
    f.finish("Head • bound sable")
    # Narrow black temple locks run behind the rolled cheek edges.
    f = Forge()
    for s in [-1, 1]:
        q.sweep(
            f,
            [
                (1.553, 0.005, 0.004, -0.103, s * 0.077),
                (1.58, 0.014, 0.018, -0.106, s * 0.079),
                (1.65, 0.016, 0.024, -0.103, s * 0.082),
                (1.697, 0.023, 0.028, -0.094, s * 0.078),
            ],
            q.hair,
            0.11,
        )
    f.finish("Head • temple")


def body_armor():
    def chest(a, v, d):
        r = 0.171 + 0.044 * v + 0.019 * sin(pi * v) + d
        return V(
            (
                r * sin(a),
                -0.036 - (0.141 - 0.03 * v + 0.045 * sin(pi * v) + d) * cos(a),
                1.031 + 0.445 * v + 0.026 * v * cos(2 * a),
            )
        )

    q.lamellar("Ward", "spine_03", chest, 27, 8)
    f = Forge()
    rows = q.sweep(
        f,
        [
            (1.443, 0.224, 0.157, -0.039),
            (1.489, 0.228, 0.146, -0.042),
            (1.527, 0.159, 0.121, -0.044),
            (1.558, 0.087, 0.083, -0.045),
        ],
        q.red,
        0.039,
    )
    f.pipe(rows[2], 0.007, q.gilt, True)
    f.pipe(rows[0], 0.007, q.gilt, True)
    f.panel(
        [rows[0], [v + Y * 0.012 * cos(a) - X * 0.012 * sin(a) for v, a in zip(rows[0], angles(64))]],
        q.red,
        True,
        True,
    )
    f.finish("Head | throat wrap")["joint"] = "neck_01"
    f = Forge()
    for sign in [-1, 1]:
        strips = []
        for u in seq(12, -1, 1):
            row = []
            for a in seq(64, -1.49, 1.49):
                v = 0.751 - 0.215 * sin(a) + 0.092 * u
                p = chest(a if sign < 0 else pi - a, v, 0.017 + 0.003 * cos(u * 6))
                row.append(p)
            strips.append(row)
        f.panel(strips, q.silk, False, sign > 0)
        for strip in [strips[0], strips[-1]]:
            f.pipe(strip, 0.004, q.gilt)
        for i in range(5, 64, 7):
            f.stud(strips[2][i], 0.004, q.gilt)
    f.finish("Chest | diagonal silk")["joint"] = "spine_03"
    f = Forge()
    rows = q.sweep(
        f,
        [
            (0.977, 0.217, 0.179, -0.031),
            (1.014, 0.218, 0.182, -0.032),
            (1.054, 0.207, 0.17, -0.032),
            (1.09, 0.197, 0.163, -0.032),
        ],
        q.hide,
    )
    for i in [0, 3]:
        f.pipe(rows[i], 0.005, q.gilt, True)
    for p in rows[1][::2]:
        f.stud(p, 0.007, q.gilt)
    f.finish("Lower | pelvis | sash")["joint"] = "pelvis"
    q.star((0, -0.218, 1.031), 0.058, "pelvis", "Seal")
    f = Forge()
    rows = q.sweep(
        f,
        [
            (0.568, 0.264, 0.209, -0.032),
            (0.628, 0.255, 0.207, -0.034),
            (0.741, 0.23, 0.18, -0.032),
            (0.876, 0.208, 0.165, -0.032),
            (1.034, 0.179, 0.143, -0.032),
        ],
        q.silk,
        0.045,
    )
    f.pipe(rows[0], 0.007, q.red, True)
    f.finish("Lower | pelvis | robe")["joint"] = "pelvis"

    def field(a, v, d):
        return V(
            (
                (0.265 - 0.073 * v + d) * sin(a),
                -0.03 - (0.222 - 0.062 * v + d) * cos(a),
                0.665 + 0.34 * v + 0.026 * abs(sin(a)) * (1 - v),
            )
        )

    for s in [0, pi]:
        q.lamellar("Skirts", "pelvis", field, 14, 6, s + 0.082, s + pi - 0.082)


def limb(s):
    a, e, w = map(V, POINTS[True, s][:3])
    end = "_l" if s > 0 else "_r"

    def wing(b, v, d):
        r = 0.13 + 0.021 * sin(pi * v) - 0.117 * v**4 + d
        return V(
            (
                s * (0.256 - 0.048 * v + r * sin(b)),
                -0.018 - 1.06 * r * cos(b),
                1.248 + 0.276 * v + 0.011 * cos(b),
            )
        )

    q.lamellar("Ward wing", "upperarm" + end, wing, 17, 5, -1, pi + 1, s < 0)
    f = Forge()
    hood = []
    for i in seq(8):
        hood.append(
            [
                wing(b, 0.609 + 0.367 * i, 0.008 + 0.032 * (1 - i))
                + Z * (0.056 * max(sin(b), 0) ** 3 - 0.021) * (1 - i)
                for b in seq(52, -1, pi + 1)
            ]
        )
    f.panel(hood, q.ink, False, s < 0)
    f.pipe(hood[0], 0.008, q.gilt)
    for v in hood[1][2::5]:
        f.stud(v, 0.005, q.gilt)
    f.finish("Upper arm • peak", 0.005)["joint"] = "upperarm" + end
    for start, stop, profile, part, bone in [
        (
            a,
            e,
            [
                (-0.19, 0.02),
                (-0.11, 0.069),
                (0.12, 0.097),
                (0.63, 0.092),
                (0.84, 0.096),
                (0.93, 0.084),
                (1.08, 0.074),
                (1.2, 0.051),
                (1.24, 0.002),
            ],
            "Arm • quilt",
            "upperarm",
        ),
        (
            e,
            w,
            [
                (-0.18, 0.004),
                (-0.084, 0.062),
                (0.105, 0.081),
                (0.186, 0.082),
                (0.251, 0.072),
                (0.45, 0.065),
                (0.74, 0.06),
                (0.88, 0.057),
                (0.993, 0.055),
                (1.03, 0.043),
                (1.045, 0.023),
            ],
            "Forearm | splint",
            "lowerarm",
        ),
    ]:
        f = Forge()
        axis = (stop - start).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        rows = [
            [
                start.lerp(stop, t) + r * (x * cos(b) + y * sin(b)) * (1 + 0.032 * cos(12 * b + 5 * t))
                for b in angles(60)
            ]
            for t, r in profile
        ]
        f.panel(rows, q.silk if start == a else q.ink)
        if start == e:
            for i in (2, 4, 7, 8):
                f.pipe(rows[i], 0.006, q.red if i in (2, 8) else q.gilt, True)
            for k in range(0, 60, 5):
                f.pipe([row[k] for row in rows[3:9]], 0.003, q.lapis)
                f.stud(rows[5][k], 0.005, q.gilt)
        f.finish(part)["joint"] = bone + end
    f = Forge()
    q.sweep(
        f,
        [
            (z, r, r * 1.12, -0.037, 0.12 * s)
            for z, r in [
                (0.377, 0.051),
                (0.439, 0.087),
                (0.49, 0.085),
                (0.542, 0.091),
                (0.587, 0.103),
                (0.734, 0.093),
                (0.892, 0.089),
                (0.986, 0.06),
            ]
        ],
        q.linen,
        0.039,
    )
    f.finish("Lower | thigh" + end + " | breeches")["joint"] = "thigh" + end

    def greave(a, v, d):
        r = 0.069 + 0.014 * v + 0.012 * sin(pi * v) + d
        return V(
            (
                s * (0.135 - 0.015 * v) + r * sin(a),
                -0.023 - 0.017 * v - 1.13 * r * cos(a),
                0.104 + 0.368 * v,
            )
        )

    q.lamellar("Shank", "calf" + end, greave, 13, 6)
    f = Forge()
    rows = q.sweep(
        f,
        [
            (z, r, 1.2 * r, -0.061, 0.12 * s)
            for z, r in [
                (0.431, 0.059),
                (0.469, 0.092),
                (0.506, 0.099),
                (0.542, 0.095),
                (0.568, 0.083),
                (0.578, 0.058),
            ]
        ],
        q.ink,
    )
    for k in (1, 4):
        f.pipe(rows[k], 0.006, q.red, True)
    f.stud((0.12 * s, -0.18, 0.505), 0.014, q.gilt)
    f.finish("Field • winged knee")["joint"] = "calf" + end
    f = Forge()
    rows = q.sweep(
        f,
        [
            (z, r, h, y, 0.137 * s)
            for z, r, h, y in [
                (0.001, 0.002, 0.002, -0.094),
                (0.001, 0.059, 0.146, -0.094),
                (0.015, 0.063, 0.149, -0.094),
                (0.038, 0.064, 0.143, -0.091),
                (0.059, 0.061, 0.133, -0.088),
                (0.073, 0.06, 0.114, -0.075),
                (0.101, 0.054, 0.060, -0.028),
                (0.153, 0.055, 0.057, -0.025),
            ]
        ],
        q.hide,
    )
    for k in (2, 6):
        f.pipe(rows[k], 0.005, q.ink, True)
    f.finish("Lower | foot" + end + " | felt")["joint"] = "foot" + end


def make(root, stage):
    body, rig, h = fitting.prepare(root / "Form2", "M")
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        o = bpy.data.objects[name]
        o.hide_set(True)
        o.hide_render = True
    hands(body, rig, h)
    q.hues()
    scene = bpy.context.scene
    before = set(scene.objects)
    finish("head", portrait, body)
    body_armor()
    for sign in [1, -1]:
        limb(sign)
    finish("prop_l", dun_arms.shield)
    finish("prop_r", dun_arms.dao)
    parts = set(scene.objects) - before
    for obj in parts:
        if obj.name.startswith("Q · "):
            title = obj.name[4:]
            joint = obj["joint"]
            if title.startswith("Ward wing"):
                obj.name = "Upper arm • fan" + (".001" if joint.endswith("_r") else "")
            elif title == "Ward":
                obj.name = "Chest | lacquer coat"
            elif title == "Nape":
                obj.name = "Head • nape"
            elif title.startswith("Shank"):
                obj.name = "Field • ridged shin" + (".001" if joint.endswith("_r") else "")
            else:
                obj.name = "Lower | " + joint + " | " + title
    fitting.attach(parts, rig)
    scene.name = "玄曜皇朝 · 饕餮重盾"
    view(scene, (-0.012, -0.153, 0.953), -45, 8, 2.12, 1680, 1780)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 7
    scene.cycles.max_bounces = 3
    output = root / "Jade"
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "Dun.blend"), compress=True)
    extract(output, stage, "Dun")
    for ext in ("npz", "json"):
        (stage / f"DunSource.{ext}").replace(stage / f"WardenSource.{ext}")
    meshes = (o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render)
    print("Dun master", sum(len(o.data.loop_triangles) for o in meshes), flush=True)


if __name__ == "__main__":
    make(*map(Path, sys.argv[-2:]))

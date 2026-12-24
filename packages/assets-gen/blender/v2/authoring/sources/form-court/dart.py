"""The Swift: atelier patterns, master assembly, still-life and capture.
blender -b -t 3 -P dart.py -- OATH COURT STAGE build proof [hero] [extract]
"""

import sys
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE)] + [
    str(HERE.parent / k) for k in ("form-oath", "form-guard", "form-study")
]
from regalia import Forge, Y, Z, angles, cloth, disk, dyes, paint, seq
from works import attach, collect, view

from dart_arms import emit, weapons
from dart_socket import HAND


def kettle():
    steel, gold, dark, bright = dyes()
    x0 = V((0, -0.077, 1.678))

    def bowl(a, t, d=0):
        u = cos(1.568 * t)
        return x0 + V(
            (
                (0.107 * u + d) * sin(a),
                -(0.132 * u + d) * cos(a) + 0.018 * t,
                0.017 * u * cos(a) + 0.121 * sin(1.568 * t),
            )
        )

    f = Forge()
    circle = angles(84)
    f.panel([[bowl(a, t) for a in circle] for t in seq(32)], steel)
    f.panel(
        [
            [bowl(a, 0, 0.042 * (1 - t)) - Z * (0.013 * (1 - t)) for a in circle]
            for t in seq(6)
        ],
        steel,
    )
    emit(f, "Spangenhelm • summer brim", "head", 0.003)
    f = Forge()
    f.panel(
        [[bowl(a, t, 0.002) for a in circle] for t in seq(5, 0.015, 0.1)], cloth()[0]
    )
    for t in (0.015, 0.1):
        f.pipe([bowl(a, t, 0.002) for a in circle], 0.0026, bright, True)
    f.pipe([bowl(a, 0, 0.042) - Z * 0.013 for a in circle], 0.0038, gold, True)
    for a in angles(22):
        f.stud(bowl(a, 0.053, 0.004), 0.0036, bright)
    for a in angles(4):
        f.pipe([bowl(a, t, 0.002) for t in seq(21, 0.107, 0.972)], 0.0024, gold)
    disk(f, bowl(0, 1), Z, 0.016)
    emit(f, "Spangenhelm • gilt seams", "head")
    # Leather lining wraps the back of the skull but leaves the ear exposed.
    f = Forge()
    aa = seq(48, 1.17, 2 * pi - 1.17)
    rows = [
        [
            V(
                (
                    0.095 * sin(a),
                    -0.073 - 0.106 * cos(a),
                    1.573 + 0.11 * t + 0.045 * max(0.0, cos(a) * (1 - t)),
                )
            )
            for a in aa
        ]
        for t in seq(10)
    ]
    f.panel(rows, dark, False)
    f.pipe(rows[0], 0.0028, cloth()[3])
    for side in (-1, 1):
        x = 0.085 * side
        strap = [
            V((x, -0.13, 1.681)),
            V((x, -0.123, 1.608)),
            V((0.066 * side, -0.137, 1.558)),
            V((0.035 * side, -0.148, 1.528)),
        ]
        f.panel(
            [[q + Y * w for w in (-0.008, 0.008)] for q in strap],
            cloth()[3],
            False,
            side > 0,
        )
        f.stud(strap[1], 0.005, gold)
    emit(f, "Spangenhelm • lining", "head", 0.004)


def jerkin():
    _, gold, _dark, bright = dyes()
    _, _, braid, leather = cloth()
    hide = paint("Russet calfskin", (0.192, 0.066, 0.024), 0.025, 0.49, 329, 0.47)

    def point(a, t, d=0):
        puff = sin(pi * 0.81 * t)
        seams = exp(-42 * sin(8 * a + 13 * t) ** 2) + exp(
            -42 * sin(8 * a - 13 * t) ** 2
        )
        ease = 0.003 * seams + 0.003 * cos(26 * a + 7 * t) * (1 - t) ** 3
        return V(
            (
                (0.162 + 0.061 * puff + d - ease) * sin(a),
                -0.037 - (0.137 + 0.036 * puff + d - ease) * cos(a),
                1.058 + 0.397 * t,
            )
        )

    f = Forge()
    f.panel([[point(a, t) for a in angles(156)] for t in seq(91)], hide)
    emit(f, "Chest | quilted jerkin", "spine_03", 0.006)
    f = Forge()
    for s in (-1, 1):
        f.pipe([point(0.91 * s, t, 0.003) for t in seq(35)], 0.0025, braid)
    for z in seq(9, 0.071, 0.74):
        f.stud(point(0, z, 0.002), 0.0043, bright)
    f.panel(
        [[point(u, t, 0.004) for u in (-0.077, 0.077)] for t in seq(19)], leather, False
    )
    emit(f, "Chest | button fly", "spine_03")
    for back in (False, True):
        f = Forge()

        def band(t, u, back=back):
            a = -0.919 + 1.526 * t + 0.245 * u
            return point(pi - a if back else a, 0.109 + 0.748 * t - 0.046 * u, 0.011)

        rows = [[band(t, u) for u in seq(10, -1, 1)] for t in seq(76)]
        f.panel(rows, leather, False, back)
        for k in (0, -1):
            f.pipe([r[k] for r in rows], 0.0022, braid)
        for t in seq(6, 0.26, 0.7):
            for u in (-0.78, 0.78):
                f.stud(band(t, u), 0.0034, gold)
        for u in (-0.91, 0.91):
            f.pipe(
                [
                    band(t, u) - Y * (0.01 if not back else -0.01)
                    for t in (0.464, 0.587)
                ],
                0.006,
                gold,
            )
        for t in (0.464, 0.587):
            f.pipe(
                [
                    band(t, u) - Y * (0.01 if not back else -0.01)
                    for u in seq(10, -0.94, 0.94)
                ],
                0.0058,
                bright,
            )
        emit(f, "Chest | sling belt", "spine_03", 0.004)


def wrap():
    _, gold, _, bright = dyes()
    blue, _, braid, _ = cloth()
    f = Forge()

    def at(a, t, d=0):
        # The leather collar fits inside; tension folds lead to an offset pin.
        k = sin(1.57 * t)
        wave = (0.009 * sin(13 * a + 1.8 * t) + 0.005 * sin(23 * a - 0.77 * t)) * t
        x = 0.096 + 0.246 * k + wave
        y = 0.10 + 0.115 * k + wave
        fall = (
            0.148
            + 0.094 * max(0.0, -cos(a))
            + 0.027 * sin(a)
            - 0.049 * max(0.0, cos(a - 0.22)) ** 12
        )
        return V(
            (
                (x + d) * sin(a),
                -0.037 - (y + d) * cos(a),
                1.52 - 0.032 * k - t**2 * fall + 0.004 * sin(a * 7 + 2 * t),
            )
        )

    rows = [[at(a, t) for a in angles(138)] for t in seq(44)]
    f.panel(rows, blue, True, True)
    f.pipe(rows[-1], 0.0041, braid, True)
    f.pipe(rows[-3], 0.0017, gold, True)
    f.pipe(rows[0], 0.003, braid, True)
    emit(f, "Head | dipped cape", "neck_01", 0.004)
    f = Forge()
    pin = at(0.204, 0.85, 0.008)
    disk(f, pin, -Y, 0.032)
    f.stud(pin - Y * 0.011, 0.014, bright)
    for i in range(3):
        f.pipe(
            [
                at(a, 0.12 + i * 0.145 + 0.04 * sin(a * 2 + i), 0.003) + Z * 0.006
                for a in angles(92)
            ],
            0.007,
            blue,
            True,
        )
    emit(f, "Head | pin and folds", "neck_01")
    f = Forge()
    f.panel(
        [
            [V((0.069 * sin(a), -0.053 - 0.078 * cos(a), z)) for a in angles(48)]
            for z in (1.423, 1.547)
        ],
        blue,
    )
    emit(f, "Head | neck cloth", "neck_01")
    for s in (1, -1):
        f = Forge()
        for j in (0, 1):

            def cap(a, t, j=j, s=s):
                r = (0.105 - 0.009 * j) * cos(t * 1.56)
                return V(
                    (
                        s * (0.227 + 0.017 * j + r * sin(a)),
                        -0.017 - r * cos(a),
                        1.327 - 0.039 * j + 0.084 * sin(t * 1.56),
                    )
                )

            rows = [[cap(a, t) for a in angles(52)] for t in seq(17)]
            f.panel(rows, cloth()[3], True, s < 0)
            f.pipe(rows[0], 0.003, gold, True)
        emit(
            f,
            "Upper arm | leather caps",
            "upperarm_l" if s == 1 else "upperarm_r",
            0.003,
        )


def stance():
    # Model-space display pose. VAT extraction uses the matching neutral bind
    # before this offset; dart_motion recreates the footwork from the same IK.
    from motion_math import Bone, I, chain, limbs
    from motion_math import V as vector

    transforms = {}
    drop = vector([0.009, 0.0, -0.014])
    for sign, side in ((1, "_l"), (-1, "_r")):
        limb = limbs(sign, True)[1]
        hip, _, ankle = limb
        landing = ankle + vector([0.0, -0.077 * sign, 0.0])
        upper, lower = chain(
            limb, hip + drop, landing, vector([0.06 * sign, -1.0, 0.14]), I
        )
        transforms.update(
            {
                "thigh" + side: upper,
                "calf" + side: lower,
                "foot" + side: Bone(ankle, landing),
            }
        )
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        tr = transforms.get(o.parent_bone, Bone(target=drop))
        # Correct the source in the object's own coordinates. Parenting and
        # armature editability survive the display pose.
        M = Matrix(tr.r.tolist()).to_4x4()
        M.translation = V(tr.d)
        o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()


def build(root, court, stage):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Warden.blend"))
    sc = bpy.context.scene
    rig = bpy.data.objects["M.Rig"]
    rig.pose.bones["head"].scale = (0.965,) * 3
    body = bpy.data.objects["M.Body"]
    body.data.shape_keys.key_blocks["veteran"].value = 0.25
    hidden = next(m.vertex_group for m in body.modifiers if m.type == "MASK")
    body.vertex_groups[hidden].add(
        [
            v.index
            for v in body.data.vertices
            if 1.42 < v.co.z < 1.525 and abs(v.co.x) < 0.18
        ],
        1.0,
        "REPLACE",
    )
    hand = rig.pose.bones["hand_r"]
    hand.matrix = (
        Matrix.Translation(hand.head)
        @ Matrix(HAND.tolist()).to_4x4()
        @ hand.matrix.to_3x3().to_4x4()
    )
    bpy.context.view_layer.update()
    # Extend the lining to the sleeve, not the old flexed wrist boundary.
    for m in list(body.modifiers)[1:]:
        m.show_viewport = False
    bpy.context.view_layer.update()
    live = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert len(live.data.vertices) == len(body.data.vertices)
    mask = next(m.vertex_group for m in body.modifiers if m.type == "MASK")
    glove = [
        v.index
        for v in live.data.vertices
        if v.co.x < -0.246 and 0.765 < v.co.z < 1.025
    ]
    body.vertex_groups[mask].remove(glove)
    exposed = set(glove)
    for face in body.data.polygons:
        if exposed.intersection(face.vertices):
            face.material_index = 1
    for m in list(body.modifiers)[1:]:
        m.show_viewport = True
    bpy.context.view_layer.update()
    for o in list(sc.objects):
        if o.name.startswith(
            (
                "Sword",
                "Escutcheon",
                "Spangenhelm",
                "Head ",
                "Chest |",
                "Field •",
                "Upper arm",
                "Arm • riveted",
                "Forearm | fluted",
                "Forearm | reinforcing",
            )
        ):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.name.startswith("Lower | pelvis |") and "belt" not in o.name:
            for v in o.data.vertices:
                hem = min(1.0, max(0.0, (1.052 - v.co.z) / 0.353))
                v.co.z += hem * 0.052
                v.co.x *= 1 - 0.056 * hem
                v.co.y = (v.co.y + 0.034) * (1 - 0.054 * hem) - 0.034
    before = set(sc.objects)
    kettle()
    jerkin()
    wrap()
    weapons()
    items = sorted(set(sc.objects) - before, key=lambda o: o.name)
    attach(items, rig)
    collect("01 • The Swift", items)
    sc.name = "Aegis • Skirmisher"
    view(sc, (0.071, -0.088, 1.009), -18, 4, 2.198, 1260, 1640)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / "Dart.blend"), compress=True)
    stance()
    bpy.ops.wm.save_as_mainfile(filepath=str(court / "Dart.blend"), compress=True)


def render(court, stage, mode):
    bpy.ops.wm.open_mainfile(filepath=str(court / "Dart.blend"))
    sc = bpy.context.scene
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = 4
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    hero = mode == "hero"
    sc.cycles.samples = 13 if hero else 3
    for name, yaw in [("Dart", -18)] if hero else [("DartFront", 0), ("DartSide", -90)]:
        view(
            sc,
            (0.077, -0.088, 1.009),
            yaw,
            4 if hero else 0,
            2.20,
            1160 if hero else 610,
            1500 if hero else 818,
        )
        sc.render.filepath = str(court / (name + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    source, target, temp, *flags = sys.argv[sys.argv.index("--") + 1 :]
    root, court, stage = map(Path, (source, target, temp))
    if "build" in flags:
        build(root, court, stage)
    if "extract" in flags:
        from extract import extract

        extract(stage, stage, "Dart")
        for ext in (".npz", ".json"):
            (stage / ("DartSource" + ext)).replace(stage / ("SkirmisherSource" + ext))
    for mode in ("proof", "hero"):
        if mode in flags:
            render(court, stage, mode)

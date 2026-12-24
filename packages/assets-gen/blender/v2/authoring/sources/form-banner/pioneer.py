"""The Ditchwright. Run blender ... -P pioneer.py -- OATH BANNER STAGE build extract proof [hero]."""

import sys
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from mathutils import Vector as V

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT)] + [
    str(ROOT.parent / f"form-{s}") for s in ("oath", "guard", "study")
]
from pioneer_motion import Carrier, arms, grasp, stations
from pioneer_tools import emit, mattock, rack
from regalia import Forge, X, Y, Z, angles, cloth, disk, dyes, insignia, paint, seq
from works import attach, collect, view


def cap():
    iron, gold, dark, bright = dyes()
    blue, _, braid, hide = cloth()

    def point(a, t, d=0):
        # A low iron skull, broad at the ears, with a shallow comb over the brow.
        w = cos(t * 1.565) ** 0.89
        r = d + 0.004 * w * exp(-55 * sin(a) ** 2)
        return V(
            (
                (0.113 * w + r) * sin(a),
                -0.067 + 0.008 * t - (0.132 * w + r) * cos(a),
                1.667 + 0.021 * cos(a) * w + 0.132 * sin(t * 1.565),
            )
        )

    f = Forge()
    f.panel([[point(a, t) for a in angles(88)] for t in seq(34)], iron)
    brim = [
        [point(a, 0, 0.047 * (1 - t)) - Z * (0.015 * (1 - t)) for a in angles(88)]
        for t in seq(6)
    ]
    f.panel(brim, iron)
    emit(f, "Spangenhelm • digger hat", "head", 0.004)
    f = Forge()
    f.pipe(brim[0], 0.0042, gold, True)
    f.panel(
        [[point(a, t, 0.002) for a in angles(88)] for t in seq(6, 0.018, 0.14)], hide
    )
    for t in (0.017, 0.14):
        f.pipe([point(a, t, 0.002) for a in angles(88)], 0.0023, braid, True)
    for a in angles(16):
        f.stud(point(a, 0.08, 0.004), 0.004, bright)
    for a in (0, pi):
        f.pipe([point(a, t, 0.002) for t in seq(24, 0.136, 1)], 0.005, iron)
    disk(f, point(0, 0.084, 0.005), -Y, 0.014)
    emit(f, "Spangenhelm • rove band", "head")

    f = Forge()
    rows = [
        [
            V(
                (
                    0.1 * sin(a),
                    -0.06 - 0.121 * cos(a),
                    1.528 + 0.158 * t + 0.043 * (1 - t) * cos(a),
                )
            )
            for a in seq(44, 1.03, 2 * pi - 1.03)
        ]
        for t in seq(14)
    ]
    f.panel(rows, dark, False)
    f.pipe(rows[0], 0.003, hide)
    for s in (-1, 1):
        x = 0.089 * s
        pts = [
            V((x, -0.121, 1.683)),
            V((x, -0.129, 1.606)),
            V((0.068 * s, -0.138, 1.558)),
            V((0.043 * s, -0.133, 1.526)),
        ]
        f.panel([[p + Y * u for u in [-0.011, 0.011]] for p in pts], hide, False, s > 0)
        f.stud(pts[1], 0.0051, gold)
    emit(f, "Spangenhelm • chin laces", "head", 0.004)

    f = Forge()

    def cowl(a, t, d=0):
        g = t**0.73 + 0.024 * sin(3 * a) * t
        pleat = 0.007 * sin(13 * a + 5 * t) * g + 0.007 * sin(
            31 * t + 0.94 * cos(3 * a)
        )
        return V(
            (
                (0.085 + 0.173 * g + d + pleat) * sin(a),
                -0.044 - (0.087 + 0.148 * g + d + pleat) * cos(a),
                1.55
                - 0.126 * t
                - 0.023 * t * cos(a)
                - 0.034 * t**3 * max(0, cos(a - 0.31)) ** 7,
            )
        )

    rows = [[cowl(a, t) for a in angles(119)] for t in seq(40)]
    f.panel(rows, blue, True, True)
    f.pipe(rows[-1], 0.004, braid, True)
    f.pipe(rows[-3], 0.0017, gold, True)
    disk(f, cowl(-0.57, 0.77, 0.01), V((-0.48, -0.84, 0.43)), 0.024)
    emit(f, "Head | folded kerchief", "neck_01", 0.005)


def jerkin():
    iron, gold, dark, bright = dyes()
    blue, ivory, braid, hide = cloth()
    buffalo = paint("Boiled oxhide", (0.235, 0.084, 0.027), 0.01, 0.49, 356, 0.46)

    def at(a, t, d=0):
        span = sin(pi * 0.76 * t)
        r = 0.0035 * cos(18 * a + 2 * t) + 0.0027 * sin(25 * a + 13 * t)
        return V(
            (
                (0.157 + 0.079 * span + d + r) * sin(a),
                -0.036 - (0.119 + 0.065 * span + d + r) * cos(a),
                1.054 + 0.415 * t + 0.024 * t**4 * cos(a) ** 2,
            )
        )

    f = Forge()
    rows = [[at(a, t) for a in angles(112)] for t in seq(41)]
    f.panel(rows, blue)
    emit(f, "Chest | work coat", thick=0.007)
    f = Forge()
    rows = [
        [at(a, t, 0.009) for a in seq(64, -0.873, 0.873)] for t in seq(47, 0.095, 0.852)
    ]
    f.panel(rows, buffalo, False)
    for pts in [rows[-1], rows[0], [r[0] for r in rows], [r[-1] for r in rows]]:
        f.pipe(pts, 0.004, hide)
    emit(f, "Chest | apron bib", thick=0.004)
    f = Forge()
    insignia(
        f, lambda x, z: at(x / 0.234, 0.483 + z / 0.415, 0.016), 0.106, ivory, braid
    )
    emit(f, "Chest | cross pattée")
    for s in (-1, 1):

        def strap(t, u, s=s):
            a = (0.823 + 0.117 * cos(pi * t) + 0.113 * u) * s
            if t < 0.87:
                return at(a, t, 0.021 - 0.018 * max(0, min(1, (t - 0.76) / 0.11)))
            first = at(a, 0.87, 0.003)
            h = (t - 0.87) * pi
            return (
                first
                + Y * (0.169 * (1 - cos(h)))
                + Z * (0.077 * sin(h) - 0.061 * (1 - cos(h)))
                + X * (s * 0.016 * sin(h))
            )

        f = Forge()
        rows = [[strap(t, u) for u in seq(8, -1, 1)] for t in seq(82, 0.101, 1.87)]
        f.panel(rows, dark, False, s < 0)
        for u in [-0.91, 0.91]:
            f.pipe([strap(t, u) for t in seq(64, 0.101, 1.87)], 0.002, braid)
            for t in seq(22, 0.095, 0.84):
                f.pipe(
                    [
                        strap(t, u * 0.86) - Y * 0.003,
                        strap(t + 0.019, u * 0.86) - Y * 0.003,
                    ],
                    0.0012,
                    braid,
                )
        for t in [0.39, 0.55]:
            f.pipe([strap(t, u) - Y * 0.009 for u in seq(10, -1, 1)], 0.0053, gold)
        for u in [-1, 1]:
            f.pipe([strap(t, u) - Y * 0.009 for t in [0.39, 0.55]], 0.0053, gold)
        for t in [0.13, 0.28, 0.665, 0.745, 0.826]:
            f.stud(strap(t, 0) - Y * 0.004, 0.0045, bright)
        emit(f, "Chest | yoke strap", thick=0.005)

    for sign, side in [(1, "_l"), (-1, "_r")]:
        f = Forge()
        for h in [0.542]:

            def band(a, t, sign=sign, h=h):
                return V(
                    (
                        sign * 0.122 + 0.082 * sin(a),
                        -0.038 - 0.085 * cos(a),
                        h + 0.033 * t + 0.012 * cos(a),
                    )
                )

            rows = [[band(a, t) for a in angles(45)] for t in seq(4)]
            f.panel(rows, dark)
            f.pipe(rows[0], 0.002, braid, True)
        emit(f, "Field • winged brace", "calf" + side, 0.003)
        f = Forge()
        for i in range(2):
            rows = []
            for t in seq(18):
                r = (0.109 + 0.009 * i) * cos(1.56 * t)
                rows.append(
                    [
                        V(
                            (
                                sign * (0.244 - 0.024 * i + r * sin(a)),
                                -0.022 - r * cos(a),
                                1.309
                                + 0.058 * i
                                + 0.127 * sin(1.56 * t)
                                + 0.008 * cos(2 * a),
                            )
                        )
                        for a in angles(56)
                    ]
                )
            f.panel(rows, hide if i == 0 else blue, True, sign < 0)
            f.pipe(rows[0], 0.004, braid, True)
            for a in range(0, 56, 7):
                f.stud(rows[2][a], 0.004, gold)
        emit(f, "Upper arm | quilted roll", "upperarm" + side, 0.005)
        from regalia import lathe

        elbow, wrist = map(V, arms[sign][1:3])
        axis = (wrist - elbow).normalized()
        f = Forge()
        lathe(
            f,
            wrist,
            axis,
            [
                (-0.065, 0.052),
                (-0.024, 0.049),
                (0.007, 0.049),
                (0.016, 0.044),
                (0.023, 0.033),
                (0.023, 0.016),
            ],
            dark,
        )
        lathe(
            f,
            wrist,
            axis,
            [(-0.015, 0.045), (-0.014, 0.051), (-0.007, 0.052), (-0.005, 0.046)],
            hide,
        )
        emit(f, "Forearm | turned cuff", "lowerarm" + side)


def dress(scene):
    body = bpy.data.objects["M.Body"]
    body.data.shape_keys.key_blocks["veteran"].value = 0.98
    body.data.shape_keys.key_blocks["stout"].value = 0.41
    body.data.shape_keys.key_blocks["power"].value = 0.86
    # Shorten the head and broaden the jaw under the open brim.
    rig = bpy.data.objects["M.Rig"]
    rig.pose.bones["head"].scale = (1.024, 1.024, 0.98)
    bpy.context.view_layer.update()
    for obj in list(scene.objects):
        if (
            obj.name.startswith(
                (
                    "Sword",
                    "Escutcheon",
                    "Spangenhelm",
                    "Head |",
                    "Chest |",
                    "Upper arm",
                    "Forearm | fluted",
                    "Forearm | reinforcing",
                    "Arm • riveted",
                    "Field • ridged",
                )
            )
            or "links" in obj.name
        ):
            bpy.data.objects.remove(obj, do_unlink=True)
        elif "walnut beard" in obj.name:
            for v in obj.data.vertices:
                x, y, z = v.co
                t = max(0, min(1, (1.592 - z) / 0.124))
                v.co = V((x * (1.06 + 0.041 * t), y - 0.006 * t, z + 0.046 * t))
            for i in range(len(obj.data.materials)):
                u = i * 0.028
                obj.data.materials[i] = paint(
                    "Grizzled " + str(i), (0.085 + u, 0.042 + u, 0.022 + u), 0, 0.76
                )
        elif obj.name.startswith("Arm • rerebrace"):
            obj.data.materials[0] = cloth()[0]
        elif obj.name.startswith("Lower | pelvis") and "belt" not in obj.name:
            for v in obj.data.vertices:
                t = max(0, min(1, (1.042 - v.co.z) / 0.356))
                v.co.z += t * 0.071
                v.co.x *= 1 - 0.044 * t
        elif "Campaign boot" in obj.name:
            for v in obj.data.vertices:
                v.co.z += 0.051 * max(0, min(1, (v.co.z - 0.26) / 0.14))
        elif "Breeches" in obj.name:
            for v in obj.data.vertices:
                v.co.z += 0.107 * max(0, min(1, (v.co.z - 0.614) / 0.099))
                v.co.x *= 1.047
        elif obj.name.startswith("Field • winged"):
            obj.data.materials[0] = cloth()[3]
    return rig


def stance(rig):
    g = np.array(["M.Body"])
    q = Carrier(np.zeros((1, 3)), np.zeros((1, 3)), g, "idle", 0.0)
    for s, side in [(1, "l"), (-1, "r")]:
        transforms = grasp(q, s)
        chain = [
            rig.pose.bones[k + "_" + side] for k in ("upperarm", "lowerarm", "hand")
        ]
        before = [b.matrix.copy() for b in chain]
        for bone, m, d in zip(chain, before, transforms, strict=True):
            pose = Matrix(d.r) @ m.to_3x3()
            bone.matrix = Matrix.Translation(bone.head) @ pose.to_4x4()
            bpy.context.view_layer.update()
        rig["Grip." + side] = transforms[-1](arms[s][3]).tolist()
        rig["Axis." + side] = stations(q)[1][:, 2].tolist()
        delta = (
            rig.pose.bones["index_01_" + side].head
            - rig.pose.bones["pinky_01_" + side].head
        )
        dot = delta.normalized().dot(V(rig["Axis." + side]))
        print("Index leads", side, dot)
        assert dot > 0.93
    bpy.context.view_layer.update()


def build(root, out, stage):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Warden.blend"))
    scene = bpy.context.scene
    rig = dress(scene)
    before = set(scene.objects)
    cap()
    jerkin()
    mattock()
    rack()
    new = sorted(set(scene.objects) - before, key=lambda o: o.name)
    attach(new, rig)
    collect("01 • The Ditchwright", new)
    scene.name = "Aegis • Field Pioneer"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    view(scene, (0.061, -0.054, 0.983), -19, 4, 2.159, 1312, 1640)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / "Pioneer.blend"), compress=True)
    tools = [(o, o.matrix_world.copy()) for o in new if o.parent_bone == "prop_r"]
    stance(rig)
    for o, world in tools:
        o.matrix_world = world
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Pioneer.blend"), compress=True)
    from audit import BARS, measure

    BARS["Pioneer"] = {s: ("Sword • ash", r) for s, r in [("l", 14.63), ("r", 13.96)]}
    result = measure(
        "Pioneer", bpy.context.evaluated_depsgraph_get(), rig, list(scene.objects)
    )
    for hand in result.values():
        assert all(abs(r) < 0.65 and gap < 0.65 for r, gap in hand["digits"].values())


def render(out, hero):
    bpy.ops.wm.open_mainfile(filepath=str(out / "Pioneer.blend"))
    sc = bpy.context.scene
    sc.cycles.samples = 11 if hero else 3
    for name, yaw in (
        [("Pioneer", -23)]
        if hero
        else [("PioneerFront", -8), ("PioneerRear", 141), ("PioneerSide", -89)]
    ):
        view(
            sc,
            (0.072, -0.07, 0.983),
            yaw,
            6,
            2.176,
            1120 if hero else 560,
            1400 if hero else 700,
        )
        sc.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    source, dest, temp, *flags = sys.argv[sys.argv.index("--") + 1 :]
    root, out, stage = map(Path, (source, dest, temp))
    if "build" in flags:
        build(root, out, stage)
    if "extract" in flags:
        from extract import extract

        extract(stage, stage, "Pioneer")
    for opt in ("proof", "hero"):
        if opt in flags:
            render(out, opt == "hero")

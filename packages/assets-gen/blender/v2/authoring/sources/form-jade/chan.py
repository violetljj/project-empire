"""Six-ring chan pilgrim • Blender -b -t 3 --factory-startup -P chan.py -- Form2 Jade Stage."""

import sys
from pathlib import Path
from math import sin, cos, pi, tau, exp
import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from fitting import glove, prepare
from forge import package, view
from sentinel_mail import Forge, paint, angles
from qiang_kit import sweep
from motion_math import limbs
from motion_arms import STAFF
from extract import extract


def seal(tool, name, joint="spine_03", depth=0):
    item = tool.finish("Chan • " + name, depth)
    item["joint"] = joint
    return item


def seq(n, a=0, b=1):
    return [a + (b - a) * i / n for i in range(n + 1)]


def dyes():
    global saffron, cinnabar, silk, brass, lining, jade, wood, stone, ink
    saffron = paint("Safflower and turmeric", (0.676, 0.271, 0.047), 0, 0.79, 581)
    cinnabar = paint("Vermilion brocade", (0.522, 0.042, 0.013), 0, 0.69, 409)
    silk = paint("Team silk · field", (0.032, 0.151, 0.192), 0, 0.74, 600)
    brass = paint("Satin bronze", (0.787, 0.420, 0.093), 0.68, 0.46)
    lining = paint("Unbleached flax", (0.767, 0.602, 0.37), 0, 0.85, 513)
    jade = paint("Nephrite", (0.019, 0.285, 0.176), 0.18, 0.24)
    wood = paint("Sandalwood", (0.105, 0.027, 0.012), 0, 0.33)
    stone = paint("Hoarfrost", (0.32, 0.269, 0.204), 0, 0.82)
    ink = paint("Soot", (0.029, 0.019, 0.015), 0, 0.69)


def portrait(body):
    # A lowered temple, heavy cheek pads, flat bridge and broad, soft jaw.
    key = body.shape_key_add(name="Elder · Guanshan", from_mix=False)
    key.value = 1
    for v in key.data:
        x, y, z = v.co
        if not (z > 1.512 and abs(x) < 0.118):
            continue

        def bell(a, b):
            return exp(-(((z - a) / b) ** 2))

        cheek = bell(1.617, 0.034) * exp(-(((abs(x) - 0.048) / 0.025) ** 2))
        nose = bell(1.627, 0.035) * exp(-((x / 0.018) ** 2))
        ear = bell(1.621, 0.041) * exp(-(((abs(x) - 0.091) / 0.011) ** 2))
        v.co += V(
            (
                x * (0.075 * bell(1.575, 0.039) + 0.074 * cheek + 0.11 * bell(1.728, 0.041)),
                0.007 * nose - 0.005 * cheek,
                -0.012 * ear - 0.004 * cheek + 0.004 * bell(1.745, 0.034),
            )
        )
    # Salt and pepper at the temples, brow creases and the pouch below the eye.
    glaze = body.data.color_attributes["Glaze"]
    if glaze.domain == "POINT":
        for v, c in zip(key.data, glaze.data):
            x, y, z = v.co
            if z < 1.54 or abs(x) > 0.113:
                continue
            old = c.color[:3]
            fade = min(1, max(0, (z - 1.726 + 0.38 * (y + 0.15)) / 0.027))
            socket = exp(-(((z - 1.645) / 0.007) ** 2) - ((abs(x) - 0.038) / 0.022) ** 2)
            c.color = (*(k * (1 - 0.23 * socket - 0.28 * fade) + 0.022 * fade for k in old), 1)
    for obj in bpy.context.scene.objects:
        if obj.name == "Brow":
            obj.data.materials[0] = ink
    # Separate swept silver brows, not a helmet or a painted hair cap.
    t = Forge()
    for s in (-1, 1):
        for j in range(8):
            path = [
                V(
                    (
                        s * (0.008 + 0.056 * u),
                        -0.170 + 0.032 * u**2 + 0.00019 * j,
                        1.674 + 0.006 * sin(pi * u) - 0.013 * u**3 + 0.0012 * j,
                    )
                )
                for u in seq(15)
            ]
            t.pipe(path, 0.00155, stone if j % 3 else ink)
    seal(t, "Snow brows", "head")


def cloth(a, z, d=0):
    # Shared coordinate field keeps the kashaya and its winding grid in register.
    f = max(0, (1.050 - z) / 0.89)
    h = min(1, max(0, (z - 1.05) / 0.461))
    pleat = (0.006 + 0.008 * f) * cos(17 * a + 0.48 * sin(z * 5 + 2 * a)) + 0.003 * cos(29 * a - z * 4)
    gather = 0.005 * cos(52 * z + 3 * sin(4 * a)) * exp(-(((z - 1.074) / 0.21) ** 2))
    w = 0.185 + 0.071 * f**0.62 + 0.034 * sin(pi * h) - 0.103 * h**10
    r = 0.142 + 0.079 * f**0.86 + 0.029 * sin(pi * h) - 0.049 * h**7
    q = d + pleat + gather
    return V(((w + q) * sin(a), -0.026 - (r + q) * cos(a), z))


def vestments():
    t = Forge()
    t.panel(
        [
            [cloth(a, z + 0.017 * max(0, 0.68 - z) * cos(6 * a)) for a in angles(176)]
            for z in seq(151, 0.166, 1.511)
        ],
        saffron,
    )
    seal(t, "Saffron", depth=0.005)
    t = Forge()
    sweep(
        t,
        [
            (1.475, 0.09, 0.096, -0.03),
            (1.505, 0.094, 0.097, -0.03),
            (1.529, 0.086, 0.092, -0.032),
            (1.533, 0.052, 0.059, -0.033),
        ],
        lining,
    )
    seal(t, "Neck fold", "neck_01", 0.002)
    t = Forge()
    for side in (1, -1):

        def collar(v, u):
            v *= 0.82 if side == 1 else 0.935
            z = 1.504 - 0.269 * v
            a = side * (1.066 - 1.735 * v + u * 0.19)
            return cloth(a, z, 0.012 - 0.004 * side)

        t.panel([[collar(v, u) for u in seq(12, -1, 1)] for v in seq(55)], lining, False, side == 1)
        t.pipe([collar(v, 1) for v in seq(55)], 0.004, cinnabar)
    seal(t, "Collar", depth=0.005)

    # From the bare right sleeve all the way around to the covered left shoulder.
    def field(a, v, offset=0):
        base = 0.415 - 0.104 * sin(a) + 0.017 * cos(4 * a)
        top = 1.288 + 0.214 * sin(a) + 0.015 * cos(a * 2)
        return cloth(a, base + (top - base) * v, 0.027 + offset + 0.005 * sin(6 * pi * v + 5 * a))

    start = -1.155
    t = Forge()
    t.panel([[field(a, v) for a in angles(216)] for v in seq(100)], silk)
    seal(t, "Fields", depth=0.005)
    t = Forge()
    for v in [0, 1]:
        t.panel(
            [[field(a, u, 0.005) for a in angles(200)] for u in seq(7, v - 0.017, v + 0.017)], cinnabar
        )
        for w in [-0.017, 0.017]:
            t.pipe([field(a, v + w, 0.007) for a in angles(181)], 0.004, brass, True)
    seal(t, "Brocade", depth=0.003)
    t = Forge()
    # Staggered long and short rice plots, sewn up the seven columns.
    for i in range(7):
        a = start + tau * i / 7
        b = a + tau / 7
        t.pipe([field(a, v, 0.005) for v in seq(77)], 0.007, brass)
        for v in [0.19, 0.566] if i % 2 else [0.43, 0.81]:
            t.pipe([field(u, v, 0.005) for u in seq(52, a, b)], 0.005, brass)
        for v in [0.034, 0.966]:
            t.stud(field(a, v, 0.011), 0.0095, brass)
    seal(t, "Sutures")
    t = Forge()
    p = field(0.99, 0.934, 0.012)
    t.stud(p, 0.042, brass)
    t.stud(p + V((0.026, -0.025, 0)), 0.023, jade)
    for a in angles(9):
        t.stud(p + V((0.019 + 0.019 * cos(a), -0.021 + 0.019 * cos(a), 0.028 * sin(a))), 0.006, brass)
    seal(t, "Clasp")


def mala():
    # Equidistant beads along the curve, not equidistant angles around the neck.
    from bisect import bisect

    # Ease the path round the nape rather than bending at the collar seam.
    path = []
    for a in angles(720):
        f = max(0, cos(a))
        z = 1.504 - 0.326 * f**1.46
        y = -0.029 - 0.123 * cos(a) - 0.106 * (1 - exp(-8 * f)) - 0.05 * sin(pi * f)
        path.append(V((0.132 * sin(a), y, z)))
    t = Forge()
    t.pipe(path, 0.005, wood, True)
    dist = [0]
    for a, b in zip(path, path[1:] + path[:1]):
        dist.append(dist[-1] + (a - b).length)
    for i in range(36):
        pos = path[bisect(dist, dist[-1] * i / 36) - 1]
        t.stud(pos, 0.019 if i % 6 else 0.022, wood if i % 6 else brass)
    t.stud(path[0] + V((0, 0, -0.043)), 0.027, jade)
    seal(t, "Mala")


def limb(side):
    suffix = "_r" if side == -1 else "_l"
    shoulder, elbow, wrist = map(V, limbs(side, True)[0])
    for upper, a, b in [(True, shoulder, elbow), (False, elbow, wrist)]:
        axis = (b - a).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)

        def row(v, offset=0):
            out = []
            for u in angles(88):
                if upper:
                    r = 0.087 + 0.008 * v - 0.059 * max(0, 1 - v * 3.4) ** 2 - 0.055 * v**10
                    h = -0.254 + 1.514 * v
                else:
                    r = 0.085 + 0.016 * sin(pi * v) - 0.034 * v**9 - 0.051 * (1 - v) ** 10
                    h = -0.22 + 1.246 * v
                r += 0.005 * cos(10 * u - 2 * v) + 0.005 * cos(26 * v + 2 * sin(u * 3)) + offset
                out.append(a.lerp(b, h) + r * (x * cos(u) + y * sin(u)))
            return out

        t = Forge()
        t.panel([row(v) for v in seq(58)], saffron)
        seal(t, "Sleeve", ("upperarm" if upper else "lowerarm") + suffix, 0.004)
        if not upper:
            t = Forge()
            t.panel([row(v, 0.006) for v in seq(16, 0.712, 0.924)], silk)
            seal(t, "Cuff", "lowerarm" + suffix, 0.003)
            t = Forge()
            for v in [0.712, 0.924]:
                t.pipe(row(v, 0.006), 0.007, cinnabar, True)
            t.pipe(row(0.748, 0.006), 0.0038, brass, True)
            seal(t, "Binding", "lowerarm" + suffix)
    for bone, profile in [
        ("thigh", [(0.401, 0.048), (0.482, 0.078), (0.611, 0.09), (0.893, 0.073)]),
        ("calf", [(0.064, 0.041), (0.121, 0.057), (0.214, 0.063), (0.46, 0.07), (0.512, 0.055)]),
    ]:
        t = Forge()
        sweep(
            t, [(z, r, r * 1.08, -0.036, side * (0.137 - 0.03 * z)) for z, r in profile], lining, 0.049
        )
        seal(t, "Puttees", bone + suffix)
    t = Forge()
    rows = sweep(
        t,
        [
            (z, w, r, y, side * cx)
            for z, w, r, y, cx in [
                (0.002, 0.003, 0.003, -0.104, 0.146),
                (0.002, 0.061, 0.147, -0.105, 0.146),
                (0.022, 0.065, 0.149, -0.108, 0.146),
                (0.051, 0.066, 0.146, -0.108, 0.145),
                (0.072, 0.056, 0.121, -0.089, 0.141),
                (0.086, 0.054, 0.091, -0.061, 0.138),
                (0.12, 0.053, 0.068, -0.031, 0.137),
                (0.129, 0.045, 0.052, -0.026, 0.137),
            ]
        ],
        ink,
    )
    t.pipe(rows[2], 0.006, lining, True)
    seal(t, "Cloth shoe", "foot" + suffix)


def staff():
    x, y = STAFF[:2]
    t = Forge()
    rows = sweep(
        t,
        [
            (z, r, r, y, x)
            for z, r in [
                (0.004, 0.003),
                (0.006, 0.022),
                (0.051, 0.023),
                (0.065, 0.0178),
                (0.55, 0.0178),
                (1.154, 0.0178),
                (1.713, 0.0178),
                (1.724, 0.023),
                (1.856, 0.023),
            ]
        ],
        wood,
    )
    for i in [2, 7, 8]:
        t.pipe(rows[i], 0.004, brass, True)
    seal(t, "Shank", "prop_r")
    t = Forge()
    sweep(
        t,
        [(z, r, r, y, x) for z, r in [(1.736, 0.023), (1.741, 0.026), (1.803, 0.026), (1.81, 0.023)]],
        cinnabar,
    )
    sweep(
        t,
        [
            (z, r, r, y, x)
            for z, r in [
                (1.81, 0.027),
                (1.821, 0.039),
                (1.847, 0.029),
                (1.868, 0.05),
                (1.89, 0.041),
                (1.909, 0.013),
                (2.089, 0.009),
            ]
        ],
        brass,
        0.097,
    )
    for a in angles(9):
        t.stud(V((x + 0.036 * sin(a), y + 0.036 * cos(a), 1.882)), 0.013, brass)
    for z, r in [(1.984, 0.033), (2.097, 0.026)]:
        sweep(
            t,
            [
                (z + h * r, k * r, k * r, y, x)
                for h, k in [(-1.48, 0.1), (-0.3, 1), (0.14, 0.98), (1.6, 0.02)]
            ],
            jade,
            0.09,
        )
    seal(t, "Lotus", "prop_r")
    t = Forge()
    for s in (-1, 1):
        t.pipe(
            [V((x + s * 0.112 * sin(pi * v) * (1.24 - 0.52 * v), y, 1.87 + 0.222 * v)) for v in seq(82)],
            0.012,
            brass,
            n=16,
        )
    seal(t, "Mandorla", "prop_r")
    t = Forge()
    for s in (-1, 1):
        for k in range(3):
            u = 0.085 + 0.094 * k
            pivot = V((x + s * 0.112 * sin(pi * u) * (1.24 - 0.52 * u), y, 1.87 + 0.222 * u))
            t.pipe(
                [
                    pivot + V((0.019 * cos(a), s * 0.033 * cos(a), 0.046 * sin(a) - 0.029))
                    for a in angles(54)
                ],
                0.0067,
                brass,
                True,
                n=12,
            )
    seal(t, "Six rings", "prop_r")


if __name__ == "__main__":
    base, out, work = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    body, rig, center = prepare(base, "M")
    assert (center - V(STAFF)).length < 0.001
    for key in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        ob = bpy.data.objects[key]
        ob.hide_set(True)
        ob.hide_render = True
    glove(body, rig, False)
    for face in body.data.polygons:
        face.material_index = 0
    dyes()
    package("01 • 关山", rig, lambda: portrait(body))
    package("02 • 福田", rig, lambda: (vestments(), mala(), limb(-1), limb(1)))
    package("03 • 六环", rig, staff)
    scene = bpy.context.scene
    scene.name = "玄曜皇朝 · 六环行者"
    view(scene, (-0.055, -0.118, 1.063), 19, 4, 2.286, 940, 1610)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 3
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Chan.blend"), compress=True)
    extract(out, work, "Chan")
    print(
        "Chan evaluated triangles",
        sum(
            len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.loop_triangles)
            for o in bpy.context.scene.objects
            if o.type == "MESH" and not o.hide_render
        ),
    )
    for ext in ("npz", "json"):
        (work / f"ChanSource.{ext}").replace(work / f"FriarSource.{ext}")

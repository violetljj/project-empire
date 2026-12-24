"""割禾人 / Xuanyao field levy. Blender -b -P min.py -- ATELIER STAGE."""

import sys
from math import cos, exp, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE),
    str(HERE.parent / "form-guard"),
    str(HERE.parent / "form-oath"),
]

import fitting
import foregrip
import grasp
import levy
import qiang_kit as q
from extract import extract
from forge import view
from march_arms import POINTS, forward, frame
from regalia import Forge, X, Y, Z, angles, paint, seq


def seal(f, tag, bone):
    f.finish(tag)["joint"] = bone


def portrait(body):
    # Keep all 13,380 body vertices; profile the cheek arch, nose and taper of chin.
    body.data.shape_keys.key_blocks["veteran"].value = 0.21
    key = body.shape_key_add(name="Min · reed cutter", from_mix=False)
    key.value = 1
    for ref, v in zip(body.data.shape_keys.key_blocks["Basis"].data, key.data):
        x, y, z = ref.co
        if z < 1.493 or y > -0.066 or abs(x) > 0.109:
            continue

        def bell(a, b, u, w, x=x, z=z):
            return exp(-(((abs(x) - a) / u) ** 2) - ((z - b) / w) ** 2)

        cheek = bell(0.06, 1.624, 0.031, 0.023)
        nose = bell(0, 1.622, 0.015, 0.036)
        chin = bell(0.032, 1.558, 0.041, 0.036)
        v.co += V((x * (0.105 * cheek - 0.113 * chin), 0.005 * (nose - cheek), -0.006 * chin))
    f = Forge()
    profile = [
        (1.610, 0.089, 0.115, -0.049),
        (1.674, 0.097, 0.130, -0.048),
        (1.727, 0.092, 0.122, -0.048),
        (1.769, 0.073, 0.099, -0.041),
        (1.791, 0.044, 0.060, -0.027),
        (1.798, 0.025, 0.027, -0.022),
        (1.82, 0.025, 0.029, -0.022),
        (1.829, 0.046, 0.044, -0.026),
        (1.85, 0.051, 0.045, -0.028),
        (1.872, 0.042, 0.039, -0.034),
        (1.883, 0.023, 0.026, -0.035),
        (1.877, 0.001, 0.002, -0.034),
    ]
    rows = []
    for k, (z, rx, ry, cy) in enumerate(profile):
        row = []
        for a in angles(96):
            r = 1 + 0.014 * cos(29 * a + k * 0.31)
            dz = (0.079 * cos(a) - 0.019 * sin(3 * a)) * max(0, 1 - k / 3)
            row.append(V((rx * r * sin(a), cy - ry * r * cos(a), z + dz)))
        rows.append(row)
    f.panel(rows, q.hair)
    for k in range(96):
        f.pipe([r[k] for r in rows], 0.0016, q.hair, n=5)
    for h in seq(5, 0, 0.021):
        f.pipe([p + h * Z for p in rows[5]], 0.004, q.red, True)
    seal(f, "Head • bound hair", "head")
    f = Forge()
    for s in [-1, 1]:
        q.sweep(
            f,
            [
                (1.576, 0.002, 0.002, -0.104, s * 0.071),
                (1.601, 0.014, 0.012, -0.101, s * 0.081),
                (1.632, 0.014, 0.025, -0.087, s * 0.083),
                (1.681, 0.021, 0.032, -0.083, s * 0.076),
            ],
            q.hair,
            0.088,
        )
    seal(f, "Head • side locks", "head")
    f = Forge()
    rows = []
    for t in seq(28):
        row = []
        for a in angles(96):
            r = 0.101 - 0.012 * t + 0.006 * sin(pi * t) + 0.0021 * cos(19 * t + 2 * a)
            z = 1.677 + 0.065 * t + 0.014 * cos(a) + 0.011 * sin(a + 2 * t)
            row.append(V((r * sin(a), -0.049 - (r + 0.035) * cos(a), z)))
        rows.append(row)
    f.panel(rows, q.silk)
    for k in [0, 28]:
        f.pipe(rows[k], 0.006, q.red, True)
    f.pipe(rows[3], 0.0017, straw, True)
    seal(f, "Head • kerchief", "head")
    f = Forge()
    f.stud((0.071, 0.045, 1.694), 0.041, q.silk)
    for s in [1, -1]:
        rows = []
        for t in seq(39):
            w = 0.033 + 0.013 * sin(t * pi)
            centre = V(
                (
                    0.074 + (0.064 + 0.029 * s) * t,
                    0.047 + t * (0.173 - s * 0.046),
                    1.697 - (0.143 + 0.052 * s) * t + 0.037 * sin(pi * t),
                )
            )
            row = []
            for a in angles(32):
                row.append(
                    centre
                    + X * (cos(a) * w)
                    + (Y + Z) * (0.005 * sin(a) + 0.004 * cos(cos(a) * 5 + 5 * t))
                    + Z * 0.017 * cos(a)
                )
            rows.append(row)
        f.panel(rows, q.silk, True, True)
        for r in [rows[-4], rows[-1]]:
            f.pipe(r, 0.0032, q.red, True)
    seal(f, "Head • tie", "head")


def jacket():
    # Quilting follows the wearer. The uppermost lapel crosses to his right.
    def point(a, t, d=0):
        crease = 0.004 * cos(14 * a + 4.5 * t) + 0.0032 * sin(27 * a - 3 * t)
        crease += 0.004 * cos(74 * t + 4 * a) * (1 - t)
        r = 0.174 + 0.048 * t + 0.021 * sin(pi * t) - 0.15 * t**12 + d + crease
        b = 0.141 + 0.026 * sin(pi * t) - 0.075 * t**8 + d + crease
        return V(
            (
                r * sin(a),
                -0.034 - b * cos(a),
                1.023 + 0.51 * t - 0.012 * t * sin(a) ** 2,
            )
        )

    f = Forge()
    f.panel([[point(a, t) for a in angles(128)] for t in seq(68)], hemp)
    for i in range(28):
        f.pipe([point(i * tau / 28, t, 0.0005) for t in seq(60)], 0.001, straw, n=5)
    seal(f, "Lower | spine_02 | quilted jacket", "spine_02")
    f = Forge()
    for s in [1, -1]:
        rows = []
        for t in seq(66):
            a = -s * ((0.82 - 1.83 * t) if s == 1 else (0.245 - 1.075 * t))
            h = 0.077 + 0.919 * t if s == 1 else 0.615 + 0.381 * t
            rows.append(
                [
                    point(
                        a + u * (0.158 + 0.27 * t**7),
                        h,
                        0.010 + s * 0.005 + 0.0026 * cos(4 * u),
                    )
                    for u in seq(12, -1, 1)
                ]
            )
        f.panel(rows, q.silk, False)
        for j in [0, -1]:
            f.pipe([r[j] for r in rows], 0.006, q.red)
        f.pipe([r[2] for r in rows], 0.0018, straw)
    seal(f, "Lower | spine_02 | folded lapels", "spine_02")
    f = Forge()
    rows = q.sweep(
        f,
        [
            (1.491, 0.100, 0.094, -0.038),
            (1.518, 0.093, 0.091, -0.036),
            (1.545, 0.075, 0.079, -0.042),
            (1.55, 0.069, 0.074, -0.042),
        ],
        q.silk,
    )
    f.pipe(rows[-1], 0.004, q.red, True)
    seal(f, "Lower | spine_03 | neck wrap", "spine_03")
    f = Forge()
    rows = []
    for t in seq(42):
        row = []
        for a in angles(128):
            r = 0.248 - 0.074 * t + (0.008 - t * 0.006) * sin(13 * a + 1.3 * t)
            h = 0.756 + 0.276 * t + (0.021 * sin(a) - 0.016 * cos(a)) * (1 - t)
            row.append(V((r * sin(a), -0.018 - (r - 0.053) * cos(a), h)))
        rows.append(row)
    f.panel(rows, hemp)
    f.pipe(rows[0], 0.007, q.red, True)
    f.pipe(rows[2], 0.002, straw, True)
    seam = []
    for t, row in zip(seq(42), rows):
        i = 124 - 8 * t
        seam.append(row[int(i)].lerp(row[int(i) + 1], i % 1))
    f.pipe(seam, 0.008, q.red)
    seal(f, "Lower | pelvis | short skirt", "pelvis")
    f = Forge()
    rows = []
    for t in seq(24):
        row = []
        for a in angles(96):
            r = 0.211 - 0.009 * t + 0.008 * sin(pi * t) + 0.004 * cos(t * 32 - 4 * a)
            z = 0.964 + 0.127 * t - 0.017 * cos(a - 0.6) + 0.003 * cos(5 * a + t)
            row.append(V((r * sin(a), -0.029 - (r - 0.029) * cos(a), z)))
        rows.append(row)
    f.panel(rows, q.silk)
    for i in [0, 24]:
        f.pipe(rows[i], 0.0047, q.red, True)
    for i in range(4):
        f.pipe(
            [
                rows[round(11 + 5 * sin(a)) + i][j] + 0.005 * V((sin(a), -cos(a), 0))
                for j, a in enumerate(angles(96))
            ],
            0.0036,
            q.red,
            True,
        )
    seal(f, "Lower | pelvis | belt", "pelvis")
    f = Forge()
    knot = V((-0.129, -0.181, 1.034))
    f.stud(knot, 0.043, q.red)
    for s in [1, -1]:
        rows = []
        for t in seq(42):
            c = knot + V(
                (
                    -0.038 * t + 0.048 * t * s,
                    -0.035 * sin(2.3 * t),
                    -t * (0.231 + 0.069 * s),
                )
            )
            rows.append(
                [
                    c
                    + V(
                        (
                            0.034 * cos(a),
                            0.009 * sin(a) - 0.019 * cos(a),
                            0.013 * cos(a) * t,
                        )
                    )
                    for a in angles(32)
                ]
            )
        f.panel(rows, q.silk, True, True)
        for i in [-1, -3]:
            f.pipe(rows[i], 0.004, q.red, True)
    seal(f, "Lower | pelvis | loose ends", "pelvis")


def sleeves(s, bone):
    a, e, w = map(V, POINTS[False, s][:3])
    f = Forge()
    rows = []
    for k, r in [
        (-0.31, 0.001),
        (-0.28, 0.043),
        (-0.17, 0.085),
        (0.07, 0.099),
        (0.26, 0.096),
        (0.49, 0.09),
        (0.62, 0.079),
        (0.74, 0.093),
        (0.84, 0.088),
        (0.94, 0.091),
        (1.07, 0.078),
        (1.23, 0.072),
        (1.28, 0.059),
        (1.29, 0.038),
    ]:
        d = ((e - a).lerp(w - e, min(1, max(0, 3 * k - 2.4)))).normalized()
        x = d.cross(Y).normalized()
        y = d.cross(x)
        c = a.lerp(e, k) if k < 1 else e.lerp(w, k - 1)
        rows.append(
            [
                c
                + r
                * (cos(b) * x + sin(b) * y)
                * (1 + 0.041 * cos(12 * b + 5 * k) + 0.036 * sin(7 * b + 3 * k))
                for b in angles(72)
            ]
        )
    f.panel(rows, hemp)
    seal(f, "Arm • padded sleeve", "upperarm" + bone)
    for label, i, j, mat, trim in [
        ("armband", 4, 6, q.silk, q.red),
        ("rolled cuff", 9, 12, straw, hemp),
    ]:
        f = Forge()
        rings = []
        for t in seq(19):
            r = [p.lerp(b, t) for p, b in zip(rows[i], rows[j])]
            c = sum(r, V()) / len(r)
            rings.append(
                [
                    p + (p - c).normalized() * (0.012 + 0.004 * cos(4 * pi * t + sin(a)))
                    for p, a in zip(r, angles(72))
                ]
            )
        f.panel(rings, mat)
        for k in [0, 19]:
            f.pipe(rings[k], 0.0065, trim, True)
        seal(f, "Arm • " + label, "upperarm" + bone)


def legs(s, bone):
    f = Forge()
    profile = [
        (0.392, 0.045),
        (0.408, 0.075),
        (0.433, 0.084),
        (0.451, 0.101),
        (0.484, 0.095),
        (0.516, 0.084),
        (0.563, 0.092),
        (0.641, 0.096),
        (0.774, 0.090),
        (0.865, 0.082),
        (0.966, 0.063),
    ]
    q.sweep(
        f,
        [
            (
                h,
                r,
                r * 1.16,
                -0.037 + 0.067 * (h - 0.49),
                s * (0.119 - 0.035 * max(0, h - 0.64) / 0.33),
            )
            for h, r in profile
        ],
        q.linen,
        0.058,
    )
    seal(f, "Lower | thigh" + bone + " | wide pants", "thigh" + bone)
    f = Forge()

    def shin(t, a, extra=0):
        r = 0.056 + 0.018 * t + 0.011 * sin(pi * t) ** 2 + 0.0015 * sin(59 * t + a) + extra
        return V(
            (
                s * (0.137 - 0.014 * t) + r * sin(a),
                -0.021 - 0.018 * t - r * 1.12 * cos(a),
                0.128 + 0.31 * t,
            )
        )

    f.panel([[shin(t, a) for a in angles(72)] for t in seq(64)], straw)
    for k in [0.08, 0.94]:
        f.pipe([shin(k, a) for a in angles(72)], 0.009, q.hide, True)
    for direction in [-1, 1]:
        f.panel(
            [
                [
                    shin(t, direction * (1.5 * tau * t + x), 0.003 + 0.001 * direction)
                    for x in seq(7, -0.22, 0.22)
                ]
                for t in seq(94, 0.08, 0.94)
            ],
            q.hide,
            False,
            direction == -1,
        )
    seal(f, "Lower | calf" + bone + " | bindings", "calf" + bone)
    f = Forge()
    rows = q.sweep(
        f,
        [
            (z, r, d, cy, s * 0.137)
            for z, r, d, cy in [
                (0.001, 0.001, 0.001, -0.094),
                (0.001, 0.062, 0.15, -0.094),
                (0.021, 0.067, 0.15, -0.094),
                (0.048, 0.066, 0.145, -0.091),
                (0.062, 0.06, 0.134, -0.081),
                (0.079, 0.058, 0.113, -0.067),
                (0.111, 0.063, 0.079, -0.030),
                (0.158, 0.064, 0.076, -0.023),
            ]
        ],
        q.hair,
    )
    for h in seq(4, -0.014, 0.004):
        f.pipe([p + h * Z for p in rows[2]], 0.005, straw, True)
    for i, b in enumerate(rows[3]):
        if i % 4 == 0:
            f.pipe([rows[1][i], rows[2][i], b], 0.002, hemp)
    seal(f, "Lower | foot" + bone + " | cloth shoe", "foot" + bone)


def make(root, stage):
    global straw, hemp
    from min_blade import chopper

    body, rig, h, axis = levy.pose(root / "Form2")
    cap = bpy.data.objects["Chestnut | cap"]
    cap.hide_set(True)
    cap.hide_render = True
    h += axis.cross(V((1, 0.21, 0))).normalized() * 0.00187
    grasp.close("Levy", rig, "r", h, axis)
    foregrip.fit("Levy")
    scene = bpy.context.scene
    start = set(scene.objects)
    q.hues()
    hemp = paint("Min · padded hemp", (0.54, 0.399, 0.245), 0, 0.83, 484)
    straw = paint("Min · undyed", (0.74, 0.622, 0.422), 0, 0.85, 620)
    portrait(body)
    jacket()
    for s, side in [(1, "_l"), (-1, "_r")]:
        sleeves(s, side)
        legs(s, side)
    _, _, wrist, centre, axis = forward(False)
    chopper(V(centre), *map(V, frame(axis, centre - wrist).T))
    fitting.attach(set(scene.objects) - start, rig)
    scene.name = "玄曜皇朝 · 割禾人"
    view(scene, (-0.052, -0.13, 0.951), -36, 8, 2.12, 1190, 1590)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 5
    scene.cycles.max_bounces = 3
    target = root / "Jade"
    bpy.ops.wm.save_as_mainfile(filepath=str(target / "Min.blend"), compress=True)
    extract(target, stage, "Min")
    for ext in ["npz", "json"]:
        (stage / ("MinSource." + ext)).replace(stage / ("LevySource." + ext))
    print(
        "Min master",
        sum(
            len(o.data.loop_triangles)
            for o in bpy.context.scene.objects
            if o.type == "MESH" and not o.hide_render
        ),
        flush=True,
    )


if __name__ == "__main__":
    make(*map(Path, sys.argv[-2:]))

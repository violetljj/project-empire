"""Company of the Gate. A curved shield of lime boards with a tacked rawhide face."""

from math import cos, exp, sin
from random import Random

import bpy
import fitting
import greaves
import greaves_boots
import sentinel
from mathutils import Matrix
from mathutils import Vector as V
from regalia import (
    Forge,
    X,
    Y,
    Z,
    angles,
    articulation,
    cloth,
    dyes,
    finish,
    harness,
    insignia,
    lathe,
    paint,
    segment,
    seq,
)


def heater(h):
    _steel, gold, dark, bright = dyes()
    navy, ivory, braid, hide = cloth()
    wood = paint("Linden", (0.19, 0.077, 0.029), 0, 0.52, 64, 0.58)
    navy = paint("Enamel", (0.014, 0.031, 0.113), 0.24, 0.42, 178, 0.42)

    # Rear-mounted vertical grip. Shield stands on its lower iron shoe.
    def pt(u, t, d=0):
        width = 0.294 * (1 - 0.38 * (1 - t) ** 2 - 0.59 * (1 - t) ** 5)
        x = u * width
        return h + V(
            (
                x + 0.097 * (1 - t),
                -0.143 + 0.78 * x * x + 0.08 * x + 0.107 * (1 - t) - d,
                0.018 - h.z + 1.36 * t - 0.075 * t**4 * u * u,
            )
        )

    f = Forge()
    us = seq(52, -1, 1)
    ts = seq(75)
    f.panel([[pt(u, t) for u in us] for t in ts], navy, False)
    f.finish("Escutcheon • gesso on linen", 0.021)
    rim = Forge()
    for i in range(9):
        k = seq(4, -1 + 2 * i / 9 + 0.002, -1 + 2 * (i + 1) / 9 - 0.002)
        rim.panel([[pt(u, t, -0.022) for u in k] for t in ts], wood if i % 2 else hide, False, True)
    for side in [-1, 1]:

        def edge(t, u, side=side):
            return pt(side * (1 - min(0.86, 0.024 / max(0.01, (pt(1, t) - pt(0, t)).x)) * u), t, 0.003)

        rim.panel([[edge(t, u) for u in seq(5)] for t in ts], gold, False)
        rim.pipe([edge(t, 0) for t in ts], 0.0065, bright)
        rim.pipe([edge(t, 1) for t in ts], 0.0022, bright)
        rim.pipe([pt(side, t, -0.013) for t in ts], 0.013, gold)
        for t in seq(14, 0.064, 0.956):
            rim.stud(edge(t, 0.5), 0.0073, bright)
    cap = [[pt(u, t, 0.004) for u in us] for t in seq(5, 0.978, 1)]
    rim.panel(cap, gold, False)
    rim.pipe(cap[-1], 0.005, bright)
    rim.pipe(cap[0], 0.002, bright)
    rim.pipe([pt(u, 1, -0.012) for u in us], 0.013, gold)
    for u in seq(7, -0.95, 0.95):
        rim.stud(pt(u, 0.99, 0.004), 0.008, bright)

    def icon(x, z):
        t = 0.647 + z * 0.266
        return pt(0.744 * x, t, 0.002)

    insignia(rim, icon, 1, ivory, braid)
    for sign in [-1, 1]:
        base = h + Z * (sign * 0.116)
        rim.pipe([base, base - Y * (0.106 if sign > 0 else 0.087)], 0.014, hide)
        for j in [-1, 1]:
            q = base + V((j * 0.04, -(0.106 if sign > 0 else 0.087), 0))
            rim.pipe([base - Y * (0.106 if sign > 0 else 0.087), q], 0.014, hide)
            rim.stud(q, 0.009, gold)
    rim.pipe([h + Z * 0.12, h - Z * 0.12], 0.0146, dark)
    for i in range(21):
        rim.pipe(
            [
                h + V((0.0144 * cos(a), 0.0144 * sin(a), i * 0.009 - 0.09 + 0.0014 * a))
                for a in angles(22)
            ],
            0.0012,
            hide,
        )
    for t in [0.624, 0.795]:
        rows = [[pt(u, t + v, -0.031) for u in seq(36, -0.88, 0.88)] for v in [-0.015, 0.015]]
        rim.panel(rows, hide, False, True)
        for row in rows:
            rim.pipe(row, 0.002, dark)
        for u in [-0.8, -0.51, 0.51, 0.8]:
            rim.stud(pt(u, t, -0.033), 0.007, gold)
    rim.finish("Escutcheon • edge irons, oak grip & tacks")
    # Scatter small worn nicks on the front surface.
    rng = Random(183)
    wear = Forge()
    for i in range(177):
        u, t = rng.uniform(-0.93, 0.93), rng.uniform(0.14, 0.98)
        p = pt(u, t, 0.001)
        r = rng.uniform(0.0003, 0.0015)
        wear.panel(
            [[p - X * r, p + X * r], [p + V((r * 2, 0, r * 4)), p + V((r * 2.1, 0, r * 4))]], braid, False
        )
    wear.finish("Escutcheon • field wear")


def blade(h, d):
    steel, gold, dark, bright = dyes()
    hide = cloth()[3]
    f = Forge()
    x = Y.cross(d).normalized()
    y = d.cross(x)

    def p(u, v, t):
        return h + u * x + v * y + t * d

    lathe(
        f,
        h,
        d,
        [(-0.104, 0.001), (-0.101, 0.015), (-0.063, 0.0138), (0.049, 0.0138), (0.088, 0.019)],
        dark,
    )
    f.pipe(
        [p(0.0134 * cos(a), 0.0134 * sin(a), -0.092 + 0.00105 * a) for a in seq(470, 0, 165)],
        0.0016,
        hide,
    )
    lathe(
        f,
        h,
        d,
        [
            (-0.159, 0.001),
            (-0.154, 0.022),
            (-0.139, 0.031),
            (-0.13, 0.032),
            (-0.112, 0.025),
            (-0.105, 0.017),
            (-0.093, 0.018),
            (-0.091, 0.001),
        ],
        gold,
    )
    lathe(f, h, d, [(-0.14, 0.0315), (-0.137, 0.033), (-0.133, 0.033)], bright)
    f.panel(
        [
            [p(0.121 * u, 0.015 * cos(a), 0.083 + 0.012 * sin(a) + 0.028 * u * u) for a in angles(24)]
            for u in seq(36, -1, 1)
        ],
        gold,
    )
    for s in [-1, 1]:
        f.stud(p(0.12 * s, 0, 0.111), 0.014, bright)
    f.finish("Sword • peened pommel and quillons")
    # Double fuller with burnished cutting bevels.
    g = Forge()
    bevel = [
        (-1, 0.03),
        (-0.63, 0.78),
        (-0.34, 0.96),
        (-0.23, 0.57),
        (0.23, 0.57),
        (0.34, 0.96),
        (0.63, 0.78),
        (1, 0.03),
    ]
    g.panel(
        [
            [p(k * w, j * v * 0.0055, t) for j in (1, -1) for k, v in bevel[::j]]
            for t, w in [
                (0.089, 0.033),
                (0.113, 0.032),
                (0.21, 0.028),
                (0.623, 0.023),
                (0.78, 0.019),
                (0.875, 0.012),
                (0.949, 0.0003),
            ]
        ],
        steel,
    )
    o = g.finish("Sword • hollow ground blade")
    for poly in o.data.polygons:
        poly.use_smooth = False


def nasal():
    steel, gold, _dark, bright = dyes()
    f = Forge()

    def p(a, t, e=0):
        u = cos(1.569 * t)
        return V(
            (
                (0.112 * u + e) * sin(a),
                -0.064 - (0.134 * u + e) * cos(a),
                1.671 + 0.031 * cos(a) * u + 0.136 * sin(1.569 * t) + 0.014 * t**5,
            )
        )

    f.panel([[p(a, t) for a in angles(100)] for t in seq(47)], steel)
    f.finish("Spangenhelm • skull", 0.004)
    f = Forge()
    f.panel([[p(a, t, 0.002) for a in angles(100)] for t in seq(4, 0, 0.065)], gold)
    f.pipe([p(a, 0, 0.002) for a in angles(100)], 0.0034, bright, True)
    for a in angles(22):
        f.stud(p(a, 0.034, 0.003), 0.0038, bright)
    for a in angles(4):
        tlist = seq(44, 0, 0.98)
        rows = [
            [p(a, t, 0.003) + V((cos(a), sin(a), 0)) * 0.014 * u for u in seq(6, -1, 1)] for t in tlist
        ]
        f.panel(rows, gold if a == 0 else steel, False)
        for j in [0, -1]:
            f.pipe([r[j] for r in rows], 0.0019, bright if a == 0 else gold)
        for t in [0.16, 0.45, 0.77]:
            f.stud(p(a, t, 0.004), 0.0048, bright)
    rows = [
        [
            V(
                (
                    u * (0.013 + 0.003 * t**3),
                    -0.202 - 0.022 * t + 0.002 * u * u,
                    1.705 - 0.105 * t + 0.004 * u * u,
                )
            )
            for u in seq(12, -1, 1)
        ]
        for t in seq(24)
    ]
    f.panel(rows, gold, False, True)
    for j in [0, -1]:
        f.pipe([r[j] for r in rows], 0.002, bright)
    f.stud(rows[-3][6], 0.0046, bright)
    f.finish("Spangenhelm • brass nasal", 0.0014)


def beard(body):
    from mathutils.bvhtree import BVHTree

    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    rng = Random(14)
    mats = [
        paint("Walnut " + str(i), c, 0, 0.71)
        for i, c in enumerate([(0.022, 0.01, 0.005), (0.057, 0.023, 0.011), (0.091, 0.044, 0.019)])
    ]
    f = Forge()
    for i in range(4600):
        x = rng.uniform(-0.068, 0.068)
        u = abs(x) / 0.068
        upper = i < 780
        if upper:
            if u > 0.53:
                continue
            z = 1.595 - 0.027 * u * u + rng.uniform(-0.003, 0.006)
        else:
            z = rng.uniform(1.528, 1.57 + 0.045 * u * u - 0.012 * exp(-((u / 0.19) ** 2)))
        pos, n, _, _ = tree.ray_cast(V((x, -0.29, z)), Y, 0.204)
        if pos is None:
            continue
        p = pos - n * 0.002
        l = rng.uniform(0.031, 0.068) * (1 - 0.35 * u)
        along = (
            V((0.72 * (1 if x > 0 else -1), -0.45, -0.54)) * 0.026
            if upper
            else V((-x * 3, -0.21, -0.88)) * l
        )
        w = rng.uniform(0.00075, 0.0023)
        f.panel(
            [
                [
                    p
                    + along * t
                    + n * (0.011 * sin(t * 2.2))
                    + V((0.001 * sin(t * 7 + i), 0, 0))
                    + (X * cos(a) + Y * sin(a)) * w * (1 - t * 0.98)
                    for a in angles(4)
                ]
                for t in seq(4)
            ],
            rng.choice(mats),
        )
    f.finish("Head • curled walnut beard")


def build(base):
    body, rig, h = fitting.prepare(base, "M")
    b = rig.pose.bones
    body.data.shape_keys.key_blocks["veteran"].value = 0.69
    for name in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"]:
        o = bpy.data.objects[name]
        o.hide_render = True
        o.hide_set(True)
    wrist = b["hand_r"]
    prev = wrist.matrix.copy()
    fitting.aim(b["lowerarm_r"], (-0.18, -0.42, -1))
    d = V((-0.36, -0.24, -0.916)).normalized()
    rot = Z.rotation_difference(-d).to_matrix().to_4x4()
    wrist.matrix = Matrix.Translation(wrist.head) @ rot @ prev.to_3x3().to_4x4()
    bpy.context.view_layer.update()
    h = wrist.matrix @ prev.inverted() @ h
    grip = fitting.pose(rig, True)
    import grasp

    grasp.close("Warden", rig, "r", h, -d)
    grasp.close("Warden", rig, "l", grip, Z)
    fitting.glove(body, rig, False)
    steel, gold, dark, bright = dyes()
    finish("head", beard, body)
    finish("head", nasal)
    finish("neck_01", sentinel.coif, dark)
    finish("spine_03", sentinel.tabard, gold)
    harness(rig, False)
    dyeset = greaves.Dyes(False)
    greaves.livery(dyeset, False)
    greaves.belt(dyeset, False)
    for s, side in [(1, "_l"), (-1, "_r")]:
        greaves_boots.leg(dyeset, rig, s, False)
        k = b["calf" + side].head
        a = b["calf" + side].tail
        f = Forge()
        segment(
            f,
            a,
            k,
            [
                (-0.017, 0.071, 0.086),
                (0.03, 0.067, 0.083),
                (0.19, 0.061, 0.069),
                (0.48, 0.072, 0.076),
                (0.71, 0.086, 0.089),
                (0.79, 0.091, 0.09),
                (0.87, 0.095, 0.098),
            ],
            steel,
            coverage=2.19,
        )
        for t, r in [(0.143, 0.066), (0.68, 0.091)]:
            band = [
                [a.lerp(k, t + u) + V((r * sin(b), -0.098 * cos(b), 0)) for b in seq(54, 1.23, 5.053)]
                for u in [-0.027, 0.027]
            ]
            f.panel(band, cloth()[3], False)
            for row in band:
                f.pipe(row, 0.002, gold)
            for j in [1.24, 5.05]:
                f.stud(a.lerp(k, t) + V((r * sin(j), -0.098 * cos(j), 0)), 0.005, bright)
        f.finish("Field • ridged greave", 0.004)["joint"] = "calf" + side
        finish("calf" + side, articulation, k - Y * 0.023, -Y, 0.095, "Field • winged knee")
    finish("prop_l", heater, grip)
    finish("prop_r", blade, h, d)
    return body, rig

"""Four mounted arms. Share the seat pattern; cut four separate sets of tack."""

from math import cos, pi, sin

import bpy
import cavalier_horse
import destrier
import fitting
import shuo
import shuo_kit as k
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq
from tack import saddle


def sack(title, p, axis, r, h, m):
    f = Forge()
    lathe(
        f,
        p,
        axis,
        [(-h, 0.003), (-h, r * 0.8), (-h * 0.8, r), (h * 0.86, r), (h, r * 0.91), (h, 0.001)],
        m,
    )
    for v in [-0.86, 0.7, 0.84]:
        lathe(
            f,
            p + axis * (v * h),
            axis,
            [(-0.012, r), (-0.009, r + 0.005), (0.008, r + 0.006), (0.01, r)],
            k.gilt,
        )
    f.finish(title)


def cap(role):
    if role in ["Long", "Yi"]:
        k.helm()
        if role == "Yi":
            for s in [-1, 1]:
                f = Forge()
                base = V((0.112 * s, 0.011, 2.527))
                for i in range(5):
                    tip = base + V((s * (0.05 + 0.002 * i), 0.214 + 0.014 * i, 0.247 - 0.052 * i))

                    def feather(t, u, base=base, tip=tip):
                        return (
                            base.lerp(tip, t)
                            + V((0, 0.029, 0.058)) * (u * sin(t * pi) ** 0.68)
                            + Z * 0.014 * sin(2 * pi * t)
                        )

                    f.panel(
                        [[feather(t, u) for u in seq(11, -1, 1)] for t in seq(27, 0.0001, 0.9999)],
                        ivory,
                        False,
                        s < 0,
                    )
                    f.pipe([feather(t, 0) + s * X * 0.003 for t in seq(24)], 0.0027, k.gilt)
                k.done(f, "Armet • Crane", "head", 0.002)
            return
        for o in bpy.context.scene.objects:
            if o.name.startswith("Panache"):
                o.hide_render = True
        f = Forge()
        lathe(f, Z * 2.65, Z, [(-0.015, 0.009), (0.04, 0.015), (0.06, 0.008), (0.076, 0.001)], k.iron)
        for j, a in enumerate(angles(16)):
            f.pipe(
                [
                    Z * (2.654 + 0.043 * sin(t * pi) - 0.119 * t * t)
                    + V((0.04 * sin(a) * t, 0.12 * t + 0.036 * cos(a) * t, 0))
                    for t in seq(22)
                ],
                0.009,
                k.vermilion if j % 3 else k.red,
            )
        k.done(f, "Panache • Fuse knot", "head")
    else:
        f = Forge()
        base = V((0, 0.013, 2.486))
        for h, d in [(0.004, 0.113), (0.045, 0.11), (0.112, 0.067)]:
            lathe(
                f,
                base + h * Z,
                Z,
                [(-0.014, d), (0.016, d + 0.01), (0.066, d - 0.019), (0.093, 0.008)],
                k.hair,
            )
        lathe(f, base, Y, [(0.01, 0.067), (0.068, 0.094), (0.114, 0.073), (0.135, 0.003)], k.hair)
        lathe(f, base, Z, [(-0.013, 0.108), (0.017, 0.127), (0.033, 0.125), (0.042, 0.097)], k.red)
        k.done(f, "Armet • Groom", "head")
        if role == "Yu":
            base += Z * 0.019
            f = Forge()
            lathe(
                f,
                base,
                Z,
                [(0.029, 0.219), (0.04, 0.227), (0.066, 0.187), (0.182, 0.051), (0.191, 0.008)],
                k.dark,
                72,
            )
            for h, r in [(0.03, 0.226), (0.053, 0.212), (0.148, 0.095)]:
                f.pipe(
                    [base + h * Z + r * (sin(a) * X + cos(a) * Y) for a in angles(64)],
                    0.004,
                    k.gilt,
                    True,
                )
            f.stud(base + Z * 0.191, 0.021, k.red)
            k.done(f, "Armet • Felt", "head", 0.003)
        else:
            f = Forge()
            lathe(f, base, Z, [(0.104, 0.048), (0.161, 0.061), (0.177, 0.04), (0.179, 0.01)], k.hair)
            f.pipe([base + Z * 0.12 - X * 0.098, base + Z * 0.127 + X * 0.099], 0.006, k.gilt)
            for j in [0, 1]:
                f.panel(
                    [
                        [
                            base
                            + V(
                                (
                                    0.04 * sin(9 * t + j) + u * 0.023,
                                    0.103 + 0.296 * t,
                                    -0.21 * t + 0.045 * sin(7 * t + j),
                                )
                            )
                            for u in [-1, 1]
                        ]
                        for t in seq(25)
                    ],
                    k.red,
                    False,
                )
            k.done(f, "Panache • Pilgrim", "head", 0.002)


def tack(feet, role):
    saddle(feet)
    cavalier_horse.bridle(
        [k.lacquer, k.iron, None, None, k.team, k.gilt, k.gilt, k.dark, k.red, k.hide]
    )
    for s in [-1, 1]:
        f = Forge()
        length = {"Long": 0.48, "Yu": 0.37, "Yi": 0.57, "Tan": 0.29}[role]

        def point(u, v, s=s, length=length):
            return V(
                (
                    s * (0.457 - 0.058 * v + 0.019 * sin(6 * u) + 0.008 * sin(11 * u + 3 * v)),
                    0.065 + 0.706 * u + 0.11 * (1 - v),
                    1.368
                    - 0.07 * u
                    + length * (v - 1)
                    - 0.103 * (1 - v) * sin(u * pi) ** 1.8
                    + 0.067 * sin(u * pi) * v,
                )
            )

        rows = [[point(u, v) for u in seq(50)] for v in seq(30)]
        f.panel(rows, k.team, False, s < 0)
        for j in [0, -1]:
            f.pipe(rows[j], 0.008, k.red)
            f.pipe([r[j] for r in rows], 0.008, k.gilt)
        for h in [0.051, 0.105]:
            f.pipe([point(u, h) + s * X * 0.006 for u in seq(52)], 0.004, k.gilt)
        f.finish("Barding • Reed saddlecloth", 0.006)
        if role in ["Yi", "Long"]:
            k.sun("Barding • Daystar", "", point(0.51, 0.38) + 0.018 * X * s, s * X, 0.092)
        q = V((s * 0.353, 0.502, 1.381))
        if role == "Long":
            for n in range(4):
                sack(
                    "Saddle • Cartridge",
                    q + Y * (n - 0.5) * 0.069 + X * 0.023 * s,
                    Z,
                    0.034,
                    0.115,
                    k.hide,
                )
        elif role == "Yu":
            if s > 0:
                axis = V((0.112, 0.673, 0.731)).normalized()
                sack("Saddle • Quiver", q - Z * 0.041, axis, 0.091, 0.275, k.hide)
                f = Forge()
                for j in range(6):
                    a = q + Y * 0.031 + V((0.04 * sin(j * 1.06), 0.057 * cos(j * 1.06), 0.019 * j))
                    end = a + axis * 0.65
                    f.pipe([a, end], 0.006, k.hide)
                    lathe(
                        f,
                        end,
                        axis,
                        [(-0.124, 0.008), (-0.083, 0.018), (-0.018, 0.021), (-0.008, 0.003)],
                        ivory,
                        9,
                    )
                f.finish("Saddle • Arrows")
        elif role == "Tan":
            sack("Saddle • Baggage", q, Z, 0.107, 0.16, k.hide)
        elif role == "Yi":
            f = Forge()
            for i in range(6):
                p = point(0.17 + i * 0.135, 0)
                lathe(f, p, -Z, [(0, 0.009), (0.023, 0.016), (0.105, 0.029), (0.11, 0.001)], k.red)
            f.finish("Barding • Knots")
    if role == "Tan":
        sack("Saddle • Blanket", V((0, 0.624, 1.566)), X, 0.095, 0.321, k.team)
    if role == "Long":
        import shuo_barding

        shuo_barding.mask()


def saber(role):
    from cavalier_motion import GRIP, SHAFT

    f = Forge()
    g, ax = V(GRIP), V(SHAFT)
    lathe(f, g, ax, [(-0.128, 0.01), (-0.082, 0.021), (0.06, 0.018), (0.074, 0.026)], k.dark)
    lathe(f, g, ax, [(0.064, 0.019), (0.075, 0.062), (0.081, 0.058), (0.091, 0.031)], k.gilt)
    n = 0.915 if role == "Yi" else 0.68
    right = ax.cross(-Y).normalized()
    front = right.cross(ax)

    def blade(t):
        return g + ax * (0.085 + t * n) - front * (0.139 if role == "Yi" else 0.038) * t**2.52

    f.panel(
        [
            [
                blade(t) + right * dx + front * dy * (1 - 0.98 * t**18)
                for dx, dy in [
                    (0, 0.029),
                    (0.006, 0.011),
                    (0.004, -0.022),
                    (-0.004, -0.022),
                    (-0.006, 0.011),
                ]
            ]
            for t in seq(44)
        ],
        k.iron,
        True,
        True,
    )
    f.pipe([blade(t) + 0.006 * right for t in seq(29, 0, 0.9)], 0.002, k.gilt)
    if role == "Tan":
        f.pipe(
            [g - ax * 0.142 + 0.026 * (ax * sin(a) + front * cos(a)) for a in angles(32)],
            0.007,
            k.gilt,
            True,
        )
    k.done(f, "Lance • shaft Swallow", "hand_r")


def vest(role):
    # Light patrolmen wear bound cloth rather than the full cuirass.
    heavy = role in ["Long", "Yi"]
    previous = k.field

    def silk(name, bone, at, cols, tiers, rev=False, loop=False):
        if name.startswith("Skirts"):
            # Cut at the thigh instead of flaring a single bell over saddle and knee.
            for j in range(5):

                def panel(u, v, d, j=j):
                    t = 0.015 + 0.97 * (j + 0.989 * u) / 5
                    v1 = v + (1 - v) * (0.132 + 0.056 * abs(2 * u - 1) ** 3 + 0.032 * sin(j * 0.93))
                    relief = (0.009 + 0.032 * sin(pi * v1) + 0.006 * sin(2 * pi * u)) * (1 - v**6)
                    p = at(t, v1, d + relief)
                    p.z -= 0.024 * (1 - v)
                    p.y += 0.011 * cos(6 * pi * u) * (1 - v)
                    return p

                if heavy or j in (0, 2, 4):
                    previous(name, bone, panel, 5, 4, rev, False)
                else:
                    f = Forge()
                    rows = [[panel(u, v, 0.002) for u in seq(24)] for v in seq(29)]
                    f.panel(rows, k.team, False, rev)
                    for i in [0, -1]:
                        f.pipe(rows[i], 0.007, k.red)
                        f.pipe([row[i] for row in rows], 0.004, k.gilt)
                    k.done(f, name, bone, 0.002)
            return
        if heavy and not name.startswith("Skirts"):
            return previous(name, bone, at, cols, tiers, rev, loop)
        f = Forge()
        rows = [
            [
                at(
                    i / 64,
                    v,
                    0.005 * sin(51 * i / 64 + 3 * v)
                    + (0.016 + 0.046 * sin(pi * v) ** 1.2 if name.startswith("Skirts") else 0),
                )
                for i in range(64 if loop else 65)
            ]
            for v in seq(24)
        ]
        f.panel(rows, k.team if "Wing" not in name else k.hide, loop, rev)
        for i in [0, 1, -1]:
            f.pipe(rows[i], 0.004 if i == 1 else 0.007, k.red if i != 1 else k.gilt, loop)
        if not loop:
            for j in [0, -1]:
                f.pipe([r[j] for r in rows], 0.005, k.gilt)
        k.done(f, name, bone, 0.002)

    k.field = silk
    try:
        k.torso()
        for o in bpy.context.scene.objects:
            if o.name.startswith("Lower | Girdle"):
                for v in o.data.vertices:
                    v.co.x *= 1.104
                    v.co.y *= 1.171
                    v.co.z -= 0.028
            if o.name.startswith("Lower | Clasp"):
                for v in o.data.vertices:
                    v.co.y -= 0.039
                    v.co.z -= 0.028
            if not heavy and "mirror" in o.name:
                o.hide_render = True
        f = Forge()
        for side in [-1, 1]:
            pts = [
                V((side * (0.134 - 0.267 * t), -0.101 - 0.068 * sin(pi * t), 2.25 - 0.416 * t))
                for t in seq(45)
            ]
            f.panel([[pt + X * d for d in [-0.024, 0.024]] for pt in pts], k.hide, False, True)
            for s in [1, -1]:
                f.pipe([p + X * (s * 0.021) for p in pts], 0.003, k.gilt)
            if heavy:
                break
        k.done(f, "Chest | Courier straps", "spine_03", 0.005)
        return [k.limb(rig, s, suffix) for s, suffix in [(1, "_l"), (-1, "_r")]]
    finally:
        k.field = previous


def build(role):
    global ivory, rig
    body, rig = shuo.pose()
    k.palette()
    ivory = paint("Crane · silk", (0.74, 0.57, 0.31), 0.07, 0.66)
    k.model(body)
    body.data.shape_keys.key_blocks["veteran"].value = {
        "Long": 0.71,
        "Yu": 0.13,
        "Yi": 0.49,
        "Tan": 0.047,
    }[role]
    before = set(bpy.data.objects)
    cap(role)
    feet = vest(role)
    if role in ["Long", "Yu"]:
        if role == "Long":
            from mounted_shot import gun as weapon
        else:
            from mounted_draw import bow_model as weapon
        weapon(k.hide, k.gilt, k.iron, k.dark, k.red)
    else:
        saber(role)
    clothes = list(set(bpy.data.objects) - before)
    fitting.attach([o for o in clothes if "joint" in o], rig)
    destrier.build()
    if role == "Yi":
        cavalier_horse.grey()
    elif role in ["Tan", "Long"]:
        obj = bpy.data.objects["Destrier • Anatomy & coat"]
        import numpy as np

        attr = obj.data.color_attributes["Pigment"].data
        values = np.empty((len(attr), 4), "f")
        attr.foreach_get("color", values.ravel())
        gain = [0.35, 0.61, 0.92] if role == "Long" else [1.79, 2.1, 2.8]
        values[:, :3] *= gain
        attr.foreach_set("color", values.ravel())
        mat = obj.data.materials[0]
        mat.diffuse_color = (*(np.array(mat.diffuse_color[:3]) * gain), 1)
    tack(feet, role)
    # Pleated upper saddle leather is sewn beneath the rider's apron.
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(("Saddle • skirt", "Saddle • sweat", "Stirrups •", "Saddle • cantle")):
            for v in ob.data.vertices:
                w = min(1.0, max(0.0, (v.co.z - 1.397) / 0.217))
                v.co.x *= 1 - 0.23 * w
                if v.co.y < 0:
                    v.co.y *= 1 - 0.30 * w

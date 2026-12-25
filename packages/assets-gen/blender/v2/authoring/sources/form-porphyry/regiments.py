"""Purpose-specific armour, pennants, bridles and saddle furniture."""

from math import cos, pi, sin
from types import SimpleNamespace

import deel as d
import trappings
import workshop as w
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq


def accents(r):
    if r.code == "Aetos":
        # Twin vanes on each ear. The free ends of the half cape follow the active rider pose.
        for side in [-1, 1]:
            f = Forge()
            for j in range(5):
                a = 0.34 + 0.17 * j
                root = V((side * 0.098, 0.012, 2.489))
                ray = V((side * 0.261, sin(a), cos(a))).normalized()
                wide = V((0, cos(a), -sin(a)))
                rows = []
                for t in seq(21):
                    p = (
                        root
                        + (0.199 + 0.026 * j) * t * ray
                        + 0.014 * wide * sin(t * pi)
                    )
                    rows.append(
                        [
                            p
                            + wide * x * 0.029 * sin(pi * t) ** 0.72
                            + side * X * 0.006 * (1 - x * x)
                            for x in seq(10, -1, 1)
                        ]
                    )
                f.panel(rows, w.ivory, False, side < 0)
                f.pipe([a[5] for a in rows], 0.003, w.brass)
            w.done(f, "Armet • Porphyry pinion", "head", 0.002)
            w.medallion("Armet • Morning star", "head", root, side * X, 0.035)
        f = Forge()
        rows = []
        for t in seq(63):
            rows.append(
                [
                    V(
                        (
                            x * (0.209 + 0.094 * t),
                            0.075 + 0.768 * t + 0.094 * (1 - x * x),
                            2.235
                            - 0.314 * t * t
                            + 0.074 * sin(8 * t + 3 * x) * t
                            - 0.064 * x * x,
                        )
                    )
                    for x in seq(47, -1, 1)
                ]
            )
        f.panel(rows, w.crimson, False)
        for j in (0, -1):
            f.pipe([row[j] for row in rows], 0.008, w.bright)
        f.pipe(rows[-1], 0.009, w.bright)
        w.done(f, "Chest | Wolf tails", "spine_03", 0.006)
    elif r.tool == "bow":
        from mounted_draw import REIN

        # Narrow gilded cord binding stays in the neutral riser, not the bent limbs.
        f = Forge()
        for sign in [-1, 1]:
            for i in range(3):
                lathe(
                    f,
                    V(REIN) + Z * (0.079 + i * 0.014) * sign,
                    Z,
                    [(-0.005, 0.023), (0.005, 0.023)],
                    d.jade if i == 1 else w.brass,
                )
        wrap = w.done(f, "Lance • shaft Horn binding", "hand_l")
        # The bow deformer tracks its exact object, not a prefix. Integrate the binding now.
        import bpy

        limb = bpy.data.objects["Lance • shaft Horn"]
        with bpy.context.temp_override(
            active_object=limb, selected_editable_objects=[limb, wrap]
        ):
            bpy.ops.object.join()
    elif r.tool == "gun":
        from mounted_shot import AXIS, GRIP, SHAFT

        f = Forge()
        origin = V(GRIP) + 0.095 * V(SHAFT)
        for s in [-1, 1]:
            f.pipe(
                [
                    origin + V(AXIS) * a + V((s * 0.031, 0, 0.004 * sin(50 * a)))
                    for a in seq(27, 0.037, 0.197)
                ],
                0.0026,
                w.bright,
            )
        lathe(
            f,
            origin + 0.398 * V(AXIS),
            V(AXIS),
            [(-0.009, 0.026), (0.007, 0.027)],
            w.brass,
        )
        w.done(f, "Lance • shaft Lock chasing", "hand_r")
    elif r.tool == "sabre":
        from falchion import A, P

        f = Forge()
        lathe(
            f,
            P - 0.112 * A,
            A,
            [(-0.026, 0.001), (-0.016, 0.021), (0.009, 0.022), (0.027, 0.016)],
            w.ivory,
        )
        w.done(f, "Lance • shaft sabre ivory", "hand_r")


def panel(r, s):
    # Separate contour, edge binding and length for every saddlecloth, set aft of rider's boot.
    length = [0.281, 0.356, 0.41, 0.525][r.grade]

    def surface(u, v):
        heel = 0.094 * abs(2 * u - 1) ** 1.4
        if r.code == "Brontes":
            heel = 0.045 * cos(4 * pi * u)
        if r.code == "Tagma":
            heel = 0.093 * (abs(2 * u - 1) + 0.226 * cos(6 * pi * u))
        if r.code == "Toxotes":
            heel = 0.136 * u
        low = 1.266 - length + heel
        return V(
            (
                s
                * (
                    0.414
                    + 0.017 * (1 - v)
                    + 0.009 * sin(19 * u + 3 * v)
                    - 0.408 * v**12
                    - 0.019 * u**5 * (1 - v)
                ),
                0.181 + 0.64 * u,
                low + (1.572 - low) * v - 0.038 * u**4 * v,
            )
        )

    f = Forge()
    rows = [[surface(u, v) for u in seq(45)] for v in seq(38)]
    f.panel(rows, w.field, False, s < 0)
    for i, mat in [(0, w.brass), (1, d.jade), (4, w.ivory), (5, w.bright)]:
        f.pipe(rows[i], 0.007, mat)
    for j in (0, -1):
        f.pipe([line[j] for line in rows], 0.006, w.brass)
    f.finish("Barding • Silk drop", 0.005)
    if r.tool == "gun" and s < 0:
        return
    if r.grade > 0:
        center = surface(0.57, 0.352) + s * X * 0.012
        w.medallion(
            "Barding • Daystar", "", center, s * X, 0.119 if r.grade >= 2 else 0.085
        )
    if r.code in ("Tagma", "Aetos"):
        f = Forge()
        for u in seq(13, 0.02, 0.98):
            p = surface(u, 0)
            lathe(
                f,
                p,
                -Z,
                [(0, 0.009), (0.023, 0.016), (0.041, 0.009), (0.085, 0.022)],
                w.crimson if r.code == "Aetos" else d.jade,
                11,
            )
            f.stud(p - 0.028 * Z, 0.014, w.bright)
        f.finish("Barding • Geometric cord")


def saddle_fit():
    import bpy

    def ramp(a, b, t):
        u = min(1, max(0, (t - a) / (b - a)))
        return u * u * (3 - 2 * u)

    for obj in bpy.data.objects:
        if obj.name.startswith("Bridle • Lead"):
            # Undo the dramatic flare in the steppe rig. The existing pose path
            # still adds its 96 mm dynamic avoidance at the crest. Never touch
            # the mouth ring, the hand return, or the knot.
            for v in obj.data.vertices:
                x, y, _z = v.co
                width = ramp(-1.242, -0.962, y) * ramp(-0.488, -0.652, y)
                v.co.x -= (0.099 if x > 0 else -0.073) * width
                v.co.z += 0.023 * width
        elif obj.name.startswith(("Saddle • cantle", "Saddle • tree")):
            # Hollow the forward arch beside the center seam where the rising
            # thigh otherwise pushes the rolled leather through the tassets.
            for v in obj.data.vertices:
                x, y, _z = v.co
                ease = ramp(-0.078, -0.19, y) * ramp(0.034, 0.181, abs(x))
                v.co.z -= 0.074 * ease
                v.co.y += 0.014 * ease
        else:
            continue
        obj.data.update()


def horse(r, feet, mats):
    import cavalier_horse
    import destrier
    import shuo_barding
    import tack

    destrier.build()
    trappings.groom(r)
    cavalier_horse.bridle(mats)
    tack.saddle(feet)
    if r.code in ("Brontes", "Tagma", "Aetos"):
        saddle_fit()
    trappings.flank = lambda unit, s: panel(unit, s)
    trappings.trim(r)
    if r.grade == 3:
        shuo_barding.mask()
        f = Forge()
        base = destrier.face(0.058, 0) + 0.038 * destrier.N
        lathe(
            f,
            base,
            Z,
            [(-0.034, 0.021), (-0.014, 0.034), (0.006, 0.027), (0.034, 0.018)],
            w.brass,
        )
        for a in angles(18):
            origin = base + V((0.017 * sin(a), 0.017 * cos(a), 0.023))
            f.pipe(
                [
                    origin
                    + V(
                        (
                            0.021 * sin(a) * t,
                            0.241 * t - 0.013 * sin(a * t),
                            0.16 * sin(t * 2.891) + 0.023 * cos(a) * t,
                        )
                    )
                    for t in seq(24)
                ],
                0.009,
                w.crimson,
            )
        f.finish("Bridle • Porphyry crest")
    if r.code == "Vigla":
        trappings.extras(SimpleNamespace(code="Swift", tool=r.tool))
    elif r.tool == "gun":
        trappings.extras(r)
    elif r.code == "Toxotes":
        f = Forge()
        q = V((0.455, 0.343, 1.493))
        lathe(
            f,
            q,
            Y,
            [(-0.131, 0.019), (-0.124, 0.096), (0.19, 0.088), (0.215, 0.013)],
            w.leather,
            25,
        )
        for y in [-0.102, 0.08, 0.169]:
            lathe(f, q + y * Y, Y, [(-0.009, 0.099), (0.011, 0.099)], w.nut)
        f.finish("Saddle • Fleece")

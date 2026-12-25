"""Fitted foundry gear on the new worker and ordnance hand stations."""

from math import cos, pi, sin

import bpy
import harness as h
import shuo_kit as q
from ledger import kits
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, lathe, seq


def case(tag):
    f = Forge()
    p = V((0, 0.187, 1.303))
    h.capsule(f, p, (0.154, 0.075, 0.167), h.ox)
    for s in [-1, 1]:
        h.capsule(f, p + X * s * 0.097, (0.016, 0.081, 0.173), h.russet)
        for j in [-1, 0, 1]:
            f.stud(p + V((0.097 * s, 0.081, 0.107 * j)), 0.008, h.brass)
    lathe(
        f, p + Z * 0.188, X, [(-0.173, 0.013), (-0.169, 0.055), (0.172, 0.055), (0.177, 0.006)], h.linen
    )
    for x in (-0.098, 0.098):
        lathe(
            f,
            p + Z * 0.188 + X * x,
            X,
            [(-0.018, 0.055), (-0.012, 0.061), (0.012, 0.061), (0.018, 0.055)],
            h.ox,
        )
    post = p + X * 0.141 + Y * 0.025
    f.pipe([post, post + Z * 0.644], 0.009, h.copper)
    f.stud(post + Z * 0.651, 0.017, h.brass)
    q.done(f, "Chest | Case", "spine_03")
    f = Forge()
    rows = [
        [
            post + V((0.183 * u, 0.023 * sin(pi * u * 2 + v), 0.495 + 0.141 * v - 0.028 * u))
            for u in seq(27)
        ]
        for v in seq(12)
    ]
    from broadcloth import line

    line(f, rows, h.wool, -Y)
    for i in [0, -1]:
        f.pipe(rows[i], 0.004, h.copper)
    q.done(f, "Chest | Charter", "spine_03")
    for side in (-1, 1):
        badge = h.stamp("Chest | Assay", "spine_03", post + X * 0.09 + Z * 0.553, side * Y, 0.047)
        for v in badge.data.vertices:
            delta = v.co - post
            u = delta.x / 0.183
            v.co.y += 0.023 * sin(pi * u * 2 + (delta.z - 0.495 + 0.028 * u) / 0.141) + 0.007 * side


def barrel(tag):
    import gunner_lock
    from gunner_stations import BORE, GRIP, REST
    from regalia import finish

    heavy = tag == "Crucible"
    finish("prop_r", gunner_lock.make)
    x, y, z = map(V, REST.T)
    grip = V(GRIP)
    for o in list(bpy.context.scene.objects):
        if not o.name.startswith("Sword"):
            continue
        for v in o.data.vertices:
            delta = v.co - grip
            t = -delta.dot(y)
            if t < -0.03:
                w = min(1.0, (-t - 0.03) / 0.115)
                a = delta.dot(z)
                v.co += z * w * ((a - 0.105) * (0.677 if heavy else -0.362) - (0.022 if heavy else 0.002))
                # The heel rides below the cheek, outboard of the trigger axis.
                v.co += y * w * (0.056 if heavy else 0.064)
                v.co -= w * (x * (0.055 if heavy else 0.057) + z * (0.100 if heavy else 0.110))
                v.co += x * w * (delta.dot(x) - 0.05) * (0.14 if heavy else -0.17)
            if t > 0.34:
                v.co -= y * (t - 0.34) * (-0.148 if heavy else 0.149)
                if heavy:
                    radial = delta + y * t - z * BORE
                    v.co += radial * 0.283 * min(1.0, (t - 0.34) * 8)
    f = Forge()
    if heavy:
        for t in [0.421, 0.575, 0.718]:
            lathe(
                f,
                grip - y * t + z * BORE,
                -y,
                [(-0.019, 0.026), (-0.012, 0.041), (0.012, 0.041), (0.018, 0.028)],
                h.copper,
                12,
            )

    else:
        for t in [0.483, 0.776]:
            lathe(
                f,
                grip - y * t + z * BORE,
                -y,
                [(-0.007, 0.021), (-0.004, 0.031), (0.004, 0.031), (0.007, 0.021)],
                h.edge,
            )
    q.done(f, "Sword • Fire muzzle", "prop_r")
    # Low off-axis bead, over the narrower side of the fluted rail. The notch is
    # an actual gap. Its point and the bead coincide in the right pupil's view.
    f = Forge()
    for t in (0.238, 0.718 if heavy else 0.854):
        axis = grip - y * t + z * BORE
        pin = axis + z * 0.048 + x * 0.018
        if t < 0.3:
            f.pipe([axis + z * 0.011, pin - z * 0.013], 0.010, h.steel)
            for sign in (-1, 1):
                f.pipe([pin - z * 0.013, pin + x * sign * 0.013 + z * 0.006], 0.0045, h.copper)
        else:
            f.pipe([axis + z * 0.014, pin], 0.005, h.brass)
            f.stud(pin, 0.0058, h.brass)
    q.done(f, "Sword • Assay sights", "prop_r")


def build(tag, role, stage):
    import devices
    import finery
    import watch

    oldtools = devices.tools
    olddress = watch.dress
    oldfield = q.field
    kind = kits[tag][4]

    def head(_):
        h.head(tag, V((0, -0.078, 1.721)))
        if tag == "Match":
            f = Forge()
            from regalia import angles

            def scarf(a, v):
                fold = 0.0023 * sin(18 * v + 2 * a)
                radius = 0.108 + 0.014 * (1 - v) + fold
                return V(
                    (
                        radius * sin(a),
                        -0.069 - (radius + 0.032) * cos(a),
                        1.536 + 0.104 * v + 0.010 * sin(a * 2) + 0.011 * max(cos(a), 0) ** 4,
                    )
                )

            rows = [[scarf(a, v) for a in angles(92)] for v in seq(25)]
            f.panel(rows, h.black)
            for i in [2, 23]:
                f.pipe(rows[i], 0.0025, h.ox, True)
            for s in [-1, 1]:
                f.pipe(
                    [scarf(s * (0.08 + u * 1.3), 0.64 - 0.26 * sin(u * pi)) for u in seq(21)],
                    0.002,
                    h.steel,
                )
            q.done(f, "Head • Sable whiskers", "head")

    def field(name, bone, surface, cols, tiers, rev=False, loop=False):
        if "East scale" in name:
            return h.cuirass(name, bone, surface, kind)
        return oldfield(name, bone, surface, cols, tiers, rev, loop)

    def tassets(_, hem):
        if tag in ("Crucible", "Bulwark"):
            for side in [-1, 1]:
                f = Forge()
                for j in range(3):
                    rows = [
                        [
                            hem(0.141 + 0.195 * j + v * 0.218, side * (0.362 + 1.34 * u))
                            + V((sin(side * (0.362 + 1.34 * u)), -cos(0.362 + 1.34 * u), 0))
                            * (0.018 + 0.009 * (1 - v))
                            for u in seq(44)
                        ]
                        for v in seq(9)
                    ]
                    f.panel(rows, h.steel, False, side < 0)
                    f.pipe(rows[0], 0.004, h.copper)
                    for i in [1, -2, 19]:
                        f.stud(rows[2][i], 0.008, h.brass)
                q.done(f, "Lower | pelvis | Jade tiles", "pelvis", 0.003)
        else:
            apron = Forge()
            w = 0.779 if tag == "Mallet" else 0.564 if tag == "Kiln" else 0.426
            rows = [
                [
                    hem(0.019 + 0.809 * v, a) + V((0.008 * sin(a), -0.016 * cos(a), 0.024 * abs(a)))
                    for a in seq(44, -w, w)
                ]
                for v in seq(22)
            ]
            apron.panel(
                rows,
                h.ox
                if tag == "Mallet"
                else h.russet
                if tag in ("Kiln", "Match")
                else h.linen
                if tag == "Salve"
                else h.wool,
                False,
            )
            apron.pipe(rows[0], 0.003, h.copper)
            for j in [0, -1]:
                apron.pipe([r[j] for r in rows], 0.004, h.ox)
            if tag in ("Mallet", "Kiln"):
                for i in [10, 31]:
                    h.capsule(apron, rows[12][i] - Y * 0.021, (0.049, 0.015, 0.059), h.russet)
            q.done(apron, "Lower | pelvis | Apron tie", "pelvis", 0.004)

    def dress(_, rig):
        olddress(role, rig)
        for ob in bpy.context.scene.objects:
            if ob.name.startswith("Chest | East") and kind != "flute" and role not in ("Yan", "Ping"):
                ob.data.materials[0] = h.russet if kind == "hide" else h.wool
            if ob.name.startswith("Field • winged"):
                center = rig.pose.bones["calf_l" if ob.data.vertices[0].co.x > 0 else "calf_r"].head
                for vert in ob.data.vertices:
                    delta = vert.co - center
                    w = 0.073 + 0.119 * max(0, -delta.z / 0.077)
                    vert.co += V((delta.x * w, delta.y * w, min(0, delta.z) * 0.153))
            if ob.name.startswith("Arm • Silk"):
                ob.data.materials[0] = h.field
            if ob.name.startswith("Head | Envoy"):
                ob.data.materials[0] = h.steel if kind == "flute" else h.ox
            if ob.name.startswith("Upper arm") and kind != "flute":
                ob.data.materials[0] = h.ox if tag != "Salve" else h.linen
            if ob.name.startswith("Lower | pelvis | Frontier") and tag in (
                "Crucible",
                "Bulwark",
                "Nettle",
            ):
                ob.data.materials[0] = h.wool

    def tools(_, ivory, jade):
        if role == "Yan":
            import gunner_dress
            from regalia import finish

            barrel(tag)
            if tag == "Crucible":
                case(tag)
            else:
                finish("spine_03", gunner_dress.powder)
        else:
            import fixtures

            oldtools(role, ivory, jade)
            fixtures.tools(tag)

    q.palette = h.dyes
    q.field = field
    q.sun = h.stamp
    watch.dress = dress
    watch.crown = head
    finery.tassets = tassets
    devices.tools = tools
    watch.build(role, stage)

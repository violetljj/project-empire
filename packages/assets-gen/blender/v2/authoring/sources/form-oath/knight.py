"""Equestrian effigy. Fit both stirrups to the shaped legs, not to a generic horse."""

from math import cos, pi, sin

import bpy
import chivalry
import fitting
import greaves
import sentinel
from mathutils import Matrix
from mathutils import Vector as V
from regalia import (
    Forge,
    Z,
    angles,
    articulation,
    cloth,
    dyes,
    finish,
    harness,
    segment,
    seq,
)
from works import collect

RISE = V((0, 0.055, 0.723))


def sabaton(foot, s):
    steel, gold, dark, _bright = dyes()
    f = Forge()

    def toe(a, t, d=0):
        end = sin(t * pi) ** 0.39
        w = (0.041 + 0.032 * t) * end + 0.012
        return foot + V(
            (
                (w + d) * sin(a) + s * 0.029 * t,
                0.071 - 0.298 * t,
                -0.031 + (0.048 + 0.025 * (1 - t)) * cos(a) * end - 0.024 * t,
            )
        )

    f.panel([[toe(a, t) for a in angles(48)] for t in seq(42)], dark, True, True)
    for i in range(7):
        rows = [
            [toe(a, t, 0.006) + Z * (0.012 + 0.023 * (t - i / 7)) for a in seq(24, -1.82, 1.82)]
            for t in seq(8, i / 7, min(1, (i + 1.1) / 7))
        ]
        f.panel(rows, steel, False, True)
        f.pipe(rows[-1], 0.003, gold)
    f.finish("Sabatons • seven lames", 0.002)


def legs(rig):
    steel, _gold, dark, _bright = dyes()
    b = rig.pose.bones
    feet = []
    for s, side in [(1, "_l"), (-1, "_r")]:
        thigh = b["thigh" + side]
        shin = b["calf" + side]
        fitting.aim(thigh, (s * 0.287, -0.215, -0.252))
        fitting.aim(shin, (s * 0.058, 0.106, -0.424))
        fitting.aim(b["foot" + side], (s * 0.029, -0.19, -0.066))
        hip, knee, foot = [p.copy() for p in [thigh.head, shin.head, shin.tail]]
        print("SADDLE", hip + RISE, knee + RISE, foot + RISE)
        feet.append(foot + RISE)
        f = Forge()
        segment(
            f,
            knee,
            hip,
            [
                (-0.12, 0.073, 0.076),
                (0.07, 0.096, 0.091),
                (0.18, 0.105, 0.10),
                (0.4, 0.109, 0.113),
                (0.84, 0.103, 0.114),
                (1.09, 0.104, 0.101),
            ],
            dark,
        )
        segment(
            f,
            knee,
            hip,
            [
                (0, 0.096, 0.101),
                (0.04, 0.102, 0.105),
                (0.21, 0.113, 0.108),
                (0.48, 0.122, 0.125),
                (0.54, 0.123, 0.126),
                (0.64, 0.124, 0.128),
            ],
            steel,
            V((s, -0.6, 0.5)),
            2.38,
        )
        f.finish("Cuisse • leather backed steel", 0.004)["joint"] = "thigh" + side
        f = Forge()
        segment(
            f,
            foot,
            knee,
            [
                (-0.08, 0.068, 0.07),
                (0.01, 0.057, 0.064),
                (0.21, 0.054, 0.059),
                (0.44, 0.071, 0.074),
                (0.68, 0.083, 0.078),
                (0.85, 0.079, 0.074),
                (1.01, 0.074, 0.078),
            ],
            steel,
        )
        f.finish("Greave • full harness", 0.004)["joint"] = "calf" + side
        finish("calf" + side, articulation, knee, V((s * 0.51, -1, 0.06)), 0.113, "Poleyn • winged cup")
        finish("foot" + side, sabaton, foot, s)
    return feet


def skirts():
    blue, _ivory, braid, _leather = cloth()
    for s in [1, -1]:
        f = Forge()

        def at(q, t, s=s):
            a = 0.036 + q * 3.074
            knee = sin(a) ** 2 * max(0, 1.15 - q * 1.37)
            x = 0.177 * sin(a)
            y = -0.042 - 0.121 * cos(a)
            z = 1.071
            fold = 0.013 * sin(8 * a + 2 * t) + 0.006 * sin(17 * a - 2 * t)
            w = 0.427 + 0.076 * knee + 0.03 * cos(a) + fold
            return V(
                (
                    s * (x + (1 - (1 - t) ** 1.57) * (w * sin(a) - x)),
                    y - t * (0.209 * cos(a) + 0.064 * sin(a) + 0.055 * sin(a * 2) - fold),
                    z - t * (0.293 + 0.021 * abs(cos(a)) + 0.012 * sin(a * 5)),
                )
            )

        rows = [[at(q, t) for q in seq(90)] for t in seq(39)]
        f.panel(rows, blue, False, s > 0)
        f.panel(rows[-4:], braid, False, s > 0)
        for j in [0, -1]:
            f.pipe([row[j] for row in rows], 0.005, braid)
        f.pipe(rows[-1], 0.005, braid)
        f.finish("Skirts • riding slit", 0.004)


def build(base):
    body, rig, grip = fitting.prepare(base, "M")
    for name in ["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow", "Iris", "Brow"]:
        o = bpy.data.objects[name]
        o.hide_render = True
        o.hide_set(True)
    before = set(bpy.data.objects)
    b = rig.pose.bones
    feet = legs(rig)
    right = b["hand_r"]
    prev = right.matrix.copy()
    fitting.aim(b["upperarm_r"], (-0.69, -0.38, -1))
    fitting.aim(b["lowerarm_r"], (-1.07, -1, 0.31))
    axis = chivalry.LANCE
    right.matrix = (
        Matrix.Translation(right.head)
        @ Z.rotation_difference(axis).to_matrix().to_4x4()
        @ prev.to_3x3().to_4x4()
    )
    bpy.context.view_layer.update()
    grip = right.matrix @ prev.inverted() @ grip
    h = fitting.pose(rig, True)
    wrist = b["hand_l"]
    prev = wrist.matrix.copy()
    fitting.aim(b["upperarm_l"], (0.36, -0.47, -1))
    fitting.aim(b["lowerarm_l"], (-0.28, -1, -0.21))
    wrist.matrix = (
        Matrix.Translation(wrist.head) @ Matrix.Rotation(-0.42, 4, "Z") @ prev.to_3x3().to_4x4()
    )
    bpy.context.view_layer.update()
    rein = wrist.matrix @ prev.inverted() @ h
    # Armour the gauntlets. The face is fully concealed behind an opaque liner.
    import grasp

    grasp.close("Knight", rig, "r", grip, axis, True)
    grasp.close("Knight", rig, "l", rein, Z, True)
    fitting.glove(body, rig, False)
    body.data.materials[-1] = dyes()[0]
    group = body.vertex_groups[body.modifiers["Tailoring · lining"].vertex_group]
    hands = []
    for v in body.data.vertices:
        if any(
            g.weight > 0.025
            and body.vertex_groups[g.group].name.startswith(
                ("thumb", "index", "middle", "pinky", "ring", "hand")
            )
            for g in v.groups
        ):
            hands.append(v.index)
    group.remove(hands)
    group.add(
        [v.index for v in body.data.vertices if v.co.z > 1.515 and abs(v.co.x) < 0.13], 1, "REPLACE"
    )
    tips = set(hands)
    for f in body.data.polygons:
        if any(i in tips for i in f.vertices):
            f.material_index = len(body.data.materials) - 1
    finish("head", chivalry.helmet)
    finish("head", chivalry.plumes)
    finish("spine_03", sentinel.tabard, dyes()[1])
    greaves.belt(greaves.Dyes(False), False)
    finish("pelvis", skirts)
    harness(rig, True)
    finish("prop_r", chivalry.standard, grip)
    equip = list(set(bpy.data.objects) - before)
    fitting.attach(equip, rig)
    collect("01 • Chevalier", equip)
    rig.location += RISE
    bpy.context.view_layer.update()
    print("RIDER", grip + RISE, rein + RISE, flush=True)
    import destrier
    import tack

    before = set(bpy.data.objects)
    destrier.build()
    collect("02 • Courser", set(bpy.data.objects) - before)
    before = set(bpy.data.objects)
    tack.build(rein + RISE, feet)
    collect("03 • Harness", set(bpy.data.objects) - before)
    return body, rig

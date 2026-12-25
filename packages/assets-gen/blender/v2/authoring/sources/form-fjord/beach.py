"""Keel-cut deckhands, stave shield, forest hunters and the watch on the landing beach."""

from math import cos, pi, sin

import bpy
import fitting
import nap as n
import workshop as w
from mathutils import Vector as V
from regalia import Forge, Y, angles, seq


def stave(p, r, slot):
    def point(a, t, d=0):
        return p + V((r * t * cos(a), -0.159 + 0.026 * t * t - d, r * t * sin(a)))

    f = Forge()
    for y, m, inside in [(0, n.blue, False), (-0.028, n.oak, True)]:
        f.panel([[point(a, t, y) for a in angles(128)] for t in seq(24, 1, 0.003)], m, True, inside)
    for j in range(4):
        rows = []
        for t in seq(24, 0.18, 0.93):
            a = j * pi * 0.5 + t * t * 0.928
            rows.append([point(a + 0.182 * u + 0.375 * t * u, t, 0.003) for u in seq(18, -1, 1)])
        f.panel(rows, n.cream, False, True)
        f.pipe([row[0] for row in rows], 0.0036, n.amber)
    w.done(f, "Escutcheon • Beast", slot)
    f = Forge()
    for t, d, span, m in [
        (1, -0.013, 0.018, n.old),
        (0.95, 0.002, 0.005, n.amber),
        (0.92, 0.003, 0.004, n.iron),
    ]:
        f.pipe([point(a, t, d) for a in angles(112)], span, m, True, 12)
    for a in angles(30):
        f.stud(point(a, 0.926, 0.005), 0.007, n.snow)
    w.done(f, "Escutcheon • vermilion rim", slot)
    n.ring("Escutcheon • knocker", slot, point(0, 0, 0.012), -Y, 0.102)


def campaign(tag, role, stage):
    import infantry
    import swords
    from march_arms import POINTS, forward, frame

    if tag == "Rim":
        base = swords.shield

        def shield():
            before = set(bpy.data.objects)
            base()
            for ob in set(bpy.data.objects) - before:
                if "grip" not in ob.name:
                    bpy.data.objects.remove(ob, do_unlink=True)
            stave(V(POINTS[True, 1][3]), 0.259, "prop_l")

        swords.shield = shield
    infantry.make(role, stage)
    if tag in ("Keel", "Rim"):
        heavy = tag == "Rim"
        _, _, wrist, p, axis = forward(heavy)
        edge = V(frame(axis, p - wrist)[:, 1])
        for ob in bpy.context.scene.objects:
            if tag == "Keel":
                if ob.name.startswith("Head • bound hair") or ob.name.startswith("Head • nape"):
                    ob.hide_render = True
                if ob.name.endswith(("quilted jacket", "short skirt")):
                    ob.data.materials[0] = n.clay
                if ob.name.endswith("folded lapels"):
                    from mathutils.bvhtree import BVHTree

                    coat = next(
                        o.data for o in bpy.context.scene.objects if o.name.endswith("quilted jacket")
                    )
                    surface = BVHTree.FromPolygons(
                        [v.co for v in coat.vertices], [face.vertices[:] for face in coat.polygons]
                    )
                    ob.data.materials[0] = n.old
                    for v in ob.data.vertices:
                        p0 = v.co.copy()
                        t = max(0, min(1, (p0.z - 1.09) / 0.414))
                        side = 1 if p0.x > 0 else -1
                        offset = 0.096 * t**2 + 0.017 + 0.014 * (1 - t)
                        v.co.x = side * offset + 0.584 * (p0.x - side * 0.084)
                        hit = surface.ray_cast(V((v.co.x, -0.42, p0.z)), Y)[0]
                        if hit:
                            v.co.y = hit.y - 0.008
                        else:
                            v.co.y = (
                                -0.01
                                - (0.156 + 0.021 * sin(t * pi))
                                * max(0.001, 1 - (v.co.x / 0.231) ** 2) ** 0.5
                            )
                elif ob.name.startswith("Arm •"):
                    for v in ob.data.vertices:
                        top = max(0, min(1, (v.co.z - 1.331) / 0.221))
                        v.co.z -= 0.033 * top * top
                        v.co.x *= 1 - 0.087 * top
                if ob.name.startswith("Arm • padded sleeve"):
                    ob.data.materials[0] = n.blue
            if ob.name.endswith(("Hewing hook", "hollow bevel")):
                for v in ob.data.vertices:
                    d = v.co - V(p)
                    t = d.dot(V(axis))
                    v.co += edge * (
                        d.dot(edge) * (0.352 if heavy else 0.548) * max(0, 1 - 0.89 * t)
                        + (0.0 if heavy else 0.007 * t * t)
                    )
        if tag == "Keel":
            f = Forge()
            rows = []
            for t in seq(22):
                pts = []
                for a in seq(33, -0.879, 0.691):
                    pts.append(
                        V(
                            (
                                (0.255 - 0.061 * t) * sin(a),
                                -0.039 - (0.233 - 0.044 * t) * cos(a),
                                0.794 + 0.248 * t + 0.055 * sin(a) * (1 - t),
                            )
                        )
                    )
                rows.append(pts)
            f.panel(rows, n.hide, False)
            f.pipe(rows[0], 0.004, n.cream)
            for row in [rows[3], rows[-3]]:
                for p in row[1::5]:
                    f.stud(p, 0.008, n.amber)
            new = w.done(f, "Lower | pelvis | belt", "pelvis", 0.005)
            fitting.attach([new], bpy.data.objects["M.Rig"])
    if tag == "Pine":
        for ob in bpy.context.scene.objects:
            if ob.name.startswith("Yan / crown"):
                for v in ob.data.vertices:
                    a = max(0, min(1, (0.09 - v.co.x) / 0.067)) * max(
                        0, min(1, (-v.co.y - 0.073) / 0.071)
                    )
                    v.co.z += a * 0.016
                    v.co.y += a * 0.016
            if ob.name.startswith("Yan / jacket"):
                ob.data.materials[0] = n.kelp
            if ob.name.startswith("Yan / lapel"):
                ob.data.materials[0] = n.cream
            if ob.name.startswith("Yan / lacquer"):
                ob.data.materials[0] = n.old
            if ob.name.startswith("Yan / chignon"):
                ob.data.materials[0] = n.hair
            if ob.name.startswith("Yan / case"):
                ob.data.materials[0] = n.old
    elif tag == "Rook":
        # nu_kit saves and reloads its source; acquire the current material handles.
        n.dyes(tag)
        for ob in bpy.context.scene.objects:
            if ob.name.startswith(
                (
                    "Head • temple band",
                    "Upper arm | wing",
                    "Upper arm | rain guards 3",
                    "Upper arm | rain guards 2",
                    "Head • long cheek.001",
                )
            ):
                ob.hide_render = True
            elif ob.name.startswith("Sword • swallow"):
                ob.data.materials[0] = n.iron
            elif ob.name.startswith("Head | sea collar"):
                ob.data.materials[0] = n.cream
            elif ob.name.startswith("Upper arm | rain guards"):
                ob.data.materials[0] = n.old
            elif ob.name.startswith("Lower | pelvis | flank scales"):
                for v in ob.data.vertices:
                    v.co.z += max(0, 1.059 - v.co.z) * 0.178
            elif ob.name.startswith("Arm • silk"):
                ob.data.materials[0] = n.kelp
        ob = n.cape(tag, "Head | sea collar", "spine_03", 1.552, 0.303, 0.224)
        fitting.attach([ob], bpy.data.objects["M.Rig"])

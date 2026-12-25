"""Workbench to town wall: expose the quilt under an ox-leather crossover and tool purse."""

from math import cos, pi, sin

import bpy
import fitting
import harness as h
import workshop as w
from mathutils import Vector as V
from regalia import Forge, Y, Z, seq


def tailor():
    before = set(bpy.data.objects)
    for ob in bpy.context.scene.objects:
        if "bound hair" in ob.name or "folded lapels" in ob.name:
            ob.hide_render = True
        if "short skirt" in ob.name or "quilted jacket" in ob.name:
            ob.data.materials[0] = h.wool
        if "armband" in ob.name:
            ob.data.materials[0] = h.ox
        if "Hewing hook" in ob.name:
            ob.data.materials[0] = h.edge
            ob.data.materials[1] = h.steel
    f = Forge()
    rows = []
    for v in seq(16):
        row = []
        for a in seq(60, 1.139, 2 * pi - 1.139):
            curl = 0.005 * sin(19 * a - 1.7 * v)
            z = 1.714 - v * (0.13 - 0.036 * cos(a) + 0.013 * sin(13 * a))
            row.append(V(((0.097 + curl) * sin(a), -0.069 - (0.117 + curl) * cos(a), z)))
        rows.append(row)
    f.panel(rows, h.black, False, True)
    w.done(f, "Head • bound hair", "head", 0.003)

    def band(t, u):
        a = -0.972 + 1.77 * t + 0.154 * u
        return V(
            (
                0.226 * sin(a),
                -0.042 - (0.18 + 0.028 * sin(pi * t)) * cos(a),
                1.055 + 0.419 * t - 0.031 * u,
            )
        )

    f = Forge()
    rows = [[band(t, u) for u in seq(12, -1, 1)] for t in seq(59)]
    f.panel(rows, h.ox, False)
    for i in [0, -1]:
        f.pipe([r[i] for r in rows], 0.004, h.copper)
    for j in [10, 18, 26, 34, 42, 50]:
        f.stud(rows[j][7] - Y * 0.003, 0.006, h.brass)
    w.done(f, "Lower | spine_02 | folded lapels", "spine_02", 0.005)
    h.stamp("Lower | spine_02 | folded lapels", "spine_02", band(0.58, 0) - Y * 0.004, -Y, 0.039)
    f = Forge()
    center = V((0.141, -0.181, 0.994))
    h.capsule(f, center, (0.066, 0.046, 0.071), h.ox)
    h.capsule(f, center + Z * 0.031 - Y * 0.034, (0.068, 0.016, 0.038), h.russet)
    h.capsule(f, center - Y * 0.051, (0.012, 0.006, 0.069), h.ox)
    f.stud(center - Y * 0.06, 0.013, h.brass)
    w.done(f, "Lower | pelvis | belt", "pelvis")
    fitting.attach(list(set(bpy.data.objects) - before), bpy.data.objects["M.Rig"])

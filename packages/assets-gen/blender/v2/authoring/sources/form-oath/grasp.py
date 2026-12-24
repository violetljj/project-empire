"""Seat thumb pads against the return of the curled index finger. Dimensions in m."""

from math import cos, sin

import bpy
from fitting import aim
from mathutils import Matrix
from mathutils import Vector as V
from regalia import Forge, dyes, finish, seq

# Fitted corrections: grip offset (mm), then absolute axial turns (rad)
# per phalanx from thumb to pinky. Measured on the subdivided posed hand.
CORRECTION = {
    "Wardenr": (
        [11.0055, 4.5437, -5.5158],
        [
            [-0.0302, 0.0018, 0.0075],
            [-0.0452, -0.2678, -0.1529],
            [0.0079, -0.2513, -0.1524],
            [0.0176, -0.2354, -0.2081],
            [-0.1812, -0.3896, -0.3521],
        ],
    ),
    "Wardenl": (
        [-17.3396, 6.0224, 0.0],
        [
            [0.0048, -0.0106, -0.0543],
            [0.0213, 0.2979, 0.232],
            [0.0083, 0.3048, 0.1841],
            [0.0, 0.2945, 0.2491],
            [0.2208, 0.4467, 0.4148],
        ],
    ),
    "Knightr": (
        [13.7439, 4.5539, 0.5753],
        [
            [0.0154, 0.0711, 0.1032],
            [-0.0699, -0.3578, -0.2224],
            [-0.0735, -0.3715, -0.1716],
            [-0.0033, -0.3202, -0.3024],
            [-0.2501, -0.467, -0.4192],
        ],
    ),
    "Knightl": (
        [-11.4177, 10.4536, 0.0],
        [
            [0.0362, 0.1131, 0.057],
            [0.0216, 0.2185, 0.1181],
            [-0.014, 0.1926, 0.0871],
            [0.0044, 0.2165, 0.1239],
            [0.1606, 0.396, 0.3577],
        ],
    ),
    "Levyr": (
        [9.1152, 3.5854, -3.5255],
        [
            [-0.0168, -0.0895, -0.0958],
            [0.0155, -0.3012, -0.2558],
            [0.0766, -0.1741, -0.1216],
            [-0.009, -0.1427, -0.0914],
            [0.0018, -0.0637, -0.1068],
        ],
    ),
}


def close(role, rig, side, center, axis, plate=False):
    b = rig.pose.bones
    axis = axis.normalized()
    thumb = b["thumb_03_" + side]
    target = b["index_03_" + side].head.lerp(b["index_03_" + side].tail, 0.49)
    aim(thumb, thumb.vector.normalized().lerp((target - thumb.head).normalized(), 0.51))
    offset, angles = CORRECTION[role + side]
    if role + side == "Knightr":
        world = V((0, 0, 1))
        author = V((0.044, -0.127, 1)).normalized()
        offset = (
            world.rotation_difference(axis) @ world.rotation_difference(author).inverted() @ V(offset)
        )
    center += V(offset) * 0.001
    for name, turns in zip(["thumb", "index", "middle", "ring", "pinky"], angles):
        previous = 0
        for i, angle in enumerate(turns, 1):
            bone = b[name + "_0" + str(i) + "_" + side]
            rotation = Matrix.Rotation(angle - previous, 4, axis)
            bone.matrix = Matrix.Translation(bone.head) @ rotation @ bone.matrix.to_3x3().to_4x4()
            bpy.context.view_layer.update()
            previous = angle
    rig["Grip." + side] = list(center)
    rig["Axis." + side] = list(axis)
    if plate:
        for name in ["index", "middle", "ring", "pinky", "thumb"]:
            for i in [1, 2, 3]:
                key = name + "_0" + str(i) + "_" + side
                if i == 1 and name == "thumb":
                    continue
                finish(key, platelet, b[key], center, axis, name, i)


def platelet(b, h, axis, digit, i):
    f = Forge()
    steel, gold, _dark, bright = dyes()
    d = b.vector.normalized()
    p = b.head.lerp(b.tail, 0.5)
    n = (p - h) - axis * (p - h).dot(axis)
    u = d.cross(n).normalized()
    v = u.cross(d)
    r = {"thumb": 0.015, "index": 0.014, "middle": 0.0142, "ring": 0.0127, "pinky": 0.0104}[digit]

    def at(a, t):
        w = r * (0.72 + 0.26 * sin(t * 3.14))
        return b.head.lerp(b.tail, t) + v * (0.0012 + w * cos(a)) + u * w * sin(a)

    rows = [[at(a, t) for a in seq(16, -1.09, 1.09)] for t in seq(8, -0.034, 0.86)]
    f.panel(rows, steel, False)
    f.pipe(rows[-1], 0.00145, gold)
    if i == 1:
        f.stud(at(0, 0.33), 0.0022, bright)
    f.finish("Gauntlet • " + b.name, 0.0012)

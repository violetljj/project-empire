"""Short firelock at arm's length. The lock, stock and fist have a single rigid frame.
The horse and left hand use the Shuo saddle clock. Body faces -Y, head up +Z.
"""

from math import sin

import canter
import numpy as np
from cavalier_motion import ARMS, GRIP, NECK, SEAT, SHAFT, bones
from motion_math import Bone, V, X, Z, align, mix, rx, ry, rz, smooth, unit

seconds = canter.seconds
# Project the forefinger root through grip centre, tangent to the trigger tongue.
AXIS = unit(np.cross(X, SHAFT))
RIGHT = unit(np.cross(SHAFT, AXIS))


def gun(wood, brass, iron, dark, red):
    from mathutils import Vector
    from regalia import Forge, lathe, seq

    grip = Vector(GRIP)
    up, axis, side = map(Vector, [SHAFT, AXIS, RIGHT])
    f = Forge()
    lathe(
        f,
        grip,
        up,
        [
            (-0.101, 0.001),
            (-0.09, 0.029),
            (-0.066, 0.023),
            (-0.039, 0.018),
            (0.04, 0.019),
            (0.071, 0.024),
            (0.094, 0.016),
            (0.094, 0.001),
        ],
        wood,
    )
    for h in [-0.085, -0.06, 0.061]:
        lathe(
            f,
            grip + up * h,
            up,
            [(-0.006, 0.019), (-0.005, 0.026), (0.004, 0.027), (0.005, 0.019)],
            brass,
        )
    p = grip + up * 0.095
    lathe(
        f,
        p,
        axis,
        [
            (-0.073, 0.001),
            (-0.071, 0.031),
            (-0.041, 0.034),
            (0.089, 0.031),
            (0.254, 0.028),
            (0.436, 0.024),
            (0.454, 0.029),
            (0.481, 0.03),
            (0.488, 0.025),
            (0.488, 0.018),
            (0.403, 0.018),
            (0.4, 0.002),
        ],
        iron,
        32,
    )
    lathe(
        f,
        p - 0.027 * up,
        axis,
        [
            (-0.093, 0.005),
            (-0.058, 0.028),
            (0.062, 0.033),
            (0.182, 0.026),
            (0.314, 0.018),
            (0.328, 0.002),
        ],
        wood,
    )
    for y, r in [(-0.052, 0.035), (0.085, 0.034), (0.192, 0.031), (0.302, 0.029), (0.465, 0.032)]:
        lathe(
            f,
            p + axis * y,
            axis,
            [(-0.009, r - 0.006), (-0.007, r), (0.008, r), (0.01, r - 0.005)],
            brass,
            24,
        )
    f.pipe([p + axis * 0.428 + up * 0.022, p + axis * 0.429 + up * 0.043], 0.005, brass)
    ob = f.finish("Lance • shaft Dragon")
    ob["joint"] = "hand_r"
    f = Forge()
    # Side-mounted serpentine and twin strands of braided match. Bronze
    # squeeze bar lies against the index, with an open rather than cage guard.
    q = p - side * 0.038
    f.pipe([q - axis * 0.042, q + axis * 0.07], 0.016, brass)
    a = [
        q + axis * x + up * z for x, z in [(-0.03, 0), (-0.044, 0.037), (-0.02, 0.079), (0.016, 0.085)]
    ]
    f.pipe(a, 0.009, iron)
    f.stud(a[0] - 0.014 * side, 0.011, brass)
    f.pipe([a[-1] + axis * 0.023 - up * 0.042, a[-1], a[-1] + up * 0.011 - axis * 0.058], 0.005, red)
    f.stud(q + axis * 0.039 + up * 0.018, 0.014, dark)
    f.pipe(
        [
            grip + up * h + axis * y
            for y, h in [(0.052, 0.056), (0.043, 0.04), (0.033, 0.031), (0.032, 0.016)]
        ],
        0.006,
        brass,
    )
    f.pipe(
        [
            grip + 0.023 * side + up * (0.08 - 0.158 * t) + axis * (0.02 + 0.014 * sin(t * 3.14))
            for t in seq(22)
        ],
        0.003,
        red,
    )
    f.finish("Lance • shaft Lock")["joint"] = "hand_r"


def frame(a):
    """Arm joints are FK; only the pistol plane is constrained to a sight line."""
    wave = sin(a.wave)
    draw = a.pulse(0.015, 0.377, 0.695, 0.977) if a.attack else 0.59 * a.charge + 0.21 * a.fast
    kick = a.pulse(0.557, 0.62, 0.64, 0.816) if a.attack else 0.0
    if a.recoil:
        draw = 0.71 * smooth(0.68, 0, a.t)
        kick = a.rear * 0.66
    lean = 0.26 * a.lean + 0.39 * a.fall - 0.06 * kick
    chest = Bone(
        SEAT,
        a.back(SEAT) + Z * (0.013 * a.fast * (1 + sin(a.c))),
        a.back.r @ rz(-0.21 * draw + 0.024 * wave) @ rx(lean) @ ry(-0.048 * draw),
    )
    head = Bone(
        NECK, chest(NECK), a.back.r @ rz(-0.053 * draw + 0.029 * wave) @ rx(0.31 * lean - 0.066 * kick)
    )
    A, B, C = ARMS[-1]
    start = chest(A)
    lift = 0.048 * wave - 0.33 * a.fall
    upper = unit(mix(V([-0.55, -0.22, -0.90 + lift]), V([-0.35, -0.93, -0.17 + 0.086 * kick]), draw))
    lower = unit(mix(V([-0.39, -0.91, 0.48 + lift]), V([0.16, -0.99, 0.22 + 0.29 * kick]), draw))
    elbow = start + a.back.r @ upper * np.linalg.norm(B - A)
    wrist = elbow + a.back.r @ lower * np.linalg.norm(C - B)
    arm = Bone(A, start, align(chest.r @ (B - A), elbow - start) @ chest.r)
    fore = Bone(B, elbow, align(chest.r @ (C - B), wrist - elbow) @ chest.r)
    # In the aiming window aim along the horizon, not the pitching horse.
    tilt = -0.083 + 0.50 * kick + 0.068 * (1 - draw)
    sight = unit(mix(a.back.r @ lower, V([0.08, -1, tilt]), draw))
    width = unit(np.cross(a.back.r @ Z, sight))
    palm = V([width, sight, np.cross(width, -sight)]).T @ V([RIGHT, AXIS, SHAFT])
    return chest, head, (arm, fore, Bone(C, wrist, palm))


def dress(a, plan=frame):
    chest, head, hand = plan(a)
    a.apply(a.ispart("chest"), chest)
    m = a.ispart("belt", "skirt")
    k = smooth(1.677, 1.827, a.p[m, 2])
    a.blend(m, [a.back, chest], [1 - k, k])
    a.apply(a.ispart("helmet", "crest"), head)
    for s, end in [(-1, hand), (1, bones(a, chest, 1))]:
        side = a.p[:, 0] * s > 0
        for parts, bone in zip([("upper", "elbow"), ("bracer",), ("skin", "gauntlet")], end):
            a.apply(side & a.ispart(*parts), bone)
    a.apply(a.ispart("lance", "banner"), hand[-1])
    m = a.ispart("bridle")
    x, y, _z = a.p[m].T
    t = smooth(-1.21, -0.493, y)
    a.blend(m, [a.muzzle, end[-1]], [1 - t, t])
    a.u[m, 2] += t * (1 - t) * (0.038 * sin(a.c) + 0.074 * a.rear)
    gate = smooth(-1.125, -0.853, y) * smooth(-0.498, -0.647, y)
    a.u[m, 0] += np.tanh(13 * x) * (0.096 * gate + t * (1 - t) * 0.069 * a.set)
    a.u[m, 2] += 0.071 * gate


def pose(p, n, groups, role, clip, t, plan=frame):
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    a.apply(slice(None), a.back)
    a.horse()
    canter.canter_legs.skin(a)
    a.cloth()
    dress(a, plan)
    if a.death:
        a.drop()
    return a.u, unit(a.v)

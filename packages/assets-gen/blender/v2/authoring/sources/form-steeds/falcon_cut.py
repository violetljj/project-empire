"""Saber combinations with a forearm-limited edge and seated rider frame."""

from math import sin

import mounted_shot
import numpy as np
from cavalier_motion import ARMS, GRIP, NECK, SEAT, SHAFT
from hussar_motion import stroke
from motion_math import Bone, V, Z, align, mix, rx, ry, rz, smooth, unit

seconds = mounted_shot.seconds


def cut(a):
    load = smooth(0.49, 0, a.t) if a.recoil else float(a.charge)
    chest = Bone(
        SEAT,
        a.back(SEAT) + Z * (0.012 * a.fast * (1 + sin(a.c))),
        a.back.r
        @ rz(0.225 * a.hit - 0.23 * a.wind + 0.023 * sin(a.wave))
        @ rx(0.745 * a.lean)
        @ ry(-0.09 * a.hit),
    )
    head = Bone(
        NECK,
        chest(NECK),
        a.back.r @ rz(-0.056 * a.hit + 0.036 * sin(a.wave)) @ rx(0.21 * a.lean),
    )
    shoulder, elbow, wrist = ARMS[-1]
    u = unit(V([-0.785, -0.208, -0.707]))
    v = unit(V([-0.301, -1, 0.135]))
    yaw, tilt, roll = (
        -0.041,
        0.182 + 0.021 * sin(a.wave) + 0.237 * a.fast + 0.72 * a.fall,
        0,
    )
    if a.attack:
        axis, reach, yaw, tilt, roll = stroke(a.t)
        weight = a.pulse(0.0, 0.136, 0.871, 1.0)
        u = unit(mix(u, axis, weight))
        v = unit(mix(v, reach, weight))
        yaw -= 0.084 * a.hit + 0.041 * (1 - weight)
        tilt += 0.182 * (1 - weight) + 0.179 * a.hit
    else:
        u = unit(mix(u, V([-0.791, -0.624, 0.128]), load))
        v = unit(mix(v, V([-0.22, -0.89, -0.316]), load))
        tilt += 0.602 * load
    axis = unit(rz(yaw) @ rx(tilt) @ ry(roll) @ SHAFT)
    # The tangent to the closed hand is the cutting bevel's forward axis.
    tangent = unit(v - axis * (axis @ v))
    v = unit(mix(v, tangent, 0.635))
    zero = unit(GRIP - wrist - SHAFT * (SHAFT @ (GRIP - wrist)))
    turn = V([tangent, np.cross(axis, tangent), axis]).T @ V(
        [zero, np.cross(SHAFT, zero), SHAFT]
    )
    r = a.back.r
    arm = Bone(shoulder, chest(shoulder), r @ align(elbow - shoulder, u))
    fore = Bone(elbow, arm(elbow), r @ align(wrist - elbow, v))
    fist = Bone(wrist, fore(wrist), r @ turn)
    return chest, head, (arm, fore, fist)


def pose(p, n, groups, role, clip, t):
    points, normals = mounted_shot.pose(p, n, groups, role, clip, t, cut)
    tail = np.char.startswith(groups, "Chest | Wolf tails")
    if clip != "death" and tail.any():
        y = p[tail, 1]
        w = smooth(0.174, 0.746, y)
        wind = 0.17 if clip in ("charge", "run") else 0.046
        points[tail, 2] += wind * w * (0.56 + 0.44 * np.cos(2 * np.pi * t - 9.6 * y))
        points[tail, 0] += 0.092 * w * np.sin(2 * np.pi * t - 7.3 * y)
    return points, normals

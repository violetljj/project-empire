"""Near-side draw cut. Roll the hand with the edge; no swivel through the grip."""

from math import cos, sin

import numpy as np
from cavalier_motion import ARMS, GRIP, NECK, SEAT, SHAFT
from motion_math import Bone, V, X, Z, align, rx, ry, rz, unit
from mounted_shot import pose as shoot


def arc(a):
    up = a.pulse(0, 0.236, 0.312, 0.51) if a.attack else 0.45 * a.charge
    low = a.pulse(0.466, 0.672, 0.702, 0.972) if a.attack else 0.0
    focus = up - low
    lean = 0.62 * a.lean - 0.08 * up
    chest = Bone(
        SEAT,
        a.back(SEAT) + Z * 0.009 * a.fast * (1 + sin(a.c)),
        a.back.r @ rz(0.31 * focus) @ rx(lean) @ ry(-0.122 * a.set),
    )
    head = Bone(NECK, chest(NECK), a.back.r @ rz(-0.13 * a.set) @ rx(0.37 * lean))
    A, B, C = ARMS[-1]
    shoulder = chest(A)
    u = unit(
        V(
            [
                -0.55 - 0.12 * up,
                -0.22 - 0.67 * a.hit + 0.35 * up - 0.44 * low,
                -0.82 + 1.02 * up + 0.78 * a.hit + 0.27 * low,
            ]
        )
    )
    l = unit(
        V(
            [
                -0.37 - 0.14 * low,
                -0.94 + 0.39 * up + 0.30 * a.hit,
                0.29 + 0.53 * up - 0.88 * low - 0.96 * a.hit,
            ]
        )
    )
    elbow = shoulder + a.back.r @ u * np.linalg.norm(B - A)
    wrist = elbow + a.back.r @ l * np.linalg.norm(C - B)
    upper = Bone(A, shoulder, align(chest.r @ (B - A), elbow - shoulder) @ chest.r)
    fore = Bone(B, elbow, align(chest.r @ (C - B), wrist - elbow) @ chest.r)
    angle = 0.21 + 0.031 * sin(a.wave) - 0.86 * up + 1.19 * a.hit + 1.53 * low + 0.74 * a.fall
    axis = unit(a.back.r @ ry(-0.114) @ rx(angle) @ SHAFT - 0.21 * a.set * X)
    old = unit(GRIP - C - SHAFT * ((GRIP - C) @ SHAFT))
    # Carry transitions to an extended wrist in the cut; rotate around the local
    # crossguard with no flipping when blade direction crosses the horizon.
    normal = unit(a.back.r @ rx(angle) @ X)
    span = unit(np.cross(normal, axis))
    hand = V([span, np.cross(axis, span), axis]).T @ V([old, np.cross(SHAFT, old), SHAFT])
    foreaxis = unit(wrist - elbow)
    palmaxis = hand @ unit(GRIP - C)
    dot = palmaxis @ foreaxis
    if dot < cos(0.49):
        limit = foreaxis * cos(0.49) + unit(palmaxis - dot * foreaxis) * sin(0.49)
        hand = align(palmaxis, limit) @ hand
    return chest, head, (upper, fore, Bone(C, wrist, hand))


def pose(p, n, groups, role, clip, t):
    return shoot(p, n, groups, role, clip, t, arc)

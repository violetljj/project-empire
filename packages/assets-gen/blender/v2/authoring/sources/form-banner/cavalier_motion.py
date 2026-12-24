"""The guidon. One saddle clock and a sewn, wind-loaded fly, not a back prop."""

from math import cos, sin

import canter
import numpy as np
from canter_rider import ARMS as BIND
from canter_rider import GRIP as OLD
from canter_rider import NECK as NAPE
from canter_rider import REIN as BIT
from canter_rider import SEAT, SHAFT
from motion_math import Bone, V, X, Z, align, mix, rx, ry, rz, smooth, unit

seconds = {"Cavalier": canter.seconds["Knight"].copy()}
RISE = 0.071
ARMS = {s: a + RISE * Z for s, a in BIND.items()}
GRIP, REIN, NECK = OLD + RISE * Z, BIT + RISE * Z, NAPE + RISE * Z
SPAN = unit(np.cross(SHAFT, X))
NORMAL = np.cross(SPAN, SHAFT)


def bones(a, chest, s):
    # Carry the shaft on the thumb side. FK, from shoulder to elbow first:
    # lowering the point tucks the elbow back and turns the forearm out.
    A, B, C = ARMS[s]
    g = GRIP if s < 0 else REIN
    r = chest.r
    if s < 0:
        tilt = 1.555 * a.set + 0.322 * a.hit + 0.215 * a.fast * (1 - a.set)
        tilt += 0.037 * sin(a.wave) - 0.118 * a.wind + 0.37 * a.rear + 0.637 * a.fall
        tuck = smooth(0, 1.50, tilt)
        fire = a.hit
        upper = unit(
            V(
                [
                    -0.52 - 0.15 * tuck,
                    -0.31 - 0.09 * tuck + 0.22 * a.wind - 0.36 * fire,
                    -0.827 + 0.11 * tuck + 0.19 * fire,
                ]
            )
        )
        shaft = a.back.r @ ry(0.079 * tuck) @ rx(tilt) @ SHAFT
        shaft = unit(shaft + a.back.r @ V([0.142 * tuck + 0.08 * a.hit, 0, 0]))
        # Bending the wrist is limited by the cuff; derive the final hand
        # frame from the *actual* forearm vector projected off the shaft.
        lower = unit(
            V(
                [
                    -0.69 - 0.30 * tuck,
                    -0.712 + 0.365 * tuck - 0.147 * fire,
                    0.168 - 0.26 * tuck + 0.13 * a.wind,
                ]
            )
        )
        arm_axis = a.back.r @ lower
        new = unit(arm_axis - shaft * (shaft @ arm_axis))
        arm_axis = unit(mix(arm_axis, new, 0.52))
        old = unit(g - C - SHAFT * (SHAFT @ (g - C)))
        hand = np.array([new, np.cross(shaft, new), shaft]).T @ np.array(
            [old, np.cross(SHAFT, old), SHAFT]
        )
    else:
        # Keep the left wrist over the pommel as the chest moves forward.
        upper = unit(V([0.314, -0.40 + 0.28 * a.set + 0.47 * a.fall, -0.863]))
        arm_axis = a.back.r @ unit(
            V(
                [
                    -0.284,
                    -1,
                    -0.206
                    + 0.19 * a.set
                    + 0.44 * a.fall
                    + 0.10 * a.rear
                    + 0.04 * sin(a.wave),
                ]
            )
        )
        neutral = a.back.r @ rx(0.25 * a.lean)
        hand = (
            align(
                neutral @ unit(g - C), unit(mix(neutral @ unit(g - C), arm_axis, 0.77))
            )
            @ neutral
        )
    start = chest(A)
    elbow = start + a.back.r @ upper * np.linalg.norm(B - A)
    wrist = elbow + arm_axis * np.linalg.norm(C - B)
    h = Bone(C, wrist, hand)
    return (
        Bone(A, start, align(r @ (B - A), elbow - start) @ r),
        Bone(B, elbow, align(r @ (C - B), wrist - elbow) @ r),
        h,
    )


def guidon(a, hand):
    grip = hand(GRIP)
    pole = hand.r @ SHAFT
    turn = align(SHAFT, pole)
    weapon = Bone(GRIP, grip, turn)
    a.apply(a.ispart("lance"), weapon)
    mask = a.ispart("banner")
    d = a.p[mask] - GRIP
    u, h, depth = d @ SPAN, d @ SHAFT, d @ NORMAL
    # A swivel at the luff. Follow the hoist rigidly while wind draws
    # the free edge aft. A lowering lance spills the sheet outboard.
    wind = a.fast + 0.32 * a.walk + 0.6 * a.hit
    tilt = smooth(0.025, 1.02, -pole[1])
    wing = unit(V([-0.22 - 0.67 * tilt, 1, -0.22 + 0.42 * tilt + 0.12 * a.hit + 0.12 * wind]))
    normal = unit(np.cross(wing, pole))
    phase = 2 * a.wave - 6.6 * u + 1.9 * h
    wave = (0.029 + 0.026 * wind) * np.sin(phase) + 0.025 * np.cos(a.wave - 3.2 * u)
    ripple = u * wave
    a.u[mask] = (
        grip
        + h[:, None] * pole
        + u[:, None] * wing
        + (depth + ripple)[:, None] * normal
    )
    # Inverse transpose of the local fabric gradient; both faces, trim
    # and the stitched emblem keep their own normals under shear.
    n = a.n[mask]
    slope = wave + u * (
        -6.6 * (0.029 + 0.026 * wind) * np.cos(phase) + 0.08 * np.sin(a.wave - 3.2 * u)
    )
    rise = u * 1.9 * (0.029 + 0.026 * wind) * np.cos(phase)
    w = n @ NORMAL
    base = np.linalg.inv(V([normal, wing, pole]))
    a.v[mask] = (
        np.column_stack([w, n @ SPAN - w * slope, n @ SHAFT - w * rise]) @ base.T
    )


def dress(a):
    c = a.c
    sit = 0.008 * a.fast * (1 + cos(c + 0.9)) + 0.004 * a.move * (1 + sin(c * 2))
    chest = Bone(
        SEAT,
        a.back(SEAT) + Z * sit,
        a.back.r
        @ rz(0.022 * sin(c) + 0.093 * a.hit - 0.049 * a.wind)
        @ rx(0.79 * a.lean)
        @ ry(-0.048 * a.set - 0.045 * a.fall),
    )
    head = Bone(
        NECK,
        chest(NECK),
        a.back.r
        @ rz(0.035 * sin(c) - 0.037 * a.set)
        @ rx(0.28 * a.lean + 0.3 * a.fall),
    )
    a.apply(a.ispart("chest"), chest)
    m = a.ispart("belt", "skirt")
    k = smooth(1.677, 1.827, a.p[m, 2])
    a.blend(m, [a.back, chest], [1 - k, k])
    a.apply(a.ispart("helmet", "crest"), head)
    m = a.ispart("crest")
    y = a.p[m, 1]
    drag = smooth(0.015, 0.47, y)
    a.u[m, 0] += drag * 0.038 * np.sin(a.wave - 4 * y)
    a.u[m, 2] += drag * (0.017 * np.cos(a.wave - 6 * y) - 0.063 * a.fast - 0.03 * a.hit)
    for s in (-1, 1):
        end = bones(a, chest, s)
        side = a.p[:, 0] * s > 0
        for parts, bone in zip(
            [("upper", "elbow"), ("bracer",), ("skin", "gauntlet")], end
        ):
            a.apply(side & a.ispart(*parts), bone)
        if s < 0:
            guidon(a, end[-1])
        else:
            a.reins = end[-1]
    m = a.ispart("bridle")
    x, y, _z = a.p[m].T
    # Pull the inbound rein over the crest, not through the mane.
    t = smooth(-1.21, -0.493, y)
    a.blend(m, [a.muzzle, a.reins], [1 - t, t])
    a.u[m, 2] += t * (1 - t) * (0.038 * sin(c) + 0.074 * a.rear)
    a.u[m, 0] += t * (1 - t) * np.tanh(13 * x) * (0.075 * a.set + 0.05 * a.rear)
    loose = a.ispart("bridle") & (a.p[:, 1] < -0.493)
    x, y, _ = a.p[loose].T
    fence = smooth(-1.125, -0.853, y) * smooth(-0.498, -0.647, y)
    a.u[loose, 0] += 0.096 * np.tanh(13 * x) * fence
    a.u[loose, 2] += 0.071 * fence


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    a.apply(slice(None), a.back)
    a.horse()
    canter.canter_legs.skin(a)
    a.cloth()
    dress(a)
    if a.death:
        a.drop()
    return a.u, unit(a.v)

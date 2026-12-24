"""The monarch dips his head and raises the jade disk. All lengths in posed V2 metres."""

from math import sin

import numpy as np
from motion import Character
from motion_arms import STAFF
from motion_math import Bone, V, align, limbs, rx, ry, rz, smooth, unit
from qiang_field import fit_glove

seconds = {"Regent": {"idle": 4, "walk": 11 / 30, "run": 10 / 30, "attack": 54 / 30, "death": 50 / 30}}


def sleeve(q, s, k, bow, lift):
    (a, b, c), _ = limbs(s, True)
    wave = sin(q.c - 0.89) * q.move
    stride = float(q.move)
    swing = 0.101 * wave
    if s > 0:
        # Draw the empty hand inward before inclining the head; spread on the fall.
        upper = V((0.087 + 0.023 * lift + 0.095 * q.fall, 0.018 + swing - 0.105 * lift, -0.23))
        fore = V(
            (
                0.035 - 0.23 * lift + 0.08 * q.fall,
                -0.088 + 0.113 * wave - 0.084 * stride - 0.047 * lift,
                -0.23 + 0.34 * lift,
            )
        )
    else:
        upper = V(
            (
                -0.087 - 0.07 * stride - 0.015 * lift - 0.112 * q.fall,
                0.01 - 0.032 * wave - 0.117 * lift,
                -0.241,
            )
        )
        fore = V(
            (
                -0.076 - 0.062 * stride + 0.092 * lift,
                -0.249,
                -0.023 + 0.044 * stride + 0.15 * lift - 0.019 * wave,
            )
        )
    # FK from the actual lengths avoids an IK overreach at the top of the salute.
    shoulder = q.chest(a)
    u = Bone(a, shoulder, q.chest.r @ align(b - a, upper))
    v = Bone(b, u(b), q.chest.r @ align(c - b, fore))
    q.apply(q.g == "upperarm" + k, u)
    q.apply(q.g == "lowerarm" + k, v)
    if s > 0:
        hand = Bone(c, v(c), v.r @ rz(-0.07))
    else:
        # Keep the disk facing the court, follow the right wrist rather than the chest.
        # On collapse the staff ends by his side and stays in the grasp.
        pitch = 0.18 * stride + 0.016 * wave + 0.062 * bow - 0.42 * lift
        hand = Bone(
            c, v(c), q.chest.r @ rz(-0.137 + 0.14 * lift - 0.12 * stride) @ rx(pitch) @ ry(0.082 * stride)
        )
        q.apply(q.g == "prop_r", hand)
    mask = q.g == "hand" + k
    q.apply(mask, v, hand, smooth(-0.023, 0.019, (q.p[mask] - c) @ unit(c - b)))


def panels(q):
    mask = q.g == "pelvis"
    p = q.p[mask]
    x, y, z = p.T
    q.apply(mask, q.hip, q.chest, smooth(0.99, 1.21, z))
    if not q.move:
        return
    # A common displacement field preserves the air between the three
    # layers. Do not project each layer separately onto the same knee.
    cloth = q.u[mask]
    leg = q.u[np.isin(q.g, ["thigh_r", "thigh_l", "calf_r", "calf_l", "foot_r", "foot_l"])]
    front = smooth(-0.018, -0.19, y)
    back = smooth(-0.035, 0.137, y)
    flare = smooth(1.035, 0.518, z)
    reach = max(0.173, min(0.306, -leg[:, 1].min() - 0.134))
    rear = max(0.014, leg[:, 1].max() - 0.113)
    cloth[:, 1] += flare * (back * rear - front * reach)
    cloth[:, 0] += flare * (0.027 * np.tanh(14 * x) + 0.014 * np.cos(2 * q.c + 4 * z))
    cloth[:, 2] += flare * (0.045 + 0.22 * reach * front + 0.23 * rear * back)
    q.u[mask] = cloth


def pose(p, n, g, role, clip, t):
    p = p.copy()
    n = n.copy()
    idx = g == "hand_r"
    grip, n[idx] = fit_glove(p[idx] - STAFF, n[idx])
    p[idx] = grip + STAFF
    q = Character(p, n, g, "Spear", "idle" if clip == "attack" else clip, t)
    q.speed = 5.8 * seconds[role][clip]
    bow = q.pulse(0.177, 0.471, 0.595, 0.889) if clip == "attack" else 0
    lift = q.pulse(0.015, 0.345, 0.677, 0.998) if clip == "attack" else 0
    pivot = V([0.0, -0.028, 1.526])
    if clip == "attack":
        q.chest = Bone(q.root, q.root + V((0, -0.014, -0.012)) * bow, rx(0.213 * bow))
        q.head = Bone(pivot, q.chest(pivot), rx(0.356 * bow))
    elif not q.move and not q.death:
        q.head = Bone(pivot, q.head(pivot), q.head.r @ rz(0.151 * sin(q.c)))
    q.apply(slice(None), q.chest)
    q.apply(g == "head", q.head)
    mask = g == "beads"
    q.apply(mask, q.head)
    root = 1.823 + 0.105 * (p[mask, 1] + 0.088)
    vertical = V((0, 0, 1))
    drift = (0.012 + 0.06 * q.move) * sin(2 * q.c) * (1 - q.fall)
    q.u[mask] += (
        (root - p[mask, 2])[:, None] * (q.head.r[:, 2] - vertical + V((0, drift, 0))) * (1 - q.fall)
    )
    mask = g == "spine_02"
    q.apply(mask, q.hip, q.chest, smooth(1.075, 1.223, p[mask, 2]))
    for s, k in [(-1, "_r"), (1, "_l")]:
        q.leg(s, k, limbs(s, True)[1])
        sleeve(q, s, k, bow, lift)
    panels(q)
    if q.death:
        q.u[:, 2] = np.maximum(q.u[:, 2], 0.002)
    return q.u, unit(q.v)

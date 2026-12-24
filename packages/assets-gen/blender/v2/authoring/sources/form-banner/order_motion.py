"""Weighted standard, measured counter-swing and a double signal to the stretcher line."""

from math import atan2, cos, pi, sin, tau

import numpy as np
from halberd_motion import at_rest, unbind
from motion import Character
from motion_math import Bone, V, chain, limbs, mix, rx, ry, rz, smooth, unit

PACE = 2.10
seconds = {"Order": {"idle": 3.2, "walk": 18 / 30, "run": 16 / 30, "attack": 48 / 30, "death": 46 / 30}}
GRIP = V([-0.347, -0.3452, 1.1538])
FLY = unit(V([-0.794, 0.608, 0]))
FACE = np.cross(FLY, V([0, 0, 1]))
EMPTY = V([0.327, -0.077, 0.821])


def arm(q, s, shoulder, elbow, wrist, hand, trace):
    label = "_r" if s < 0 else "_l"
    (_a, b, c), _ = limbs(s, True)
    q.apply(q.g == "upperarm" + label, elbow)
    q.apply(q.g == "lowerarm" + label, wrist)
    q.apply(q.g == "hand" + label, hand)
    if trace is not None:
        trace[label].append([shoulder, elbow(b), hand(c), hand(GRIP if s < 0 else EMPTY)])
    # Push the mantle outward over the seam as the arm raises, fading to zero at neck.
    cloak = (q.g == "spine_03") & (q.p[:, 0] * s > 0.19) & (q.p[:, 2] > 1.214)
    p = q.p[cloak]
    w = smooth(0.194, 0.298, s * p[:, 0]) * smooth(1.475, 1.31, p[:, 2])
    q.u[cloak] += w[:, None] * 0.83 * (elbow(p) - q.chest(p))


def signal(q, lift, trace):
    (a, b, c), _ = limbs(1, True)
    swing = -0.43 * sin(q.c - 0.21 * tau) if q.move else 0
    bend = q.pulse(0.416, 0.536, 0.559, 0.69) if lift else 0
    # Reach out from the shoulder, beckon with the whole forearm; no unsupported wrist snap.
    high = (
        q.chest.r
        @ ry(-0.097 - 0.16 * lift - 0.69 * q.fall)
        @ rx(0.119 + swing - 0.84 * lift + 0.084 * q.fall)
    )
    low = (
        q.chest.r
        @ ry(-0.045 - 0.62 * q.fall)
        @ rx(-0.185 + swing - 1.88 * lift - 0.337 * bend - (0.34 if q.move else 0))
    )
    palm = low @ rx(0.104 - 0.235 * lift) @ rz(-0.829 * lift)
    shoulder = q.chest(a)
    elbow = shoulder + high @ (b - a)
    wrist = elbow + low @ (c - b)
    arm(q, 1, shoulder, Bone(a, shoulder, high), Bone(b, elbow, low), Bone(c, wrist, palm), trace)


def wave(q, staff):
    # Keep both sides, gold braid and every appliqué on one analytic wave.
    cloth = (q.g == "prop_r") & (q.p[:, 2] > 1.593)
    p = q.p[cloth]
    u = (p - GRIP) @ FLY
    v = 2.277 - p[:, 2]
    x = np.clip((u - 0.035) / 0.61, 0, 1)
    y = np.clip(v / 0.6, 0, 1)
    phase = 9 * u + 5 * v - q.c * (1 if q.move else 3)
    amp = (1 - q.fall) * (0.089 if q.move else 0.062)
    shifted = p + (amp * x * y * np.sin(phase))[:, None] * FACE
    q.u[cloth] = staff(shifted)
    du = amp * y * (x * 9 * np.cos(phase) + np.sin(phase) / 0.61)
    dv = amp * x * (y * 5 * np.cos(phase) + np.sin(phase) / 0.60)
    grad = du[:, None] * FLY - dv[:, None] * V([0, 0, 1])
    q.v[cloth] = (q.n[cloth] - (q.n[cloth] @ FACE)[:, None] * grad) @ staff.r.T


def bear(q, lift, trace):
    (a, b, c), _ = limbs(-1, True)
    point = GRIP + V([0, -0.036, 0.002])
    frame = rx(0)
    guide = V([-0.29, 0.76, -0.79])
    twist = -0.36 + 0.085 * lift
    if q.move:
        twist = -0.47 + 0.133 * cos(q.c + 0.785)
        point = q.chest(GRIP) + V([-0.065, 0.012 + 0.058 * sin(q.c - 0.44), 0.23 + 0.011 * cos(2 * q.c)])
        point[2] = max(point[2], 1.192)
        frame = ry(-0.045) @ rx(-0.188 + 0.043 * sin(q.c))
    elif q.death:
        drop = smooth(0.05, 0.795, q.t)
        frame = rx(0.5 * pi * drop) @ rz(atan2(0.608, 0.794) * drop)
        point = mix(point, V([-0.667, 0.761, 0.072]), q.fall)
        point[:2] += V([-0.196, 0.194]) * sin(pi * q.fall)
        twist -= 1.309 * q.fall + 0.359 * sin(pi * q.fall)
        point[2] = max(point[2], 1.154 * cos(0.5 * pi * drop) + 0.033 * drop)
        guide = mix(guide, V([-1.46, 0.34, 1.45]), q.fall)
    else:
        point += V([-0.047, -0.047, 0.202]) * lift
        frame = ry(-0.083 * lift) @ rx(-0.201 * lift)
    staff = Bone(GRIP, point, frame)
    q.apply(q.g == "prop_r", staff)
    wave(q, staff)
    shoulder = q.chest(a)
    hand = Bone(GRIP, point, frame @ rz(twist))
    upper, fore = chain((a, b, c), shoulder, hand(c), guide, q.chest.r)
    arm(q, -1, shoulder, upper, fore, hand, trace)


def pose(p, n, g, role, clip, t, trace=None):
    duty = clip == "attack"
    base, normal = unbind(p, n, g)
    # The satchel is a rigid tool, unlike the skirt.
    waist = g == "pelvis"
    base[waist] = p[waist]
    q = Character(base, normal, g, "Spear", "idle" if duty else clip, t)
    lift = q.pulse(0.06, 0.373, 0.621, 0.973) if duty else 0
    if q.move or q.death:
        q.speed = 2 * PACE * seconds[role][clip]
        q.apply(slice(None), q.chest)
        q.apply(g == "head", q.head)
        collar = g == "neck_01"
        q.apply(collar, q.chest, q.head, smooth(1.47, 1.55, p[collar, 2]))
        torso = g == "spine_03"
        q.apply(torso, q.hip, q.chest, smooth(1.071, 1.265, p[torso, 2]))
        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            legs[s] = q.leg(s, side, limbs(s, True)[1])
            foot = g == "foot" + side
            q.u[foot, 2] += max(0, -q.u[foot, 2].min())
        q.drape(legs)
        q.apply(waist, q.hip)
    else:
        q.u, q.v = at_rest(p, n, g, "Spear", t)
        neck = V([0, -0.028, 1.526])
        look = q.head.r @ rz(-0.236 * lift + 0.108 * sin(q.c)) @ rx(0.102 * lift)
        q.apply(g == "head", Bone(neck, q.chest(neck), look))
    signal(q, lift, trace)
    bear(q, lift, trace)
    q.u[:, 2] = np.maximum(0, q.u[:, 2])
    return q.u, unit(q.v)

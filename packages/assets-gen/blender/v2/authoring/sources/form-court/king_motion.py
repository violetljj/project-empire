"""Regent, 30Hz. Non-combat sovereign: attack is a proclamation, not a strike."""

from math import cos, sin

import numpy as np
from motion import Character
from motion_arms import STAFF, arm, rest_hand
from motion_math import Bone, V, chain, limbs, mix, rx, ry, rz, smooth, unit

seconds = {"Regent": {"idle": 4.0, "walk": 11 / 30, "run": 10 / 30, "attack": 48 / 30, "death": 49 / 30}}


def sceptre(q, order):
    if q.death:
        lower = smooth(0.06, 0.712, q.t)
        rot = rx(-1.576 * lower)
        point = mix(STAFF, V([-0.648, 0.18, 0.067]), lower)
        point[2] = max(point[2], 1.154 * cos(1.576 * lower) + 0.018)
        return Bone(STAFF, point, rz(0.52 * lower) @ rot)
    if q.move:
        wave = sin(q.c - 0.592)
        point = q.chest(STAFF) + V([-0.056, 0.078 + 0.1 * wave, 0.109 + 0.012 * sin(2 * q.c)])
        return Bone(STAFF, point, rz(0.065) @ rx((0.588 if q.run else 0.326) + 0.075 * wave) @ ry(-0.134))
    lift = q.pulse(0.36, 0.548, 0.612, 0.853) if not order else q.pulse(0.014, 0.393, 0.584, 0.887)
    pulse = (0.213 if order else 0.048) * lift
    point = STAFF + V([-0.051 * lift, -0.117 * lift if order else 0.016 * lift, pulse])
    return Bone(STAFF, point, rx((0.415 if order else 0.041) * lift) @ ry(-0.087 * lift))


def right(q, order):
    rod = sceptre(q, order)
    q.apply(q.g == "prop_r", rod)
    limb, _ = limbs(-1, True)
    shoulder, elbow, wrist = limb
    fixed = rod
    if q.death:
        # The palm opens outwards with the falling shoulder while the stave rolls away.
        free = rest_hand(q, -1, limb)
        drop = smooth(0.01, 0.435, q.t)
        fixed = Bone(wrist, mix(rod(wrist), free(wrist), drop), q.chest.r @ ry(0.3 * drop))
    pole = rx(-1.331 * q.fall) @ V([-0.188, 0.74, -0.741])
    upper, fore = chain(limb, q.chest(shoulder), fixed(wrist), pole, q.chest.r)
    q.apply(q.g == "upperarm_r", upper)
    q.apply(q.g == "lowerarm_r", fore)
    q.apply(q.g == "pauldron_r", Bone(shoulder, q.chest(shoulder), q.chest.r))
    ix = q.g == "hand_r"
    d = (q.p[ix] - wrist) @ unit(wrist - elbow)
    q.apply(ix, fore, fixed, smooth(-0.033, 0.02, d))


def garments(q, legs):
    # Base hem movement on the actual two leg poses; don't drive the full length
    # of the parted train from either thigh. Braid and emblems share its field.
    ix = q.g == "pelvis"
    p = q.p[ix]
    x, y, z = p.T
    q.apply(ix, legs[-1], legs[1], smooth(-0.09, 0.09, x))
    root = q.hip(p)
    edge = smooth(1.027, 0.594, z)
    shift = q.u[ix] - root
    diff = legs[1](p) - legs[-1](p)
    spread = np.abs(diff[:, 1])
    shift[:, 1] += (0.114 + 0.17 * np.exp(-((x / 0.082) ** 2))) * spread * np.tanh((y + 0.03) * 17)
    shift[:, 0] += 0.099 * spread * np.tanh(x * 10.0)
    if q.move:
        # Knee clearance must not rotate a 53cm panel as a rigid extension of the
        # thigh. Retain depth at the knee, but let the lower hem fall under gravity.
        fold = smooth(0.958, 0.691, z)
        drop = smooth(0.727, 0.525, z)
        front = smooth(0.015, -0.195, y)
        shift[:, 2] *= 0.29 + 0.12 * (1 - front)
        shift[:, 1] *= 1 - 0.18 * drop
        shift[:, 1] -= 0.055 * front * (1 - drop) * fold
        edge = smooth(0.99, 0.642, z)
    q.u[ix] = root + shift * edge[:, None]
    if q.move:
        # The knee takes the panel with it, not just its central wearer vertex.
        # Scan the actual moving trouser surface along the long axis of the leg.
        cloth = q.u[ix]
        for s, side in ((1, "_l"), (-1, "_r")):
            leg = q.u[np.isin(q.g, ["thigh" + side, "calf" + side])]
            samples = np.linspace(0.3, 1.0, 27)
            bounds = np.array([np.min(leg[:, 1] + np.abs(leg[:, 2] - h) * 1.34) for h in samples])
            stop = np.interp(cloth[:, 2], samples, bounds) - 0.042
            ease = smooth(-0.066, 0.01, x * s) * smooth(0.051, -0.099, y) * smooth(1.02, 0.894, z)
            delta = cloth[:, 1] - stop
            gap = 0.5 * (delta + np.sqrt(delta * delta + 0.0005))
            gap += 0.35 * gap * front
            cloth[:, 1] -= gap * ease
            cloth[:, 0] += s * ease * gap * 0.137
        q.u[ix] = cloth
    q.v[ix] = mix(q.n[ix] @ q.hip.r.T, q.v[ix], edge[:, None])
    ix = q.g == "train"
    p = q.p[ix]
    x, y, z = p.T
    q.apply(ix, q.hip, q.chest, smooth(0.94, 1.37, z))
    trail = smooth(1.34, 0.156, z)
    wind = np.sin(2 * q.c + 3 * z + 5 * x)
    if q.move:
        q.u[ix, 1] += trail * (0.213 + 0.043 * wind + 0.097 * q.run)
        q.u[ix, 2] += trail * (0.205 + 0.056 * wind + 0.096 * q.run)
        q.u[ix, 0] += 0.042 * trail * np.cos(q.c + 3 * z)
    elif not q.death:
        q.u[ix, 1] += trail * (0.038 + 0.012 * wind)
        q.u[ix, 0] += 0.016 * trail * np.cos(q.c + z * 2)


def pose(p, n, groups, role, clip, t):
    order = clip == "attack"
    # The standing costume is cut in a staggered stance. Restore the symmetric
    # gait reference for travel and collapse, retaining the stance for ceremonies.
    p = p.copy()
    for side, sign in [("_l", 1), ("_r", -1)]:
        ix = np.isin(groups, [stem + side for stem in ("calf", "thigh", "foot")])
        p[ix, 1] += 0.074 * sign * np.clip((0.93 - p[ix, 2]) / 0.77, 0, 1)
    q = Character(p, n, groups, "Spear", "idle" if order else clip, t)
    q.speed = 5.8 * seconds[role][clip]
    if order:
        mark = q.pulse(0.034, 0.352, 0.71, 0.974)
        q.chest = Bone(
            q.root, q.root + V([-0.023, -0.032, -0.015]) * mark, rz(0.208 * mark) @ rx(0.031 * mark)
        )
        pivot = V([0.0, -0.028, 1.526])
        q.head = Bone(pivot, q.chest(pivot), rx(-0.075 * mark) @ rz(-0.075 * mark))
    elif not q.move and not q.death:
        pivot = V([0.0, -0.028, 1.526])
        q.head = Bone(pivot, q.head(pivot), q.head.r @ rz(0.12 * sin(q.c)))
    q.apply(slice(None), q.chest)
    q.apply(groups == "head", q.head)
    ix = groups == "spine_02"
    q.apply(ix, q.hip, q.chest, smooth(1.079, 1.265, p[ix, 2]))
    legs = {}
    for s, k in [(-1, "_r"), (1, "_l")]:
        arms, lower = limbs(s, True)
        legs[s] = q.leg(s, k, lower)
        if s > 0:
            arm(q, s, k, arms)
    right(q, order)
    garments(q, legs)
    if not q.move and not q.death:
        for side, sign in [("_l", 1), ("_r", -1)]:
            ix = np.isin(groups, [stem + side for stem in ("calf", "thigh", "foot")])
            q.u[ix, 1] -= 0.074 * sign * np.clip((0.93 - p[ix, 2]) / 0.77, 0, 1)
    if q.death:
        # The heavy velvet spreads sideways on the ground, not beneath it.
        below = q.u[:, 2] < 0
        q.u[below, 0] += np.tanh(q.u[below, 0] * 7) * (-q.u[below, 2]) * 0.64
        q.u[below, 2] *= 0.042
    return q.u, unit(q.v)

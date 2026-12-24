"""Blade, axe, free hand and shield. All poses are absolute in Blender rest space.

The sweep uses separate paths for the wrist and weapon axis. An offset taken
from the authored grasp frames is never recomputed from the LOD geometry.
"""

from math import cos, sin

import numpy as np
from motion_math import Bone, V, align, chain, mix, rx, ry, rz, smooth, unit

# Each row: shoulder, elbow, wrist, edited palm socket, direction to business end.
POINTS = {
    (True, 1): V(
        [
            [0.19388, -0.02006, 1.42961],
            [0.27289, -0.00031, 1.18269],
            [0.41099, -0.21951, 1.11474],
            [0.38875, -0.31620, 1.11388],
            [0, 0, 1],
        ]
    ),
    (True, -1): V(
        [
            [-0.19388, -0.02006, 1.42961],
            [-0.27289, -0.00031, 1.18269],
            [-0.31674, -0.10263, 0.93908],
            [-0.29236, -0.19642, 0.95365],
            [-0.35537, -0.23691, -0.90421],
        ]
    ),
    (False, 1): V(
        [
            [0.19388, -0.02006, 1.42961],
            [0.25887, 0.00993, 1.17965],
            [0.31251, -0.05010, 0.92420],
            [0.302, -0.069, 0.853],
            [0, 0, 1],
        ]
    ),
    (False, -1): V(
        [
            [-0.19388, -0.02006, 1.42961],
            [-0.24962, 0.02493, 1.17967],
            [-0.29307, -0.09627, 0.94480],
            [-0.26207, -0.18079, 0.90068],
            [-0.47741, 0.51054, -0.71514],
        ]
    ),
}


def frame(axis, palm):
    z = unit(axis)
    x = unit(np.cross(palm, z))
    return np.array([x, np.cross(z, x), z]).T


def forward(plate):
    # The shared tailoring block uses a reverse grip. Change the hand pose
    # separately from the blade: the thumb, not the fifth digit, leads.
    limb = POINTS[plate, -1].copy()
    _, _, wrist, grip, reverse = limb
    axis = unit(V([-0.21, -0.91, 0.36] if plate else [-0.14, -0.95, 0.25]))
    carried = frame(axis, V([0.12, -0.56, -1.0]))
    offset = carried @ frame(-reverse, grip - wrist).T @ (grip - wrist)
    limb[3] = wrist + offset
    limb[4] = axis
    return limb


def through(keys, t):
    """Time-aware Hermite interpolation with low overshoot on reversals."""
    for i in range(len(keys) - 1):
        a, p = keys[i]
        b, q = keys[i + 1]
        if t <= b:
            u = (t - a) / (b - a)
            lo, prev = keys[max(i - 1, 0)]
            hi, nxt = keys[min(i + 2, len(keys) - 1)]
            left = 0.76 * (q - prev) / (b - lo) if i else 0
            right = 0.76 * (nxt - p) / (hi - a) if i + 2 < len(keys) else 0
            return mix(p, q, u * u * (3 - 2 * u)) + (b - a) * u * (1 - u) * ((1 - u) * left - u * right)
    return keys[-1][1]


def cut(q, limb):
    shoulder, _, wrist, grip, axis = limb
    # Wrist offset from the moving shoulder and weapon axis in world space.
    # First show the shield, then cut down past its inside edge. The shorter
    # hatchet takes a high chop with more follow-through and a late recovery.
    start = np.r_[wrist - shoulder, axis]
    if q.plate:
        arc = [
            (0.13, V([-0.198, -0.171, -0.392, -0.64, -0.73, 0.30])),
            (0.30, V([-0.258, -0.173, 0.107, -0.842, -0.042, 0.56])),
            (0.38, V([-0.224, -0.161, 0.219, -0.614, 0.040, 0.813])),
            (0.464, V([-0.148, -0.411, 0.232, -0.336, -0.671, 0.68])),
            (0.550, V([0.023, -0.508, 0.014, 0.202, -0.972, -0.123])),
            (0.645, V([0.097, -0.417, -0.226, 0.368, -0.764, -0.56])),
            (0.735, V([0.041, -0.367, -0.316, 0.203, -0.663, -0.747])),
            (0.849, V([-0.122, -0.304, -0.372, -0.564, -0.815, -0.23])),
        ]
    else:
        arc = [
            (0.135, V([-0.216, -0.194, -0.341, -0.78, -0.54, 0.31])),
            (0.249, V([-0.239, -0.193, 0.023, -0.788, -0.087, 0.601])),
            (0.359, V([-0.148, -0.071, 0.297, -0.362, 0.448, 0.801])),
            (0.426, V([-0.101, -0.264, 0.321, -0.263, -0.184, 0.94])),
            (0.531, V([0.031, -0.496, 0.097, 0.072, -0.992, 0.149])),
            (0.598, V([0.122, -0.459, -0.151, 0.293, -0.830, -0.519])),
            (0.705, V([0.094, -0.337, -0.352, 0.167, -0.381, -0.926])),
            (0.791, V([-0.178, -0.301, -0.347, -0.424, -0.434, -0.797])),
            (0.876, V([-0.217, -0.208, -0.354, -0.79, -0.566, -0.19])),
        ]
    k = through([(0, start), *arc, (1, start)], q.t)
    palm = grip - wrist
    # Lead with the blade, not the flat. Align the knuckles with the
    # tangent of the cut through the contact window. Use a separate
    # roll guide while chambering and recovering (speed approaches zero).
    guide = through(
        [
            (0, unit(palm)),
            (0.13, V([0.08, -0.73, -0.65])),
            (0.30, V([0.18, -0.96, -0.29])),
            (0.38, V([0.22, -0.98, -0.06])),
            (0.49, V([0.43, -0.5, -0.81])),
            (0.56, V([0.41, 0.06, -0.88])),
            (0.69, V([0.26, 0.74, -0.61])),
            (0.81, V([0.72, 0.19, -0.49])),
            (0.915, V([0.6, -0.63, -0.69])),
            (1, unit(palm)),
        ],
        q.t,
    )
    if 0.40 < q.t < 0.68:
        def station(t):
            row = through(arc, t)
            return row[:3] + (0.74 if q.plate else 0.35) * unit(row[3:])

        tangent = unit(station(q.t + 0.007) - station(q.t - 0.007))
        guide = mix(guide, tangent, smooth(0.40, 0.48, q.t) * smooth(0.68, 0.59, q.t))
    rotation = frame(k[3:], guide) @ frame(axis, palm).T
    return k[:3], rotation


def guard(q, limb):
    shoulder, _, wrist, _, _ = limb
    offset = wrist - shoulder
    if q.attack:
        forward = q.pulse(0.003, 0.204, 0.323, 0.52)
        cover = q.pulse(0.52, 0.757, 0.8, 0.982)
        # Clear the path for the sword before the cross-cut arrives.
        d = through(
            [
                (0, offset),
                (0.161, V([-0.038, -0.339, -0.146])),
                (0.248, V([-0.063, -0.493, -0.074])),
                (0.36, V([0.031, -0.437, -0.102])),
                (0.502, V([0.254, -0.334, -0.156])),
                (0.645, V([0.273, -0.304, -0.174])),
                (0.805, V([0.093, -0.35, -0.168])),
                (1, offset),
            ],
            q.t,
        )
        r = (
            rz(-0.14 * forward + 0.48 * q.hit - 0.08 * cover)
            @ rx(-0.094 * q.ready)
            @ ry(-0.11 * forward + 0.068 * q.hit)
        )
    else:
        wave = q.wave
        d = V(
            [
                0.161 + 0.019 * sin(wave),
                -0.319 + 0.046 * sin(wave - 0.41),
                -0.105 - 0.023 * cos(2 * wave - 0.20),
            ]
        )
        r = (
            rz(0.121 - 0.087 * sin(wave))
            @ rx(-0.065 - 0.073 * cos(wave - 0.48))
            @ ry(-0.036 - 0.048 * sin(wave))
        )
    return d, r


def swing(q, s, limb):
    shoulder, elbow, wrist, *_ = limb
    # A simple FK pendulum prevents elbow flipping at support transitions.
    swing = -s * sin(q.wave - 0.28)
    carrying = s < 0
    amp = 0.262 if carrying and q.plate else 0.364 if carrying else 0.536
    upper = Bone(
        shoulder,
        q.chest(shoulder),
        q.chest.r @ ry(-s * (0.139 if carrying and q.plate else 0.052)) @ rx(amp * swing + 0.082),
    )
    bend = (0.127 if carrying else 0.283) + (0.129 if q.run else 0)
    fore = Bone(elbow, upper(elbow), upper.r @ rx(-bend + 0.13 * sin(q.wave - 0.57) * (-s)))
    if s > 0:
        r = fore.r @ rx(0.12 * sin(q.wave - 0.65))
    elif q.plate:
        # Carry the sword forward rather than scraping its point.
        r = rz(-0.054 * sin(q.wave)) @ rx(0.11 + 0.185 * swing) @ ry(0.087)
    else:
        r = fore.r @ rx(0.066 * sin(q.wave - 0.61))
    return upper, fore, Bone(wrist, fore(wrist), r)


def arms(q, s):
    limb = forward(q.plate) if s < 0 else POINTS[q.plate, s]
    shoulder, elbow, wrist, *_ = limb
    start = q.chest(shoulder)
    if q.moving and (s < 0 or not q.plate):
        return swing(q, s, limb)
    # Match the measured elbow plane at rest, including a relaxed left hand.
    d = unit(wrist - shoulder)
    pole = unit((elbow - shoulder) - d * ((elbow - shoulder) @ d))
    if q.attack or q.moving:
        if s < 0:
            offset, rot = cut(q, limb)
            pole = mix(pole, V([-0.87, 0.59, -0.49]), q.ready)
            if q.plate:
                pole = mix(pole, V([-0.44, 0.16, 0.17]), q.pulse(0.351, 0.54, 0.653, 0.826))
        elif q.plate:
            offset, rot = guard(q, limb)
            pole = mix(pole, V([0.908, 0.448, -0.922]), q.ready if q.attack else 1)
        else:
            # The levy guards with his empty arm, then sweeps it back for balance.
            offset = through(
                [
                    (0, wrist - shoulder),
                    (0.231, V([0.031, -0.357, -0.137])),
                    (0.399, V([-0.051, -0.411, -0.119])),
                    (0.577, V([0.247, 0.049, -0.352])),
                    (0.688, V([0.271, 0.128, -0.321])),
                    (0.852, V([0.174, -0.016, -0.428])),
                    (1, wrist - shoulder),
                ],
                q.t,
            )
            rot = rx(-1.01 * q.wind + 0.51 * q.hit) @ ry(-0.322 * q.ready)
            pole = mix(pole, V([0.581, 0.592, -0.96]), q.wind)
    elif q.death:
        f = smooth(0.068, 0.61, q.t)
        if s == 1 and q.plate:
            offset = q.chest.r @ mix(
                wrist - shoulder, V([0.394, -0.139 + 0.24 * smooth(0.432, 0.793, q.t), -0.211]), f
            )
            offset[2] += 0.027 * q.pulse(0.56, 0.724, 0.769, 0.945)
            rot = q.chest.r @ rz(0.21 * f) @ rx(0.165 * f)
        else:
            offset = q.chest.r @ mix(
                wrist - shoulder,
                V(
                    [
                        s * 0.398,
                        -0.048 + (0.124 if q.plate or s > 0 else 0) * smooth(0.41, 0.815, q.t),
                        -0.23,
                    ]
                ),
                f,
            )
            rot = q.chest.r @ rz(-0.336 * f if q.plate else 0.0) @ ry(-s * 0.98 * f)
        if s < 0:
            # The released arm falls outboard. Do not leave the new
            # forward guard pointing into the air above a fallen unit.
            flat = frame(V([-0.84, -0.54, 0.04]), V([0.55, -0.84, -0.12]))
            rest = flat @ frame(limb[4], limb[3] - wrist).T
            u, _, vt = np.linalg.svd(mix(rot, rest, smooth(0.265, 0.743, q.t)))
            rot = u @ vt
        settle = smooth(0.427, 0.759, q.t)
        elbow_plane = V([0.23 * s, 0.21, -1.0]) if q.plate and s < 0 else V([0.27 * s, 0.49, -1.0])
        pole = q.chest.r @ mix(pole, elbow_plane, settle)
    else:
        breath = sin(q.a - 0.43) - sin(-0.43)
        offset = q.chest.r @ (wrist - shoulder) + V([s * 0.004 * breath, 0.009 * breath, 0.004 * breath])
        rot = q.chest.r @ rx(0.019 * breath)
        pole = q.chest.r @ pole
    if s < 0 and q.plate and not q.death:
        # Keep the pommel outside the flared hem at rest and on recovery.
        clear = 1 - q.pulse(0, 0.15, 0.818, 1) if q.attack else 1
        offset += V([-0.024, -0.003, 0.012]) * clear
    target = start + offset
    upper, fore = chain(limb[:3], start, target, pole, q.chest.r)
    if s < 0 and q.attack:
        # Stop the palm folding back over the cuff. Clamp after IK since
        # the elbow plane changes with the shoulder and the planted foot.
        knuckles = unit(rot @ (limb[3] - wrist))
        reach = unit(target - upper(elbow))
        bend = np.arccos(np.clip(knuckles @ reach, -1.0, 1.0))
        limit = 0.45 + 0.16 * q.pulse(0.40, 0.55, 0.653, 0.802)
        if bend > limit:
            side = unit(knuckles - (knuckles @ reach) * reach)
            rot = align(knuckles, cos(limit) * reach + sin(limit) * side) @ rot
    return upper, fore, Bone(wrist, target, rot)

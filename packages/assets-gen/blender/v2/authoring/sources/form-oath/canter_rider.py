"""Mounted knight FK and two-anchor constraints. The rider keeps both feet
in the stirrups, one gauntlet on the reins and the other on a balanced lance.
"""

from math import cos, sin

import numpy as np
from motion_math import Bone, V, Z, align, chain, mix, rx, ry, rz, smooth, unit

# Measured wrist and grip positions from the final V2 build (knight.py).
GRIP = V([-0.5027, -0.3174, 2.0119])
REIN = V([0.1459, -0.4044, 1.8749])
SHAFT = unit(V([0.037, 0.091, 1.0]))
SEAT = V([0.0, 0.0492, 1.6859])
NECK = V([0.0, 0.0429, 2.2456])
ARMS = {
    -1: V(
        [
            [-0.1939, 0.0349, 2.1526],
            [-0.3348, -0.0427, 1.9484],
            [-0.5263, -0.2216, 2.0038],
        ]
    ),
    1: V(
        [[0.1939, 0.0349, 2.1526], [0.2744, -0.0702, 1.9289], [0.2036, -0.323, 1.8758]]
    ),
}


def direction(a):
    # Flare the butt clear of the irons while passing the bent knee.
    tilt = a.pitch
    return (
        a.back.r
        @ rx(0.5 * a.lean)
        @ ry(0.188 * sin(tilt * 1.76) + 0.031 * a.set)
        @ rx(tilt)
    )


def lance(a, hand):
    g = hand(GRIP)
    # Keep the palm between the two brass stops in every take.
    # Rotation about the wood is allowed, sliding past a stop is not.
    swing = direction(a)
    weapon = Bone(GRIP, g, swing)
    a.apply(a.ispart("lance"), weapon)
    cloth = a.ispart("banner")
    # All cloth layers and both appliqués share the same transfer, with
    # an envelope that is exactly zero along the sewn edge.
    p = a.p[cloth]
    station = (p - GRIP) @ SHAFT
    base = GRIP + station[:, None] * SHAFT
    vec = p - base
    extent = np.clip(np.linalg.norm(vec, axis=1) * 2.23, 0.0, 1.12)
    trailing = vec @ swing.T
    breathe = a.wave * 2.0 - 5.5 * extent + 8.0 * station
    flutter = 0.018 * np.sin(breathe) + 0.013 * np.sin(a.wave - 9 * extent)
    # Steady wind draws out the fabric as velocity increases.
    trailing[:, 0] += (-0.13 * a.set - 0.049 * a.fast + flutter) * extent
    trailing[:, 1] += (0.058 * a.fast + flutter * 0.46) * extent
    trailing[:, 2] += (-0.25 * a.set + 0.024 * np.cos(breathe)) * extent
    a.u[cloth] = weapon(base) + trailing
    a.v[cloth] = a.n[cloth] @ swing.T
    a.lance = weapon


def arm(a, s, chest):
    right = s < 0
    start, joint, wrist = limb = ARMS[s]
    anchor = GRIP if right else REIN
    if right:
        # Right hand reaches forward, elbow low; the arm stays outside
        # the plates and saddle even at the catch after recoil.
        place = chest(anchor)
        place += a.back.r @ V(
            [
                -0.13 * a.set - 0.04 * a.hit - 0.044 * sin(a.pitch * 1.71),
                0.043 * a.wind - 0.04 * a.hit + 0.04 * a.set,
                -0.131 * a.set - 0.046 * a.hit,
            ]
        )
        # Roll the wrist around the shaft rather than swinging it through the fist.
        basis = align(Z, SHAFT)
        # Neutral thumb-up carry, with the shaft outside the vambrace.
        # Keep the couched grip near the elbow; reach comes from the torso.
        pronation = 0.65 + 0.36 * smooth(0.0, 1.43, a.pitch)
        rotation = direction(a) @ basis @ rz(-pronation) @ basis.T
    else:
        # The rein hand follows the neck independently of the torso.
        place = mix(chest(anchor), a.back(anchor), 0.34)
        place += a.back.r @ V(
            [
                0.011 * a.set,
                -0.043 * a.hit + 0.028 * a.rear,
                0.046 * a.rear + 0.014 * a.move * sin(a.c),
            ]
        )
        rotation = a.back.r @ rx(0.36 * a.lean)
    end = place + rotation @ (wrist - anchor)
    shoulder = chest(start)
    line = end - shoulder
    reach = min(0.518, float(np.linalg.norm(line)))
    end = shoulder + reach * unit(line)
    # Offset the bend pole from the bind elbow, avoiding a discontinuity
    # if an almost extended arm approaches the pole.
    pole = chest.r @ unit(joint - start) + a.back.r @ V(
        [0.28 * s * a.set, 0.12 * a.set, -0.08 * a.set]
    )
    upper, forearm = chain(limb, shoulder, end, pole, chest.r)
    hand = Bone(wrist, end, rotation)
    side = a.p[:, 0] * s > 0
    a.apply(a.ispart("upper", "elbow") & side, upper)
    a.apply(a.ispart("bracer") & side, forearm)
    fingers = a.ispart("gauntlet") & side
    skin = a.ispart("skin") & side
    arm_skin = skin & ((a.p[:, 0] < -0.374) if right else (a.p[:, 1] < -0.20))
    a.apply(fingers | arm_skin, hand)
    if right:
        lance(a, hand)
    else:
        a.reins = hand


def reins(a):
    # The bridle is a single mesh. The poll and bit belong to the head;
    # the ends of the split reins and the knot belong to the gauntlet.
    mask = a.ispart("bridle")
    x, y, _z = a.p[mask].T
    t = smooth(-1.242, -0.489, y)
    a.blend(mask, [a.muzzle, a.reins], [1 - t, t])
    slack = t * (1 - t) * 4.0
    a.u[mask, 2] += slack * (0.009 * sin(a.c) - 0.012 * a.hit + 0.024 * a.rear)
    a.u[mask, 0] += slack * np.tanh(x * 18.0) * (0.029 * a.set + 0.014 * a.rear)


def rider(a):
    c = a.c
    hip = a.back(SEAT)
    yaw = 0.023 * sin(c) - 0.067 * a.set + 0.108 * a.hit - 0.071 * a.wind
    roll = 0.022 * sin(c + 0.42) * a.move - 0.056 * a.set - 0.073 * a.fall
    # Preserve saddle contact. Pitch and bounce are absorbed by the hips,
    # allowing the helmet and lance to travel on a steadier track.
    sit = 0.013 * a.fast * (1 + cos(c + 0.9)) + 0.007 * a.move * (1 + sin(c * 2.0))
    hip = hip + Z * sit
    chest = Bone(SEAT, hip, a.back.r @ rz(yaw) @ rx(a.lean) @ ry(roll))
    head = Bone(
        NECK,
        chest(NECK),
        a.back.r
        @ rz(0.03 * sin(c) - 0.048 * a.set)
        @ rx(0.34 * a.lean + 0.293 * a.fall),
    )
    a.apply(a.ispart("chest", "skin"), chest)
    waist = a.ispart("belt", "skirt")
    k = smooth(1.689, 1.836, a.p[waist, 2])
    a.blend(waist, [a.back, chest], [1 - k, k])
    a.apply(a.ispart("helmet", "crest"), head)
    crest = a.ispart("crest")
    _x, y, z = a.p[crest].T
    drag = smooth(2.535, 2.809, z) + smooth(0.106, 0.529, y) * 0.64
    a.u[crest, 0] += drag * 0.027 * np.sin(a.wave - 4 * y)
    a.u[crest, 1] += drag * (0.045 * a.fast + 0.036 * a.hit)
    a.u[crest, 2] += drag * (0.013 * np.sin(a.wave - 4 * y) - 0.056 * a.fall)
    # Stirrups, feet, knees and saddle share the same support frame.
    for s in (1, -1):
        arm(a, s, chest)
    reins(a)

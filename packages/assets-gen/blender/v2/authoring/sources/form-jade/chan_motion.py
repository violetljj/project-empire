"""Open palm, measured staff lift and controlled release on the V2 bind."""

from math import sin, cos, tau, pi
import numpy as np

from motion import Character
from motion_math import Bone, V, limbs, mix, rx, ry, rz, smooth, unit
from motion_arms import STAFF
from monk_motion import train

PACE = 1.44
seconds = {"Friar": {"idle": 4, "walk": 20 / 30, "run": 18 / 30, "attack": 52 / 30, "death": 44 / 30}}


def sleeve(q, side, top, low, hand):
    # Forward kinematics keeps the shoulder, elbow and wrist exactly coincident.
    suffix = "_l" if side > 0 else "_r"
    (a, b, c), _ = limbs(side, True)
    shoulder = q.chest(a)
    elbow = shoulder + top @ (b - a)
    wrist = elbow + low @ (c - b)
    q.apply(q.g == "upperarm" + suffix, Bone(a, shoulder, top))
    q.apply(q.g == "lowerarm" + suffix, Bone(b, elbow, low))
    palm = Bone(c, wrist, hand)
    q.apply(q.g == "hand" + suffix, palm)
    return palm


def teaching(q, gesture):
    # The fingers of the left hand are brought up in a single unarmed mudra.
    swing = -0.48 * sin(q.c - 0.19 * tau) if q.move else 0
    high = swing - 0.094 - 0.809 * gesture
    fore = swing - 0.34 - 1.81 * gesture - (0.23 if q.move else 0)
    inside = -0.113 * gesture
    arm = q.chest.r @ ry(-0.065 - 0.316 * q.fall) @ rx(high)
    lower = q.chest.r @ rz(inside) @ ry(0.064 - 0.249 * q.fall) @ rx(fore)
    hand = lower @ rx(-0.403 * gesture) @ rz(-1.41 * gesture)
    sleeve(q, 1, arm, lower, hand)


def walking_stick(q, raise_staff):
    # Drive the pole from the hand, not the reverse: it never pulls the elbow
    # out of its arc even at full reach. The gilded heel clears the stride.
    wave = sin(q.c - 0.7)
    high = -0.011 - 0.316 * raise_staff - 0.23 * q.fall
    bend = -0.085 - 0.572 * raise_staff
    if q.move:
        high = 0.133 * wave - 0.20
        bend = -0.677 - 0.04 * cos(2 * q.c)
    top = q.chest.r @ ry(0.04 + 0.434 * q.fall) @ rx(high)
    low = q.chest.r @ rz(0.092 - 0.14 * q.fall) @ rx(bend + 0.66 * q.fall)
    orient = rz(-0.279 + 0.026 * wave) @ rx(
        -0.038 - 0.293 * raise_staff + (-0.236 + 0.049 * wave) * q.move
    )
    if q.death:
        orient = q.chest.r @ rz(-0.279) @ rx(-0.038 + 0.66 * q.fall)
    if not q.move and not q.death:
        # Settle the ferrule on its lowest rim when at rest. Solve the small
        # forearm adjustment around the elbow rather than sliding the grasp.
        (a, b, c), _ = limbs(-1, True)
        reach = low @ (c - b)
        centre = q.chest(a) + top @ (b - a) + orient @ (STAFF - c)
        ferrule = 1.148 * orient[2, 2] + 0.022 * abs(orient[2, 1]) + 0.002
        target = reach[2] + (ferrule - centre[2] - reach[2]) * (1 - raise_staff)
        phi = np.arctan2(reach[2], -reach[1]) - np.arcsin(target / np.linalg.norm(reach[1:]))
        low = rx(phi) @ low
    palm = sleeve(q, -1, top, low, orient)
    point = palm(STAFF)
    if q.death:
        # Let go as the shoulder drops; pitch the staff onto the path.
        drop = smooth(0.048, 0.757, q.t)
        point = mix(point, V([-0.762, -0.046, 0.064]), drop)
        orient = rz(-0.279 + 0.243 * drop) @ rx(mix(-0.038, pi / 2, drop))
        point[2] = max(point[2], 1.15 * orient[2, 2] + 0.011)
    staff = Bone(STAFF, point, orient)
    q.apply(q.g == "prop_r", staff)
    if q.death:
        q.u[q.g == "prop_r", 2] += max(0, 0.001 - q.u[q.g == "prop_r", 2].min())


def pose(p, n, g, role, clip, t):
    active = clip == "attack"
    q = Character(p, n, g, "Spear", "idle" if active else clip, t)
    if q.move:
        q.speed = 2 * PACE * seconds[role][clip]
    q.apply(slice(None), q.chest)
    q.apply(g == "head", q.head)
    neck = g == "neck_01"
    q.apply(neck, q.chest, q.head, smooth(1.47, 1.538, p[neck, 2]))
    for s, suffix in [(-1, "_r"), (1, "_l")]:
        q.leg(s, suffix, limbs(s, True)[1])
        shoe = g == "foot" + suffix
        q.u[shoe, 2] += max(0, -q.u[shoe, 2].min())
    robe = g == "skirt"
    if q.move:
        train(q)
        # The rice pattern continues across the hip and up the shoulder.
        w = smooth(0.92, 1.20, p[robe, 2])[:, None]
        q.u[robe] = mix(q.u[robe], q.chest(p[robe]), w)
        q.v[robe] = mix(q.v[robe], n[robe] @ q.chest.r.T, w)
    elif q.death:
        q.apply(robe, q.hip, q.chest, smooth(0.897, 1.212, p[robe, 2]))
    lift = gesture = 0
    if active:
        lift = q.pulse(0.038, 0.373, 0.574, 0.964)
        gesture = q.pulse(0.115, 0.472, 0.679, 0.983)
        nod = q.pulse(0.013, 0.223, 0.255, 0.583)
        pivot = V([0, -0.034, 1.525])
        q.apply(g == "head", Bone(pivot, q.chest(pivot), q.head.r @ rx(0.199 * nod - 0.084 * gesture)))
    elif not q.move and not q.death:
        gesture = 0.073 * (1 - cos(q.c))
    teaching(q, gesture)
    walking_stick(q, lift)
    if q.death:
        q.u[:, 2] = np.maximum(q.u[:, 2], 0.001)
    return q.u, unit(q.v)

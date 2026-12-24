"""Vow, benediction, measured travel. Author coordinates: metres, -Y forward."""

from math import cos, sin, tau

import numpy as np
from halberd_motion import at_rest, unbind
from motion import Character
from motion_arms import STAFF
from motion_math import Bone, V, limbs, mix, rx, ry, rz, smooth, unit

seconds = {"Friar": {"idle": 4.0, "walk": 20 / 30, "run": 18 / 30, "attack": 52 / 30, "death": 44 / 30}}
KNOT = V([0.36, -0.062, 0.875])
PACE = 1.44


def bless(q, lift):
    # Forward kinematics, no second grip or staff thrust. Pull the elbow away
    # from the moving cloth before exposing the palm and raising the rosary.
    (a, b, c), _ = limbs(1, True)
    side = sin(lift * 3.14)
    swing = -0.42 * sin(q.c - 0.22 * tau) if q.move else 0
    base = q.chest.r
    high = base @ ry(-0.03 - 0.23 * side + 0.065 * lift) @ rx(-0.77 * lift + swing + 0.116 * (1 - lift))
    fore = base @ ry(0.089 + 0.084 * lift) @ rx(-0.17 - 1.9 * lift + swing - (0.36 if q.move else 0))
    hand = base @ rx(0.023 - 2.96 * lift + swing - (0.36 if q.move else 0)) @ rz(-1.28 * lift) @ ry(0.089)
    shoulder = q.chest(a)
    elbow = shoulder + high @ (b - a)
    wrist = elbow + fore @ (c - b)
    palm = Bone(c, wrist, hand)
    q.apply(q.g == "upperarm_l", Bone(a, shoulder, high))
    q.apply(q.g == "lowerarm_l", Bone(b, elbow, fore))
    ix = q.g == "hand_l"
    q.apply(ix, palm)
    # The extended fingers open about the metacarpal crease.
    d = q.p[ix] - V([0.327, -0.077, 0.821])
    curve = -1.25 * lift * smooth(0.008, -0.046, d[:, 2])
    fold = np.zeros_like(d)
    fold[:, 0] = (np.cos(curve) - 1) * d[:, 0] + np.sin(curve) * d[:, 2]
    fold[:, 2] = -np.sin(curve) * d[:, 0] + (np.cos(curve) - 1) * d[:, 2]
    q.u[ix] += fold @ hand.T
    weight = rx(0.095 * sin(q.c * 2 - 0.6) + swing * 0.25) @ ry(-0.13 - 0.17 * lift)
    q.apply(q.g == "chaplet", Bone(KNOT, palm(KNOT), weight))
    # Slide the leading corner of the cape over the blessing arm.
    ix = (q.g == "spine_03") & (q.p[:, 2] > 1.22)
    p = q.p[ix]
    w = smooth(0.102, 0.258, p[:, 0]) * smooth(1.453, 1.235, p[:, 2])
    q.u[ix] += w[:, None] * V([0.061 * side, -0.146 * lift + 0.105 * swing, 0.073 * lift])


def sweep(q, stance, prayer):
    # Rigid grip + finial. Travel carries it a few cm above the road.
    (a, b, c), _ = limbs(-1, True)
    if q.move:
        point = q.chest(STAFF) + V([-0.045, 0.042 + 0.04 * sin(q.c - 0.5), 0.18 + 0.018 * cos(2 * q.c)])
        point[2] = max(point[2], 1.182)
        rot = ry(-0.059) @ rx(0.199 + 0.042 * sin(q.c))
    else:
        point = STAFF + V([-0.043 * prayer, -0.036 - 0.046 * prayer, 0.0006 + 0.281 * prayer])
        rot = ry(-0.089 * prayer) @ rx(0.1 * prayer)
    staff = Bone(STAFF, point, rot)
    q.apply(q.g == "prop_r", staff)
    q.apply(q.g == "hand_r", staff)
    from motion_math import chain

    upper, fore = chain((a, b, c), q.chest(a), staff(c), V([-0.28, 0.79, -0.76]), q.chest.r)
    q.apply(q.g == "upperarm_r", upper)
    q.apply(q.g == "lowerarm_r", fore)
    ix = (q.g == "spine_03") & (q.p[:, 2] > 1.22)
    p = q.p[ix]
    w = smooth(-0.11, -0.257, p[:, 0]) * smooth(1.44, 1.235, p[:, 2])
    q.u[ix] += w[:, None] * V([-0.053 * stance, -0.078 * prayer, 0.066 * prayer])


def train(q):
    # Gather each half on its own knee. Spread the centre fold only enough
    # to cover the two shins. Boot rotations must not turn the whole skirt.
    ix = q.g == "skirt"
    x, y, z = q.p[ix].T
    blend = smooth(-0.119, 0.119, x)
    along = smooth(1.042, 0.438, z)
    knee = smooth(0.78, 0.216, z)
    centres = []
    lifts = []
    for s, side in [(-1, "_r"), (1, "_l")]:
        shin = q.g == "calf" + side
        cap = q.g == "thigh" + side
        foot = q.g == "foot" + side
        # Track the actual moving leg rather than extrapolating the hip angle.
        u = (q.u[cap] - q.p[cap]).mean(0)
        v = (q.u[shin] - q.p[shin]).mean(0)
        a = (q.u[foot] - q.p[foot]).mean(0)
        centres.append(mix(u[1], mix(v[1], a[1], 0.40), knee))
        lifts.append(mix(u[2], a[2], knee))
    spread = abs(centres[0] - centres[1])
    mid = 1 - abs(2 * blend - 1)
    advance = mix(*centres, blend) * 0.76
    # A traveling fold wraps the front knee, not an inverted W between legs.
    advance += np.tanh((y + 0.02) * 16) * spread * (0.096 + 0.33 * mid)
    h = mix(*lifts, blend)
    p = q.hip(q.p[ix])
    p[:, 1] += along * advance
    p[:, 2] += along * (0.067 + h * 0.44 + 0.018 * np.sin(9 * x + q.c + z * 5))
    p[:, 0] += along * np.tanh(x * 19) * (0.008 + 0.04 * spread)
    q.u[ix] = p
    # Gather the hidden undergarment inside the moving outer fold; leave the
    # visible shoe and ankle on their original planted trajectory.
    inside = np.isin(q.g, ["thigh_l", "thigh_r", "calf_l", "calf_r"])
    under = q.p[inside]
    x0, _, z0 = under.T
    w = smooth(0.155, 0.277, z0)
    centre = q.hip(under)
    centre[:, 1] = (
        -0.022
        + 0.38 * (under[:, 1] + 0.022)
        + 0.69
        * smooth(1.042, 0.438, z0)
        * mix(
            *(np.interp(z0, z[np.argsort(z)], v[np.argsort(z)]) for v in centres), smooth(-0.119, 0.119, x0)
        )
    )
    centre[:, 0] *= 0.835
    q.u[inside] = mix(q.u[inside], centre, w[:, None])
    q.v[ix] = q.n[ix] @ q.hip.r.T


def pose(p, n, g, role, clip, t):
    active = clip == "attack"
    core = "idle" if active else clip
    base, normal = unbind(p, n, g)
    dd = g == "chaplet"
    # Restore the same forearm bind as the glove geometry.
    if dd.any():
        (a, b, c), _ = limbs(1, True)
        arm = rx(0.116)
        fore = ry(0.089) @ rx(-0.170)
        hand = rx(0.193) @ fore
        old = a + arm @ (b - a) + fore @ (c - b)
        base[dd] = c + (p[dd] - old) @ hand
        normal[dd] = n[dd] @ hand
    robe = g == "skirt"
    x, _, z = p[robe].T
    fall = np.clip((1.083 - z) / 0.903, 0, 1)
    base[robe, 1] = p[robe, 1] - 0.054 * fall**2 + 0.103 * fall * np.sin(np.arcsin(np.clip(x / 0.25, -1, 1)))
    q = Character(base, normal, g, "Spear", core, t)
    if q.death:
        q.u, q.v = q.produce()
        # The released rosary settles alongside the hand.
        delta = (q.u[g == "hand_l"] - base[g == "hand_l"]).mean(0)
        q.u[dd] = base[dd] + delta
        q.u[:, 2] = np.maximum(q.u[:, 2], 0.001)
        return q.u, q.v
    if q.move:
        q.speed = 2 * PACE * seconds[role][clip]
        q.u[:] = q.chest(base)
        q.v[:] = normal @ q.chest.r.T
        q.apply(g == "head", q.head)
        q.apply(g == "neck_01", q.chest, q.head, smooth(1.47, 1.552, p[g == "neck_01", 2]))
        q.apply(g == "pelvis", q.hip)
        for s, side in [(-1, "_r"), (1, "_l")]:
            q.leg(s, side, limbs(s, True)[1])
            shoe = g == "foot" + side
            q.u[shoe, 2] += max(0, -q.u[shoe, 2].min())
        train(q)
        bless(q, 0.0)
        sweep(q, 0.0, 0.0)
    else:
        q.u, q.v = at_rest(p, n, g, "Spear", t)
        high = q.pulse(0.05, 0.418, 0.644, 0.971) if active else q.pulse(0.09, 0.359, 0.492, 0.814)
        rise = high if active else 0.83 * high
        bless(q, rise)
        sweep(q, high, high if active else 0.061 * high)
        # Bow, then look forward under the hood.
        axis = rx(0.133 * high - 0.08 * rise**4)
        c = V([0, -0.034, 1.526])
        q.apply(g == "head", Bone(c, q.chest(c), q.head.r @ axis))
    return q.u, unit(q.v)

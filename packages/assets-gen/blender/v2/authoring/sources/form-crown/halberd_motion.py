"""Unbind the staggered C stance before procedural locomotion, maintain the pole grip."""

import numpy as np
from motion import Character, seconds
from motion_math import limbs, mix, rx, ry, rz, smooth, unit

from halberd_fit import offset

__all__ = ["pose", "seconds"]


def unbind(p, n, groups):
    """Undo rigid plate transforms, keeping the deliberately curled fingers."""
    p, n = p.copy(), n.copy()
    for sign, side in ((1, "_l"), (-1, "_r")):
        (shoulder, elbow, wrist), (_, _, ankle) = limbs(sign, True)
        leg = np.isin(groups, ["calf" + side, "foot" + side, "thigh" + side])
        p[leg, 1] -= offset(p[leg, 2], sign)

        def unwind(keys, old, new, rotation):
            ix = np.isin(groups, keys)
            p[ix] = old + (p[ix] - new) @ rotation
            n[ix] = n[ix] @ rotation

        if sign < 0:
            unwind(["foot_r"], ankle, ankle, rz(-0.215))
        arm = rx(0.116 if sign > 0 else -0.146)
        fore = ry(0.089) @ rx(-0.170) if sign > 0 else np.eye(3)
        hand = rx(0.193) @ fore if sign > 0 else fore
        joint = shoulder + arm @ (elbow - shoulder)
        palm = joint + fore @ (wrist - elbow)
        unwind(["upperarm" + side, "pauldron" + side], shoulder, shoulder, arm)
        unwind(["lowerarm" + side], elbow, joint, fore)
        unwind(["hand" + side, "prop" + side], wrist, palm, hand)
    # Re-centre the hem between swinging legs.
    i = np.isin(groups, ["pelvis", "skirt", "belt"])
    p[i, 1] += 0.03 * np.clip((1.022 - p[i, 2]) / 0.268, 0, 1) * np.tanh(14 * p[i, 0])
    return p, n


def at_rest(p, n, g, role, t):
    """The two planted shoes and the grounded staff are stationary on watch."""
    q = Character(p, n, g, role, "idle", t)
    q.apply(slice(None), q.chest)
    q.apply(g == "head", q.head)
    collar = g == "neck_01"
    q.apply(collar, q.chest, q.head, smooth(1.47, 1.548, p[collar, 2]))
    planted = np.isin(g, ["foot_r", "foot_l", "calf_l", "calf_r", "prop_r", "hand_r"])
    q.u[planted] = p[planted]
    q.v[planted] = n[planted]
    legs = np.isin(g, ["thigh_l", "thigh_r", "pelvis", "belt", "skirt"])
    q.u[legs] = mix(p[legs], q.hip(p[legs]), smooth(0.53, 0.95, p[legs, 2, None]))
    arm = g == "lowerarm_r"
    q.u[arm] = mix(p[arm], q.chest(p[arm]), smooth(-0.25, -0.045, p[arm, 1, None]))
    return q.u, unit(q.v)


def load(stage):
    with np.load(stage / "Hand.npz") as data:
        grip.update({key: data[key] for key in data.files})


grip = {}


def pose(p, n, g, role, clip, t):
    if clip == "idle":
        return at_rest(p, n, g, role, t)
    base, normal = unbind(p, n, g)
    q = Character(base, normal, g, role, clip, t)
    xyz, axis = q.produce()
    if clip == "attack":
        from halberd_cut import apply_arms

        xyz, axis = apply_arms(q, grip)
    # Roll the longer pointed sabatons against the same ground plane.
    for side in ("_l", "_r"):
        ix = g == "foot" + side
        delta = max(0, -xyz[ix, 2].min())
        xyz[ix, 2] += delta
        calf = g == "calf" + side
        xyz[calf, 2] += delta * np.clip((0.38 - base[calf, 2]) / 0.26, 0, 1)
    return xyz, axis

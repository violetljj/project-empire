"""Field spear: bring the point down, catch it in the left palm, then thrust.

Both polearms use a closed-palm capture from their own male source. The saddle,
archers and ceremonial variants do not instantiate this shot.
"""

from importlib.util import module_from_spec, spec_from_file_location
from math import pi, sin
from pathlib import Path

import numpy as np
from motion import Character, seconds
from motion_arms import STAFF, rest_hand, spear
from motion_math import Bone, V, chain, limbs, mix, rx, rz, smooth, unit


def capture():
    # Reuse the male glove fitter, without changing the shared module search path.
    path = Path(__file__).parent.parent / "form-crown" / "halberd_grip.py"
    spec = spec_from_file_location("polearm_grip", path)
    fitter = module_from_spec(spec)
    spec.loader.exec_module(fitter)
    return fitter


def fitted(stage):
    capture().fitted(stage)


class Thrust:
    seconds = seconds

    def __init__(self, stage):
        capture().bind(stage)
        with np.load(stage / "Hand.npz") as grip:
            self.hand = dict(grip)

    def pose(self, p, n, groups, role, clip, t):
        q = Character(p, n, groups, role, clip, t)
        standard = q.produce()
        if q.move:
            march(q)
            return q.u, unit(q.v)
        if not q.attack:
            return standard
        ready = q.pulse(0.008, 0.305, 0.745, 0.984)
        strike = q.hit
        tilt = 0.085 + 1.14 * ready + 0.291 * strike
        yaw = 0.37 * ready - 0.207 * strike
        frame = rz(yaw) @ rx(tilt)
        moment = mix(q.chest(STAFF), V([-0.291, -0.044, 1.059]), ready)
        moment += V([0.047, -0.374, 0.003]) * strike
        moment[2] = max(moment[2], 1.1538 * np.cos(tilt) + 0.017)
        staff = Bone(STAFF, moment, frame @ rz(0.86 * ready))
        q.apply(q.g == "prop_r", staff)
        # Keep the original pennant flutter in the new staff frame.
        previous = spear(q)
        flag = q.g == "flag"
        q.u[flag] = staff((q.u[flag] - previous.d) @ previous.r)
        q.v[flag] = q.n[flag] @ staff.r.T
        reach = 0.435 - 0.144 * strike - 0.073 * q.pulse(0.56, 0.679, 0.746, 0.851)
        return two_hands(
            q,
            self.hand,
            self.hand["orientation"],
            moment,
            frame,
            yaw,
            tilt,
            ready,
            reach,
            front_roll=-1.62,
            front_ease=0.61,
            rear_roll=0.65,
            bend=(-0.87, 0.342, 0.41),
        )


def march(q):
    # Rotate the palm around the shaft, not the weapon around a locked wrist.
    staff = spear(q)
    hand = Bone(STAFF, staff(STAFF), staff.r @ rz(-0.40))
    arm = limbs(-1, True)[0]
    shoulder, elbow, wrist = arm
    bend = V([-0.96, 0.46, -0.16] if q.run else [-0.8, 0.27, -0.4])
    upper, fore = chain(arm, q.chest(shoulder), hand(wrist), bend, q.chest.r)
    q.apply(q.g == "upperarm_r", upper)
    q.apply(q.g == "lowerarm_r", fore)
    glove = q.g == "hand_r"
    depth = (q.p[glove] - wrist) @ unit(wrist - elbow)
    q.apply(glove, fore, hand, smooth(-0.031, 0.026, depth))
    u, _, v = np.linalg.svd(mix(q.chest.r, upper.r, 0.21))
    q.apply(q.g == "pauldron_r", Bone(shoulder, q.chest(shoulder), u @ v))


def two_hands(
    q,
    hand,
    orientation,
    moment,
    frame,
    yaw,
    tilt,
    ready,
    reach,
    *,
    front_roll=-1.834,
    front_ease=0.0,
    rear_roll=1.21,
    bend=(-0.87, 0.55, 0.26),
):
    engage = q.pulse(0.028, 0.31, 0.742, 0.964)
    curl = q.pulse(0.169, 0.317, 0.747, 0.878)

    for s, side in [(-1, "_r"), (1, "_l")]:
        arm, _ = limbs(s, True)
        shoulder, elbow, wrist = arm
        start = q.chest(shoulder)
        if s < 0:
            # Palm pronates during the catch; the rear wrist rests outside
            # the shaft and guides it, instead of folding over its axis.
            grip = Bone(STAFF, moment, frame @ rz(rear_roll * ready))
            end = grip(wrist)
            q.apply(q.g == "hand_r", grip)
        else:
            free = rest_hand(q, s, arm)
            anchor = moment + frame[:, 2] * reach
            twist = frame @ rz(front_roll)
            dest = anchor + twist @ hand["wrist"]
            end = mix(free(wrist), dest, engage) + V([0.052, -0.147, -0.04]) * sin(pi * engage)
            idx = q.g == "hand_l"
            # Interpolate the captured closed hand in its palm frame.

            initial = rz(engage * yaw) @ rx(engage * tilt) @ rz(front_roll * engage)
            left_basis, _, right_basis = np.linalg.svd(mix(free.r, initial @ orientation, engage))
            rotation = left_basis @ right_basis
            a = q.p[idx] - wrist
            b = (hand["xyz"] - hand["wrist"]) @ orientation

            q.u[idx] = end + mix(a, b, curl) @ rotation.T
            q.v[idx] = unit(mix(q.n[idx], hand["normals"] @ orientation, curl) @ rotation.T)
        pole = V([s * (0.24 + 0.58 * ready), 0.62 - 0.43 * ready, -0.85 + 0.14 * ready])
        if s < 0:
            pole = mix(pole, V(bend), ready)
        elif front_ease:
            pole += V([0.2, 0.84, -0.38]) * front_ease * ready
        upper, fore = chain(arm, start, end, pole, q.chest.r)
        q.apply(q.g == "upperarm" + side, upper)
        q.apply(q.g == "lowerarm" + side, fore)

        # Closed wool bends inside the elbow. A rigid, open sleeve otherwise
        # leaves a see-through hole in the outside of an acute bend.
        for segment, pivot, bone in [("upperarm", shoulder, upper), ("lowerarm", wrist, fore)]:
            m = q.g == segment + side
            local = q.p[m] - elbow
            along = unit(pivot - elbow)
            h = local @ along
            radial = local - h[:, None] * along
            shrink = 0.92 * smooth(0.009, -0.036, h)
            if segment == "upperarm":
                shrink += 0.57 * smooth(0.157, 0.25, h)
            else:
                shrink += 0.38 * smooth(0.244, 0.308, h)
            q.u[m] -= (shrink * ready)[:, None] * (radial @ bone.r.T)
        # Cuffs follow the wrist without shearing the phalanges.
        idx = q.g == "hand" + side
        distal = (q.p[idx] - wrist) @ unit(wrist - elbow)
        blend = smooth(0.028, -0.025, distal)[:, None]
        q.u[idx] = mix(q.u[idx], fore(q.p[idx]), blend)
        q.v[idx] = mix(q.v[idx], q.n[idx] @ fore.r.T, blend)
        left, _, right = np.linalg.svd(mix(q.chest.r, upper.r, 0.32))
        q.apply(q.g == "pauldron" + side, Bone(shoulder, start, left @ right))
    return q.u, unit(q.v)

"""The two kerchief tails rotate about the knot before coming to rest on the field."""

from math import sin

import numpy as np
from march import Step, seconds
from march_arms import POINTS, arms, forward, frame
from motion_math import Bone, rx, ry, rz, smooth, unit

__all__ = ["FieldHand", "pose", "seconds"]


class FieldHand(Step):
    def bones(self, s):
        upper, fore, hand = arms(self, s)
        a, b, c, d, e = forward(False) if s < 0 else POINTS[False, s]
        if s == 1 and (self.attack or self.death):
            # He guards with an empty hand. Roll the palm with the forearm,
            # rather than folding the wrist when the elbow sweeps back.
            hand = Bone(c, fore(c), fore.r)
        if s == -1:
            if self.death:
                # Settle the knife to the outside, not across the knuckles.
                # Follow the collapsing elbow plane, aiming the hook down.
                r = smooth(0.33, 0.81, self.t)
                palm = (1 - r) * (fore.r @ (d - c)) + r * (fore(c) - upper(b)) * 0.39
                fall = frame(
                    (fore.r @ e) * (1 - r) + r * np.array([0.13, -1.0, -0.53]), palm
                )
                hand = Bone(c, fore(c), fall @ frame(e, d - c).T)
            if self.moving or self.death:
                # Swing the entire arm from the shoulder, clearing the
                # flared coat hem on footfall and the sash at the initial hit.
                yaw = 0.061 if self.moving else 0.149 * self.pulse(0, 0.075, 0.13, 0.28)
                axis, pivot = ry(yaw), upper(a)
                upper, fore, hand = [
                    Bone(a, pivot + axis @ (bone(a) - pivot), axis @ bone.r)
                    for bone in (upper, fore, hand)
                ]
        return upper, fore, hand

    def arm(self, s, side):
        if (
            not self.death
            and not (self.attack and s > 0)
            and not (self.moving and s < 0)
        ):
            return super().arm(s, side)
        upper, fore, hand = self.bones(s)
        _, elbow, wrist, grip, _ = forward(False) if s < 0 else POINTS[False, s]
        sleeve = self.g["upperarm" + side]
        self.transform(
            sleeve,
            upper,
            fore,
            smooth(elbow[2] + 0.057, elbow[2] - 0.053, self.p[sleeve, 2]),
        )
        if s < 0:
            self.transform(self.g["prop_r"], hand)
        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        idx = skin[(s * x > 0.19) & (z < 1.28) & (z > 0.69)]
        along = grip - wrist if s < 0 else wrist - elbow
        distal = (self.p[idx] - wrist) @ unit(along)
        self.transform(idx, fore, hand, smooth(-0.034, 0.013, distal))


def pose(p, n, groups, role, clip, t):
    take = FieldHand(p, n, groups, role, clip, t)
    v, w = take.finish()
    tips = groups == "Head • tie"
    root = np.array([0.071, 0.045, 1.694])
    local = p[tips] - root
    weight = smooth(0.037, 0.125, np.linalg.norm(local, axis=1))[:, None]
    if take.death:
        lift = -0.81 * smooth(0.49, 0.78, t)
        wind = -0.75 * smooth(0.42, 0.77, t)
    elif take.moving:
        lift = 0.174 + 0.091 * sin(2 * take.wave - 0.2)
        wind = 0.107 * sin(take.wave - 0.4)
    else:
        lift = 0.19 * take.hit + 0.02 * sin(take.a)
        wind = -0.27 * take.hit + 0.083 * take.wind
    turn = rz(wind) @ rx(lift)
    v[tips] += weight * ((local @ turn.T - local) @ take.head.r.T)
    w[tips] = unit(w[tips] + weight * ((n[tips] @ turn.T - n[tips]) @ take.head.r.T))
    return v, w

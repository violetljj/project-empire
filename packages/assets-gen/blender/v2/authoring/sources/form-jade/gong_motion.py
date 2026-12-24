"""Yan's bow: jaw anchor with a brief withdrawal before the rear elbow swings out."""

from unittest.mock import patch

import heraldbow_motion as fitted
import motion
import motion_arms as arms
import numpy as np
from motion_math import X, Y, Z, smooth

seconds = {"Archer": motion.seconds["Archer"]}


class Grips:
    GRIP, DRAW, rest_hand = arms.GRIP, arms.DRAW, staticmethod(arms.rest_hand)

    @staticmethod
    def bow_arms(q, side, limb):
        hand, flex = arms.bow_arms(q, side, limb)
        # No standard on the shoulder: lean the sight line into the jaw.
        # Match string, two hands and shaft until the exact loose sample.
        lift = q.pulse(0.311, 0.478, 0.622, 0.744)
        shift = (X * 0.063 + Z * 0.026) * lift
        if side < 0:
            q.u[np.isin(q.g, ["string", "prop_l", "arrow"])] += shift
            # The string is free at 28/50. Pull off the jaw and feed the
            # palm back into the recovery arc by sample 31/50.
            shift -= X * 0.017 * q.pulse(0.54, 0.562, 0.57, 0.62)
            shift *= smooth(0.62, 0.558, q.t)
        hand.d += shift
        return hand, flex


class Swallow(fitted.Take):
    def windward(self):
        # No banner. The ribbon is animated after solving the head.
        pass

    def fitted(self, side, suffix, limb):
        if self.attack:
            with patch.object(fitted, "arms", Grips):
                super().fitted(side, suffix, limb)
        else:
            super().fitted(side, suffix, limb)


def pose(p, n, groups, role, clip, t, trace=None):
    actor = Swallow(p, n, groups, clip, t, trace)
    xyz, norm = actor.sample()
    if actor.death:
        # The body can settle against the ground, but the dropped horn stave
        # must retain its shape: support the entire bow on its lowest point.
        bow, nock, lift, draw = arms.bow(actor)
        arms.string_pose(actor, bow, nock, lift, draw)
        item = np.isin(groups, ["prop_l", "string", "arrow"])
        xyz[item, 2] += max(0.0, 0.002 - xyz[item, 2].min())
    mask = groups == "head"
    hair = p[mask]
    weight = smooth(1.677, 1.422, hair[:, 2]) * smooth(0.067, 0.132, hair[:, 1])
    phase = actor.c * (1 if actor.move else 3) - 3.2 * weight
    wave = weight[:, None] * (
        0.014 * np.sin(phase)[:, None] * X + 0.012 * np.sin(phase + 0.2)[:, None] * Y
    )
    xyz[mask] += wave @ actor.head.r.T * (1 - actor.fall)
    return xyz, norm

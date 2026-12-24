"""Set the broad wicker rim down in the dust. Resolve the lower contact at
the elbow, not by translating the prop or collapsing the shield into a plane."""

import numpy as np
import dun_motion
from motion_math import Bone, align, smooth, unit
from march_arms import POINTS
from march import seconds

__all__ = ["seconds", "pose"]


class Buckler(dun_motion.Dun):
    def arm(self, s, side):
        super().arm(s, side)
        if not self.death or s < 0:
            return
        shell = self.g["prop_l"]
        lift = 0.003 - self.u[shell, 2].min()
        if lift <= 0:
            return
        upper, fore, hand = dun_motion.arms(self, s)
        _, elbow, wrist, *_ = POINTS[True, s]
        joint = upper(elbow)
        reach = fore(wrist) - joint
        goal = reach.copy()
        goal[2] += lift
        goal[:2] *= np.sqrt((reach @ reach - goal[2] ** 2) / (reach[:2] @ reach[:2]))
        turn = align(unit(reach), unit(goal))
        fore = Bone(elbow, joint, turn @ fore.r)
        hand = Bone(wrist, fore(wrist), hand.r)
        self.transform(shell, hand)
        self.transform(self.g["forearm_l"], fore)
        skin = self.g["skin"]
        idx = skin[(self.p[skin, 0] > 0.19) & (self.p[skin, 2] < 1.28)]
        self.transform(
            idx, fore, hand, smooth(-0.034, 0.013, (self.p[idx] - wrist) @ unit(wrist - elbow))
        )


def pose(p, n, groups, role, clip, t):
    actor = Buckler(p, n, groups, role, clip, t)
    u, v = actor.finish()
    # Roll the extended felt toe on the ground without deforming the sole.
    for key in ("foot_l", "foot_r"):
        ix = actor.g[key]
        u[ix, 2] += max(0, 0.0002 - u[ix, 2].min())
    return u, v

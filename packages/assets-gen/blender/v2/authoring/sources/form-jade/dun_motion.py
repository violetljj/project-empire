"""Independent shield-hand strain relief and final landing for the ring sword."""

import numpy as np
from march import Step, seconds
from march_arms import POINTS, forward
from march_arms import arms as block
from motion_math import Bone, V, align, mix, smooth, unit

__all__ = ["arms", "pose", "seconds"]


def arms(step, side):
    upper, fore, hand = block(step, side)
    if side < 0 and not step.death:
        return upper, fore, hand
    arm = forward(True) if side < 0 else POINTS[True, 1]
    _, elbow, wrist, palm, _ = arm
    reach = unit(fore(wrist) - upper(elbow))
    direction = unit(hand.r @ (palm - wrist))
    angle = np.arccos(np.clip(direction @ reach, -1, 1))
    if angle < 0.52:
        return upper, fore, hand
    guide = unit(direction - (reach @ direction) * reach)
    settle = smooth(0.39, 0.72, step.t) if step.death else 0
    target = unit(reach + (0.568 + 0.149 * settle) * guide)
    if side < 0:
        target = unit(mix(target, V([-0.975, -0.21, -0.056]), settle))
    change = align(direction, target)
    r = change @ hand.r
    if settle:
        tilt = r @ arm[4]
        flat = unit(V([tilt[0], tilt[1], -0.082 if side < 0 else 0.0]))
        r = align(tilt, unit(mix(tilt, flat, smooth(0.48, 0.72, step.t)))) @ r
    if side > 0 and settle:
        # Seat the outer edge of the falling shield on the ground.
        lift = align(reach, reach + V([0.0, 0.0, 0.025 * settle]))
        fore = Bone(elbow, upper(elbow), lift @ fore.r)
    return upper, fore, Bone(wrist, fore(wrist), r)


class Dun(Step):
    def arm(self, s, side):
        super().arm(s, side)
        if s < 0 and not self.death:
            return
        arm = forward(True) if s < 0 else POINTS[True, s]
        _, elbow, wrist, grip, _ = arm
        _, fore, hand = arms(self, s)
        self.transform(self.g["forearm" + side], fore)
        self.transform(self.g["prop" + side], hand)
        skin = self.g["skin"]
        idx = skin[(s * self.p[skin, 0] > 0.19) & (self.p[skin, 2] < 1.28)]
        along = grip - wrist if s < 0 else wrist - elbow
        self.transform(idx, fore, hand, smooth(-0.034, 0.013, (self.p[idx] - wrist) @ unit(along)))


def pose(p, n, groups, role, clip, t):
    return Dun(p, n, groups, role, clip, t).finish()

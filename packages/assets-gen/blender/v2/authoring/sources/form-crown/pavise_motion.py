"""Short overhead mace strike with wrist and hand anchored on the same haft."""

import numpy as np
from march import Step
from march_arms import POINTS, arms
from motion_math import Bone, V, rx, ry, smooth, unit
from pavise_chain import arc, relax
from pavise_socket import AXIS, GRIP, WRIST


def swing(q):
    # A short percussion arc: lift with elbow out, load, drive the
    # upper arm forward, snap the forearm down and let the head rebound.
    return arc(
        q,
        GRIP,
        AXIS,
        [
            (0.12, V([-0.58, 0.11, -0.81, -0.16, -0.76, -0.62, -0.42, -0.63, 0.58])),
            (0.25, V([-0.89, 0.11, -0.43, 0.07, -0.96, 0.27, -0.21, 0.06, 0.97])),
            (0.38, V([-0.94, -0.30, 0.08, 0.06, -0.77, 0.65, -0.09, 0.54, 0.84])),
            (0.45, V([-0.63, -0.71, 0.32, 0.07, -0.89, 0.42, -0.06, 0.29, 0.94])),
            (0.50, V([-0.42, -0.87, 0.28, 0.10, -0.95, -0.29, -0.04, -0.58, 0.79])),
            (0.56, V([-0.37, -0.93, 0.10, 0.21, -0.56, -0.81, 0.04, -0.98, 0.13])),
            (0.64, V([-0.28, -0.87, -0.40, 0.23, -0.25, -0.94, 0.14, -0.95, -0.18])),
            (0.72, V([-0.36, -0.84, -0.44, 0.18, -0.37, -0.91, 0.09, -0.99, 0.14])),
            (0.83, V([-0.53, -0.37, -0.76, -0.03, -0.72, -0.71, -0.2, -0.78, 0.59])),
        ],
    )


class Tower(Step):
    def arm(self, s, side):
        if s > 0:
            super().arm(s, side)
            _, fore, hand = arms(self, s)
            wrist, grip = POINTS[True, s][2:4]
            hand = relax(fore, hand, s, grip)
            self.transform(self.g["prop_l"], hand)
            skin = self.g["skin"]
            x, _, z = self.p[skin].T
            idx = skin[(x > 0.19) & (z < 1.28) & (z > 0.845)]
            distal = (self.p[idx] - wrist) @ unit(grip - wrist)
            self.transform(idx, fore, hand, smooth(-0.035, 0.011, distal))
            return
        shoulder = POINTS[True, -1][0]
        upper, fore, hand = arms(self, s)
        if self.attack:
            upper, fore, hand = swing(self)
        else:
            if self.moving:
                hand = Bone(
                    WRIST, fore(WRIST), rx(0.16 * np.sin(self.wave - 0.26)) @ ry(-0.033)
                )
            if self.death:
                hand = Bone(WRIST, fore(WRIST), rx(0.6 * smooth(0.12, 0.48, self.t)))
            hand = relax(fore, hand, -1, GRIP)
        self.transform(self.g["upperarm_r"], upper)
        self.transform(self.g["forearm_r"], fore)
        a, _, b = np.linalg.svd(0.71 * self.chest.r + 0.29 * upper.r)
        self.transform(
            self.g["pauldron_r"], Bone(shoulder, self.chest(shoulder), a @ b)
        )
        prop = self.g["prop_r"]
        self.transform(prop, hand)

        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        idx = skin[(x < -0.19) & (z < 1.28) & (z > 0.765)]
        distal = (self.p[idx] - WRIST) @ unit(GRIP - WRIST)
        self.transform(idx, fore, hand, smooth(-0.035, 0.011, distal))
        if self.death:
            lift = max(0.002 - min(self.u[prop, 2].min(), self.u[idx, 2].min()), 0.0)
            self.u[prop, 2] += lift
            self.u[idx, 2] += lift
            sleeve = self.g["forearm_r"]
            self.u[sleeve, 2] += lift * smooth(1.18, 0.95, self.p[sleeve, 2])

"""Noncombatants. An inspector presents an ivory tablet. The doctor lifts a flask.
Do not play a sword attack when receiving the generic 'attack' event.
"""

from math import cos, sin

import numpy as np
from march import Step
from march_arms import POINTS, frame
from motion_math import Bone, V, align, chain, mix, rx, rz, smooth, unit

seconds = {
    k: {"idle": 3.2, "walk": 18 / 30, "run": 15 / 30, "attack": 44 / 30, "death": 46 / 30}
    for k in ["Order", "Official"]
}


class Reader(Step):
    # Double the world cadence (the client displays at half scale).
    # East Asian civil units retain their original, slightly shorter step.
    gait_speed = 4.08

    def core(self):
        show = self.attack
        self.attack = False
        super().core()
        self.present = self.pulse(0.039, 0.429, 0.599, 0.947) if show else 0.0
        self.distance = self.gait_speed * seconds["Order"][self.clip]
        neck = V([0.0, -0.032, 1.532])
        nod = 0.19 * self.present + 0.078 * (1 - self.death) * (1 - self.moving) * (1 + sin(self.a))
        self.head = Bone(neck, self.head(neck), self.head.r @ rx(nod) @ rz(0.067 * self.present))

    def grip(self, s):
        shoulder, elbow, wrist, palm, axis = POINTS[True, s].copy()
        tall = self.doctor and s < 0
        axis = -axis if s < 0 else axis
        inspect = self.present if ((self.doctor and s > 0) or (not self.doctor and s < 0)) else 0.0
        stride = 0.052 * sin(self.wave) * self.moving
        center = V([0.288 * s, -0.31 - stride * s, 1.175 + 0.039 * s + 0.025 * cos(self.a)])
        center += V([-0.112 * s, -0.053, 0.178]) * inspect
        if tall:
            center += V([-0.072, -0.046, -0.078])
        center = mix(center, V([s * 0.426, -0.204, 1.089]), self.fall)
        target = self.chest(center)
        up = self.chest.r @ unit(V([s * 0.053, -0.122 - 0.25 * inspect, 1.0]))
        if tall:
            up = mix(up, V([-0.045, -0.021, 0.999]), 0.70 * (1 - self.fall))
        roll = self.chest.r @ unit(V([-0.158 * s, -1.0, 0.077 + 0.128 * inspect]))
        r = frame(unit(up), roll) @ frame(axis, palm - wrist).T
        end = target - r @ (palm - wrist)
        start = self.chest(shoulder)
        pole = self.chest.r @ V([0.539 * s, 0.39, -1.0])
        upper, fore = chain((shoulder, elbow, wrist), start, end, pole, self.chest.r)
        # Limit extension at the raised wrist rather than levering an
        # upright tablet through a bent hand. Its heel turns with the palm.
        direction = unit(end - upper(elbow))
        hand = unit(r @ (palm - wrist))
        dot = hand @ direction
        if dot < cos(0.504):
            target = direction * cos(0.504) + unit(hand - dot * direction) * sin(0.504)
            r = align(hand, target) @ r
        return upper, fore, Bone(wrist, end, r)

    def arm(self, s, side):
        a, _b, c, d, _e = POINTS[True, s]
        upper, fore, h = self.grip(s)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        x, _, y = np.linalg.svd(0.71 * self.chest.r + 0.29 * upper.r)
        self.transform(self.g["pauldron" + side], Bone(a, self.chest(a), x @ y))
        self.transform(self.g["prop" + side], h)
        skin = self.g["skin"]
        mask = skin[(self.p[skin, 2] < 1.29) & (s * self.p[skin, 0] > 0.19)]
        self.transform(mask, fore, h, smooth(-0.041, 0.006, (self.p[mask] - c) @ unit(d - c)))
        if self.doctor and s < 0:
            idx = self.banner
            u = self.p[idx, 2]
            wave = 0.022 * np.sin(2 * self.a + 9 * u) + 0.021 * self.moving
            self.u[idx] += wave[:, None] * (h.r @ V([0.0, 1.0, 0.0]))
        if self.death:
            prop = self.g["prop" + side]
            up = max(0.0, 0.002 - self.u[prop, 2].min())
            self.u[prop, 2] += up
            self.u[mask, 2] += up
            idx = self.g["forearm" + side]
            self.u[idx, 2] += up * smooth(1.18, 0.98, self.p[idx, 2])


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip != "death":
        t = 0
    q = Reader.__new__(Reader)
    q.clip = clip
    q.doctor = role == "Order"
    q.__init__(p, n, groups, "Warden", clip, t)
    if "banner" not in q.g:
        q.g["banner"] = np.flatnonzero(np.char.startswith(groups, "Sword • swallowtail"))
    q.banner = q.g["banner"]
    return q.finish()

"""Ditchwright. Closed-chain mattock swing shared between the posed master and the field rig."""

from math import cos, sin

import numpy as np
from march import Step
from march import seconds as clock
from march_arms import POINTS, frame, through
from motion_math import Bone, V, Y, Z, chain, mix, rz, smooth, unit

seconds = {
    "Pioneer": {**clock["Warden"], "walk": 16 / 30, "run": 14 / 30, "attack": 48 / 30}
}
# Both axes leave the clenched hand at the index end, not the heel.
arms = {s: POINTS[True, s].copy() for s in (-1, 1)}
arms[-1][4] *= -1

# Centre between the palms, direction to the socket iron, half span.
REST = V([0.0, -0.385, 1.163, 0.87, -0.1, 0.48, 0.176])
KEYS = [
    (0.0, REST),
    (0.15, V([-0.064, -0.366, 1.201, 0.78, -0.11, 0.63, 0.182])),
    (0.33, V([-0.077, -0.392, 1.519, 0.41, 0.286, 0.9, 0.155])),
    (0.39, V([-0.056, -0.405, 1.557, 0.38, 0.353, 0.887, 0.137])),
    (0.48, V([-0.06, -0.457, 1.435, 0.792, 0.124, 0.60, 0.148])),
    (0.565, V([-0.041, -0.458, 1.202, 0.984, -0.033, 0.19, 0.129])),
    (0.646, V([0.002, -0.414, 1.055, 0.997, 0.035, -0.061, 0.128])),
    (0.73, V([0.025, -0.396, 1.061, 0.997, 0.038, -0.112, 0.13])),
    (0.846, V([0.026, -0.382, 1.096, 0.974, -0.032, 0.214, 0.145])),
    (1.0, REST),
]


def stations(q):
    k = through(KEYS, q.t) if q.attack else REST.copy()
    if q.moving:
        w = q.wave
        k[:3] += V([0.015 * sin(w), 0.022 * sin(w), -0.027 * cos(2 * w - 0.33)])
        k[3:6] += V([-0.045 * sin(w), 0.053 * sin(w), 0.074 * sin(w)])
    elif q.death:
        k = mix(k, V([-0.046, -0.314, 1.093, 0.898, -0.084, 0.435, 0.203]), q.fall)
    else:
        k[2] += 0.007 * sin(q.a) * (1 - q.attack)
    u = unit(k[3:6])
    guide = (
        through(
            [
                (0, -Y - 1.43 * Z),
                (0.39, -Y),
                (0.49, -0.7 * Y - 0.8 * Z),
                (0.56, -Z),
                (0.66, 0.42 * Y - 0.94 * Z),
                (0.8, -0.5 * Y - 0.77 * Z),
                (1, -Y - 1.43 * Z),
            ],
            q.t,
        )
        if q.attack
        else -Y - 1.43 * Z
    )
    return q.chest(k[:3]), q.chest.r @ frame(u, guide), k[-1]


def grasp(q, s):
    shoulder, elbow, wrist, palm, axis = arms[s]
    origin, T, span = stations(q)
    z = T[:, 2]
    target = origin + s * z * span
    a, b, c = q.chest(shoulder), q.chest(elbow), q.chest(wrist)
    L = np.linalg.norm(palm - wrist)
    # Approximate the forearm and palm by a rigid link to find the
    # elbow plane, then recover the wrist with a second exact solve.
    pole = q.chest.r @ V([s * 0.89, 0.69, -0.88])
    v = unit(c - b)
    up, _ = chain((a, b, c + L * v), a, target, pole, np.eye(3))
    fore = target - up(b)
    R = frame(z, fore) @ frame(axis, palm - wrist).T
    dest = target - R @ (palm - wrist)
    upper, lower = chain((shoulder, elbow, wrist), a, dest, pole, q.chest.r)
    return upper, lower, Bone(wrist, dest, R)


class Carrier(Step):
    def __init__(self, p, n, groups, clip, t):
        super().__init__(p, n, groups, "Warden", clip, t)
        if "rigid_pack" not in self.g:
            self.g["rigid_pack"] = np.flatnonzero(
                np.char.startswith(groups, "Chest | pack")
            )
        self.distance = 2 * 2.06 * seconds["Pioneer"][clip]

    def core(self):
        if self.attack:
            self.plate = False
        super().core()
        if self.attack:
            # Left boot plants under the leading fist; swing from the right hip.
            twist = rz(0.61 * self.wind - 1.306 * self.hit - 0.263 * self.ready)
            root = V([0.0, -0.006, 0.963])
            self.chest = Bone(root, self.chest(root), self.chest.r @ twist)
            neck = V([0.0, -0.032, 1.532])
            self.head = Bone(neck, self.chest(neck), self.head.r @ rz(-0.33 * self.hit))
            self.hip = Bone(root, self.hip(root), self.hip.r @ rz(-0.513 * self.hit))
        self.plate = True
        if self.death:
            # The rack lands before the back and lifts the torso off the ground.
            for bone in [self.hip, self.chest, self.head]:
                bone.d += Z * (0.171 * self.fall**3)

    def arm(self, s, side):
        shoulder, elbow, wrist, palm, _ = arms[s]
        upper, fore, hand = grasp(self, s)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        a, _, b = np.linalg.svd(0.63 * self.chest.r + 0.37 * upper.r)
        self.transform(
            self.g["pauldron" + side], Bone(shoulder, self.chest(shoulder), a @ b)
        )
        skin = self.g["skin"]
        idx = skin[(self.p[skin, 0] * s > 0.19) & (self.p[skin, 2] < 1.28)]
        self.transform(
            idx,
            fore,
            hand,
            smooth(-0.046, 0.006, (self.p[idx] - wrist) @ unit(palm - wrist)),
        )
        if s < 0:
            point, frame_, _ = stations(self)
            self.transform(
                self.g["prop_r"],
                Bone(REST[:3], point, frame_ @ frame(REST[3:6], -Y - 1.43 * Z).T),
            )

    def finish(self):
        super().finish()
        self.transform(self.g["rigid_pack"], self.chest)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    return Carrier(p, n, groups, clip, t).finish()

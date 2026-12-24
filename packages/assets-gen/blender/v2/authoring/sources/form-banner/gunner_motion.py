"""One loaded unit, shoulder presentation, recoil, priming pan and lock reset."""

import json
from math import pi, sin

import march
import numpy as np
from gunner_stations import GRIP, PIVOT, REST, ROLE
from motion_math import Bone, V, chain, mix, rx, ry, rz, smooth, unit

seconds = {ROLE: {"idle": 3.2, "walk": 18 / 30, "run": 15 / 30, "attack": 84 / 30, "death": 46 / 30}}


def setup(stage):
    Gunner.limbs = {k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()}
    with np.load(stage / "Gunner.npz") as mesh:
        groups = mesh["groups"]
        Gunner.lock = np.flatnonzero(groups == "Sword • serpentine")
    with np.load(stage / "Release.npz") as released:
        Gunner.digits = tuple(released[k] for k in ("idx", "delta", "norm"))


class Gunner(march.Step):
    def core(self):
        self.aim = self.recoil = self.dip = self.fire = self.reset = self.open = 0.0
        if not self.attack:
            super().core()
            if self.death:
                ground = min(
                    self.chest(self.p[self.g["torso"]])[:, 2].min(),
                    self.head(self.p[self.g["head"]])[:, 2].min(),
                )
                for bone in (self.chest, self.head, self.hip):
                    bone.d[2] += max(0, 0.003 - ground)
            return

        self.ready = self.pulse(0, 0.23, 0.806, 1)
        self.aim = self.pulse(0.047, 0.373, 0.588, 0.774)
        self.recoil = self.pulse(0.56, 0.604, 0.619, 0.715)
        self.dip = self.pulse(0.61, 0.758, 0.85, 1)
        self.fire = self.pulse(0.532, 0.56, 0.834, 0.897)
        self.reset = self.pulse(0.703, 0.818, 0.85, 0.927)
        self.open = self.pulse(0.658, 0.737, 0.918, 0.99)
        root = V([0.0, -0.006, 0.963])
        pos = root + V(
            [
                0.014 * self.ready,
                -0.027 * self.ready - 0.037 * self.aim + 0.038 * self.recoil,
                -0.039 * self.ready - 0.012 * self.aim - 0.041 * self.dip,
            ]
        )
        yaw = -0.49 * self.aim + 0.138 * self.dip
        lean = 0.115 * self.aim - 0.074 * self.recoil + 0.222 * self.dip
        self.hip = Bone(root, pos, rz(0.39 * yaw))
        self.chest = Bone(root, pos, ry(-0.057 * self.aim) @ rx(lean) @ rz(yaw))
        neck = V([0.0, -0.032, 1.532])
        self.head = Bone(
            neck,
            self.chest(neck),
            ry(-0.221 * self.aim)
            @ rx(0.101 * self.aim + 0.315 * self.dip - 0.044 * self.recoil)
            @ rz(-0.057 * self.aim + 0.146 * self.dip),
        )

    def carriage(self):
        a = self.aim
        r = self.chest.r @ REST
        p = self.chest(GRIP)
        if self.attack:
            p = mix(
                p,
                self.chest(V([0.0, 0.0, 1.395])) + V([-0.179, -0.366 - 0.029 * self.recoil, -0.019]),
                a,
            )
            p += V([0.085, -0.104, 0.015]) * self.dip + V([-0.01, -0.036, 0.0]) * sin(pi * a)
            r = (
                rz(0.81 * (1 - a) + 0.135 * self.dip)
                @ rx(0.109 * (1 - a) + 0.041 * self.dip - 0.106 * self.recoil)
                @ ry(0.166 * self.dip)
            )
        elif self.moving:
            r = r @ rx(0.026 * sin(self.a))
            p[2] += 0.017 + 0.014 * sin(self.a)
        elif not self.death:
            p[2] += 0.009 * sin(self.a)
        for start, elbow, wrist in self.limbs.values():
            line = p + r @ REST.T @ (wrist - GRIP) - self.chest(start)
            span = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow) - 0.012
            p -= unit(line) * max(0, np.linalg.norm(line) - span)
        self.gun = Bone(GRIP, p, r @ REST.T)
        # Under load, the butt compresses the padded shoulder; never shear the gun.
        if self.attack:
            pad = np.concatenate([self.g["torso"], self.g["neck"]])
            x, y, z = ((self.u[pad] - p) @ r).T
            patch = (
                smooth(0.132, 0.056, abs(x - 0.052))
                * smooth(0.145, 0.068, abs(z - 0.095))
                * smooth(0.071, 0.119, y)
            )
            self.u[pad] += self.ready * np.maximum(0.17 - y, 0)[:, None] * patch[:, None] * r[:, 1]
        self.transform(self.g["prop_r"], self.gun)
        # The shooter withdraws his right fist sideways before lifting it
        # to the flash-pan. Left arm alone holds the weapon during this beat.
        self.right = self.gun
        if self.attack:
            rot = r @ rx(0.73 * self.fire)
            pivot = GRIP + REST @ PIVOT
            self.transform(self.lock, Bone(pivot, p + r @ PIVOT, rot @ REST.T))
            grip = p + r @ V(
                [
                    -0.122 * self.open + 0.025 * self.reset**3,
                    0.018 * self.open - 0.093 * self.reset,
                    0.144 * self.reset,
                ]
            )
            self.right = Bone(GRIP, grip, r @ rx(-0.38 * self.reset) @ rz(-0.25 * self.open) @ REST.T)

    def arm(self, s, side):
        start, elbow, wrist = limb = self.limbs[side[1]]
        hand = self.gun if s > 0 else self.right
        shoulder = self.chest(start)
        end = hand(wrist)
        length = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow)
        reach = np.linalg.norm(end - shoulder)
        assert reach < length, (self.t, s, reach, length)
        pole = (
            self.chest.r @ V([-1.29 if s < 0 else 0.54, 0.036, -1.0])
            + V([0.44 if s < 0 else 0.30, 0.0, 0.223]) * self.aim
        )
        upper, fore = chain(limb, shoulder, end, pole, self.chest.r)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        u, _, v = np.linalg.svd(0.59 * self.chest.r + 0.41 * upper.r)
        self.transform(self.g["pauldron" + side], Bone(start, shoulder, u @ v))

    def finish(self):
        self.transform(slice(None), self.chest)
        self.transform(self.g["head"], self.head)
        skin = self.g["skin"]
        hi = self.p[skin, 2] > 1.464
        self.transform(skin[hi], self.head)
        self.transform(
            self.g["neck"], self.chest, self.head, smooth(1.45, 1.564, self.p[self.g["neck"], 2])
        )
        self.carriage()
        hands = skin[~hi]
        right = self.p[hands, 0] < -0.047
        self.transform(hands[right], self.right)
        self.transform(hands[~right], self.gun)
        if self.attack:
            curl = self.pulse(0.656, 0.708, 0.729, 0.795) + self.pulse(0.89, 0.924, 0.941, 0.98)
            idx, shift, norm = self.digits
            self.u[idx] += curl * shift @ self.right.r.T
            self.v[idx] += curl * norm @ self.right.r.T

        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            self.g.setdefault("knee" + side, np.empty(0, int))
            legs[s] = self.leg(s, side)
            self.arm(s, side)
        self.drape("pelvis", legs)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip != "death":
        t = 0
    a = Gunner(p, n, groups, "Warden", clip, t)
    a.distance = 3.84 * seconds[role][clip]
    return a.finish()

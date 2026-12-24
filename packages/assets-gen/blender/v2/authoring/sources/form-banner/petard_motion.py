"""The carrier braces with his off foot and drives from his rear heel. -Y is forward."""

from math import cos, sin

import march
import numpy as np
from motion_math import Bone, V, chain, rx, ry, rz, smooth, unit

seconds = {
    "Petard": {
        "idle": 3.2,
        "walk": 16 / 30,
        "run": 14 / 30,
        "attack": 40 / 30,
        "death": 46 / 30,
    }
}
CENTRE = V([0.0, -0.46, 1.182])


class Carrier(march.Step):
    def core(self):
        if not self.attack:
            super().core()
            if self.moving:
                # Centre the chest behind the burden rather than pitching ahead of it.
                w = self.wave
                root = V([0.0, -0.006, 0.963])
                bob = (0.022 if self.run else 0.015) * cos(2 * w - 0.49)
                pos = root + V(
                    [0.021 * cos(w - 0.21), 0.017 - 0.009 * sin(2 * w), -0.118 + bob]
                )
                self.hip = Bone(root, pos, self.hip.r)
                lean = (0.112 if self.run else 0.053) + 0.018 * sin(2 * w - 0.28)
                self.chest = Bone(
                    root,
                    pos,
                    ry(0.039 * cos(w)) @ rx(lean) @ rz(-0.083 * sin(w - 0.38)),
                )
                neck = V([0.0, -0.032, 1.532])
                self.head = Bone(
                    neck, self.chest(neck), ry(0.019 * cos(w)) @ rx(0.019 * sin(2 * w))
                )
            return

        self.ready = self.pulse(0.0, 0.26, 0.782, 1.0)
        self.wind = self.pulse(0.046, 0.305, 0.326, 0.505)
        self.hit = self.pulse(0.338, 0.552, 0.581, 0.76)
        drive = self.pulse(0.246, 0.539, 0.625, 0.925)
        catch = self.pulse(0.548, 0.633, 0.661, 0.828)
        root = V([0.0, -0.006, 0.963])
        pos = root + V(
            [
                -0.034 * self.wind + 0.029 * drive,
                0.047 * self.wind - 0.163 * drive + 0.032 * catch,
                -0.064 * self.ready - 0.036 * self.wind - 0.041 * drive - 0.036 * catch,
            ]
        )
        yaw = -0.149 * self.wind + 0.149 * drive
        lean = -0.08 * self.wind + 0.249 * drive + 0.094 * catch
        self.hip = Bone(root, pos, rz(yaw * 0.55))
        self.chest = Bone(root, pos, ry(0.046 * drive) @ rx(lean) @ rz(yaw))
        neck = V([0.0, -0.032, 1.532])
        self.head = Bone(
            neck,
            self.chest(neck),
            rx(0.136 * self.wind + 0.153 * catch) @ rz(0.19 * yaw),
        )

    def carry(self):
        x, y, z, pitch, roll, yaw = [0.0] * 6
        a = self.a
        if self.moving:
            w = self.wave
            x = -0.014 * cos(w - 0.36)
            y = 0.01 * cos(2 * w - 0.3)
            z = (0.103 if self.run else 0.033) - 0.016 * cos(2 * w - 0.93)
            pitch = -0.053 + 0.034 * sin(2 * w - 0.5)
            roll = 0.037 * cos(w - 0.61)
            yaw = 0.047 * sin(w - 0.58)
        elif self.attack:
            y = 0.016 * self.wind - 0.061 * self.hit
            z = -0.009 * self.wind + 0.108 * self.hit + 0.051 * self.ready
            pitch = 0.126 * self.hit - 0.056 * self.wind
            roll = -0.041 * self.wind
            yaw = 0.081 * self.wind - 0.116 * self.hit
        elif self.death:
            drop = smooth(0.16, 0.71, self.t)
            settle = self.pulse(0.64, 0.778, 0.79, 0.949)
            z = -0.018 * drop - 0.009 * settle
            pitch = 0.014 * drop
            roll = -0.034 * drop
        else:
            y = 0.005 * sin(a)
            z = 0.009 * sin(a - 0.29) + 0.009 * sin(0.29)
            roll = -0.013 * sin(a)
        self.cask = Bone(
            CENTRE,
            self.chest(CENTRE + V([x, y, z])),
            self.chest.r @ ry(roll) @ rx(pitch) @ rz(yaw),
        )
        self.transform(self.g["prop_r"], self.cask)
        # A fluttering crown of coals. Its root stays fixed to the lamp.
        i = self.ember
        q = self.p[i].copy()
        amp = smooth(1.455, 1.593, q[:, 2])
        amplitude = 1.0 - self.fall
        if self.moving:
            a *= 0.4
        q[:, 0] += amplitude * amp * (0.016 * sin(5 * a) + 0.006 * sin(10 * a))
        q[:, 2] += amplitude * amp * 0.016 * sin(5 * a)
        q[:, 1] += amp * (0.05 * self.moving + 0.06 * self.hit)
        self.u[i] = self.cask(q)

    def arm(self, s, side):
        start, elbow, wrist = limb = self.limbs[side[1]]
        end = self.cask(wrist)
        shoulder = self.chest(start)
        reach = np.linalg.norm(end - shoulder)
        span = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow)
        assert reach < span, (self.t, s, reach, span)
        pole = self.chest.r @ V([0.59 * s, 0.036, -1.0])
        upper, fore = chain(limb, shoulder, end, pole, self.chest.r)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        u, _, v = np.linalg.svd(0.66 * self.chest.r + 0.34 * upper.r)
        self.transform(self.g["pauldron" + side], Bone(start, shoulder, u @ v))

    def finish(self):
        self.transform(slice(None), self.chest)
        self.transform(self.g["head"], self.head)
        self.carry()
        skin = self.g["skin"]
        hi = self.p[skin, 2] > 1.464
        self.transform(skin[hi], self.head)
        self.transform(skin[~hi], self.cask)
        neck = self.g["neck"]
        self.transform(
            neck, self.chest, self.head, smooth(1.45, 1.564, self.p[neck, 2])
        )
        # Match the coat seam to the skirt and belt when hips counterrotate.
        torso = self.g["torso"]
        self.transform(
            torso, self.hip, self.chest, smooth(1.036, 1.267, self.p[torso, 2])
        )
        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            self.g.setdefault("knee" + side, np.empty(0, int))
            legs[s] = self.leg(s, side)
            self.arm(s, side)
        self.drape("pelvis", legs)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    a = Carrier(p, n, groups, "Warden", clip, t)
    a.distance = 4.48 * seconds[role][clip]
    return a.finish()

"""One carriage, wrist sockets and winding action. Z-up authoring metres."""

from math import sin, sqrt, tau

import march
import numpy as np
from arbalest_stations import CATCH, GRIP, REST, TIP, WIDTH, WINCH
from motion_math import Bone, V, chain, mix, rx, ry, rz, smooth, unit

seconds = {
    "Arbalest": {"idle": 3.2, "walk": 18 / 30, "run": 15 / 30, "attack": 72 / 30, "death": 46 / 30}
}


class Marksman(march.Step):
    def core(self):
        self.aim = self.kick = self.down = self.fire = self.windup = 0.0
        if not self.attack:
            super().core()
            if self.death:
                # Unlike the warden, this soldier lands on a rigid bolt case.
                # Seat the whole trunk on that contact before solving both legs;
                # never flatten just the fletching or lift the boots.
                lowest = self.chest(self.p[self.g["torso"]])[:, 2].min()
                lift = max(0.0, 0.003 - lowest)
                for bone in (self.chest, self.head, self.hip):
                    bone.d[2] += lift
            return
        t = self.t
        self.ready = self.pulse(0, 0.22, 0.78, 1)
        self.aim = self.pulse(0.056, 0.383, 0.582, 0.761)
        self.kick = self.pulse(0.536, 0.58, 0.587, 0.679)
        self.down = self.pulse(0.586, 0.744, 0.861, 1)
        self.fire = self.pulse(0.521, 0.555, 0.625, 0.89)
        self.windup = smooth(0.625, 0.89, t)
        root = V([0.0, -0.006, 0.963])
        pos = root + V(
            [
                0.013 * self.ready,
                -0.023 * self.ready - 0.041 * self.aim + 0.023 * self.kick,
                -0.034 * self.ready - 0.018 * self.aim - 0.043 * self.down,
            ]
        )
        yaw = -0.387 * self.aim + 0.136 * self.down
        lean = 0.108 * self.aim - 0.059 * self.kick + 0.196 * self.down
        self.hip = Bone(root, pos, rz(yaw * 0.4))
        self.chest = Bone(root, pos, ry(-0.056 * self.aim) @ rx(lean) @ rz(yaw))
        neck = V([0.0, -0.032, 1.532])
        self.head = Bone(
            neck,
            self.chest(neck),
            ry(-0.187 * self.aim)
            @ rx(0.068 * self.aim + 0.354 * self.down)
            @ rz(-0.095 * self.aim + 0.22 * self.down),
        )

    def carriage(self):
        a = self.aim
        # The head dips to the rear sight. The butt moves into the shoulder
        # pocket; the weapon never follows the elbow swap.
        r = self.chest.r @ REST
        p = self.chest(GRIP)
        if self.attack:
            p = mix(
                p,
                self.chest(V([0.0, 0.0, 1.395])) + V([-0.111, -0.287 + 0.051 * self.kick, -0.028]),
                a,
            )
            p += V([0.02, 0.027, 0.022]) * self.down
            r = (
                rz(0.81 * (1 - a) + 0.136 * self.down)
                @ rx(0.109 * (1 - a) + 0.357 * self.down - 0.039 * a - 0.093 * self.kick)
                @ ry(0.194 * self.down)
            )
        elif self.moving:
            r = r @ rx(0.047 * sin(self.a))
            p[2] += 0.025 * sin(self.a)
        elif not self.death:
            p[2] += 0.009 * sin(self.a)
        # Project the carriage, never the wrist: both handles keep a fixed
        # transform and both elbows retain the lengths of the fitted body.
        for limb in self.limbs.values():
            start, elbow, wrist = limb
            line = p + r @ REST.T @ (wrist - GRIP) - self.chest(start)
            span = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow) - 0.004
            p -= unit(line) * max(0, np.linalg.norm(line) - span)
        self.gun = Bone(GRIP, p, r @ REST.T)
        idx = self.g["prop_r"]
        self.transform(idx, self.gun)
        if not self.attack:
            return
        for key, selection in self.mechanism.items():
            q = (self.p[selection] - GRIP) @ REST
            normal = self.n[selection] @ REST
            x, y, z = q.T
            f = self.fire
            tip = TIP + 0.119 * f
            centre = CATCH + 0.468 * f
            span = sqrt(WIDTH**2 + (TIP - CATCH) ** 2 - (tip - centre) ** 2)
            if key == "string":
                u = np.clip(abs(x) / WIDTH, 0, 1)
                x *= span / WIDTH
                y -= 0.468 * f * (1 - u) + 0.119 * f * u
            elif key == "limb":
                u = np.clip(abs(x) / WIDTH, 0, 1)
                x += np.sign(x) * (span - WIDTH) * u**1.64
                y -= 0.119 * f * u**2.1
            elif key == "wheel":
                rot = rx(-tau * 2 * self.windup)
                q = (q - WINCH) @ rot.T + WINCH
                normal = normal @ rot.T
            elif key == "catch":
                y -= 0.468 * f
                z -= 0.022 * self.pulse(0.51, 0.534, 0.603, 0.64)
            elif key == "bolt":
                # The simulated projectile takes over outside the stirrup.
                launch = smooth(0.521, 0.558, self.t)
                vanish = smooth(0.556, 0.572, self.t)
                load = smooth(0.882, 0.981, self.t)
                q[:, 1] -= 0.468 * launch * (1 - load)
                q = mix(q, V([0.0, -0.238, 0.112]), vanish * (1 - load))
            self.u[selection] = p + q @ r.T
            self.v[selection] = normal @ r.T

    def arm(self, s, side):
        start, elbow, wrist = limb = self.limbs[side[1]]
        end = self.gun(wrist)
        shoulder = self.chest(start)
        length = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow)
        reach = np.linalg.norm(end - shoulder)
        assert reach < length, (self.t, s, reach, length)
        # A broader carrying elbow keeps the metacarpals in line with the forearm.
        pole = (
            self.chest.r @ V([-1.29 if s < 0 else 0.54, 0.036, -1.0])
            + V([0.44 if s < 0 else 0.30, 0, 0.223]) * self.aim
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
        self.carriage()
        self.transform(skin[~hi], self.gun)
        self.transform(
            self.g["neck"], self.chest, self.head, smooth(1.45, 1.564, self.p[self.g["neck"], 2])
        )
        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            legs[s] = self.leg(s, side)
            self.arm(s, side)
        self.drape("pelvis", legs)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip != "death":
        t = 0
    a = Marksman(p, n, groups, "Warden", clip, t)
    a.g.setdefault("knee_l", np.empty(0, int))
    a.g.setdefault("knee_r", np.empty(0, int))
    a.distance = 3.68 * seconds[role][clip]
    return a.finish()

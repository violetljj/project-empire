"""A skirmisher throws from a planted left boot. All lengths in atelier metres."""

from math import pi, sin

import numpy as np
from march import Step
from march_arms import POINTS, arms
from motion_math import Bone, I, V, chain, limbs, mix, rx, ry, rz, smooth, unit
from pavise_chain import arc, relax

from dart_socket import AXIS, GRIP

seconds = {
    "Skirmisher": {
        "idle": 3.2,
        "walk": 16 / 30,
        "run": 14 / 30,
        "attack": 50 / 30,
        "death": 46 / 30,
    }
}


def cast(q):
    # Upper and lower arm unit directions followed by the javelin axis.
    # External rotation as the elbow comes up; plant, drive the elbow
    # ahead, release with the hand still high, then let the arm unfold.
    return arc(
        q,
        GRIP,
        AXIS,
        [
            (0.10, V([-0.20, -0.35, -0.92, -0.79, -0.38, -0.54, -0.06, -0.88, 0.48])),
            (0.18, V([-0.45, -0.48, -0.74, -0.89, -0.27, 0.38, 0.035, -0.99, 0.15])),
            (0.26, V([-0.84, -0.14, -0.49, -0.38, -0.21, 0.92, 0.04, -0.98, 0.14])),
            (0.36, V([-0.79, 0.57, -0.06, 0.27, 0.21, 0.96, 0.09, -0.98, 0.18])),
            (0.43, V([-0.97, 0.20, 0.13, 0.22, 0.38, 0.89, 0.08, -0.97, 0.24])),
            (0.50, V([-0.84, -0.54, 0.23, 0.31, 0.32, 0.92, 0.06, -0.97, 0.24])),
            (0.56, V([-0.40, -0.91, 0.16, 0.12, -0.08, 0.98, 0, -0.989, 0.15])),
            (0.62, V([-0.24, -0.95, -0.20, 0.18, -0.85, 0.495, 0.10, -0.48, -0.88])),
            (0.66, V([-0.60, -0.75, -0.27, 0.28, -0.94, 0.18, 0.46, 0.11, -0.83])),
            (0.71, V([-0.98, 0.04, -0.19, 0.44, -0.59, 0.69, 0.55, 0.78, -0.23])),
            (0.75, V([-0.80, 0.58, 0.07, 0.56, 0.12, 0.79, -0.11, 0.80, 0.45])),
            # Re-grip 26 cm above the balance point, following the first
            # spare in chest space. The contact is pinned by the solver.
            (
                0.80,
                V(
                    [
                        -0.322240,
                        0.753670,
                        0.597561,
                        0.963554,
                        0.145723,
                        -0.139468,
                        0.203995,
                        0.129724,
                        0.970339,
                    ]
                ),
            ),
            (0.85, V([-0.66, 0.70, 0.26, 0.38, 0.91, -0.18, 0.05, 0.05, 0.98])),
            (0.89, V([-0.83, 0.49, -0.15, -0.33, 0.87, -0.31, -0.44, 0.18, 0.85])),
            (0.94, V([-0.62, 0.09, -0.79, -0.77, 0.10, -0.64, -0.42, -0.60, 0.66])),
            (0.97, V([-0.42, 0.03, -0.93, -0.43, -0.28, -0.858, -0.23, -0.66, 0.71])),
        ],
        launch=True,
    )


class Dart(Step):
    def core(self):
        if self.moving or self.death:
            return super().core()
        shift = V([0.009, 0.0, -0.014])
        if self.attack:
            self.ready = self.pulse(0, 0.2, 0.87, 1)
            w = self.wind = self.pulse(0.08, 0.28, 0.36, 0.54)
            h = self.hit = self.pulse(0.38, 0.57, 0.63, 0.84)
            hips = -0.16 * w + 0.25 * h
            yaw = -0.55 * w + 0.61 * h - 0.33 * self.pulse(0.64, 0.729, 0.755, 0.8041)
            lean = -0.046 * w + 0.25 * h
            tilt = -0.08 * w + 0.025 * h
            glance = 0
            shift += V(
                [
                    -0.036 * w + 0.048 * h,
                    0.041 * w - 0.15 * h,
                    -0.045 * self.ready - 0.044 * h,
                ]
            )
        else:
            breath = sin(self.a)
            shift += V([0.011 * breath, 0.006 * breath, 0.004 * sin(2 * self.a)])
            hips = 0.014 * breath
            yaw = -0.026 * breath
            lean = 0.009 * breath
            tilt = 0.009 * sin(2 * self.a)
            glance = 0.11 * sin(self.a) * self.pulse(0.03, 0.21, 0.74, 0.97)
        root = V([0, -0.006, 0.963])
        self.hip = Bone(root, root + shift, rz(hips))
        self.chest = Bone(root, root + shift, ry(tilt) @ rx(lean) @ rz(yaw))
        neck = V([0, -0.032, 1.532])
        self.head = Bone(
            neck, self.chest(neck), rx(0.3 * lean) @ rz(0.18 * yaw + glance)
        )

    def leg(self, s, side):
        if self.moving or self.death:
            return super().leg(s, side)
        limb = limbs(s, True)[1]
        hip, knee, ankle = limb
        step = self.pulse(0.12, 0.41, 0.77, 0.983) if self.attack and s > 0 else 0.0
        sole = rx(0.31 * self.hit if s < 0 else 0.0)
        pivot = V([0, -0.216, -ankle[2]])
        landing = (
            ankle
            + V([0.032 * step, -0.077 * s - 0.18 * step, 0.047 * sin(pi * step)])
            + pivot
            - sole @ pivot
        )
        upper, lower = chain(limb, self.hip(hip), landing, V([s * 0.06, -1.0, 0.14]), I)
        idx = self.g["thigh" + side]
        self.transform(
            idx,
            upper,
            lower,
            0.76 * smooth(knee[2] + 0.086, knee[2] - 0.067, self.p[idx, 2]),
        )
        self.transform(self.g["calf" + side], lower)
        self.transform(self.g["foot" + side], Bone(ankle, landing, sole))
        return upper

    def reach(self, s, limb):
        shoulder, elbow, wrist = limb[:3]
        start = self.chest(shoulder)
        d = unit(wrist - shoulder)
        pole = unit((elbow - shoulder) - d * ((elbow - shoulder) @ d))
        if s > 0:
            target = mix(
                self.chest(wrist),
                V(
                    [
                        0.32 + 0.09 * self.hit,
                        -0.30 - 0.12 * self.wind,
                        1.18 + 0.12 * self.wind,
                    ]
                ),
                self.ready,
            )
            rot = rz(0.29 * self.hit - 0.11 * self.wind) @ rx(-0.12 * self.wind)
        else:
            return cast(self)
        delta = target - start
        target = start + unit(delta) * min(0.521, np.linalg.norm(delta))
        pole = mix(pole, V([s * 0.87, 0.4, -0.69]), self.ready)
        upper, fore = chain(limb[:3], start, target, pole, self.chest.r)
        return upper, fore, Bone(wrist, target, rot)

    def arm(self, s, side):
        limb = POINTS[True, s]
        shoulder, _elbow, wrist, grip, _ = limb
        upper, fore, hand = self.reach(s, limb) if self.attack else arms(self, s)
        if s > 0:
            self.transform(self.g["back"], self.chest)
        else:
            grip = GRIP
            if self.moving:
                hand = Bone(wrist, fore(wrist), rx(0.11 * sin(self.wave)) @ ry(0.14))
            if self.death:
                hand = Bone(wrist, fore(wrist), rx(0.918 * smooth(0.16, 0.51, self.t)))
        if not (self.attack and s < 0):
            hand = relax(fore, hand, s, grip)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        a, _, b = np.linalg.svd(0.71 * self.chest.r + 0.29 * upper.r)
        self.transform(
            self.g["pauldron" + side], Bone(shoulder, self.chest(shoulder), a @ b)
        )
        prop = self.g["prop" + side]
        self.transform(prop, hand)
        if s < 0 and self.attack:
            if 0.56 < self.t < 0.80:
                self.u[prop] = hand(GRIP)
            elif 0.80 <= self.t < 0.93:
                self.u[prop] -= 0.26 * smooth(0.93, 0.80, self.t) * (hand.r @ AXIS)
        if self.death and s < 0:
            # As the grip opens, let the shaft settle on its lower ferrule.
            self.u[prop, 2] += max(0.005 - np.min(self.u[prop, 2]), 0)
        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        idx = skin[(s * x > 0.19) & (z < 1.28) & (z > 0.79)]
        distal = (self.p[idx] - wrist) @ unit(grip - wrist)
        self.transform(idx, fore, hand, smooth(-0.035, 0.011, distal))


def pose(p, n, groups, role, clip, t):
    q = Dart(p, n, groups, "Warden", clip, t)
    q.distance = 2 * 1.92 * seconds[role][clip]
    if "back" not in q.g:
        q.g["back"] = np.flatnonzero(
            np.char.startswith(groups, "Chest | reserve")
            | np.char.startswith(groups, "Chest | quiver")
        )
        q.g["knee_r"] = q.g["knee_l"] = np.array([], dtype=int)
    xyz, normal = q.finish()
    if q.death:
        # The rear sling bears the weight of the shoulders on landing.
        lift = max(0.002 - xyz[q.g["back"], 2].min(), 0.0)
        w = smooth(0.75, 1.27, p[:, 2])
        for part in ("skin", "back", "prop_l", "prop_r", "forearm_l", "forearm_r"):
            w[q.g[part]] = 1.0
        xyz[:, 2] += w * lift
    return xyz, normal

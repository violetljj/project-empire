"""Guard VAT production. All velocities and joint offsets are in fitted V2 coordinates."""

from math import cos, sin, tau

import numpy as np

import motion_arms
from motion_math import Bone, O, V, chain, limbs, mix, rx, ry, rz, smooth, unit

# All durations land on whole key intervals at 30 Hz. Match wasp-waist step
# lengths to 2.00 and 1.92 map units per second at 1:2 authoring scale.
seconds = {
    "Spear": {
        "idle": 3.0,
        "walk": 16 / 30,
        "run": 14 / 30,
        "attack": 40 / 30,
        "death": 44 / 30,
        "brace": 1.8,
    },
    "Archer": {"idle": 3.0, "walk": 16 / 30, "run": 14 / 30, "attack": 50 / 30, "death": 44 / 30},
}


class Character:
    def __init__(self, p, n, groups, role, clip, t):
        self.man = role == "Spear"
        self.p, self.n, self.g = p, n, groups
        self.u, self.v = p.copy(), n.copy()
        self.t = t
        self.c = t * tau
        self.run = clip == "run"
        self.move = clip in ("walk", "run")
        self.attack = clip == "attack"
        self.death = clip == "death"
        self.speed = (4.0 if self.man else 3.84) * seconds[role][clip]
        self.fall = smooth(0.19, 0.72, t) if self.death else 0.0
        self.turn = 0.0
        self.brace = clip == "brace"
        self.wind, self.hit, self.ready, self.stance = 0.0, 0.0, 0.0, 0.0
        if self.attack:
            self.wind = self.pulse(0.0, 0.355, 0.36, 0.57)
            self.hit = self.pulse(0.35, 0.56, 0.58, 0.795)
            self.ready = self.pulse(0.0, 0.405, 0.640, 1.0)
            self.stance = self.pulse(0.02, 0.35, 0.654, 0.974)
        if self.brace:
            self.wind = 0.19 + 0.052 * sin(self.c)
            self.stance = 0.274
        self.root = V([0.0, -0.028, 0.958 if self.man else 0.863])
        self.frame()

    def pulse(self, a, b, c, d):
        return smooth(a, b, self.t) * smooth(d, c, self.t)

    def frame(self):
        c = self.c
        delta = O.copy()
        lean, tilt, yaw = 0.0, 0.0, 0.0
        hips = 0.0
        if self.move:
            # A foot is centered in stance at cycle .20. Hip roll transfers
            # weight to this side. Counter-rotate the chest in the stride.
            wave = c - 0.2 * tau
            delta = V([0.026 * cos(wave), 0.008 * sin(2 * wave), -0.112 - 0.009 * cos(2 * wave)])
            lean = 0.22 if self.run else 0.124
            tilt = 0.035 * cos(wave)
            hips = 0.123 * sin(wave)
            yaw = -0.118 * sin(wave - 0.21)
        elif self.death:
            jerk = self.pulse(0.0, 0.117, 0.155, 0.36)
            land = self.pulse(0.676, 0.728, 0.729, 0.81)
            delta = V(
                [
                    -0.04 * self.fall,
                    0.28 * self.fall - 0.016 * jerk,
                    (0.157 - self.root[2]) * self.fall - 0.054 * jerk + 0.015 * land,
                ]
            )
            lean = -1.47 * self.fall - 0.241 * jerk + 0.062 * land
            tilt = -0.11 * self.fall
            yaw = 0.16 * jerk - 0.114 * self.fall
            hips = -0.13 * self.fall
        elif self.attack or self.brace:
            if self.man:
                delta = V(
                    [
                        -0.037 * self.wind - 0.032 * self.hit,
                        0.048 * self.wind - 0.145 * self.hit,
                        -0.091 * self.stance - 0.036 * self.hit,
                    ]
                )
                yaw = -0.49 * self.wind - 0.19 * self.hit
                lean = 0.098 * self.wind + 0.336 * self.hit
                tilt = -0.074 * self.wind - 0.066 * self.hit
                hips = -0.183 * self.stance
            else:
                lift = self.pulse(0.17, 0.462, 0.655, 0.936)
                delta = V([0.021 * self.wind, -0.038 * lift, -0.046 * self.stance])
                yaw = -1.04 * lift + 0.062 * self.pulse(0.553, 0.612, 0.66, 0.762)
                lean = -0.042 * lift + 0.042 * self.wind
                tilt = -0.053 * lift
                hips = -0.388 * lift
        else:
            delta = V([0.008 * sin(c), 0.004 * sin(c - 0.28), -0.003 + 0.0022 * sin(c - 0.46)])
            lean = 0.015 * cos(c + 0.21)
            yaw = 0.031 * sin(c)
            tilt = 0.014 * sin(c + 0.61)
        self.turn = yaw
        self.hip = Bone(self.root, self.root + delta, rz(hips) @ rx(-1.24 * self.fall))
        self.chest = Bone(self.root, self.root + delta, ry(tilt) @ rx(lean) @ rz(yaw))
        # Stabilize the line of sight, keeping the collar on the shoulders.
        neck = V([0.0, -0.028, 1.526 if self.man else 1.426])
        head = (
            ry(tilt * 0.37)
            @ rx(lean * (0.96 if self.death else 0.29))
            @ rz(yaw * (0.24 if self.man else 0.12))
        )
        self.head = Bone(neck, self.chest(neck), head)

    def apply(self, idx, a, b=None, weight=None):
        x = self.p[idx]
        y = self.n[idx]
        p, n = a(x), y @ a.r.T
        if b is not None:
            w = weight[:, None]
            p = mix(p, b(x), w)
            n = mix(n, y @ b.r.T, w)
        self.u[idx] = p
        self.v[idx] = n

    def gait(self, s):
        ph = (self.t + (0.5 if s < 0 else 0.0)) % 1.0
        stance = 0.325 if self.run else 0.354
        span = self.speed * stance
        if ph <= stance:
            # Incremental displacement cancels world movement in support.
            v = ph / stance
            pitch = 0.49 * smooth(0.59, 1, v) - 0.118 * smooth(0.22, 0, v)
            h = 0.0
            y = span * (v - 0.5)
            out = 0.0
        else:
            v = (ph - stance) / (1 - stance)
            swing = sin(v * tau / 2)
            pitch = 0.49 + 0.36 * sin(v * tau) - 0.608 * smooth(0.1, 0.84, v)
            y = span * (0.5 - smooth(0.0, 1.0, v)) + self.speed * (1.0 - stance) * v * (1 - v) * (1 - 2 * v)
            h = swing * swing * ((0.215 if self.run else 0.124) + 0.052 * cos(v * tau / 2))
            out = 0.018 * swing * swing
        return y, h, pitch, out

    def leg(self, s, side, limb):
        hip, knee, ankle = limb
        start = self.hip(hip)
        y = h = pitch = out = 0.0
        if self.move:
            y, h, pitch, out = self.gait(s)
        elif self.attack or self.brace:
            step = self.pulse(0.255, 0.45, 0.691, 0.951) if self.attack else 0.42
            if s > 0:
                y = (-0.266 if self.man else -0.155) * step
                h = 0.064 * sin(step * tau * 0.5) if self.attack else 0.0
                pitch = 0.12 * sin(step * tau) if self.attack else 0.0
            else:
                y = 0.092 * self.stance
                pitch = 0.41 * self.hit if self.man else 0.0
            out = 0.054 * self.stance
        elif self.death:
            y = -0.533 * self.fall
            out = (0.118 + s * 0.042) * self.fall
            pitch = -(1.30 + s * 0.102) * self.fall
        shoe = rx(pitch) @ rz(-0.12 * self.stance if s < 0 else 0.02 * self.stance)
        # Roll about toe/heel support, keeping the sole above the ground.
        toe = V([0.0, -0.199 if pitch > 0 else 0.047, -ankle[2]])
        roll = toe - shoe @ toe
        foot = ankle + V([out * s, y, h]) + roll
        knee_pole = V([0.071 * s, -1.0, 0.13])
        thigh, calf = chain(limb, start, foot, knee_pole, rx(-1.29 * self.fall))
        idx = self.g == "thigh" + side
        self.apply(idx, thigh, calf, 0.72 * smooth(knee[2] + 0.085, knee[2] - 0.07, self.p[idx, 2]))
        idx = self.g == "calf" + side
        self.apply(idx, calf)
        self.apply((self.g == "foot" + side) | (self.g == "ball" + side), Bone(ankle, foot, shoe))
        return thigh

    def drape(self, legs):
        idx = (self.g == "skirt") | (self.g == "pelvis") | (self.g == "belt")
        p = self.p[idx]
        if not len(p):
            return
        x, y, z = p.T
        s = smooth(-0.115, 0.115, x)
        # Flare the leading edge away from the knee. No independent edge
        # transforms: lining, gold piping and chain rows share the same field.
        k = smooth(1.034, 0.739 if self.man else 0.786, z)
        self.apply(idx, legs[-1], legs[1], s)
        inner = self.hip(p)
        swing = self.u[idx] - inner
        delta = legs[1](p) - legs[-1](p)
        amount = (0.132 + 0.31 * (1.0 - abs(2 * s - 1))) * abs(delta[:, 1])
        swing[:, 1] += np.tanh((y + 0.03) * 13.0) * amount
        swing[:, 0] += 0.19 * np.tanh(x * 12.0) * amount
        if self.move:
            swing[:, 1] += 0.024 * (1.0 + np.sin(self.c + 7 * x - 3 * z))
        self.u[idx] = inner + swing * k[:, None]
        self.v[idx] = mix(self.n[idx] @ self.hip.r.T, self.v[idx], k[:, None])

    def produce(self):
        p = self.p
        self.apply(slice(None), self.chest)
        torso = np.isin(self.g, ["spine_01", "spine_02", "spine_03"])
        self.apply(torso, self.hip, self.chest, smooth(1.079, 1.262, p[torso, 2]))
        self.apply((self.g == "head") | (self.g == "crown"), self.head)
        collar = self.g == "neck_01"
        base = 1.47 if self.man else 1.365
        self.apply(collar, self.chest, self.head, smooth(base, base + 0.078, p[collar, 2]))
        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            arm, leg = limbs(s, self.man)
            legs[s] = self.leg(s, side, leg)
            motion_arms.arm(self, s, side, arm)
        self.drape(legs)
        if self.death:
            # Settle small uneven surfaces (mail or quiver) against ground.
            z = self.u[:, 2]
            z[z < 0] *= 0.08
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    return Character(p, n, groups, role, clip, t).produce()

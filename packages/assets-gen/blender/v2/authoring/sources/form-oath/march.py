"""Oath foot units, authored at 1:2 world scale. Blender metres, +Z up, -Y forward."""

from math import cos, pi, sin, tau

import numpy as np
from march_arms import POINTS, arms, forward
from motion_math import Bone, V, chain, limbs, mix, rx, ry, rz, smooth, unit

seconds = {
    "Warden": {"idle": 3.2, "walk": 18 / 30, "run": 15 / 30, "attack": 44 / 30, "death": 46 / 30},
    "Levy": {"idle": 3.0, "walk": 17 / 30, "run": 14 / 30, "attack": 38 / 30, "death": 42 / 30},
}


def channel(name):
    if name == "M.Body":
        return "skin"
    if name.startswith(("Spangenhelm", "Head •", "Chestnut |", "Brow", "Iris")):
        return "head"
    if name.startswith("Head |"):
        return "neck"
    if name.startswith("Chest |"):
        return "torso"
    if name.startswith("Sword"):
        return "prop_r"
    if name.startswith("Escutcheon"):
        return "prop_l"
    if name.startswith("Lower |"):
        key = name.split(" | ")[1]
        return {"spine_03": "mantle", "spine_02": "tunic"}.get(key, key)
    side = "_r" if name.endswith(".001") else "_l"
    for prefix, key in [
        ("Upper arm", "pauldron"),
        ("Forearm", "forearm"),
        ("Arm •", "upperarm"),
        ("Field • ridged", "calf"),
        ("Field • winged", "knee"),
    ]:
        if name.startswith(prefix):
            return key + side
    raise ValueError("Unbound Oath part: " + name)


# Reuse only the current immutable LOD's indices, never baked poses or coordinates.
_last = None


def channels(groups):
    global _last
    if _last is not None and groups is _last[0]:
        return _last[1]
    names, g = np.unique(groups, return_inverse=True)
    keys = np.array([channel(name) for name in names])
    out = {k: np.flatnonzero((keys == k)[g]) for k in keys}
    _last = groups, out
    return out


class Step:
    def __init__(self, p, n, groups, role, clip, t):
        self.p, self.n = p, n
        self.g = channels(groups)
        self.u, self.v = np.empty_like(p), np.empty_like(n)
        self.t = t
        self.a = t * tau
        self.plate = role == "Warden"
        self.attack = clip == "attack"
        self.death = clip == "death"
        self.moving = clip in ("walk", "run")
        self.run = clip == "run"
        self.distance = 3.68 * seconds[role][clip]
        self.stance = 0.339 if self.run else 0.362
        self.wave = self.a - 0.5 * tau * self.stance
        self.wind = self.hit = self.ready = self.fall = 0.0
        self.core()

    def pulse(self, a, b, c, d):
        return smooth(a, b, self.t) * smooth(d, c, self.t)

    def core(self):
        a, w = self.a, self.wave
        root = V([0.0, -0.006, 0.963])
        if self.moving:
            rock = 0.019 if self.run else 0.013
            bob = -0.104 + rock * cos(2 * w - 0.44)
            drift = 0.018 * cos(w - 0.13)
            shift = V([drift, -0.012 * sin(2 * w), bob])
            hips = 0.147 * sin(w)
            yaw = -0.141 * sin(w - 0.21)
            tilt = 0.029 * cos(w - 0.19)
            lean = (0.21 if self.run else 0.112) + 0.022 * sin(2 * w - 0.18)
            if self.plate:
                lean *= 0.77
                yaw *= 0.76
                shift[0] -= 0.009
        elif self.attack:
            self.ready = self.pulse(0.0, 0.219, 0.761, 1)
            self.wind = self.pulse(0.038, 0.322, 0.363, 0.529)
            self.hit = self.pulse(0.369, 0.549, 0.604, 0.832)
            lunge = self.pulse(0.221, 0.481, 0.664, 0.948)
            hips = -0.12 * self.wind + 0.202 * self.hit
            yaw = -0.369 * self.wind + 0.462 * self.hit + 0.124 * lunge
            tilt = -0.083 * self.wind - 0.065 * self.hit
            lean = -0.052 * self.wind + 0.263 * self.hit + 0.049 * lunge
            shift = V(
                [
                    -0.035 * self.wind + 0.026 * lunge,
                    0.04 * self.wind - 0.148 * lunge,
                    -0.048 * self.ready - 0.061 * lunge - 0.026 * self.hit,
                ]
            )
            if self.plate:
                # Dip into the shield, punch it out and open the inside line.
                brace = self.pulse(0.037, 0.17, 0.29, 0.395)
                tilt += 0.126 * brace
                lean += 0.167 * brace
                shift += V([0.014 * brace, -0.058 * brace, -0.045 * brace])
            else:
                # The levy throws his whole weight over the leading foot.
                yaw += 0.124 * (self.hit - self.wind)
                hips += 0.087 * (self.hit - self.wind)
                tilt += 0.038 * (self.hit - self.wind)
                lean += 0.094 * self.hit
                shift += V([-0.038 * lunge, -0.033 * lunge, 0.013 * self.wind - 0.023 * self.hit])
        elif self.death:
            t = self.t
            self.fall = smooth(0.189, 0.769, t)
            flinch = self.pulse(0.0, 0.112, 0.124, 0.403)
            contact = self.pulse(0.718, 0.769, 0.805, 0.898)
            shift = V(
                [
                    -0.069 * self.fall,
                    0.275 * self.fall + 0.049 * flinch,
                    -0.785 * self.fall - 0.042 * flinch + 0.019 * contact,
                ]
            )
            lean = -1.524 * self.fall - 0.227 * flinch + 0.048 * contact
            tilt = -0.102 * self.fall
            hips = -0.114 * self.fall
            yaw = 0.151 * flinch + 0.044 * self.fall
        else:
            breath = sin(a)
            shift = V([0.009 * breath, 0.004 * sin(2 * a), 0.004 * breath])
            hips = 0.016 * breath
            lean = 0.012 * breath
            tilt = 0.009 * sin(2 * a)
            yaw = 0.038 * breath
        self.hip = Bone(root, root + shift, rz(hips) @ rx(-1.36 * self.fall))
        self.chest = Bone(root, root + shift, ry(tilt) @ rx(lean) @ rz(yaw))
        neck = V([0.0, -0.032, 1.532])
        glance = 0
        if not (self.moving or self.death or self.attack):
            glance = 0.074 * self.pulse(0.098, 0.342, 0.48, 0.815) - 0.033 * self.pulse(
                0.61, 0.789, 0.82, 0.974
            )
        self.head = Bone(
            neck,
            self.chest(neck),
            ry(tilt * 0.31) @ rx(lean * (0.98 if self.death else 0.3)) @ rz(0.21 * yaw + glance),
        )

    def transform(self, idx, a, b=None, w=None):
        p, n = self.p[idx], self.n[idx]
        target, normal = a(p), n @ a.r.T
        if b is not None:
            target = mix(target, b(p), w[:, None])
            normal = mix(normal, n @ b.r.T, w[:, None])
        self.u[idx] = target
        self.v[idx] = normal

    def gait(self, s):
        phase = (self.t + (0.5 if s < 0 else 0)) % 1
        span = self.distance * self.stance
        if phase < self.stance:
            # Exact counter-displacement for the planted portion of each step.
            u = phase / self.stance
            pitch = 0.416 * smooth(0.54, 1, u) - 0.092 * smooth(0.28, 0, u)
            return span * (u - 0.5), 0.0, pitch, 0.0
        x = (phase - self.stance) / (1 - self.stance)
        swing = sin(pi * x) ** 2
        # Cubic with the same derivative at both toe-off and heel contact.
        runout = self.distance * (1 - self.stance) * x * (1 - x) * (1 - 2 * x)
        reach = span * (0.5 - smooth(0, 1, x)) + runout
        pitch = 0.416 + 0.326 * sin(x * tau) - 0.508 * smooth(0.07, 0.86, x)
        height = (0.188 if self.run else 0.111) + 0.063 * cos(pi * x)
        return reach, height * swing, pitch, 0.018 * swing

    def leg(self, s, side):
        limb = limbs(s, True)[1]
        hip, knee, ankle = limb
        y = h = pitch = out = turn = 0.0
        if self.moving:
            y, h, pitch, out = self.gait(s)
        elif self.attack:
            # A step behind the shield, or on the axe side for the levy.
            leading = (s > 0) == self.plate
            if leading:
                step = self.pulse(0.143, 0.427, 0.687, 0.934)
                y = -0.283 * step
                h = 0.075 * sin(pi * step)
                pitch = 0.109 * sin(tau * step)
                out = 0.058 * step
            else:
                pitch = 0.37 * self.hit
                turn = -0.184 * self.ready * s
        elif self.death:
            y = -0.512 * self.fall
            out = (0.111 + 0.049 * s) * self.fall
            pitch = -(1.28 + 0.063 * s) * self.fall
            turn = -0.14 * s * self.fall
        sole = rx(pitch) @ rz(turn)
        pivot = V([0.0, -0.216 if pitch > 0 else 0.066, -ankle[2]])
        landing = ankle + V([s * out, y, h]) + pivot - sole @ pivot
        thigh, calf = chain(limb, self.hip(hip), landing, V([s * 0.07, -1.0, 0.152]), rx(-1.301 * self.fall))
        idx = self.g["thigh" + side]
        self.transform(idx, thigh, calf, 0.76 * smooth(knee[2] + 0.086, knee[2] - 0.067, self.p[idx, 2]))
        self.transform(self.g["calf" + side], calf)
        self.transform(self.g["foot" + side], Bone(ankle, landing, sole))
        if self.plate:
            # Couter-like sliding poleyn spans the two rigid plates.
            a, _, b = np.linalg.svd(0.53 * calf.r + 0.47 * thigh.r)
            self.transform(self.g["knee" + side], Bone(knee, thigh(knee), a @ b))
        return thigh

    def drape(self, key, legs):
        idx = self.g[key]
        p = self.p[idx]
        x, y, z = p.T
        w = smooth(-0.104, 0.104, x)
        low = smooth(1.049, 0.729, z)
        self.transform(idx, legs[-1], legs[1], w)
        base = self.hip(p)
        delta = self.u[idx] - base
        gap = abs(legs[1](p)[:, 1] - legs[-1](p)[:, 1])
        flare = (0.142 + 0.345 * (1 - abs(2 * w - 1))) * gap
        delta[:, 1] += np.tanh((y + 0.022) * 14) * flare
        delta[:, 0] += 0.28 * np.tanh(x * 16) * flare
        if self.moving:
            delta[:, 1] += 0.019 * (1 + np.sin(self.a + 9 * x - 4 * z))
        top = smooth(1.036, 1.267, z)[:, None]
        self.u[idx] = mix(base + delta * low[:, None], self.chest(p), top)
        n = self.n[idx]
        self.v[idx] = mix(mix(n @ self.hip.r.T, self.v[idx], low[:, None]), n @ self.chest.r.T, top)

    def arm(self, s, side):
        arm = forward(self.plate) if s < 0 else POINTS[self.plate, s]
        shoulder, elbow, wrist = arm[:3]
        upper, fore, hand = arms(self, s)
        idx = self.g["upperarm" + side]
        if self.plate:
            self.transform(idx, upper)
            self.transform(self.g["forearm" + side], fore)
            # Tilt the articulated shoulder cap less than the under-plate.
            a, _, b = np.linalg.svd(0.71 * self.chest.r + 0.29 * upper.r)
            self.transform(self.g["pauldron" + side], Bone(shoulder, self.chest(shoulder), a @ b))
        else:
            self.transform(idx, upper, fore, smooth(elbow[2] + 0.057, elbow[2] - 0.053, self.p[idx, 2]))
            idx = self.g["mantle"]
            pts = self.p[idx]
            weight = smooth(0.084, 0.273, s * pts[:, 0]) * smooth(1.52, 1.236, pts[:, 2])
            self.u[idx] += (upper(pts) - self.chest(pts)) * (0.69 * weight[:, None])
        if self.plate or s < 0:
            self.transform(self.g["prop" + side], hand)
        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        idx = skin[(s * x > 0.19) & (z < 1.28) & (z > 0.69)]
        # On the turned sword wrist the forearm axis cuts through the knuckles.
        # End the cuff blend before the palm, measured along the socket instead.
        along = arm[3] - wrist if s < 0 else wrist - elbow
        distal = (self.p[idx] - wrist) @ unit(along)
        self.transform(idx, fore, hand, smooth(-0.034, 0.013, distal))

    def finish(self):
        self.transform(slice(None), self.chest)
        self.transform(self.g["head"], self.head)
        skin = self.g["skin"]
        face = skin[self.p[skin, 2] > 1.48]
        self.transform(face, self.head)
        if self.plate:
            neck = self.g["neck"]
            self.transform(neck, self.chest, self.head, smooth(1.452, 1.543, self.p[neck, 2]))
            chest = self.g["torso"]
            self.transform(chest, self.hip, self.chest, smooth(1.067, 1.267, self.p[chest, 2]))
        legs = {}
        for s, side in [(-1, "_r"), (1, "_l")]:
            legs[s] = self.leg(s, side)
            self.arm(s, side)
        self.drape("pelvis", legs)
        if not self.plate:
            self.drape("tunic", legs)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    return Step(p, n, groups, role, clip, t).finish()

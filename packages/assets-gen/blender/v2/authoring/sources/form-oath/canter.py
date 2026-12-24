"""The Oath • equestrian authored motion, in +Z up, -Y forward, metres.

Seven VAT clips. Distances account for the 1:2 GLB conversion in field.py.
The horse, barding, seated knight, bridle and lance are evaluated together;
no per-frame Blender operations and no change to the authoritative simulation.
"""

import itertools
from math import cos, sin, tau

import canter_legs
import canter_rider
import numpy as np
from motion_math import Bone, V, mix, rx, ry, rz, smooth, unit

seconds = {
    "Knight": {
        "idle": 3.0,
        "walk": 12 / 30,
        "run": 16 / 30,
        "attack": 45 / 30,
        "death": 53 / 30,
        "charge": 16 / 30,
        "recoil": 1.0,
    }
}


def category(label):
    labels = {
        "M.Body": "skin",
        "Chest": "chest",
        "Upper arm": "upper",
        "Arm": "upper",
        "Elbow": "elbow",
        "Forearm": "bracer",
        "Gauntlet": "gauntlet",
        "Lower": "belt",
        "Skirts": "skirt",
        "Armet": "helmet",
        "Panache": "crest",
        "Bridle": "bridle",
        "Saddle": "fixed",
        "Cuisse": "fixed",
        "Stirrups": "fixed",
        "Greave": "fixed",
        "Sabatons": "fixed",
        "Poleyn": "fixed",
        "Barding": "drape",
        "Breast collar": "collar",
    }
    part = label.split(" • ")[0].split(" | ")[0]
    if part == "Destrier":
        return {
            "Anatomy": "torso",
            "Eyes": "eyes",
            "Hooves": "hoof",
            "Switch": "tail",
            "Fetlocks": "fetlock",
            "Mane": "mane",
        }[label.split(" • ")[1].split()[0]]
    if part == "Lance":
        return "lance" if "shaft" in label else "banner"
    return labels[part]


def segments(groups):
    # Atlas seams repeat source names. Collapse adjacent runs once to avoid
    # comparing dozens of unicode arrays in the per-joint skinning loops.
    ends = np.r_[0, np.nonzero(groups[1:] != groups[:-1])[0] + 1, len(groups)]
    parts = {}
    for i, j in itertools.pairwise(ends):
        key = category(groups[i])
        if key not in parts:
            parts[key] = np.zeros(len(groups), bool)
        parts[key][i:j] = True
    return parts


class Canter:
    def __init__(self, p, n, groups, clip, t):
        self.p = p
        self.n = n
        self.u = p.copy()
        self.v = n.copy()
        self.parts = segments(groups)
        self.knees = {}
        self.walk = clip == "walk"
        self.fast = clip in ("run", "charge")
        self.move = self.walk or self.fast
        self.charge = clip == "charge"
        self.attack = clip == "attack"
        self.recoil = clip == "recoil"
        self.death = clip == "death"
        self.travel = seconds["Knight"][clip] * 2 * (2.60 if self.charge else 2.79)
        self.t = t
        self.c = t * tau
        self.wave = self.c * (3 if clip == "idle" else 1)
        self.frame()

    def pulse(self, a, b, c, d):
        return smooth(a, b, self.t) * smooth(d, c, self.t)

    def ispart(self, *names):
        out = np.zeros(len(self.p), bool)
        for key in names:
            if key in self.parts:
                out |= self.parts[key]
        return out

    def apply(self, k, bone):
        self.u[k] = bone(self.p[k])
        self.v[k] = self.n[k] @ bone.r.T

    def blend(self, k, bones, weights):
        p, n = self.p[k], self.n[k]
        x, y = np.zeros_like(p), np.zeros_like(n)
        for bone, w in zip(bones, weights):
            x += bone(p) * w[:, None]
            y += (n @ bone.r.T) * w[:, None]
        self.u[k] = x
        self.v[k] = y

    def frame(self):
        c = self.c
        self.rear = self.wind = self.hit = self.fall = self.set = 0.0
        x, y, z = 0.0, 0.0, 0.0
        pitch = roll = twist = 0.0
        nod = turn = 0.0
        lean = lift = 0.0
        if self.walk:
            x = 0.019 * cos(c)
            y = 0.011 * sin(2 * c)
            z = -0.031 + 0.017 * cos(2 * c)
            pitch = 0.025 * sin(2 * c + 0.34)
            roll = 0.022 * sin(c)
            twist = 0.022 * cos(c)
            nod = 0.067 * sin(2 * c - 0.8)
            turn = -0.027 * cos(c + 0.15)
            lean = 0.101 - 0.027 * sin(2 * c)
            lift = 0.035 - 0.037 * sin(2 * c - 0.59)
        elif self.fast:
            # Hind support peaks before the forehand strikes. Highest point
            # in suspension, then load the shoulders before the next lead.
            self.set = 1.0 if self.charge else 0.19
            x = 0.011 * sin(c - 0.27)
            y = 0.027 * cos(c - 0.72)
            z = -0.029 + 0.058 * cos(c + 0.52) + 0.013 * cos(2 * c + 0.47)
            pitch = -0.062 * cos(c - 0.69)
            roll = 0.019 * sin(c + 0.62)
            twist = 0.018 * sin(c + 0.49)
            nod = -0.052 * cos(c - 0.88) + 0.084 * self.set
            turn = 0.016 * sin(c + 0.15)
            lean = (0.526 if self.charge else 0.256) - 0.046 * sin(c - 1.7)
            lift = (1.479 if self.charge else 0.663) - 0.032 * sin(c - 0.45)
        elif self.attack:
            self.wind = self.pulse(0.0, 0.235, 0.268, 0.469)
            self.set = self.pulse(0.028, 0.365, 0.633, 0.983)
            self.hit = self.pulse(0.341, 0.552, 0.568, 0.781)
            x = -0.035 * self.hit
            y = 0.052 * self.wind - 0.135 * self.hit
            z = -0.042 * self.set - 0.029 * self.hit
            pitch = -0.051 * self.wind + 0.056 * self.hit
            twist = -0.024 * self.wind + 0.026 * self.hit
            nod = -0.056 * self.wind + 0.126 * self.hit
            turn = 0.043 * self.set
            lean = 0.218 * self.set + 0.35 * self.hit - 0.109 * self.wind
            lift = 1.651 * self.set + 0.023 * self.hit - 0.108 * self.wind
        elif self.recoil:
            self.rear = self.pulse(0.011, 0.233, 0.29, 0.662)
            land = self.pulse(0.484, 0.643, 0.655, 0.95)
            self.set = smooth(0.025, 0.501, 1 - self.t) * smooth(0.51, 0.0, self.t)
            y = 0.117 * self.rear
            z = 0.084 * self.rear - 0.063 * land
            pitch = -0.152 * self.rear + 0.043 * land
            nod = -0.077 * self.rear + 0.075 * land
            turn = 0.047 * self.rear
            lean = 0.476 * self.set - 0.181 * self.rear + 0.188 * land
            lift = 1.492 * self.set + 0.489 * self.rear
        elif self.death:
            flinch = self.pulse(0.0, 0.118, 0.151, 0.297)
            self.fall = smooth(0.236, 0.722, self.t)
            collapse = smooth(0.124, 0.475, self.t)
            z = -0.374 * collapse + 0.032 * flinch
            pitch = 0.107 * collapse - 0.073 * flinch
            y = -0.17 * collapse
            nod = -0.19 * flinch + 0.132 * collapse
            turn = 0.15 * flinch + 0.21 * self.fall
            lean = -0.27 * flinch + 0.764 * smooth(0.163, 0.824, self.t)
            lift = 0.41 * flinch + 1.475 * smooth(0.142, 0.787, self.t)
            self.set = 0.56 * self.fall
        else:
            # Neutral at the seam: recoil and attack naturally return here.
            x = 0.010 * sin(c)
            y = 0.004 * sin(2 * c)
            z = 0.005 * sin(c)
            roll = 0.009 * sin(c)
            nod = 0.042 * sin(c) + 0.013 * sin(2 * c)
            turn = 0.081 * sin(c) - 0.022 * sin(2 * c)
            lean = 0.017 * sin(c)
            lift = 0.022 * sin(c)
        self.lean = lean
        self.pitch = lift
        center = V([0.0, 0.0, 1.186])
        self.back = Bone(
            center, center + V([x, y, z]), rz(twist) @ ry(roll) @ rx(pitch)
        )
        root = V([0.0, -0.647, 1.331])
        self.neck = Bone(root, self.back(root), self.back.r @ rz(turn * 0.61) @ rx(nod))
        poll = V([0.0, -1.063, 1.981])
        self.muzzle = Bone(
            poll, self.neck(poll), self.neck.r @ rz(turn * 0.54) @ rx(-0.52 * nod)
        )

    def horse(self):
        p = self.p
        k = self.ispart("torso", "mane", "eyes", "collar")
        x, y, z = p[k].T
        throat = smooth(1.242, 1.662, z) * smooth(-0.293, -0.787, y)
        skull = smooth(-0.991, -1.156, y)
        self.blend(
            k,
            [self.back, self.neck, self.muzzle],
            [(1 - throat) * (1 - skull), throat * (1 - skull), skull],
        )
        # The lower layers can lag; the poll and mane roots cannot.
        k = self.ispart("mane")
        x, y, z = p[k].T
        locks = smooth(0.063, 0.162, abs(x)) * smooth(-1.24, -0.91, y)
        self.u[k, 0] += locks * 0.019 * np.sin(self.wave + 6 * y + 4 * z)
        self.u[k, 1] += locks * (0.047 * self.fast + 0.023 * np.sin(self.wave + 7 * y))
        self.u[k, 2] += locks * 0.018 * np.sin(self.wave + 11 * y)
        k = self.ispart("tail")
        x, y, z = p[k].T
        sweep = smooth(1.36, 0.213, z)
        self.u[k, 0] += sweep * (
            0.15 * np.sin(self.c + z) + 0.043 * np.sin(self.wave - 3 * z)
        )
        self.u[k, 1] += sweep * (
            0.038 * np.sin(self.wave + 2 * z) + 0.123 * self.walk + 0.314 * self.fast
        )
        self.u[k, 2] += sweep * (
            0.028 * np.sin(self.c + 4 * z) + 0.089 * self.fast + 0.061 * self.fall
        )

    def cloth(self):
        # Hem motion follows the actual knee on each side. Braid, lining,
        # cross and scallops use the same curve, anchored above the skirt.
        k = self.ispart("drape")
        x, y, z = self.p[k].T
        hem = smooth(1.204, 0.571, z)
        side = smooth(-0.126, 0.126, x)
        front = smooth(0.213, -0.109, y)

        def lift(fore):
            return mix(self.knees[-1, fore][1], self.knees[1, fore][1], side)

        delta = mix(lift(False), lift(True), front)
        ripple = np.sin(self.wave * 2.0 - 7.4 * y + 1.3 * x + 1.8 * z)
        self.u[k, 0] += (
            hem
            * np.tanh(11 * x)
            * (0.009 * ripple + 0.104 * abs(delta) + 0.014 * self.fast)
        )
        self.u[k, 1] += hem * (0.285 * delta + 0.036 * self.fast + 0.011 * ripple)
        self.u[k, 2] += hem * (0.076 * abs(delta) + 0.023 * self.fast + 0.008 * ripple)

    def drop(self):
        # Once the knees buckle, roll the entire assembly onto its near
        # side. Place the body rather than flattening the horse or rider.
        roll = 1.492 * self.fall
        pivot = self.back(V([0.0, 0.0, 1.072]))
        impact = self.pulse(0.657, 0.721, 0.725, 0.86)
        centre = mix(pivot, V([0.35, -0.177, 0.405 + 0.041 * impact]), self.fall)
        body = Bone(pivot, centre, ry(roll))
        self.u[:] = body(self.u)
        self.v[:] = self.v @ body.r.T
        z = self.u[:, 2]
        # Soft contacts for ironwork extending below the broad shoulder.
        z -= max(0.0, float(z.min()))
        z[z < 0.0] *= 0.04

    def produce(self):
        self.apply(slice(None), self.back)
        self.horse()
        canter_legs.skin(self)
        self.cloth()
        canter_rider.rider(self)
        if self.death:
            self.drop()
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    if role != "Knight":
        raise ValueError(role)
    if t >= 1.0 and clip != "death":
        t = 0 if clip != "recoil" else 1
    return Canter(p, n, groups, clip, t).produce()

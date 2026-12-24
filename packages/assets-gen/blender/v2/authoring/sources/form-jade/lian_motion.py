"""Three darts loose in the same simulation tick, with travel time offset by shot.
The palm on the pump follows the bronze pin; its wrist is *not* a stock joint.
"""

from math import pi, sin, sqrt

import march
import numpy as np
from lian_stations import CATCH, DRAW, GRIP, PIVOT, REST, TIP, WIDTH
from motion_math import Bone, V, chain, mix, rx, ry, rz, smooth, unit

seconds = {
    "Repeater": {"idle": 3.2, "walk": 18 / 30, "run": 15 / 30, "attack": 78 / 30, "death": 46 / 30}
}


class Lian(march.Step):
    def core(self):
        self.aim = self.kick = self.dip = self.press = 0.0
        if not self.attack:
            super().core()
            if self.death:
                # Keep the silk tail from levering the torso off the ground.
                ground = self.chest(self.p[self.g["torso"]])[:, 2].min()
                for b in (self.chest, self.head, self.hip):
                    b.d[2] += max(0.0, 0.002 - ground)
            return
        self.ready = self.pulse(0, 0.236, 0.814, 1)
        self.aim = self.pulse(0.05, 0.384, 0.592, 0.786)
        self.kick = self.pulse(0.56, 0.601, 0.607, 0.706)
        self.dip = self.pulse(0.619, 0.76, 0.855, 1)
        self.press = self.pulse(0.668, 0.796, 0.81, 0.936)
        root = V([0, -0.006, 0.963])
        pos = root + V(
            [
                0.013 * self.ready,
                -0.024 * self.ready - 0.038 * self.aim + 0.022 * self.kick,
                -0.034 * self.ready - 0.019 * self.aim - 0.036 * self.dip,
            ]
        )
        yaw = -0.145 * sin(pi * self.aim) ** 2 - 0.446 * self.aim + 0.117 * self.dip
        self.hip = Bone(root, pos, rz(0.4 * yaw))
        lean = 0.11 * self.aim - 0.047 * self.kick + 0.187 * self.dip
        self.chest = Bone(root, pos, ry(-0.057 * self.aim) @ rx(lean) @ rz(yaw))
        neck = V([0, -0.032, 1.532])
        self.head = Bone(
            neck,
            self.chest(neck),
            ry(-0.203 * self.aim)
            @ rx(0.096 * self.aim + 0.312 * self.dip)
            @ rz(-0.049 * self.aim + 0.158 * self.dip),
        )

    def raise_bow(self):
        a = self.aim
        r = self.chest.r @ REST
        p = self.chest(GRIP)
        if self.attack:
            target = self.chest(V([0, 0, 1.395])) + V([-0.134, -0.283 + 0.007 * self.kick, 0.022])
            p = (
                mix(p, target, a)
                - V([0, 0.098 + 0.05 * (a - 0.5), -0.016]) * sin(pi * a) ** 2
                + V([0.026, -0.045, 0.023]) * self.dip
            )
            r = (
                rz(0.81 * (1 - a) + 0.116 * self.dip)
                @ rx(0.109 * (1 - a) + 0.241 * self.dip - 0.078 * self.kick)
                @ ry(0.106 * self.dip)
            )
        elif self.moving:
            r = r @ rx(0.036 * sin(self.a))
            p[2] += 0.016 + 0.017 * sin(self.a)
        elif not self.death:
            p[2] += 0.009 * sin(self.a)
        turn = rx(-0.376 * self.press)
        # Rotate the fist about the cylindrical lever handle while seating the
        # butt. This is pronation about its own axis, never a change in grip.
        roll = rz(0.35 * a)
        centre = GRIP + REST @ PIVOT
        for side, (start, elbow, wrist) in self.limbs.items():
            rel = REST.T @ (wrist - centre)
            if side == "r":
                rel = turn @ (roll @ (rel + PIVOT) - PIVOT)
            line = p + r @ (PIVOT + rel) - self.chest(start)
            span = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow) - 0.012
            p -= unit(line) * max(0, np.linalg.norm(line) - span)
        self.stock = Bone(GRIP, p, r @ REST.T)
        self.pump = Bone(centre, p + r @ PIVOT, r @ turn @ REST.T)
        self.hand = Bone(GRIP, self.pump(GRIP), r @ turn @ roll @ REST.T)
        self.transform(self.g["prop_r"], self.stock)
        if not self.attack:
            return
        self.transform(self.parts["lever"], self.pump)
        # The slider follows the pin through a slot. The cam pulls the cord home
        # only on the return stroke, when the box also feeds the next row.
        idx = self.parts["hopper"]
        self.u[idx] -= r[:, 1] * (0.075 * self.press)
        launch = smooth(0.532, 0.56, self.t)
        return_home = smooth(0.798, 0.936, self.t)
        fire = launch * (1 - return_home)
        tip = TIP + 0.066 * fire
        centre = CATCH + DRAW * fire
        span = sqrt((WIDTH - 0.023) ** 2 + (TIP - CATCH) ** 2 - (tip - centre) ** 2) + 0.023
        for key in ("cord", "limb", "bolt", "saddle"):
            ix = self.parts[key]
            q = (self.p[ix] - GRIP) @ REST
            x, y, z = q.T
            if key == "limb":
                u = np.clip(abs(x) / WIDTH, 0, 1)
                x += np.sign(x) * (span - WIDTH) * u**1.8
                y -= 0.066 * fire * u**2
            if key == "cord":
                u = np.clip((abs(x) - 0.023) / (WIDTH - 0.023), 0, 1)
                x += np.sign(x) * u * (span - WIDTH)
                y -= fire * (DRAW * (1 - u) + 0.066 * u)
            if key == "saddle":
                y -= DRAW * fire
            if key == "bolt":
                # Only the game projectile continues past the firing point.
                # Hide under the lid, then extend in the feed channel and drop.
                vanish = smooth(0.565, 0.576, self.t)
                reload = smooth(0.90, 0.955, self.t)
                y -= DRAW * launch * (1 - reload)
                q = mix(q, V([0, -0.26, 0.235]), vanish * (1 - reload))
                q[:, 2] += 0.032 * self.pulse(0.9, 0.94, 0.954, 0.987)
            self.u[ix] = p + q @ r.T

    def arms(self, side, s):
        start, elbow, wrist = limb = self.limbs[side]
        shoulder = self.chest(start)
        end = (self.hand if s < 0 else self.stock)(wrist)
        assert np.linalg.norm(end - shoulder) < np.linalg.norm(start - elbow) + np.linalg.norm(
            elbow - wrist
        )
        pole = (
            self.chest.r @ V([-1.29 if s < 0 else 0.54, 0.036, -1])
            + V([0.44 if s < 0 else 0.3, 0, 0.223]) * self.aim
        )
        if s < 0:
            axis = unit(end - shoulder)
            palm = unit(self.hand(GRIP) - end)
            best = unit(axis * (axis @ palm) - palm)
            pole = mix(unit(pole), best, 0.39 + 0.09 * self.dip)
        upper, fore = chain(limb, shoulder, end, pole, self.chest.r)
        self.transform(self.g["upperarm_" + side], upper)
        self.transform(self.g["forearm_" + side], fore)
        u, _, v = np.linalg.svd(0.62 * self.chest.r + 0.38 * upper.r)
        self.transform(self.g["pauldron_" + side], Bone(start, shoulder, u @ v))

    def leg(self, s, side):
        # Keep the forward sole planted through the press. The common shield
        # step otherwise retreats while both arms are still loading the bow.
        if not (self.attack and s > 0 and self.t > 0.687):
            return super().leg(s, side)
        t = self.t
        self.t = 0.687 + 0.247 * max(0.0, t - 0.879) / 0.118
        try:
            return super().leg(s, side)
        finally:
            self.t = t

    def finish(self):
        self.transform(slice(None), self.chest)
        self.transform(self.g["head"], self.head)
        neck = self.g["neck"]
        self.transform(neck, self.chest, self.head, smooth(1.45, 1.57, self.p[neck, 2]))
        self.raise_bow()
        self.transform(self.parts["face"], self.head)
        self.transform(self.parts["left"], self.stock)
        self.transform(self.parts["right"], self.hand)
        legs = {}
        for side, s in [("r", -1), ("l", 1)]:
            self.g.setdefault("knee_" + side, np.empty(0, int))
            legs[s] = self.leg(s, "_" + side)
            self.arms(side, s)
        self.drape("pelvis", legs)
        if self.death:
            # The horsehair bends sideways on contact with the ground.
            plume = self.parts["plume"]
            height = self.u[plume, 2]
            crush = np.logaddexp(0, (0.004 - height) * 93) / 93
            self.u[plume, 0] += 0.83 * crush
            self.u[plume, 2] += crush
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip != "death":
        t = 0
    state = Lian(p, n, groups, "Warden", clip, t)
    state.distance = 3.84 * seconds[role][clip]
    return state.finish()

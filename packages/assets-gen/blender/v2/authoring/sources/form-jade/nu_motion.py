"""Near-hand draw sled. The bow is not a rigid part of either upper arm."""

from math import sin, sqrt

import numpy as np
from arbalest_motion import Marksman, seconds
from arbalest_stations import CATCH, FRONT, GRIP, REST
from motion_math import Bone, V, chain, mix, rx, smooth, unit
from nu_stations import DRAW, TIP, WIDTH


class Nu(Marksman):
    mechanism = {}

    def leg(self, s, side):
        # Plant through the draw stroke. Delay withdrawal until the catch seats.
        t = self.t
        if self.attack and s > 0 and t > 0.687:
            self.t = 0.687 + 0.247 * max(0, t - 0.879) / 0.12
        try:
            return super().leg(s, side)
        finally:
            self.t = t

    def carriage(self):
        # The same V2 shoulder pocket, without the Court's winding assembly.
        super().carriage()
        if not self.attack:
            return
        # The long ear plates must clear the corner of the butt on the
        # lift and in recoil. Give the stock an outward arc and a soft stop.
        a = self.aim
        bias = V([-0.012, -0.026 - 0.036 * self.kick, -0.012]) * a
        self.gun = Bone(GRIP, self.gun(GRIP), rx(0.027 * a + 0.061 * self.kick) @ self.gun.r)
        bias[1] -= 0.074 * sin(np.pi * a) ** 2 + 0.029 * self.down
        self.gun.d += bias
        for start, elbow, wrist in self.limbs.values():
            line = self.gun(wrist) - self.chest(start)
            span = np.linalg.norm(start - elbow) + np.linalg.norm(wrist - elbow) - 0.011
            self.gun.d -= unit(line) * max(0, np.linalg.norm(line) - span)
        self.transform(self.g["prop_r"], self.gun)
        r = self.gun.r @ REST
        p = self.gun(GRIP)
        t = self.t
        stroke = self.pulse(0.522, 0.556, 0.643, 0.873)
        tip = TIP + 0.124 * stroke
        centre = CATCH + DRAW * stroke
        span = sqrt(WIDTH**2 + (TIP - CATCH) ** 2 - (tip - centre) ** 2)
        for name, idx in self.parts.items():
            q = (self.p[idx] - GRIP) @ REST
            x, y, z = q.T
            if name == "string":
                u = np.clip(abs(x) / WIDTH, 0, 1)
                x *= span / WIDTH
                y -= stroke * (DRAW * (1 - u) + 0.124 * u)
            elif name == "limb":
                u = np.clip(abs(x) / WIDTH, 0, 1)
                x += np.sign(x) * (span - WIDTH) * u**1.72
                y -= 0.124 * stroke * u**2.04
            elif name == "catch":
                # A pair of hooks drops away, then rides forward to pick
                # up the string. Never let them outrun the shot.
                y -= DRAW * self.pulse(0.565, 0.643, 0.643, 0.873)
                z -= 0.029 * self.pulse(0.506, 0.527, 0.598, 0.645)
            elif name == "bolt":
                # The simulation owns flight. Conceal the next dart in the
                # bed until the return stroke raises it into the twin rails.
                launch = smooth(0.522, 0.556, t)
                hide = smooth(0.556, 0.572, t)
                load = smooth(0.873, 0.968, t)
                q[:, 1] -= DRAW * launch * (1 - load)
                centreline = V([0, -0.287, 0.112])
                q += (centreline - q) * hide * (1 - load)
            else:
                continue
            self.u[idx] = p + q @ r.T

    def arm(self, s, side):
        start, elbow, wrist = limb = self.limbs[side[1]]
        shoulder = self.chest(start)
        hand = self.gun
        if s > 0 and self.attack:
            delta = 0.062 * self.pulse(0.643, 0.873, 0.885, 0.99) * (hand.r @ REST[:, 1])
            hand = Bone(r=hand.r, target=hand.d + delta)
            self.transform(self.parts["cradle"], hand)
        end = hand(wrist)
        assert np.linalg.norm(end - shoulder) < np.linalg.norm(start - elbow) + np.linalg.norm(
            wrist - elbow
        )
        grip = hand(GRIP - (FRONT if s > 0 else 0) * REST[:, 1])
        pole = (
            self.chest.r @ V([-1.29 if s < 0 else 0.54, 0.036, -1])
            + V([0.44 if s < 0 else 0.30, 0, 0.223]) * self.aim
        )
        axis = unit(end - shoulder)
        palm = unit(grip - end)
        best = unit(axis * (axis @ palm) - palm)
        pole = mix(unit(pole), best, 0.48 if s < 0 else 0.32)
        upper, fore = chain(limb, shoulder, end, pole, self.chest.r)
        self.transform(self.g["upperarm" + side], upper)
        self.transform(self.g["forearm" + side], fore)
        u, _, v = np.linalg.svd(0.59 * self.chest.r + 0.41 * upper.r)
        self.transform(self.g["pauldron" + side], Bone(start, shoulder, u @ v))

    def finish(self):
        super().finish()
        ids = self.parts["crest"]
        q = self.p[ids] - V([0, -0.064, 1.898])
        w = np.clip(np.linalg.norm(q, axis=1) / 0.295, 0, 1) ** 2
        wave = 0.013 * sin(self.a) + 0.012 * sin(2 * self.a) * self.moving
        self.u[ids] += w[:, None] * (self.head.r @ V([wave, 0.025 * self.kick, -0.018 * self.down]))
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip != "death":
        t = 0
    a = Nu(p, n, groups, "Warden", clip, t)
    for side in ("_l", "_r"):
        a.g.setdefault("knee" + side, np.empty(0, int))
    a.distance = 2 * 1.84 * seconds[role][clip]
    return a.finish()

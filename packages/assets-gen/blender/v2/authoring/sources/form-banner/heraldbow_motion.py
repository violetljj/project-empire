"""Fitted bow take. All distances in the full-size authoring frame, before the 1:2 export."""

from math import cos

import motion
import motion_arms as arms
import numpy as np
from motion_math import Bone, V, X, Y, Z, align, limbs, mix, smooth, unit

seconds = {"HeraldBow": motion.seconds["Archer"]}


class Take(motion.Character):
    def __init__(self, p, n, g, clip, t, trace):
        super().__init__(p, n, g, "Archer", clip, t)
        self.trace = trace

    def windward(self):
        idx = self.g == "fly"
        p = self.p[idx]
        z = p[:, 2]
        u = np.maximum(
            0,
            -(p[:, 0] + 0.021 + 0.148 * (z - 0.952)) * 0.922
            + (p[:, 1] - 0.158 - 0.095 * (z - 0.952)) * 0.387
            - 0.014,
        )
        # Fabric beats at stride frequency, with a second harmonic lagging at the free point.
        phase = self.c * (1 if self.move else 3) - 7 * u + 2.4 * z
        amplitude = (0.124 if self.move else 0.079) * (1 - 0.65 * self.fall)
        wave = np.sin(phase) + 0.23 * np.sin(2 * phase + 1.4)
        slope = np.cos(phase) + 0.46 * np.cos(2 * phase + 1.4)
        df = amplitude * (wave - 7 * u * slope)
        lateral = V([0.387, 0.922, 0])
        p = p + (amplitude * u * wave)[:, None] * lateral
        normal = self.n[idx]
        n = normal - (normal @ lateral * df)[:, None] * V([-0.922, 0.387, 0])
        self.u[idx] = self.chest(p)
        self.v[idx] = n @ self.chest.r.T

    def fitted(self, side, suffix, limb):
        """Solve to the grip instead of interpolating the forearm toward a moving string."""
        hand, flex = arms.bow_arms(self, side, limb)
        palm = arms.GRIP if side > 0 else arms.DRAW
        shoulder, elbow, wrist = limb
        a = self.chest(shoulder)
        b = hand(palm)
        pole = V([0.87, 0.33, -0.63]) if side > 0 else V([-0.66, 0.48, -0.72])

        if self.attack:
            # Present the nock beyond the yoke. At full extension bring both
            # hands across the face together, keeping a straight flight line.
            present = self.pulse(0.09, 0.22, 0.347, 0.479)
            aim = self.pulse(0.236, 0.433, 0.662, 0.79)
            offset = V([-0.075, 0.023, -0.012]) * aim + V([-0.018, -0.054, 0.009]) * present
            offset += Y * (
                0.025 * self.pulse(0.295, 0.361, 0.389, 0.458)
                + 0.019 * self.pulse(0.54, 0.6, 0.639, 0.69)
            )
            b += offset
            if side < 0:
                self.u[np.isin(self.g, ["prop_l", "string", "arrow"])] += offset
        if self.attack and side < 0:
            # Slack clears the cheek before the palm rolls open; fingers never chase a flying shaft.
            lift = self.pulse(0.235, 0.47, 0.666, 0.861)
            b += V([-0.026, 0.003, 0.006]) * self.pulse(0.54, 0.626, 0.67, 0.824)
            pole = mix(pole, V([-0.715, 0.99, 0.28]), lift)
            if self.t >= 0.62:
                # Stroke back behind the cheek. Recover in an arc OUTSIDE
                # the breast pin instead of hinging about a single wrist.
                u = (self.t - 0.62) / 0.38
                v = 1 - u
                top = V([-0.275, -0.024, 1.443])
                outside = V([-0.342, -0.537, 1.32])
                back = arms.rest_hand(self, side, limb)(palm)
                b = (
                    (v**4 + 4 * u * v**3) * top
                    + 6 * u * u * v * v * outside
                    + (4 * v * u**3 + u**4) * back
                )
        if self.move and side < 0:
            pole = self.chest.r @ V([-0.77, 0.93, 0.05])
        length = np.linalg.norm
        axis = unit(b - a)
        distance = length(b - a)
        upper, fore, hand_span = map(length, (shoulder - elbow, elbow - wrist, wrist - palm))
        bend = 0.173 if side > 0 else 0.132
        if self.attack:
            bend += self.pulse(0.546, 0.611, 0.635, 0.73) * (0.106 if side > 0 else 0.21)
        radius = (fore**2 + hand_span**2 + 2 * fore * hand_span * cos(bend)) ** 0.5
        assert distance < upper + radius - 0.001 or side < 0
        distance = min(distance, upper + radius - 0.001)
        b = a + distance * axis
        x = (upper**2 + distance**2 - radius**2) / (2 * distance)
        outward = unit(pole - axis * (pole @ axis))
        joint = a + x * axis + outward * max(0, upper**2 - x**2) ** 0.5
        reach = unit(b - joint)
        normal = unit(outward - reach * (outward @ reach))
        step = (radius**2 + fore**2 - hand_span**2) / (2 * radius)
        w = joint + step * reach + normal * max(0, fore**2 - step**2) ** 0.5
        upper = Bone(shoulder, a, align(self.chest.r @ (elbow - shoulder), joint - a) @ self.chest.r)
        cuff = Bone(wrist, w, align(self.chest.r @ (wrist - elbow), w - joint) @ self.chest.r)
        grasp = Bone(palm, b, align(hand.r @ (palm - wrist), b - w) @ hand.r)
        if self.trace is not None:
            self.trace[suffix].append([a, joint, w, b])
        self.apply(self.g == "upperarm" + suffix, upper)
        self.apply(self.g == "lowerarm" + suffix, cuff)
        idx = self.g == "mantle"
        p = self.p[idx]
        weight = smooth(0.115, 0.286, side * p[:, 0]) * smooth(1.404, 1.19, p[:, 2])
        self.u[idx] += (upper(p) - self.chest(p)) * (0.68 * weight[:, None])
        idx = self.g == "hand" + suffix
        p = self.p[idx]
        distal = (p - wrist) @ unit(wrist - elbow)
        self.apply(idx, cuff, grasp, smooth(-0.031, 0.026, distal))
        if flex:
            x = p - palm
            fold = flex * smooth(0.018, -0.06, x[:, 2]) * 2.04
            u = (np.cos(fold) - 1) * x[:, 0] - np.sin(fold) * x[:, 2]
            v = np.sin(fold) * x[:, 0] + (np.cos(fold) - 1) * x[:, 2]
            self.u[idx] += (u[:, None] * X + v[:, None] * Z) @ grasp.r.T

    def sample(self):
        self.apply(slice(None), self.chest)
        self.windward()
        idx = self.g == "spine_02"
        self.apply(idx, self.hip, self.chest, smooth(1.079, 1.262, self.p[idx, 2]))
        self.apply(self.g == "head", self.head)
        legs = {}
        for side, suffix in [(-1, "_r"), (1, "_l")]:
            arm, leg = limbs(side, False)
            legs[side] = self.leg(side, suffix, leg)
            if self.death:
                arms.arm(self, side, suffix, arm)
            else:
                self.fitted(side, suffix, arm)
        self.drape(legs)
        if self.death:
            z = self.u[:, 2]
            z[z < 0] = 0.006 * np.tanh(z[z < 0] / 0.006)
        return self.u, unit(self.v)


def pose(p, n, groups, role, clip, t, trace=None):
    return Take(p, n, groups, clip, t, trace).sample()

"""Blender -b --factory-startup -P qiang_field.py -- <stage>. Fitted 30 Hz jab and defensive guard."""

import sys
from math import sin, cos
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from motion import Character, seconds
from motion_math import align, limbs, V, Bone, rz, rx, smooth, mix, unit
from motion_arms import STAFF, spear
from spear_cast import capture, two_hands

ASSET = "v2_spearman_east_asia"


def fit_glove(p, n):
    # Preserve finger order around the helve; compress the inside of the
    # soft glove into a 2 mm contact band without flattening the knuckles.
    p = p.copy()
    n = n.copy()
    radius = np.linalg.norm(p[:, :2], axis=1, keepdims=True)
    radial = p[:, :2] / np.maximum(radius, 1.0e-6)
    k = np.clip(0.01655 - 0.873 * radius, 0, None)
    p[:, :2] += radial * k
    # Inverse transpose of the radial deformation at the compressed pad.
    rc = (radial * n[:, :2]).sum(axis=1, keepdims=True) * radial
    tangent = n[:, :2] - rc
    n[:, :2] = rc / np.where(k > 0, 0.127, 1.0) + tangent * radius / np.maximum(radius + k, 1.0e-6)
    return p, unit(n)


class Pike:
    seconds = seconds

    def __init__(self, stage):
        with np.load(stage / "Hand.npz") as data:
            self.hand = dict(data)
        self.hand["xyz"], self.hand["normals"] = fit_glove(self.hand["xyz"], self.hand["normals"])

    @staticmethod
    def march(q):
        # In locomotion lead with the elbow, never ask the wrist to counter
        # the full rotation of the pole. Give the heel room to clear the road.
        arm, _ = limbs(-1, True)
        shoulder, elbow, wrist = arm
        start = q.chest(shoulder)
        wave = sin(q.c - 0.34)
        up = unit(V([-0.153, 0.036 + 0.072 * wave, -0.224]))
        joint = start + up * np.linalg.norm(elbow - shoulder)
        fore = unit(V([-0.114, -1.0, 0.18 + 0.047 * cos(2 * q.c)]))
        end = joint + fore * np.linalg.norm(wrist - elbow)
        a = Bone(elbow, joint, align(elbow - shoulder, up))
        b = Bone(wrist, end, align(wrist - elbow, fore))
        q.apply(q.g == "upperarm_r", a)
        q.apply(q.g == "lowerarm_r", b)
        pitch = (0.419 if q.run else 0.382) + 0.021 * cos(q.c)
        frame = rz(0.064 + 0.05 * wave) @ rx(pitch) @ rz(-0.278)
        anchor = end + frame @ (STAFF - wrist)
        anchor[2] = max(anchor[2], 0.018 + 1.154 * cos(pitch))
        staff = Bone(STAFF, anchor, frame)
        q.apply(q.g == "prop_r", staff)
        m = q.g == "hand_r"
        q.apply(m, b, staff, smooth(-0.03, 0.023, (q.p[m] - wrist) @ unit(wrist - elbow)))
        # The same damped cap as in the defensive stance.
        left, _, right = np.linalg.svd(mix(q.chest.r, a.r, 0.21))
        q.apply(q.g == "pauldron_r", Bone(shoulder, start, left @ right))
        return staff

    def set_point(self, q):
        if q.brace:
            ready = 1.0
            moment = V([-0.254 + 0.005 * sin(q.c), -0.108 + 0.009 * cos(q.c), 1.054 + 0.012 * sin(q.c)])
            reach = 0.397
            yaw = 0.411 + 0.017 * sin(q.c)
            tilt = 1.051 + 0.027 * cos(q.c)
        else:
            ready = q.pulse(0.006, 0.306, 0.737, 0.989)
            # Arrest the haft against the heel of the palm after full extension.
            stop = q.pulse(0.566, 0.645, 0.656, 0.756)
            yaw = 0.37 * ready - 0.201 * q.hit - 0.024 * stop
            tilt = 0.085 + 1.14 * ready + 0.333 * q.hit - 0.063 * stop
            moment = mix(q.chest(STAFF), V([-0.291, -0.044, 1.059]), ready)
            moment += V([0.032, -0.374, 0.003]) * q.hit + V([-0.009, 0.027, 0.012]) * stop
            reach = 0.435 - 0.144 * q.hit - 0.073 * q.pulse(0.56, 0.679, 0.746, 0.851)
            moment[2] = max(moment[2], 1.154 * cos(tilt) + 0.017)
        frame = rz(yaw) @ rx(tilt)
        staff = Bone(STAFF, moment, frame @ rz(0.86 * ready))
        q.apply(q.g == "prop_r", staff)
        phase = q.t
        if q.brace:
            q.t = 0.5  # stay in the captured portion of the two-hand fit
        two_hands(
            q,
            self.hand,
            self.hand["orientation"],
            moment,
            frame,
            yaw,
            tilt,
            ready,
            reach,
            front_roll=-1.426 if q.brace else -1.62,
            front_ease=-0.65 if q.brace else 0.61,
            rear_roll=0.513 if q.brace else 0.65,
            bend=(-0.87, 0.342, 0.41),
        )
        q.t = phase
        return staff

    @staticmethod
    def slide(q, staff, side):
        # Only while the hand is opening or closing: keep the soft finger
        # pads outside the moving shaft even as the palm leaves the socket.
        ids = np.flatnonzero(q.g == side)
        local = (q.u[ids] - staff.d) @ staff.r - STAFF
        contact = np.linalg.norm(local[:, :2], axis=1) < 0.0168
        if contact.any():
            ids = ids[contact]
            xyz, n = fit_glove(local[contact], q.v[ids] @ staff.r)
            q.u[ids] = staff(xyz + STAFF)
            q.v[ids] = n @ staff.r.T

    def pose(self, p, n, g, role, clip, t):
        p = p.copy()
        n = n.copy()
        r = g == "hand_r"
        fitted, n[r] = fit_glove(p[r] - STAFF, n[r])
        p[r] = fitted + STAFF
        q = Character(p, n, g, role, clip, t)
        q.produce()
        staff = self.set_point(q) if q.attack or q.brace else self.march(q) if q.move else spear(q)
        if q.attack and not 0.317 <= t <= 0.742:
            self.slide(q, staff, "hand_l")
        if q.death:
            self.slide(q, staff, "hand_r")
        m = g == "silks"
        # Gravity bends horsehair below the rotating collar. A travelling
        # wave runs from its root to the free ends after the stop.
        x, y, z = p[m].T
        f = np.clip((2.151 - z) / 0.238, 0, 1.12)
        wind = (2 if q.move else 3) * q.c - 4 * f + 18 * x
        amp = (0.031 if q.move else 0.016) * (1 - q.fall)
        points = staff(p[m])
        drop = V([0.0, 0.0, -1]) + staff.r[:, 2]
        points += f[:, None] ** 1.6 * (0.078 * drop)
        points[:, 0] += f * amp * np.cos(wind)
        points[:, 1] += f * (amp * np.sin(wind) + 0.079 * q.hit)
        q.u[m] = points
        q.v[m] = n[m] @ staff.r.T
        if q.death:
            q.u[m, 2] = np.maximum(q.u[m, 2], 0.004)
        return q.u, unit(q.v)


if __name__ == "__main__":
    from field import bake

    stage = Path(sys.argv[-1])
    capture().bind(stage)
    bake(stage, stage / "issued", "Spear", animation=Pike(stage), roster={"Spear": ASSET})

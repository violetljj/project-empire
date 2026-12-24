"""Blender -b -P ji_motion.py -- <stage>. Catch, press the low crescent, recover."""

import sys
from math import cos, sin
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from motion import Character
from motion_arms import STAFF, spear
from motion_math import Bone, V, mix, rx, rz, smooth
from qiang_field import Pike
from spear_cast import capture, two_hands

ASSET = "v2_halberdier_east_asia"


class TwinMoons(Pike):
    def set_point(self, q):
        # Load the pole a little higher than the light infantry. Turn both
        # cutting edges into the plane of the descending thrust BEFORE the catch.
        if q.brace:
            ready = 1.0
            moment = V(
                [
                    -0.255 + 0.007 * sin(q.c),
                    -0.113 + 0.006 * cos(q.c),
                    1.053 + 0.014 * sin(q.c),
                ]
            )
            yaw = 0.388 + 0.019 * sin(q.c)
            tilt = 1.067 + 0.022 * cos(q.c)
            reach = 0.408
        else:
            ready = q.pulse(0.006, 0.306, 0.737, 0.989)
            press = q.pulse(0.54, 0.626, 0.644, 0.766)
            yaw = 0.377 * ready - 0.227 * q.hit - 0.056 * press
            tilt = 0.085 + 1.074 * ready + 0.404 * q.hit + 0.083 * press
            moment = mix(q.chest(STAFF), V([-0.291, -0.044, 1.059]), ready)
            moment += (
                V([0.017, -0.37, 0.007]) * q.hit + V([0.015, 0.042, -0.023]) * press
            )
            moment[2] = max(moment[2], 1.154 * cos(tilt) + 0.017)
            reach = 0.435 - 0.144 * q.hit - 0.073 * q.pulse(0.56, 0.679, 0.746, 0.851)
        frame = rz(yaw) @ rx(tilt)
        staff = Bone(STAFF, moment, frame @ rz(1.317 * ready))
        q.apply(q.g == "prop_r", staff)
        t = q.t
        if q.brace:
            q.t = 0.5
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
        q.t = t
        return staff

    def pose(self, p, n, g, role, clip, t):
        u, v = super().pose(p, n, g, role, clip, t)
        q = Character(p, n, g, role, clip, t)
        if q.death:
            # The haft rolls on release. Let the fork land flat instead
            # of compressing one recurve into a blade buried in the ground.
            dropped = spear(q)
            free = smooth(0.038, 0.729, t)
            staff = Bone(STAFF, dropped(STAFF), dropped.r @ rz(0.87 * free))
            m = g == "prop_r"
            u[m], v[m] = staff(p[m]), n[m] @ staff.r.T
        # Feathers stream aft and splay on landing. Distance down the vane
        # sets phase lag; the root remains inside the brow band.
        m = (g == "head") & (np.abs(p[:, 0]) > 0.085) & (p[:, 2] > 1.78)
        x, y, _ = p[m].T
        f = smooth(0.034, 0.356, y)
        wave = (2 if q.move else 1) * q.c - 4.3 * f
        u[m, 0] += np.sign(x) * f * (0.014 * np.sin(wave) + q.fall * 0.081)
        u[m, 2] += f * (1 - q.fall) * (0.024 * np.cos(wave) - 0.067 * q.hit)
        u[m, 1] += f * 0.035 * q.hit
        if q.death:
            u[m, 2] = np.maximum(u[m, 2], 0.004)
        # Roll the outsole over its own toe rather than the shorter V2 foot.
        for side in ("foot_l", "foot_r"):
            foot = g == side
            u[foot, 2] += max(0.0, 0.0002 - u[foot, 2].min())
        return u, v


if __name__ == "__main__":
    from field import bake

    stage = Path(sys.argv[-1])
    capture().bind(stage)
    bake(
        stage,
        stage / "issued",
        "Spear",
        animation=TwinMoons(stage),
        roster={"Spear": ASSET},
    )

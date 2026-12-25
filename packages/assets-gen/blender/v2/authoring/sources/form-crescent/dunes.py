"""The two camel mounts pace laterally. Preserve wrist, hand and blade as one rigid frame."""

from types import SimpleNamespace
from unittest.mock import patch

import cavalier_motion
import falcon_cut
import mounted_shot
import numpy as np
import palfrey
from motion_math import Bone, rx, rz, smooth


def rider(r):
    def plan(anim):
        chest, head, chain = falcon_cut.cut(anim)
        # Upright court draw and a lower travelling guard. Ease to the calibrated
        # contact stroke before it reaches the target. Both palms remain locked.
        quiet = 1 - anim.pulse(0.0, 0.283, 0.812, 1.0) if anim.attack else 1
        if anim.charge:
            quiet = 0
        if anim.recoil:
            quiet = smooth(0.29, 1.0, anim.t)
        hand = -0.138 if r.code == "Hilal" else 0.218
        rotation = rz(quiet * (-0.092 if r.code == "Naqa" else 0.048)) @ rx(
            hand * quiet
        )
        a = chest(cavalier_motion.ARMS[-1][0])
        fitted = tuple(
            Bone(a, a + rotation @ (part(a) - a), rotation @ part.r) for part in chain
        )
        anim.reins = cavalier_motion.bones(anim, chest, 1)[-1]
        return chest, head, fitted

    def clothes(a):
        mounted_shot.dress(a, plan)

    def pose(p, n, g, role, clip, t):
        if r.code == "Rih":
            return falcon_cut.pose(p, n, g, role, clip, t)
        with patch.object(cavalier_motion, "dress", clothes):
            xyz, normals = palfrey.pose(p, n, g, role, clip, t)
        if clip != "death":
            tail = np.char.startswith(g, "Chest | Wolf tails")
            y = p[tail, 1]
            w = smooth(0.151, 0.714, y)
            force = 0.163 if clip in ("charge", "run") else 0.055
            xyz[tail, 2] += (
                force * w * (0.54 + 0.46 * np.cos(2 * np.pi * t - 8.161 * y))
            )
            xyz[tail, 0] += 0.076 * w * np.sin(2 * np.pi * t - 8 * y)
        return xyz, normals

    return SimpleNamespace(pose=pose, seconds=palfrey.seconds)

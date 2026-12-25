"""Near-synchronous ipsilateral gait. Animation cycle length matches the Knight stride contract."""

from math import cos, pi, sin
from unittest.mock import patch

import canter
import caravan
import cavalier_motion
import numpy as np
from motion_math import Bone, V, rz, smooth, unit

seconds = canter.seconds


def pads(anim, side, fore):
    # Hind pads touch first. Smoothstep plus a Hermite tangent preserves foot velocity at lift.
    delay = (0.091 if anim.walk else 0.051) if fore else 0.0
    phase = (anim.t - delay - (0.5 if side > 0 else 0.0)) % 1
    plant = 0.475 if anim.walk else 0.338
    if phase <= plant:
        return anim.travel * (phase - plant * 0.5), 0.0, 0.0, 0.0, 0.0
    a = (phase - plant) / (1 - plant)
    y = anim.travel * (
        plant * (0.5 - smooth(0, 1, a)) + (1 - plant) * a * (1 - a) * (1 - 2 * a)
    )
    wave = sin(pi * a) ** 2
    return (
        y,
        (0.093 if anim.walk else 0.192) * wave,
        0.509 * wave * (0.47 + cos(pi * a)),
        0.029 * wave,
        0.739 * wave,
    )


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip not in ("recoil", "death"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    if a.move:
        center = V([0, 0, 1.26])
        # Counter the sharp crest of the two-beat northern gait with a gentler rolling sway.
        a.back = Bone(
            center,
            a.back(center)
            + V([-0.011 * sin(a.c), 0.009 * sin(2 * a.c), -0.009 * cos(2 * a.c)]),
            a.back.r @ rz(-0.013 * sin(a.c)),
        )
    with patch.object(caravan, "pace", pads):
        caravan.gait(a)
    # Restore the dropped neck after limb weighting. No throat vertex may
    # follow a foreleg when the carpus lifts across the brisket.
    mask = (
        a.ispart("torso", "mane", "collar") & (a.p[:, 1] < -0.806) & (a.p[:, 2] > 0.958)
    )
    y, z = a.p[mask, 1], a.p[mask, 2]
    root = smooth(-0.806, -1.241, y)
    jaw = smooth(1.703, 2.008, z)
    a.blend(mask, [a.back, a.neck, a.muzzle], [1 - root, root * (1 - jaw), root * jaw])
    cavalier_motion.dress(a)
    m = np.char.startswith(groups, "Bridle • Lead")
    w = smooth(-1.54, -0.498, a.p[m, 1])
    a.blend(m, [a.muzzle, a.reins], [1 - w, w])
    a.u[m, 2] += 0.038 * np.sin(pi * w) + 0.036 * w * (1 - w) * sin(a.wave)
    if a.death:
        a.drop()
    return a.u, unit(a.v)

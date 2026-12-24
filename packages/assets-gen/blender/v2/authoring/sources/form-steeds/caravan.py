"""Lateral gait: hind starts first, fore on the same side follows by 7%.
The long neck uses three pivots rather than the horse's high, straight crest.
"""

from math import cos, pi, sin

import canter
import canter_legs
import cavalier_motion
import numpy as np
from motion_math import Bone, V, rx, rz, smooth, unit

seconds = canter.seconds


def pace(anim, s, fore):
    offset = (0.5 if s > 0 else 0.0) + (
        (0.113 if anim.walk else 0.067) if fore else 0.0
    )
    stance = 0.48 if anim.walk else 0.346
    phase = (anim.t - offset) % 1
    span = anim.travel * stance
    if phase <= stance:
        return span * (phase / stance - 0.5), 0.0, 0.0, 0.0, 0.0
    t = (phase - stance) / (1 - stance)
    wave = sin(pi * t) ** 2
    y = span * (0.5 - smooth(0.0, 1.0, t)) + anim.travel * (1 - stance) * t * (
        1 - t
    ) * (1 - 2 * t)
    return (
        y,
        (0.108 if anim.walk else 0.184) * wave,
        0.62 * wave * (0.55 + cos(t * pi)),
        0.028 * wave,
        0.825 * wave,
    )


def gait(a):
    # Upper sway opposes loaded pads, balanced by a small nod of the skull.
    if a.move:
        sway = sin(a.c - 0.2)
        b = V([0.0, 0.0, 1.27])
        a.back = Bone(
            b,
            a.back(b) + V([0.043 * sway, 0, 0.018 * cos(2 * a.c)]),
            a.back.r @ rz(0.027 * sway),
        )
    root = V([0.0, -0.653, 1.251])
    jaw = V([0.0, -1.328, 1.921])
    a.neck = Bone(
        root,
        a.back(root),
        a.back.r @ rx(0.048 * sin(a.wave) + 0.049 * a.hit - 0.053 * a.rear),
    )
    a.muzzle = Bone(
        jaw,
        a.neck(jaw),
        a.neck.r
        @ rx(0.040 * sin(a.wave + 0.09) - 0.065 * a.rear)
        @ rz(0.044 * sin(a.c)),
    )
    a.apply(slice(None), a.back)
    neck = a.ispart("mane", "torso", "eyes", "collar")
    y, z = a.p[neck, 1], a.p[neck, 2]
    u = smooth(-0.724, -1.204, y) * smooth(0.933, 1.19, z)
    v = smooth(1.676, 2.02, z)
    a.blend(neck, [a.back, a.neck, a.muzzle], [1 - u, u * (1 - v), u * v])
    m = a.ispart("tail")
    a.u[m, 0] += 0.099 * smooth(1.26, 0.44, a.p[m, 2]) * np.sin(a.wave + a.p[m, 2])
    previous = canter_legs.pattern
    try:
        canter_legs.pattern = pace
        canter_legs.skin(a)
    finally:
        canter_legs.pattern = previous


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    gait(a)
    cavalier_motion.dress(a)
    # Keep both ends constrained, but let the two leather leads clear the
    # anterior hump. Unlike a horse, the bridle attachment lies 1.7m forward.
    m = np.char.startswith(groups, "Bridle • Lead")
    _x, y, _z = a.p[m].T
    w = smooth(-1.54, -0.498, y)
    a.blend(m, [a.muzzle, a.reins], [1 - w, w])
    a.u[m, 2] += 0.137 * np.sin(pi * w) + 0.035 * w * (1 - w) * sin(a.wave)
    if a.death:
        a.drop()
    return a.u, unit(a.v)

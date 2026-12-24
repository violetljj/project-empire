"""High guard, slicing descent and point extension. +Z is up, -Y is downrange."""

from math import atan2, pi

import numpy as np
from motion_arms import STAFF
from motion_math import Bone, V, mix, rx, ry, rz
from spear_cast import two_hands


def apply_arms(q, hand):
    # Edge normal in the resting mesh is (-.957,+.290,0). Align it with
    # the tangent d(axis)/d(pitch), so the crescent leads the descending cut.
    ready = q.pulse(0.008, 0.305, 0.745, 0.984)
    strike = q.pulse(0.28, 0.558, 0.604, 0.831)
    sweep = q.pulse(0.26, 0.606, 0.648, 0.854)
    tilt = 0.085 + 0.81 * ready + 0.736 * sweep
    yaw = 0.381 * ready - 0.243 * strike
    edge = pi / 2 + atan2(0.29, 0.957)
    frame = rz(yaw) @ rx(tilt)
    moment = mix(q.chest(STAFF), V([-0.339, -0.044, 1.239]), ready)
    moment += V([0.063, -0.351, -0.132]) * strike
    moment[2] = max(moment[2], 1.1538 * np.cos(tilt) + 0.017)
    pole = Bone(STAFF, moment, frame @ rz(edge * ready))
    q.apply(q.g == "prop_r", pole)
    orientation = hand["orientation"] @ (rx(0.193) @ ry(0.089) @ rx(-0.170))
    reach = 0.427 - 0.093 * strike - 0.068 * q.pulse(0.56, 0.69, 0.753, 0.842)
    return two_hands(q, hand, orientation, moment, frame, yaw, tilt, ready, reach)

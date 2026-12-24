"""Rider in metres, Z up. Preserve bone lengths, not a world-space sword path."""

import numpy as np
from motion_math import X, Z, align, rx, rz, unit

SOURCE_GRIP = np.array([-0.5027, -0.3174, 2.0119])
SOURCE_WRIST = np.array([-0.5263, -0.2216, 2.0038])
SOURCE_AXIS = unit(np.array([0.037, 0.091, 1.0]))
REIN = (0.1459, -0.4044, 1.8749)
HEAD = (0.0, -0.069, 2.341)
SHOULDER = np.array([-0.1939, -0.0121, 2.2076])
UPPER = np.linalg.norm(SHOULDER - [-0.341, -0.066, 1.973])
FORE = np.linalg.norm(SOURCE_WRIST - [-0.341, -0.066, 1.973])
CANT = 0.22
LENGTH = 1.006
CURVE = 0.119
SWEEP = 0.044


def grip_frame(pitch, yaw):
    return rz(yaw) @ rx(pitch) @ rz(-0.24) @ align(SOURCE_AXIS, Z)


def arm_frame(upper, fore_pitch, fore_yaw, bend, turn):
    """The fist follows the forearm. Only bend/turn are wrist rotations."""
    e = unit(np.array(upper)) * UPPER
    w = rz(fore_yaw) @ rx(fore_pitch) @ np.array([0.0, -FORE, 0.0])
    return e, w, grip_frame(fore_pitch + bend, fore_yaw + turn)


READY = (-0.705, -0.26, -0.88)
BIND = (READY, 0.094, -0.124, 0.385, 0.113)
elbow, fore, PALM = arm_frame(*BIND)
ELBOW = SHOULDER + elbow
WRIST = ELBOW + fore
GRIP = WRIST + PALM @ (SOURCE_GRIP - SOURCE_WRIST)
SHAFT = PALM @ SOURCE_AXIS
GUARD = PALM @ unit(np.cross(X, SOURCE_AXIS))
BLADE = np.cos(CANT) * SHAFT + np.sin(CANT) * GUARD
EDGE = np.cos(CANT) * GUARD - np.sin(CANT) * SHAFT

ARMS = {
    -1: (SHOULDER, ELBOW, WRIST),
    1: ((0.1939, -0.0121, 2.2076), (0.279, -0.095, 1.953), (0.2036, -0.323, 1.8758)),
}

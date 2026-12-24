"""Stations of the three-shot magazine, in the shared rig's right-handed frame."""

import numpy as np
from motion_math import rx, rz

GRIP = np.array([-0.135, -0.309, 1.177])
REST = rz(0.81) @ rx(0.109)
FRONT = 0.257
PIVOT = np.array([0, 0, 0.108])
WIDTH = 0.412
TIP = 0.398
CATCH = 0.036
STRING = 0.154
DRAW = 0.391

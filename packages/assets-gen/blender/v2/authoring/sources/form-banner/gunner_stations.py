"""Fitting datum of the Ember Swallow arquebus (metres, +Z up)."""

import numpy as np
from motion_math import rx, rz

GRIP = np.array([-0.135, -0.309, 1.177])
REST = rz(0.81) @ rx(0.109)
FRONT = 0.268
PIVOT = np.array([-0.044, -0.044, 0.104])
MUZZLE = 0.858
BUTT = 0.162
BORE = 0.129
ROLE = "Gunner"
ASSET = "v2_hand_cannoneer_west_europe"

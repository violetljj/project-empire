"""Z-up metre stations in the assembled reference pose."""

import numpy as np
from motion_math import rx, rz

GRIP = np.array([-0.135, -0.309, 1.177])
REST = rz(0.81) @ rx(0.109)
FRONT = 0.268
CATCH = 0.029
NOCK = 0.455
STRING = 0.169
WIDTH = 0.469
TIP = 0.429
WINCH = np.array([-0.064, -0.104, 0.084])

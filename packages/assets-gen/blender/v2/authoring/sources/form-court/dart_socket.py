"""Hand and back sockets for the skirmisher, in the atelier's Z-up frame."""

import numpy as np
from march_arms import POINTS, frame
from motion_math import unit

LEFT = POINTS[True, 1][3]
_, _, WRIST, OLD, INVERTED = POINTS[True, -1]
AXIS = unit(np.array([-0.115, -0.604, 0.788]))
HAND = frame(AXIS, [-0.32, -0.84, -0.52]) @ frame(-INVERTED, OLD - WRIST).T
GRIP = WRIST + HAND @ (OLD - WRIST)
SPARES = [
    (np.array([0.038, 0.177, 1.266]), unit(np.array([0.212, 0.144, 0.98]))),
    (np.array([0.091, 0.178, 1.251]), unit(np.array([0.292, 0.139, 0.97]))),
]

"""Tower guard: align the mace with the thumb side, not through the little finger."""

import numpy as np
from march_arms import POINTS, frame
from motion_math import unit

_, _, WRIST, OLD, REVERSE = POINTS[True, -1]
AXIS = unit(np.array([-0.19, -0.805, 0.55]))
HAND = frame(AXIS, [-0.22, -0.63, -0.79]) @ frame(-REVERSE, OLD - WRIST).T
GRIP = WRIST + HAND @ (OLD - WRIST)

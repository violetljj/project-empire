"""Hussar arm stations in author metres. Front is -Y. Keep cuff and fist together."""

import numpy as np

V = np.array


def unit(v):
    return v / np.linalg.norm(v)


ARMS = {
    -1: V([[-0.1939, -0.0121, 2.2076], [-0.392, -0.064, 2.003], [-0.458, -0.292, 2.056]]),
    1: V([[0.1939, -0.0121, 2.2076], [0.279, -0.095, 1.953], [0.2036, -0.323, 1.8758]]),
}
# Angled channel through fist. EDGE points at the cutting bevel, not the spine.
AXIS = unit(V([-0.035, -0.632, 0.774]))
EDGE = unit(np.cross(V([1.0, 0.0, 0.0]), AXIS))
FLAT = np.cross(AXIS, EDGE)
GRIP = ARMS[-1][2] + EDGE * 0.073 + AXIS * 0.061 + FLAT * 0.006
REIN = V([0.1459, -0.4044, 1.8749])

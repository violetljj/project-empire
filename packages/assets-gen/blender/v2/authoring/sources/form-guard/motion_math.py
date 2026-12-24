"""Authoring-space FK and analytic elbow/knee solver. Metres, +Z up, -Y forward."""

from math import cos, sin

import numpy as np

V = np.array
I = np.eye(3)
X, Y, Z = I
O = np.zeros(3)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def smooth(lo, hi, x):
    r = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return r * r * (3.0 - 2.0 * r)


def mix(a, b, t):
    return a + t * (b - a)


def rx(a):
    c, s = cos(a), sin(a)
    return V([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def ry(a):
    c, s = cos(a), sin(a)
    return V([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def rz(a):
    c, s = cos(a), sin(a)
    return V([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def align(v, d):
    """Shortest rotation sending v to d."""
    u, w = unit(v), unit(d)
    x, y, z = np.cross(u, w)
    k = V([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    return I + k + k @ k / max(1.0e-8, 1.0 + u @ w)


class Bone:
    def __init__(self, source=O, target=O, r=I):
        self.r = r
        self.d = target - r @ source

    def __call__(self, p):
        return p @ self.r.T + self.d


def chain(limb, start, end, pole, parent):
    """Return a pair of rigid transforms. Anchor the far joint at the prop,
    under the vambrace, allowing a small amount of reach at full extension."""
    a, b, c = limb
    x, y = np.linalg.norm(a - b), np.linalg.norm(b - c)
    d = end - start
    l = np.linalg.norm(d)
    axis = unit(d)
    delta = (x * x - y * y + l * l) / (2 * max(l, 1.0e-6))
    perp = unit(pole - (pole @ axis) * axis)
    joint = start + delta * axis + np.sqrt(max(0, x * x - delta * delta)) * perp
    upper = align(parent @ (b - a), joint - start) @ parent
    fore = align(parent @ (c - b), end - joint) @ parent
    return Bone(b, joint, upper), Bone(c, end, fore)


def limbs(s, man):
    if man:
        leg = V([[s * 0.1115, 0.0048, 0.956], [s * 0.1203, -0.0435, 0.5177], [s * 0.1359, -0.0234, 0.0727]])
        arm = V([[s * 0.1939, -0.0201, 1.4296], [0.2589, 0.0099, 1.1797], [0.3125, -0.0501, 0.9242]])
        if s < 0:
            arm[1:] = [[-0.2729, -0.0003, 1.1827], [-0.3697, -0.2484, 1.1542]]
    else:
        leg = V(
            [[s * 0.098, -0.0193, 0.8631], [s * 0.1059, -0.0627, 0.4689], [s * 0.1199, -0.0447, 0.0702]]
        )
        arm = V([[s * 0.1601, -0.0209, 1.3273], [0.2347, -0.0022, 1.0941], [0.3499, -0.185, 1.0374]])
        if s < 0:
            arm[1:] = [[-0.2215, 0.0075, 1.0912], [-0.2662, -0.0426, 0.8782]]
    return arm, leg

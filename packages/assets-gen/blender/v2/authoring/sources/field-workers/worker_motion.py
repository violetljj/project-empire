"""Common field hand motion set. Blender metres, Z up, -Y facing.

The fitted tool is a wrist-local solid, not bound to the head, belt or
environment. All three tools share the same wood/iron UV islands; unarmed
clips fold them to a single point inside the hand. Each pose is independent.
"""

from math import cos, sin, tau
import numpy as np
import stride
import tasks as work
from stride import smooth

seconds = dict(
    idle=5.0, walk=20 / 30, gather=84 / 30, build=54 / 30, mine=78 / 30, forage=74 / 30, attack=34 / 30, death=44 / 30
)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-8)


# Reconstruct the authoring basis, including the lens correction on the axe.
hub = np.array([-160.0, -65.0, 348.0]) * 0.00185
grip = np.array([-131.0, -8.0, 436.0]) * 0.00185
up = unit(np.array([0.272, 0.513, 0.814]))
side = -unit(np.cross(up, [0.645, 0.615, -0.54]))
out = -np.cross(side, up)
frame = np.column_stack([out, side, up])


def reprofile(q, kind):
    """Forging profiles in blade, cheek, socket coordinates, millimetres."""
    x, y, z = q.T
    if kind == "mine":
        # Twin tapered tines swept back towards the user's knuckles.
        extent = np.interp(
            x,
            [-33.0, -24.0, -9.0, 1.0, 35.0, 72.0, 128.0, 140.0],
            [-201.0, -178.0, -45.0, 0.0, 54.0, 119.0, 215.0, 224.0],
        )
        a = abs(extent) / np.where(extent < 0, 201.0, 224.0)
        length = np.minimum(a, 1.0)
        w = np.interp(length, [0.0, 0.14, 0.42, 0.79, 1.0], [1.0, 0.95, 0.63, 0.45, 0.08])
        height = np.interp(length, [0.0, 0.14, 0.42, 0.79, 1.0], [1.0, 0.98, 0.58, 0.29, 0.046])
        return np.column_stack([extent, y * w, z * height + 62 * length**1.85])
    if kind == "build":
        # Crosspeen mallet: bevelled poll, full cheek and a peaked back.
        extent = np.interp(
            x,
            [-33.0, -30.0, -21.0, -5.0, 23.0, 54.0, 86.0, 126.0, 142.0],
            [-96.0, -91.0, -78.0, -21.0, 22.0, 50.0, 76.0, 91.0, 95.0],
        )
        w = np.interp(
            x,
            [-33.0, -28.0, -5.0, 24.0, 40.0, 54.0, 75.0, 92.0, 130.0],
            [1.29, 1.46, 1.19, 1.12, 1.46, 1.85, 2.1, 1.96, 1.41],
        )
        h = np.interp(
            x,
            [-33.0, -28.0, -5.0, 23.0, 40.0, 53.0, 75.0, 92.0, 136.0],
            [0.87, 1.0, 1.0, 0.92, 0.91, 0.89, 0.76, 0.7, 0.55],
        )
        return np.column_stack([extent, y * w, z * h])
    return q


def tool_shape(p, n, head, kind):
    a = (p - hub) @ frame
    b = n @ frame
    if kind in ("mine", "build"):
        q = a[head] * 1000
        m = np.stack([(reprofile(q + r, kind) - reprofile(q - r, kind)) / 0.04 for r in np.eye(3) * 0.02], axis=1)
        a[head] = reprofile(q, kind) * 0.001
        # n' = J^-T n under the non-uniform smithing warp.
        b[head] = unit((np.linalg.inv(m) @ b[head, :, None])[..., 0])
    # Maintain a completely rigid socket, extend only the section of haft
    # beyond the fist. Tuck the cutting edge toward the working plane.
    length, angle = {"mine": (0.232, 0.69), "build": (0.063, 0.72)}.get(kind, (0.131, 0.31))
    stretch = smooth(0.154, 0.055, a[:, 2])
    a[:, 2] -= stretch * length
    c, s = np.cos(angle * stretch), -np.sin(angle * stretch)
    for value in (a, b):
        if kind == "build":
            value[head, :2] *= -1
        x, y = value[:, :2].T.copy()
        value[:, 0], value[:, 1] = c * x - s * y, s * x + c * y
    return hub + a @ frame.T, b @ frame.T


class Rig:
    def __init__(self, p, n, groups):
        self.source = (p, n, groups)
        names, ids = np.unique(groups, return_inverse=True)

        def mask(prefix):
            return np.char.startswith(names, prefix)[ids.ravel()]

        self.tool = mask("Hatchet")
        self.hand = mask("Hand") & (p[:, 0] < 0) & (p[:, 2] < 0.884)
        self.center = p[self.hand].mean(0)
        self.fit = (p[self.hand] - self.center).T
        self.tools = {}
        for kind in ("gather", "build", "mine"):
            self.tools[kind] = tool_shape(p[self.tool], n[self.tool], mask("Hatchet • forged")[self.tool], kind)
        # Elongate the curled fingers into a looser half open hand.
        self.open = p.copy()
        u = self.open[self.hand]
        s = smooth(0.892, 0.812, u[:, 2])
        A = grip
        T = np.array([0.286, 0.607, 0.741])
        O = np.array([-0.958, 0.18, 0.221])
        W = -np.cross(O, T)
        _, O0, W0 = ((u - A) @ np.column_stack([T, O, W]) * 1000).T
        curl = smooth(18, -20, O0) * smooth(7, -14, W0)
        thumb = smooth(14, -18, O0) * smooth(43, 22, W0) * (1.0 - smooth(1, -11, W0))
        u += (s * curl)[:, None] * (O * 0.014 - T * 0.011 - W * 0.009)
        u += (s * thumb)[:, None] * (O * 0.018 - T * 0.011 + W * 0.003)
        u[:, 0] += s * (0.006 - 0.13 * (u[:, 0] + 0.241))
        u[:, 1] -= s * (0.008 + 0.08 * (u[:, 1] + 0.017))
        u[:, 2] -= s * (0.003 + 0.12 * (0.847 - u[:, 2]))
        self.open[self.hand] = u
        self.open[self.tool] = self.center
        self.arms = stride.Fit(self.open, groups).chains

    def swing(self, u, v, t):
        # Legacy stride balances a permanent axe by stiffening one side.
        # Both wrists are free now; give both arms an opposing pendulum
        # in the walking torso frame, with the elbow leading on recovery.
        phase = t * tau
        strike = 2 * phase - 2.22
        offset = np.array([-0.024 * sin(phase + 0.074), 0.007 * sin(strike - 0.12), -0.063 - 0.029 * cos(strike)])
        torso = (-0.159 * cos(phase + 0.371), 0.042 * sin(phase + 0.29), 0.138 + 0.019 * cos(strike - 0.64))
        for side, inds, _, shoulder, elbow, wrist in self.arms:
            x = self.open[inds].copy()
            n = self.source[1][inds].copy()

            def rotate(axis, pivot, angle):
                j, k = (axis + 1) % 3, (axis + 2) % 3
                c, s = np.cos(angle), np.sin(angle)
                a, b = x[:, j] - pivot[j], x[:, k] - pivot[k]
                x[:, j], x[:, k] = pivot[j] + a * c - b * s, pivot[k] + a * s + b * c
                a, b = n[:, j].copy(), n[:, k].copy()
                n[:, j], n[:, k] = a * c - b * s, a * s + b * c

            swing = side * cos(phase + 0.244 + side * 0.017)
            follow = side * cos(phase - 0.246)
            flex = 0.185 - 0.469 * swing
            bend = -0.715 - 0.166 * follow
            lift = 0.078 + 0.034 * sin(phase + 0.44) * side
            turn = -0.078 * side - 0.076 * max(swing, 0) * side
            hand = -0.018 + 0.116 * side * cos(phase - 0.89)
            x[:, 2] += shoulder * (0.013 * follow)
            rotate(0, (side * 0.237, 0.011, 0.893), hand * wrist)
            rotate(0, (side * 0.185, 0.023, 1.122), bend * elbow)
            pivot = (side * 0.149, 0.017, 1.359)
            rotate(1, pivot, -side * lift * shoulder)
            rotate(0, pivot, flex * shoulder)
            rotate(2, pivot, turn * shoulder)
            rotate(2, (0.0, 0.0, 1.014), torso[0])
            rotate(1, (0.0, 0.0, 1.014), torso[1])
            rotate(0, (0.0, 0.0, 0.98), torso[2])
            u[inds], v[inds] = x + offset, n

    def equip(self, u, v, kind):
        center = u[self.hand].mean(0)
        if kind in ("gather", "build", "mine", "attack"):
            a, b = self.tools["gather" if kind == "attack" else kind]
            l, _, r = np.linalg.svd(self.fit @ (u[self.hand] - center))
            R = l @ r
            u[self.tool] = (a - self.center) @ R + center
            v[self.tool] = b @ R
        else:
            u[self.tool] = center
        return u, v


_last = None


def pose(p, n, groups, k, t):
    global _last
    if _last is None or any(a is not b for a, b in zip((p, n, groups), _last.source)):
        _last = Rig(p, n, groups)
    rig = _last
    if k in ("idle", "walk", "death"):
        u, v = stride.pose(rig.open, n, groups, k, t)
        if k == "walk":
            rig.swing(u, v, t)
    elif k in seconds:
        u, v = work.pose(rig.open if k == "forage" else p, n, groups, k, t)
    else:
        raise ValueError("Unknown worker clip: " + k)
    return rig.equip(u, v, k)

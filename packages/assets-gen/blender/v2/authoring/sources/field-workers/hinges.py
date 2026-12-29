"""Work rig and slope-limited phase interpolation."""

import numpy as np


def smooth(a, b, t):
    u = (t - a) / (b - a)
    u = np.clip(u, 0.0, 1.0) if isinstance(u, np.ndarray) else min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def stroke(t, a, b, c):
    return smooth(a, b, t) - smooth(b, c, t)


class Fit:
    def __init__(self, p, groups):
        self.p = p
        self.groups = groups
        x, y, z = p.T
        u = np.abs(x)
        g = np.asarray(groups)
        names, id = np.unique(g, return_inverse=True)
        id = id.ravel()

        def matches(*part):
            return np.array([str(k).startswith(part) for k in names])[id]

        sleeves = matches(
            "04   /",
            "Rolled edge.078",
            "Rolled edge.079",
            "Rolled edge.080",
            "Rolled edge.081",
            "Rolled edge.082",
            "Rolled edge.083",
            "Rolled edge.084",
            "Rolled edge.085",
            "Rolled edge.086",
            "Rolled edge.087",
            "Running stitch.03",
            "Running stitch.040",
            "Running stitch.041",
        )
        arm = sleeves | matches("Nail", "Hand", "Hatchet")
        shoe = matches("Shoes |")
        self.braid = matches("Three-way", "Chestnut", "Ribbon", "Loose ends")
        self.hood = matches("Kerchief", "Selvedge")
        self.cloth = (z < 1.075) & ~(arm | shoe | matches("Pouch", "Girdle"))
        self.hips = smooth(0.11, 0.84, z)
        self.hips[arm] = 1
        self.hips[shoe] = 0
        self.chest = smooth(0.85, 1.23, z)
        self.chest[arm] = 1
        self.head = smooth(1.393, 1.471, z)
        self.head[self.hood] = 1
        self.chains = []
        for side in (-1, 1):
            ai = np.flatnonzero(arm & (x * side > 0))
            si = np.flatnonzero(shoe & (x * side > 0))
            # Anchor the inside of the gathered sleeve to the yoke, allowing
            # cloth on the outside to travel around the shoulder capsule.
            shoulder = np.maximum(smooth(1.393, 1.24, z[ai]), smooth(0.107, 0.183, u[ai]))
            elbow = smooth(1.187, 1.065, z[ai])
            wrist = smooth(0.966, 0.884, z[ai])
            wrist[matches("Hatchet")[ai]] = 1
            self.chains.append((side, ai, si, shoulder, elbow, wrist))
        self.all = slice(None)
        self.cheeks = smooth(1.338, 1.28, z)
        self.under = smooth(1.05, 0.18, z) * self.cloth
        self.left = smooth(-0.138, 0.138, x)
        self.tool = matches("Hatchet")
        self.purse = matches("Pouch")
        self.waist = np.where(arm | shoe, 0, smooth(0.21, 0.74, z) * smooth(1.28, 0.92, z))


def sample(t, keys):
    # Slope-limited cubic through force, follow-through and recovery poses.
    # Explicit near-contact keys keep the cutting arc fast without overshoot.
    table = np.asarray(keys)
    ts = table[:, 0]
    values = table[:, 1:]
    i = max(0, min(len(ts) - 2, np.searchsorted(ts, t) - 1))
    d = np.diff(values, axis=0) / np.diff(ts)[:, None]
    v = np.zeros_like(values)
    left, right = d[:-1], d[1:]
    same = left * right > 0
    v[1:-1][same] = (2 * left * right)[same] / (left + right)[same]
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    return (
        values[i]
        + (values[i + 1] - values[i]) * u * u * (3 - 2 * u)
        + (ts[i + 1] - ts[i]) * u * (1 - u) * ((1 - u) * v[i] - u * v[i + 1])
    )

"""Shape pass for the projected field silhouettes, before fitting and baking."""

import numpy as np


def silhouette(name, p, role):
    x, y, z = p.T
    if name.startswith("Upper arm"):
        # A higher fan over the shield shoulder, shorter over the sword.
        flare = 0.25 if role == "Warden" and x.mean() > 0 else 0.11
        z0 = 2.08 if role == "Knight" else 1.36
        y0 = y.mean()
        x += flare * (x - np.sign(x) * 0.157)
        y += flare * (y - y0)
        z += flare * np.maximum(z - z0, 0)
    elif name.startswith("Panache"):
        flow = np.clip((y + 0.06) * 3.3, 0, 1)
        x += flow * (0.28 * x - 0.06)
        z += flow * (0.3 * (z - 2.55) + 0.045)
        y += 0.21 * flow**2
    elif name.startswith("Lance"):
        # Move length from behind the gauntlet to the striking end.
        # Leave the turned stop collars and 31.6 mm grip untouched.
        axis = np.array([0.037, 0.091, 1.0])
        axis /= np.linalg.norm(axis)
        if "shaft" in name:
            station = (p - [-0.5027, -0.3174, 2.0119]) @ axis
            shift = (
                np.clip((station - 0.41) / 0.123, 0, 1) * 0.59
                + np.clip((-station - 0.17) / 1.48, 0, 1) * 0.65
            )
            p += shift[:, None] * axis
            return p
        p += 0.59 * axis
        y = y - 0.59 * axis[1]
        x = x - 0.59 * axis[0]
        # Extend along the current fly direction. Pin both staff ties.
        fly = np.clip((y + 0.22) * 0.8 + (x + 0.462) * 0.56, 0, 1)
        p[:, 1] += fly * 0.33
        p[:, 0] += fly * 0.19
        z -= fly**2 * 0.19
    elif "bonnet" in name:
        top = np.clip((z - 1.688) * 9, 0, 1)
        x += top * (0.23 * x - 0.044)
        y += 0.024 * top
        z += top * (0.032 + 0.22 * x)
    elif "mantle" in name:
        hang = np.clip((1.43 - z) * 4.7, 0, 1)
        x += 0.08 * hang * x
        z -= hang * (0.041 - 0.16 * x + 0.014 * np.sin(31 * x + 12 * y))
    return p

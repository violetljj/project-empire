"""Art-directed plane and volume corrections in metrical rest space."""

import numpy as np


def fall(x):
    return np.exp(-x * x)


def planes(v, female):
    x, y, z = v.T.copy()
    cheek, temple = np.abs(x), v[6785, 2]
    chin = v[5162, 2]

    def brush(at, depth, hi, sx, sy, sz):
        return fall((cheek - at) / sx) * fall((y - depth) / sy) * fall((z - hi) / sz)

    # Brow shelves, zygoma, masseter, chin. Leave mouth and eyelid edge loops alone.
    jaw = brush(0.048, -0.094, chin + 0.016, 0.023, 0.055, 0.029)
    side = brush(0.053, -0.12, temple - 0.024, 0.023, 0.039, 0.017)
    hollow = brush(0.047, -0.115, temple - 0.049, 0.022, 0.038, 0.018)
    point = brush(0, -0.14, chin, 0.027, 0.05, 0.018)
    brow = brush(0.027, -0.135, temple + 0.021, 0.03, 0.03, 0.009)
    v[:, 0] += np.sign(x) * ((-0.001 if female else 0.0048) * jaw + 0.002 * side - 0.002 * hollow)
    v[:, 1] += (-0.0018 if female else -0.0038) * point - 0.002 * side + 0.0027 * hollow
    v[:, 1] -= brow * (0.001 if female else 0.003)
    # Lift the lip corners very slightly away from the default compressed mouth.
    v[:, 2] += (0.0019 if female else 0.0014) * brush(0.021, v[494, 1], v[494, 2], 0.009, 0.016, 0.012)
    return v


def volume(v, source, female, style):
    # Section radii vary around the bones instead of scaling complete extremities.
    out = v.copy()
    names = source["names"].tolist()
    joints = source["joints"]
    weights = source["weights"]
    h = v[:, 2].max()
    x, y, z = v.T
    factors = {
        "base": (0.09, 0.065, 0.035, 0.022) if not female else (0.025, 0.016, 0.008, 0.008),
        "power": (0.26, 0.145, 0.078, 0.068),
        "lean": (-0.112, -0.092, -0.075, -0.084),
        "stout": (0.132, 0.084, 0.062, 0.162),
        "veteran": (-0.068, -0.04, -0.038, 0.014),
    }
    arm, fore, leg, trunk = factors[style]
    for side in ("l", "r"):
        for kind, f, center, r in (
            ("upperarm", arm, 0.41, 0.51),
            ("lowerarm", fore, 0.37, 0.45),
            ("thigh", leg, 0.44, 0.48),
            ("calf", leg, 0.34, 0.41),
        ):
            i = names.index(kind + "_" + side)
            a, b = joints[i]
            t = (v - a) @ (b - a) / sum((b - a) ** 2)
            radial = v - (a + t[:, None] * (b - a))
            out += radial * (f * fall((t - center) / r) * weights[:, i])[:, None]
    t = z / h
    torso = np.clip(1.0 - (np.abs(x) - 0.145) / 0.052, 0.0, 1.0) * fall((t - 0.682) / 0.112)
    if style == "stout":
        torso *= 1.6 * fall((t - 0.60) / 0.108)
    if style == "power":
        torso *= 1.3 * fall((t - 0.738) / 0.082)
    out[:, 0] += trunk * x * torso
    out[:, 1] += trunk * y * torso
    return out

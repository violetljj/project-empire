"""Optional: condense the local MPFB expression-independent sculpt targets into two small offsets."""

import os
from pathlib import Path

import numpy as np

# Male and female values in target units, not millimetres.
DIALS = {
    "forehead/forehead-trans-backward": (0.18, 0.06),
    "forehead/forehead-temple-decr": (0.33, 0.12),
    "eyebrows/eyebrows-trans-forward": (0.24, 0.08),
    "eyebrows/eyebrows-angle-down": (0.16, 0.04),
    "eyebrows/eyebrows-trans-down": (0.26, 0.16),
    "chin/chin-width-incr": (0.34, 0.02),
    "chin/chin-prominent-incr": (0.37, 0.17),
    "chin/chin-cleft-incr": (0.54, 0.08),
    "chin/chin-jaw-drop-incr": (0.48, 0.14),
    "chin/chin-bones-incr": (0.21, 0.04),
    "nose/nose-volume-incr": (0.30, 0.05),
    "nose/nose-hump-incr": (0.51, 0.12),
    "nose/nose-nostrils-width-incr": (0.20, 0.04),
    "nose/nose-curve-convex": (0.32, 0.04),
    "nose/nose-point-down": (0.18, 0.05),
    "nose/nose-base-up": (0.0, 0.16),
    "nose/nose-width2-incr": (0.24, 0.02),
    "mouth/mouth-angles-up": (0.36, 0.70),
    "mouth/mouth-trans-backward": (0.13, 0.09),
    "mouth/mouth-scale-horiz-incr": (0.38, 0.36),
    "mouth/mouth-cupidsbow-incr": (0.3, 0.45),
    "mouth/mouth-philtrum-volume-incr": (0.36, 0.26),
    "mouth/mouth-lowerlip-volume-incr": (0.09, 0.31),
    "mouth/mouth-upperlip-volume-incr": (0.04, 0.46),
    "mouth/mouth-laugh-lines-in": (0.69, 0.35),
    "mouth/mouth-dimples-in": (0.26, 0.31),
    "eyes/*-eye-bag-incr": (0.69, 0.33),
    "eyes/*-eye-corner2-up": (0.19, 0.62),
    "eyes/*-eye-eyefold-up": (0.50, 0.26),
    "eyes/*-eye-eyefold-concave": (0.36, 0.23),
    "eyes/*-eye-height2-decr": (0.21, 0.16),
    "eyes/*-eye-scale-incr": (0.14, 0.26),
    "cheek/*-cheek-bones-incr": (0.37, 0.46),
    "cheek/*-cheek-inner-decr": (0.45, 0.16),
    "cheek/*-cheek-trans-up": (0.31, 0.27),
    "cheek/*-cheek-volume-incr": (0.09, 0.45),
}

if __name__ == "__main__":
    folder = Path(os.environ["BLENDER_USER_EXTENSIONS"]) / "user_default/mpfb/data/targets"
    data = np.zeros((2, 13380, 3))
    for name, pair in DIALS.items():
        for side in ("l", "r") if "*" in name else ("",):
            obj = np.loadtxt(folder / (name.replace("*", side) + ".target.gz"))
            obj = obj[obj[:, 0] < 13380]
            data[:, obj[:, 0].astype(int)] += (
                np.array(pair)[:, None, None] * obj[:, [1, 3, 2]] * [0.10, -0.10, 0.10]
            )
    np.savez_compressed(
        Path(__file__).with_name("inputs") / "planes-v2.npz", M=data[0].astype("f"), F=data[1].astype("f")
    )

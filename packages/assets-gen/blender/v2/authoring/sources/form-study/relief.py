"""Sculpt at anatomical landmarks, preserving eyelid, mask and socket vertex IDs."""

from pathlib import Path

import numpy as np


def cut(v, female):
    v = v + np.load(Path(__file__).with_name("inputs") / "planes-v2.npz")["F" if female else "M"]
    xx, y, z = v.T.copy()
    x = abs(xx)
    side = np.sign(xx)
    eye = (v[6785] + v[13370]) / 2
    lip = v[494].copy()
    chin = v[5162].copy()
    nose = v[297].copy()

    # Sculpt in millimetres about each face's canthus, not world height.
    def b(cx, cy, cz, rx, ry, rz):
        return np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2))

    def plane(mask, dx=0, depth=0, dz=0):
        v[:, 0] += side * mask * 0.001 * dx
        v[:, 1] -= mask * 0.001 * depth
        v[:, 2] += mask * 0.001 * dz

    def cheek(cx, cz, rx, rz, depth=None):
        return b(
            0.001 * cx,
            eye[1] if depth is None else depth,
            eye[2] + cz * 0.001,
            0.001 * rx,
            0.041,
            0.001 * rz,
        )

    plane(cheek(30, 1, 30, 15), depth=-1.6 if female else -3.2)
    plane(cheek(21, 16, 22, 9), depth=1.5 if female else 2.6)
    plane(cheek(9, 9, 12, 19), depth=1.0 if female else 1.9)
    plane(cheek(34, -17, 19, 8), depth=1.7 if female else 1.4)
    plane(cheek(46, -24, 20, 13, eye[1] + 0.021), dx=0.68, depth=0.85)
    plane(cheek(39, -45, 15, 19, eye[1] + 0.031), dx=-0.9, depth=-1.1 if female else -2.6)
    plane(b(0.054, -0.067, chin[2] + 0.026, 0.019, 0.044, 0.028), dx=-0.7 if female else 3.1, dz=-2.1)
    plane(b(0, chin[1], chin[2], 0.027, 0.021, 0.019), depth=1.9 if female else 2.0)
    plane(b(0.014, nose[1] + 0.014, nose[2] - 0.007, 0.005, 0.014, 0.004), depth=-1.9)
    # Nasolabial furrow follows the outside of the mouth, broadening with age.
    q = np.clip((nose[2] - 0.007 - z) / 0.034, 0.0, 1.0)
    seam = b(0.016 + 0.015 * np.sin(q * 1.82), lip[1] + 0.011, lip[2] + 0.009, 0.0038, 0.021, 0.016)
    plane(seam, depth=-0.85 if female else -1.45)
    plane(b(0.025, lip[1], lip[2], 0.008, 0.021, 0.009), dz=-0.84 + 0.48 * side, depth=-1.4)
    plane(b(0, lip[1], lip[2] + 0.004, 0.0027, 0.017, 0.007), depth=-0.8)
    plane(b(0, lip[1], lip[2] - 0.014, 0.014, 0.02, 0.005), depth=-1.45)
    # Asymmetry is small but lets the two brows rest at different heights.
    plane(cheek(35, 16, 19, 11), dz=0.64 * side)
    v[:, 0] += 0.0012 * b(0, nose[1], nose[2], 0.013, 0.019, 0.022)
    # A softened angle where the mandibular plane turns towards the ear.
    plane(b(0.047, -0.086, chin[2] + 0.004, 0.025, 0.048, 0.026), dx=-2.65 if female else -1.0)
    plane(b(0.021, lip[1] + 0.001, lip[2], 0.009, 0.019, 0.009), dz=-0.48 if female else -0.74)
    return v

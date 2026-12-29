"""Orchard: infer upper hip and lower ankle frames, then retarget breeches and hanging apron."""

import numpy as np

cache = {}


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def frame(p, u, mask):
    a, b = p[mask], u[mask]
    x, y = a.mean(0), b.mean(0)
    A, _, B = np.linalg.svd((a - x).T @ (b - y))
    R = A @ B
    if np.linalg.det(R) < 0:
        R = A @ np.diag([1, 1, -1]) @ B
    return R, y - x @ R


def fit(p, n, obj, u, b):
    h, H = frame(p, u, obj == 177)
    thigh = []
    for s, k in ((-1, 239), (1, 299)):
        r, t = frame(p, u, obj == k)
        hip = np.array([s * 0.084, 0.009, 0.884]) @ h + H
        ankle = np.array([s * 0.091, 0.024, 0.081]) @ r + t
        v = unit(hip - ankle)
        fw = unit(np.array([0.0, -1.0, 0.0]) @ (0.85 * h + 0.15 * r))
        d = unit(fw - (fw @ v) * v)
        span = np.linalg.norm(hip - ankle)
        knee = ankle + 0.482 * (hip - ankle) + d * np.sqrt(max(0.0001, 0.408**2 - (span * 0.5) ** 2))
        thigh.append(knee)
        L = (np.isin(obj, [268, 26])) & (p[:, 0] * s > 0)
        x, y, z = p[L].T

        def basis(normal):
            z = unit(normal)
            x = unit(np.cross(z, fw))
            y = np.cross(z, x)
            return np.array([x, y, z])

        lower = basis(knee - ankle)
        upper = basis(hip - knee)
        a = smooth((z - 0.407) / 0.128)[:, None]
        row = np.column_stack((x - s * 0.091, y - (0.025 - 0.022 * smooth((z - 0.26) / 0.22)), np.zeros_like(z)))
        low = ankle + ((z - 0.081) / 0.389)[:, None] * (knee - ankle) + row @ lower
        high = knee + ((z - 0.47) / 0.414)[:, None] * (hip - knee) + row @ upper
        target = (1 - a) * low + a * high
        norm = (1 - a) * (n[L] @ lower) + a * (n[L] @ upper)
        blend = smooth((z - 0.055) / 0.082)[:, None]
        u[L] = blend * target + (1 - blend) * (p[L] @ r + t)
        b[L] = unit(blend * norm + (1 - blend) * (n[L] @ r))
    # Carry the apron on the leading thigh. Keep the stitched-on pocket with its lining.
    for mask in [obj == 36, (obj == 80) & (p[:, 2] < 1.04)]:
        x, y, z = p[mask].T
        q = p[mask] @ h + H
        dirs = np.stack(thigh)
        shift = (dirs - H) @ h.T
        swing = smooth((0.997 - z) / 0.455)
        f = smooth((0.11 - y) / 0.18)
        lift = max(0.0, -shift[:, 1].min() - 0.053)
        back = max(0.0, shift[:, 1].max() - 0.041)
        offsets = np.stack(
            (
                swing * shift[:, 0].mean(),
                swing * (back * (1 - f) - lift * f),
                swing * (0.43 * lift**1.6 + 0.36 * back**1.6),
            ),
            axis=-1,
        )
        yoke = smooth((1.04 - z) / 0.06)[:, None]
        u[mask] = yoke * (q + offsets @ h) + (1 - yoke) * u[mask]
        b[mask] = unit(yoke * (n[mask] @ h) + (1 - yoke) * b[mask])

    # After cloth drape the fallen hem must lie on the ground just like the baked shoulders.
    u[:, 2] = np.maximum(0.0, u[:, 2])

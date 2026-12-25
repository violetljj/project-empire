"""Project each lead onto the corresponding side of the neck, away from the bit.
Use the actual decoded LOD0. Interior contacts have a negative signed distance along X.
"""

import numpy as np
from scipy.spatial import cKDTree


def sample(p, q, mesh, body, lead, live):
    zone = body & (p[:, 2] > 1.17) & (p[:, 1] < -0.30)
    cloth = lead & (p[:, 1] < -0.516) & (p[:, 1] > -1.177)
    tris = mesh[zone[mesh].all(1)]
    results = []
    for i in np.flatnonzero(live):
        t = q[i, tris]
        abc = t.mean(1)
        strip = q[i, cloth]
        sign = np.sign(p[cloth, 0])
        # Nearby triangle centres in the YZ projection on either side.
        candidates = cKDTree(abc[:, 1:]).query(strip[:, 1:], k=14)[1]
        a, b, c = t[candidates].transpose(2, 0, 1, 3)
        e, f, h = b - a, c - a, strip[:, None, :] - a

        def det(u, v):
            return u[..., 1] * v[..., 2] - u[..., 2] * v[..., 1]

        with np.errstate(invalid="ignore", divide="ignore"):
            u, v = det(h, f) / det(e, f), det(e, h) / det(e, f)
            valid = (u >= 0) & (v >= 0) & (u + v <= 1)
            margin = (h[:, :, 0] - u * e[:, :, 0] - v * f[:, :, 0]) * sign[:, None]
            gap = np.min(margin, axis=1, where=valid, initial=100)
        j = gap.argmin()
        results.append((float(gap[j]), int(i), p[cloth][j].round(3).tolist()))
    print("THROAT", min(results), results[0], flush=True)
    return {
        "worst": min(results),
        "idle": results[0],
        "framesBelowSurface": sum(x[0] < 0 for x in results),
    }

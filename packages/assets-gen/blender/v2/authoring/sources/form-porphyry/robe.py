"""The knee stop in king_motion compresses shell and trim together on fast strides.
Keep the applied band above the fabric after enforcing clearance for each knee."""

import json
from unittest.mock import patch

import king_issue
import king_motion
import numpy as np
from motion_math import smooth


def bake(stage):
    names = json.loads((stage / "RegentSource.json").read_text(encoding="utf8"))
    trim = [
        i
        for i, row in enumerate(names)
        if row[0].startswith(("Regent | Braid", "Regent | Lapel"))
    ]
    with np.load(stage / "Regent.npz") as data:
        band = np.isin(data["obj"], trim)
        assert band.any() and (data["groups"][band] == "pelvis").all()
    shared = king_motion.garments

    def lifted(q, legs):
        shared(q, legs)
        if not q.move:
            return
        for side, sign in [("_r", -1), ("_l", 1)]:
            knee = q.u[q.g == "calf" + side, 1].min()
            loaded = smooth(-0.118, -0.374, knee)
            active = band & (q.p[:, 0] * sign > 0)
            _, y, z = q.p[active].T
            relief = smooth(0.0, -0.118, y) * smooth(1.03, 0.87, z)
            q.u[active, 1] -= 0.017 * relief * loaded

    with patch.object(king_motion, "garments", lifted):
        king_issue.issue(stage, False)

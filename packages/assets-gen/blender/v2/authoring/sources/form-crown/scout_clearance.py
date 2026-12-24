"""Blender -P scout_clearance.py -- <stage>.

Check actual issued vertices, not the authored FK. Distinguish the inner
handle, which should touch the fingers, from the knuckle bow, which must not.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
from contacts import decoder
from scout_stations import GRIP, SHAFT


def audit(stage):
    source = np.load(stage / "Scout.npz")
    p, g, t = source["p"], source["groups"], source["f"]
    folder = stage / "issued/desktop/vat/v2_scout_cavalry_west_europe"
    meta = json.loads((folder / "vat.json").read_text())
    frames = meta["frames"]
    w = meta["atlas"]["width"]
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, frames, w, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    clip = next(c for c in meta["clips"] if c["name"] == "attack")
    start = clip["firstFrame"]
    stop = start + clip["frameCount"]
    q = lo + table[start:stop].reshape(stop - start, -1, 3)[:, : len(p)] * ((hi - lo) / 65535.0)

    def selection(mask):
        ids = t[mask[t[:, 0]]]
        v, ix = np.unique(ids.ravel(), return_inverse=True)
        return v, ix.reshape(-1, 3)

    horse = selection(np.char.startswith(g, "Destrier"))
    hand = selection((g == "M.Body") & (p[:, 2] < 2.155))
    sleeve = selection(np.char.startswith(g, "Forearm"))
    sword = selection(g == "Lance • shaft curved falchion")
    guard = selection(g == "Lance • shaft and guard")
    leg = selection(np.char.startswith(g, "Cuisse") | np.char.startswith(g, "Greave"))
    right = selection(np.char.startswith(g, "Forearm") & (p[:, 0] < 0))

    def tree(points, subset):
        ids, faces = subset
        return BVHTree.FromPolygons(points[ids].tolist(), faces.tolist(), all_triangles=True)

    touch = 0.0
    for i, frame in enumerate(q):
        mount, glove, arm, blade, hilt, knee, weapon_arm = [
            tree(frame, k) for k in [horse, hand, sleeve, sword, guard, leg, right]
        ]
        for part, others in [
            (blade, [mount, glove, arm]),
            (hilt, [arm, mount, knee]),
            (weapon_arm, [mount, knee]),
        ]:
            assert not any(part.overlap(other) for other in others), ("collision", i)
        for gi, _ in hilt.overlap(glove):
            local = p[guard[0][guard[1][gi]]] - GRIP
            touch = max(touch, np.linalg.norm(np.cross(local, SHAFT), axis=1).max())
    assert touch < 0.018, ("finger outside grip cylinder", touch)
    print(f"Tested {len(q)} frames; outermost hand contact {touch * 1000:.3f} mm from handle axis.")


if __name__ == "__main__":
    audit(Path(sys.argv[-1]))

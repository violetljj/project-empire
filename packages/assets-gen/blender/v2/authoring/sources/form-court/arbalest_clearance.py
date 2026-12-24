"""Blender -P arbalest_clearance.py -- <stage> following arbalest_contacts.py."""

import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

d = Path(sys.argv[-1])
f = np.load(d / "Arbalest.npz")
p, g, t = [f[k] for k in ["p", "groups", "f"]]
attack = np.load(d / "shots.npy")


def subset(mask):
    ids = t[mask[t[:, 0]]]
    v, ix = np.unique(ids.ravel(), return_inverse=True)
    return v, ix.reshape(-1, 3).tolist()


face = subset((g == "M.Body") & (p[:, 2] > 1.47))
hand = subset((g == "M.Body") & (p[:, 2] < 1.47))


def tree(p, idx):
    v, ix = idx
    return BVHTree.FromPolygons(p[v].tolist(), ix, all_triangles=True)


for label in ["walnut", "bowstring", "crank", "quarrel", "catch", "laminated"]:
    gear = subset(np.char.startswith(g, "Sword • " + label))
    values = []
    for i in range(len(attack)):
        b = tree(attack[i], gear)
        values.append([len(b.overlap(tree(attack[i], k))) for k in [face, hand]])
    print(label, np.max(values, axis=0))
    assert np.max(values) == 0, label

"""A narrow slit can be sealed by a perfectly valid decimation. Check both eyes in all five streams."""

import json

import numpy as np
from foundry import low
from ledger import uid
from strip import meshes

helms = {
    "Crucible": "Spangenhelm • Border crown",
    "Windlass": "Head • iron peak",
    "Gable": "Armet • Kettle",
    "Swift": "Armet • Kettle",
    "Breech": "Armet • Kettle",
    "Porter": "Armet • Kettle",
    "Match": "Spangenhelm • Border crown",
    "Bulwark": "Spangenhelm • Border crown",
    "Cleaver": "Q · Peak helm",
    "Spindle": "Q · Peak helm",
    "Tiller": "Yan / crown",
    "Bastion": "Spangenhelm • open crown",
}


def scan(tag, stage):
    helmet = helms.get(tag)
    if not helmet:
        return {}
    rig = low(tag)
    names = [ob[0] for ob in json.loads((stage / (rig + "Source.json")).read_bytes())]
    with np.load(stage / (rig + "Source.npz")) as m:
        iris = m["p" + str(names.index("Iris"))]
        lid = str(names.index(helmet))
        high = m["p" + lid][m["t" + lid]].astype(float)
    eyes = []
    for side in (-1, 1):
        eye = iris[side * iris[:, 0] > 0]
        mid = (eye.min(0) + eye.max(0)) * 0.5
        mid[1] = eye[:, 1].min()
        eyes.append(mid)

    def windows(tris):
        # Y is depth. Intersect the actual metal facets with a vertical section through each pupil.
        pts = []
        for x, y, z in eyes:
            # Solve barycentric x,z for the pupil and two neighboring rays. An edge-only
            # clearance check would miss the case where one big triangle covers the slit.
            a, b, c = tris.transpose(1, 0, 2)
            b, c = b - a, c - a
            det = b[:, 0] * c[:, 2] - b[:, 2] * c[:, 0]
            valid = abs(det) > 1e-10
            det = np.where(valid, det, 1)
            for dz in [-0.003, 0, 0.003]:
                X, Z = x - a[:, 0], z + dz - a[:, 2]
                u = (X * c[:, 2] - Z * c[:, 0]) / det
                v = (Z * b[:, 0] - X * b[:, 2]) / det
                covered = (
                    valid & (u >= 0) & (v >= 0) & (u + v <= 1) & (a[:, 1] + u * b[:, 1] + v * c[:, 1] < y)
                )
                assert not covered.any(), (tag, "blocked sight line", x, y, z, dz, len(tris))
            seg = tris[tris[:, :, 1].max(1) < y + 0.002]
            a, b, c = seg.transpose(1, 0, 2)
            hits = []
            for first, last in [(a, b), (b, c), (c, a)]:
                take = (first[:, 0] > x) != (last[:, 0] > x)
                delta = last[take] - first[take]
                hits.extend(first[take, 2] + (x - first[take, 0]) * delta[:, 2] / delta[:, 0])
            rel = (np.array(hits) - z) * 1000
            above = rel[rel > 0]
            below = -rel[rel <= 0]
            pts.append([round(float(arr.min()), 1) if len(arr) else None for arr in [above, below]])
        return pts

    report = {"eyeZ": round(float(eyes[0][2]), 5), "high": windows(high)}
    with np.load(stage / (rig + ".npz")) as m:
        p = m["p"].astype(float)
        idx = m["obj"] == int(lid)
    raw = (stage / "issued" / "desktop" / (uid(tag) + ".glb")).read_bytes()
    for i, f in enumerate(meshes(raw)):
        report["L" + str(i)] = windows(p[f[idx[f[:, 0]]]])
    print("SIGHT", tag, report, flush=True)
    return {"sightMm": report}

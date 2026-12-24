"""Blender: -- STAGE. Check all VAT samples and every index set. Distances in author metres."""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path[:0] = [
    str(root),
    str(root.parent / "form-guard"),
    str(root.parent / "form-oath"),
    str(root.parents[4] / "vat"),
]
from arm_review import review
from codec import decode_positions, read_png
from contacts import transfer
from heraldpike_issue import ASSET, ROLE
from motion_arms import STAFF
from motion_math import limbs, unit


def read(work):
    folder = work / "issued" / "desktop" / "vat" / ASSET
    info = json.loads((folder / "vat.json").read_text())
    cells = read_png(folder / "positions.png").reshape(
        -1, info["frames"], info["atlas"]["width"], 3
    )
    cells = cells.transpose(1, 0, 2, 3).reshape(info["frames"], -1, 3)[
        :, : info["vertices"]
    ]
    lo, hi = [np.array(info["bounds"][k]) for k in ("min", "max")]
    return info, decode_positions(cells, lo, hi - lo)[:, :, [0, 2, 1]] * [2, -2, 2]


def audit(work):
    meta, q = read(work)
    low = np.load(work / (ROLE + ".npz"))
    ranks = np.load(work / (ROLE + "Ranks.npz"))
    p, g, tri = low["p"].astype(float), low["groups"], low["f"]
    parts = json.loads((work / "SpearSource.json").read_text("utf8"))
    labels = np.array(
        [parts[i][0].split(".")[0] if i >= 0 else "-" for i in low["obj"]]
    )
    proof = {
        "asset": ASSET,
        "source": meta["sourceSha256"],
        "master": json.loads((work / "high.json").read_text()),
        "vertices": len(p),
        "frames": len(q),
        "tiers": [],
        "clips": {},
    }
    for f in [tri] + [ranks["lod" + str(i)].reshape(-1, 3) for i in (1, 2, 3)]:
        used = g[f[:, 0]]
        groups = {key: int((used == key).sum()) for key in np.unique(g)}
        assert min(groups.values()) >= 10, groups
        for part in (
            "Standard",
            "Blazon",
            "Wing",
            "Stave",
            "Doublet",
            "Point",
            "Helm",
            "Fork",
        ):
            keep = labels[f[:, 0]] == "Vigil / " + part
            assert keep.any(), part
            groups[part] = int(keep.sum())
        proof["tiers"].append({"triangles": len(f), "parts": groups})

    def fit(mask, point):
        return transfer(p[mask], q[:, mask], point)

    staff = g == "prop_r"
    origin = fit(staff, STAFF)
    axis = unit(fit(staff, STAFF + [0, 0, 1]) - origin)
    left = np.load(work / "Hand.npz")["xyz"]
    m = np.linalg.norm(left, axis=1) < 0.068
    hands = {
        "l": transfer(left[m], q[:, g == "hand_l"][:, m], np.zeros(3)),
        "r": fit((g == "hand_r") & (np.linalg.norm(p - STAFF, axis=1) < 0.068), STAFF),
    }

    def faces(mask):
        return tri[mask[tri[:, 0]]]

    arms = np.isin(
        g,
        [
            "upperarm_r",
            "upperarm_l",
            "lowerarm_r",
            "lowerarm_l",
            "hand_l",
            "hand_r",
            "pauldron_r",
            "pauldron_l",
        ],
    )

    def tree(frame, mask):
        v, ids = np.unique(faces(mask), return_inverse=True)
        return BVHTree.FromPolygons(
            frame[v].tolist(), ids.reshape(-1, 3).tolist(), all_triangles=True
        )

    silks = g == "silk"
    mast = g == "mast"
    for clip in meta["clips"]:
        name, start, n = map(clip.get, ("name", "firstFrame", "frameCount"))
        idx = np.arange(start, start + n)
        frames = q[idx]
        row = {"frames": n}
        proof["clips"][name] = row

        if name in ("walk", "run"):
            speeds = []
            for s, side in ((1, "l"), (-1, "r")):
                ankle = limbs(s, True)[1][2]
                ph = (np.arange(n - 1) / (n - 1) + (0.5 if s < 0 else 0)) % 1.0
                support = ph / (0.325 if name == "run" else 0.354)
                for toe in (False, True):
                    anchor = ankle + [0, -0.199 if toe else 0.047, -ankle[2]]
                    ids = idx[:-1][(support < 1) & ((support > 0.4) == toe)]
                    speeds.extend(
                        np.diff(fit(g == "foot_" + side, anchor)[ids, 1]) * 15
                    )
            row["speed"] = [min(speeds), max(speeds)]
            assert np.max(np.abs(np.array(speeds) - 2)) < 0.001
        row["pikeForward"] = (-axis[idx, 1]).max()
        row["pikeUp"] = [axis[idx, 2].min(), axis[idx, 2].max()]
        overlaps = 0
        clearance = []
        for frame in frames:
            arm = tree(frame, arms)
            hits = arm.overlap(tree(frame, mast | silks))
            if hits and not overlaps:
                print(
                    {
                        (labels[faces(arms)[a, 0]], labels[faces(mast | silks)[b, 0]])
                        for a, b in hits
                    }
                )
            overlaps += len(hits)
            clearance.append(min(arm.find_nearest(v)[3] for v in frame[mast | silks]))
        row["armRackHits"] = overlaps
        row["minRackVertexToArm"] = min(clearance)
        assert overlaps == 0, (name, overlaps)
        if name == "death":
            continue
        if name == "attack":
            row["extensionM"] = (-origin[idx, 1]).round(4).tolist()
            row["tipM"] = (-(origin[idx, 1] + 1.377 * axis[idx, 1])).round(4).tolist()
            assert row["pikeForward"] > 0.98
        if name == "brace":
            assert row["pikeForward"] > 0.80 and row["pikeUp"][0] > 0.4
        for s, side in ((1, "l"), (-1, "r")):
            if s > 0 and name not in ("attack", "brace"):
                continue
            held = idx[13:30] if s > 0 and name == "attack" else idx
            d = hands[side] - origin
            along = (d * axis).sum(1)
            radial = np.linalg.norm(d - along[:, None] * axis, axis=1)
            row[side + "DriftMM"] = float(radial[held].max() * 1000)
            assert row[side + "DriftMM"] < 0.05
            row[side + "Slide"] = [along[held].min(), along[held].max()]
            # An on-axis palm alone could still be open: recover the largest angular
            # gap in the glove vertices surrounding the grip, separately at every sample.
            coverage = []
            for frame in held:
                glove = q[frame, g == "hand_" + side] - origin[frame]
                u = unit(np.cross(axis[frame], [1, 0, 0]))
                v = np.cross(axis[frame], u)
                x, y = glove @ u, glove @ v
                theta = np.sort(np.arctan2(y, x)[np.hypot(x, y) < 0.032])
                gap = np.max(np.diff(np.r_[theta, theta[0] + 2 * np.pi]))
                coverage.append(360 - np.degrees(gap))
            row[side + "MinGripArcDegrees"] = round(min(coverage), 2)
            assert min(coverage) > 300
            shoulder, elbow, wrist = limbs(s, True)[0]
            upper = g == "upperarm_" + side
            fore = g == "lowerarm_" + side

            def shaft(point, fore=fore, held=held):
                return fit(fore, point)[held]

            u = fit(upper, shoulder)[held]
            e = fit(upper, elbow)[held]
            w = shaft(wrist)
            peaks = review(u, e, w, hands[side][held])["overall"]["peaks"]
            row[side + "Angles"] = {
                k: round(v["value"], 2)
                for k, v in peaks.items()
                if k
                in (
                    "wrist_max",
                    "elbow_min",
                    "elbow_max",
                    "hand_step_max",
                    "fore_step_max",
                    "hand_spike_max",
                )
            }
            row[side + "ElbowErrorMM"] = float(
                np.max(np.linalg.norm(e - shaft(elbow), axis=1)) * 1000
            )
        print(name, row, flush=True)
    (work / "contacts.json").write_text(json.dumps(proof, indent=2))


if __name__ == "__main__":
    audit(Path(sys.argv[-1]))

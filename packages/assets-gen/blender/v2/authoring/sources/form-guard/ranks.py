"""Generate progressively cheaper index streams without moving a single VAT anchor."""

import ctypes
import json
import sys
from pathlib import Path

import meshoptimizer as mo
import numpy as np


def ranks(folder, role, *, tailor=None):
    data = np.load(folder / (role + ".npz"))
    p, n, uv, t, obj, mat, fixed = [
        data[x] for x in ("p", "n", "uv", "f", "obj", "mat", "fixed")
    ]
    parts = json.loads((folder / (role + "Source.json")).read_text(encoding="utf8"))
    # Each set is simplified separately. A vanishing stitch must never
    # collapse onto the neighbouring coat or transfer its team mask.
    labels = np.full(len(p), "body", dtype="<U12")
    labels[fixed] = "trim"
    for i, (name, _, materials) in enumerate(parts):
        if name.startswith(("Chestnut | flow", "Iris", "Brow")):
            labels[obj == i] = "groom"
        if name.startswith(("Spear •", "Longbow")):
            labels[obj == i] = "weapon"
        for j, m in enumerate(materials):
            if "ivory" in m[0] or "appliqué" in m[0]:
                labels[(obj == i) & (mat == j)] = "heraldry"
    labels[obj == -1] = "weapon"
    subsets = labels[t[:, 0]]
    assert (labels[t] == subsets[:, None]).all()
    budgets = {
        "body": [10400, 4080, 1950],
        "groom": [740, 0, 0],
        "trim": [1400, 0, 0],
        "weapon": [490, 235, 132],
        "heraldry": [180, 102, 58],
    }
    if tailor is not None:
        tailor(data, labels, budgets)
        subsets = labels[t[:, 0]]
        assert (labels[t] == subsets[:, None]).all()
    attrs = np.ascontiguousarray(np.column_stack((n, uv)), "f")
    pos = np.ascontiguousarray(p, "f")
    levels = {}
    for level in range(3):
        faces = []
        for label, targets in budgets.items():
            ix = t[subsets == label].astype("I").ravel()
            if not len(ix) or not targets[level]:
                continue
            out = np.empty_like(ix)
            weights = np.array([0.014, 0.014, 0.014, 0.08, 0.08], "f")
            count = mo.simplify_with_attributes(
                out,
                ix,
                pos,
                attrs,
                weights,
                target_index_count=min(targets[level] * 3, len(ix)),
                target_error=ctypes.c_float(0.18),
                options=mo.SIMPLIFY_PRUNE if label in ("groom", "trim") or (
                    tailor and level >= 1 and label == "body"
                ) else 0,
            )
            print(label, len(ix) // 3, count // 3)
            faces.append(out[:count])
        indices = np.concatenate(faces)
        opt = np.empty_like(indices)
        mo.optimize_vertex_cache(opt, indices, vertex_count=len(p))
        levels["lod" + str(level + 1)] = opt
        print(role, level + 1, len(opt) // 3, len(np.unique(opt)))
    np.savez(folder / (role + "Ranks.npz"), **levels)


if __name__ == "__main__":
    for role in ["Spear", "Archer"]:
        ranks(Path(sys.argv[1]), role)

"""Offline form-oath uv pins: python -B ji_cage.py <stage>."""

import json
import sys
from pathlib import Path

import numpy as np
from qiang_cage import CUT, cage, lacquer, ranks, team, transfer


def anchors(stage):
    # Independent islands keep the shaft, branches and all three points
    # readable under minification without bridging the two openings.
    cage.CUTS = {
        "Brow diamond": [24, 48],
        "Wing ridge": [346, 74, 74, 68, 62],
        "Peak helm": [921, 179, 158, 92],
        "Hairknot": [338, 66, 51, 51],
        "Crest": [480, 86, 86],
        "Arrow beard": [29] * 18,
        "Moon mirror": [383, 120, 132, 60],
        "Split skirt": [748],
        "Buckle": [24, 82],
        "Tassel": [44] * 19,
        "Willow spine": [248],
        "crescent": [328],
        "Branch": [118, 118],
        **{
            k: v
            for k, v in CUT.items()
            if k not in ("Crest", "Split skirt", "Buckle", "Tassel")
        },
        **cage.CUTS,
    }
    cage.build(stage, "Spear")
    path = stage / "Spear.npz"
    with np.load(path) as source:
        data = dict(source)
    parts = json.loads((stage / "SpearSource.json").read_text(encoding="utf8"))
    groups = np.array([bone or "head" for _, bone, _ in parts], dtype="<U20")[
        data["obj"]
    ]
    p = data["p"]
    for i, (name, bone, _) in enumerate(parts):
        ids = data["obj"] == i
        if "Wing" in name:
            groups[ids] = "pauldron_" + bone[-1]
        if "Tassel" in name:
            groups[ids] = "silks"
        if name == "M.Body":
            groups[ids & (p[:, 0] < -0.18)] = "hand_r"
            groups[ids & (p[:, 0] > 0.18)] = "hand_l"
    data["groups"] = groups
    np.savez(path, **data)

    def tiers(mesh, labels, budgets):
        # PRUNE is reserved for brows and whiskers. Separate per-side limits
        # prevent even the farthest rank from borrowing the entire other boot.
        labels[:] = "harness"
        budgets.update(
            harness=[3460, 1286, 622],
            face=[1840, 604, 211],
            helm=[781, 345, 157],
            mirror=[674, 312, 148],
            plume=[487, 211, 97],
            haft=[349, 178, 107],
            point=[144, 86, 52],
            horns=[360, 192, 112],
            branch=[233, 115, 64],
            silks=[297, 129, 70],
            groom=[499, 120, 0],
        )
        for i, (name, bone, _) in enumerate(parts):
            ids = mesh["obj"] == i
            if bone == "prop_r":
                labels[ids] = "haft"
            for key, tag in [
                ("M.Body", "face"),
                ("Brow", "groom"),
                ("Iris", "groom"),
                ("beard", "groom"),
                ("Crest", "plume"),
                ("helm", "helm"),
                ("Brow diamond", "helm"),
                ("Hairknot", "helm"),
                ("mirror", "mirror"),
                ("Willow", "point"),
                ("crescent", "horns"),
                ("Branch", "branch"),
                ("Tassel", "silks"),
            ]:
                if key in name:
                    labels[ids] = tag
        for s in ["_l", "_r"]:
            for stem, target in {
                "hand": [683, 262, 123],
                "foot": [270, 144, 76],
                "calf": [196, 98, 55],
                "upperarm": [288, 126, 62],
                "lowerarm": [320, 154, 79],
                "pauldron": [480, 210, 122],
                "thigh": [269, 120, 62],
            }.items():
                tag = stem + s
                labels[groups == tag] = tag
                budgets[tag] = target

    ranks(stage, "Spear", tailor=tiers)
    with np.load(stage / "SpearRanks.npz") as streams:
        for tier, t in [("lod0", data["f"]), *streams.items()]:
            tri = t.reshape(-1, 3)
            assert (groups[tri] == groups[tri[:, 0], None]).all()
            counts = {
                str(k): int(np.sum(groups[tri[:, 0]] == k)) for k in np.unique(groups)
            }
            print(tier, len(tri), counts, flush=True)
            assert min(counts.values()) > 0
            for i, (name, _, _) in enumerate(parts):
                if any(
                    tag in name
                    for tag in ["crescent", "Branch", "Willow", "Crest", "Shaft"]
                ):
                    assert np.count_nonzero(data["obj"][tri[:, 0]] == i) > 12, (
                        name,
                        tier,
                    )


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    anchors(stage)
    transfer(stage, "Spear", uniform=team, treatment=lacquer)

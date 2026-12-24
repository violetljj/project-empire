"""uv run (offline form-oath/issue.ps1 environment) python -B qiang_cage.py <stage>."""

import json
import sys
from pathlib import Path

import numpy as np

src = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(src / "form-guard"), str(src / "form-oath")]
import cage
from finish import mottling
from ranks import ranks
from transfer import transfer

# One projection shell per lamellar zone. Studs and lacing project onto that
# shell while the crest, spear tassel and stars retain their silhouettes.
CUT = {
    "Cheek curtains": [840],
    "Brigade shell": [1260],
    "Split skirt": [1350],
    "Wing": [718],
    "Shin": [425],
    "Phoenix helm": [1140, 234, 124],
    "Crest": [74] * 29,
    "Forked beard": [242] + [32] * 22,
    "Cross collar": [411, 126, 126, 126],
    "mirror": [242, 121, 126, 44],
    "Waist": [355, 112, 112],
    "Buckle": [160, 88, 120, 36],
    "Tunic": [542, 166],
    "Apron seal": [158, 96, 114, 36],
    "Apron": [318, 68, 92, 92],
    "Cloud sleeve": [498],
    "Wrist guard": [402, 86, 86, 86],
    "Trousers": [517],
    "Turned shoe": [370, 162, 121, 91],
    "Q · Shaft": [312],
    "Socket": [154],
    "Willow edge": [159],
    "Tassel": [48] * 26,
}


def anchors(stage):
    cage.CUTS = {**CUT, **cage.CUTS}
    cage.build(stage, "Spear")
    path = stage / "Spear.npz"
    with np.load(path) as model:
        data = dict(model)
    parts = json.loads((stage / "SpearSource.json").read_text(encoding="utf8"))
    p = data["p"]
    groups = np.array([part[1] or "head" for part in parts], dtype="<U20")[data["obj"]]
    body = data["groups"] == "M.Body"
    groups[body & (p[:, 0] > 0.18)] = "hand_l"
    groups[body & (p[:, 0] < -0.18)] = "hand_r"
    for i, (name, bone, _) in enumerate(parts):
        if "Wing" in name:
            groups[data["obj"] == i] = "pauldron_" + bone[-1]
        if "Tassel" in name:
            groups[data["obj"] == i] = "silks"
    data["groups"] = groups
    triangles = data["f"]
    assert (groups[triangles] == groups[triangles[:, 0], None]).all()
    np.savez(path, **data)

    def tiers(mesh, labels, budgets):
        # Never hand the extremities or their sleeves to the PRUNE lane.
        labels[:] = "armor"
        budgets["armor"] = [5340, 2210, 1160]
        for i, (name, bone, _) in enumerate(parts):
            idx = data["obj"] == i
            if "Iris" in name or "Brow" in name or "beard" in name:
                labels[idx] = "groom"
            if "Crest" in name:
                labels[idx] = "plume"
            if "mirror" in name or "seal" in name or "Buckle" in name:
                labels[idx] = "stars"
            if "M.Body" in name:
                labels[idx] = "face"
            if bone == "prop_r":
                labels[idx] = "weapon"
            if bone.startswith("calf"):
                labels[idx] = "greave"
            if "Willow" in name:
                labels[idx] = "point"
            if "mirror" in name or "seal" in name or "Buckle" in name:
                labels[idx & (mesh["mat"] == 1)] = "blazon"
            if "Tassel" in name:
                labels[idx] = "silks"
            if bone.startswith(("lowerarm", "foot")):
                labels[idx] = "reach"
        labels[np.isin(groups, ["hand_l", "hand_r"])] = "hands"
        budgets.update(
            face=[1790, 560, 220],
            hands=[1300, 422, 190],
            stars=[608, 278, 143],
            reach=[1340, 583, 265],
            weapon=[370, 163, 84],
            plume=[520, 210, 122],
            greave=[378, 203, 107],
            point=[110, 64, 42],
            blazon=[441, 196, 93],
            silks=[369, 162, 92],
            groom=[424, 126, 0],
        )

    ranks(stage, "Spear", tailor=tiers)
    with np.load(stage / "SpearRanks.npz") as streams:
        for level, t in [("LOD0", triangles), *streams.items()]:
            f = t.reshape(-1, 3)
            row = {g: int(np.sum(groups[f[:, 0]] == g)) for g in np.unique(groups)}
            print(level, len(f), row, flush=True)
            assert min(row.values()) > 0


def team(name, mats, indices):
    return np.array(["Team silk" in mat[0] for mat in mats])[indices]


def lacquer(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    # The atlas stores cloth intensity; player hue is applied by the renderer.
    grain = mottling(q, 8412)
    rgb = paint[:, :3]
    x, y, z = q[tint].T
    weave = 0.096 + 0.012 * np.sin(132 * x + 12 * z + 11 * y)
    rgb[tint] = weave[:, None] * [0.92, 1.0, 1.12]
    paint[tint, 3:] = [0.78, 0]
    for i, (name, _, _) in enumerate(files):
        if name == "M.Body":
            mask = srcid == i
            grain[mask] *= 0.34
            rgb[mask] *= [0.92, 0.81, 0.72]
        elif "mirror" in name or "seal" in name or "Buckle" in name:
            rgb[(srcid == i) & (paint[:, 4] > 0.52)] = [0.94, 0.54, 0.164]
        elif name == "Brow":
            rgb[srcid == i] = [0.017, 0.009, 0.004]
    recess = 0.72 + 0.28 * np.clip((normal * high).sum(axis=1), 0, 1)
    rgb *= ((1 + np.clip(grain, -0.24, 0.24)) * recess * (0.37 + 0.63 * ambient))[:, None]


if __name__ == "__main__":
    stage = Path(sys.argv[1])
    anchors(stage)
    transfer(stage, "Spear", uniform=team, treatment=lacquer)

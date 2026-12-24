"""Produce just the royal longbow package. Stage separate from the field pair.

Blender -P royal.py -- Guard Stage Crown; then with form-guard/issue.ps1 uv pins:
python -B royal_issue.py Stage
Blender -P royal_issue.py -- Stage [--publish]
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
asset = "v2_royal_longbowman_west_europe"
role = "Archer"


def cut(name, bone, fallback):
    if name.startswith("Longbow"):
        return bone, [1170, 312]
    if name.endswith(".Body"):
        return "body", [5730, 940, 940]
    if "quiver" in name:
        return "pack", [592] + [212, 101, 93, 93, 93]
    if not name.startswith("Merlin | "):
        return fallback(name, bone)
    key = name.split(" | ")[1]
    if key.startswith(("Wing guard", "Wind greave")):
        return bone, [366] + [48] * 5
    if "cross" in key:
        return ("mantle" if "Pectoral" in key else bone), [92] * 5
    if key.startswith(("Snow wing", "Falcon mantle", "Shoulder seals")):
        bone = "mantle"
    budgets = {
        "Collar": [246, 211],
        "Cowl": [1830, 1060, 204],
        "Chevrons": [211] * 2 + [88] * 6,
        "Brow band": [335] + [111] * 4,
        "Sidelocks": [111] * 4,
        "Flight feathers": [367, 367, 112, 112, 112, 112],
        "Snow wing": [1202, 593, 192],
        "Falcon mantle": [1820, 701, 292],
        "Snow wing edging": [292, 201],
        "Falcon mantle edging": [362, 233],
        "Shoulder seals": [108] * 6 + [60] * 6,
        "Pennon train": [1010, 588],
        "Pennon hem": [215, 175, 175],
        "Waxed doublet": [1183, 212],
        "King's surcoat": [782],
        "Surcoat braid": [131] * 4,
        "Clasps": [65] * 12,
        "Bow laminations": [125] * 8 + [57] * 6,
    }
    return bone, budgets[key]


def uniform(name, mats, indices):
    return np.array(["field azure" in m[0] or "Woad" in m[0] for m in mats])[indices]


def retopology(stage):
    import ranks
    import retopo
    import transfer

    regular = retopo.panels
    original_tube = retopo.tube

    def bodkin(a, b, r, num, sides=5):
        if b[1] != -0.78 or not np.all(a == 0):
            return original_tube(a, b, r, num, sides)
        # Socket and diamond point replace the open cut end of the borrowed shaft.
        _, normal, _ = original_tube(a, b, r, 1, sides)
        radial = normal[:sides]
        rows = []
        normals = []
        for y, radius, slope in [
            (0, r, 0),
            (-0.708, r, 0),
            (-0.73, 0.006, 0),
            (-0.736, 0.014, 0),
            (-0.789, 0.00021, 0.3),
        ]:
            rows.append(radial * radius + [0, y, 0])
            normals.append(retopo.unit(radial + [0, -slope, 0]))
        i = np.arange(4 * sides).reshape(4, sides)
        j = np.roll(i, -1, axis=1)
        tri = np.stack([i, j, j + sides, i, j + sides, i + sides], axis=-1).reshape(-1, 3)
        return np.vstack(rows), np.vstack(normals), tri

    try:
        retopo.tube = bodkin
        retopo.panels = lambda n, b: cut(n, b, regular)
        retopo.build(stage, role)
    finally:
        retopo.tube = original_tube
        retopo.panels = regular
    src = json.loads((stage / "ArcherSource.json").read_text(encoding="utf8"))

    def tailor(data, labels, budgets):
        for j, (name, _, _) in enumerate(src):
            if "edging" in name or name.endswith(
                ("Surcoat braid", "Pennon hem", "Bow laminations", "Clasps")
            ):
                labels[data["obj"] == j] = "trim"
            if name.endswith("Flight feathers"):
                labels[data["obj"] == j] = "plume"
        # Protect narrow wrists, shoes and open fingers from disconnected-island pruning.
        labels[
            np.isin(data["groups"], ["hand_r", "hand_l", "foot_l", "foot_r", "lowerarm_r", "lowerarm_l"])
        ] = "extremity"
        budgets["extremity"] = [2320, 810, 410]
        labels[(data["groups"] == "skirt") & (labels == "body")] = "skirts"
        budgets["skirts"] = [691, 296, 148]
        budgets.update(
            body=[8510, 3210, 1920], heraldry=[351, 156, 85], plume=[277, 122, 55], weapon=[625, 295, 167]
        )

    ranks.ranks(stage, role, tailor=tailor)

    def treatment(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
        transfer.finish(files, srcid, paint, q, normal, high, tint, applique, ambient, role)
        paint[(srcid == -1) & (q[:, 1] < -0.722)] = [0.104, 0.126, 0.155, 0.31, 0.79]

    transfer.transfer(stage, role, size=2048, uniform=uniform, treatment=treatment)


def inspect_shot(stage, motion):
    """Check the string/arrow join on each sampled instant including the release."""
    low = np.load(stage / "Archer.npz")
    p, n, g = [low[k] for k in ("p", "n", "groups")]
    assert len(p) < 65536, "16-bit field index buffer overflow"
    notch = (g == "arrow") & (np.abs(p[:, 1]) < 1e-5)
    latch = (g == "string") & (np.abs(p[:, 2] - 1.04) < 1e-5)
    assert notch.any() and latch.any()

    # A split UV seam may repeat any corner. Count each ring vertex just once.
    def centre(points):
        return np.unique(points, axis=0).mean(0)

    errors = []
    for t in np.linspace(0, 1, round(motion.seconds[role]["attack"] * 30) + 1):
        moved, _ = motion.pose(p, n, g, role, "attack", t)
        errors.append(np.linalg.norm(centre(moved[latch]) - centre(moved[notch])))
    assert max(errors) < 0.0003, "arrow has separated from the string"
    print("Arrow: max pre-encoding error (m)", max(errors), "over", len(errors), "frames")


def issue(stage, publish):
    import shutil

    import field

    dest = stage / "issued"
    import royal_motion

    inspect_shot(stage, royal_motion)
    field.bake(stage, dest, role, animation=royal_motion, roster={role: asset})
    if publish:
        folder = Path("desktop") / "vat" / asset
        for file in [
            Path("desktop") / (asset + ".glb"),
            Path("sources/form-guard/reference") / (asset + ".json"),
            *[folder / k for k in ("positions.png", "normals.png", "vat.json")],
        ]:
            target = here.parents[1] / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dest / file, target)
            print(target)


if __name__ == "__main__":
    if "--" in sys.argv:
        issue(Path(sys.argv[sys.argv.index("--") + 1]).resolve(), "--publish" in sys.argv)
    else:
        retopology(Path(sys.argv[1]))

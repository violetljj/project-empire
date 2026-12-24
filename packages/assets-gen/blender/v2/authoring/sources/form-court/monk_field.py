"""Fit the Friar to the shared high-to-LOD workflow without changing the infantry masters.
uv ... python monk_field.py STAGE
blender -b -t 3 --factory-startup --python-exit-code 1 -P monk_field.py -- STAGE
"""

import sys
from pathlib import Path

import numpy as np

here = Path(__file__).parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-crown"), str(here.parent / "form-guard")]
ROLE = "Friar"
ID = "v2_monk_west_europe"


def joints(mesh, role):
    # UV1 palette correction codes: torso 1..3, left arm 7..9 and right arm 13..15.
    p, g = mesh["p"], mesh["groups"]
    z = p[:, 2]
    uv = np.zeros((len(p), 2), "f")
    uv[:, 0] = 17

    def link(name, a, b=None, w=None):
        ix = g == name
        uv[ix, 0] = a + 16 * (a if b is None else b)
        if w is not None:
            uv[ix, 1] = np.clip(w[ix], 0, 1)

    link("spine_03", 1, 2, (z - 1) / 0.29)
    link("neck_01", 2, 3, (z - 1.47) / 0.083)
    link("head", 3)
    for side, k in [("_l", 7), ("_r", 13)]:
        link("upperarm" + side, k, 2, (z - 1.34) / 0.146)
        link("lowerarm" + side, k + 1)
        link("hand" + side, k + 2)
    link("prop_r", 15)
    link("chaplet", 9)
    return uv


def issue(stage):
    from halberd_field import plates
    from ranks import ranks
    from transfer import transfer

    # 'Spear' here is just the shared V2 tailor input stem.
    files = plates(stage)
    for suffix in ["Source.json", "Source.npz", ".npz"]:
        (stage / ("Spear" + suffix)).replace(stage / (ROLE + suffix))
    with np.load(stage / "Friar.npz") as cage:
        data = {k: cage[k] for k in cage.files}
    names = [item[0] for item in files]
    pairs = [i for i, label in enumerate(names) if label.startswith("Watch / Bead")][14:]
    pairs.extend(
        i for i, name in enumerate(names) if name.startswith(("Watch / Rosary.001", "Watch / Pendant"))
    )
    data["groups"][np.isin(data["obj"], pairs)] = "chaplet"
    np.savez(stage / "Friar.npz", **data)

    def tailor(mesh, labels, budgets):
        groups = mesh["groups"]
        labels[groups == "prop_r"] = "weapon"
        labels[(groups == "skirt") & ~mesh["fixed"]] = "skirt"
        for i, (name, _, _) in enumerate(files):
            ix = mesh["obj"] == i
            if name.startswith(("Watch / Binding", "Watch / Ring", "Watch / Pearl", "Watch / Boss")):
                labels[ix] = "trim"
            if name.startswith(("Watch / Hood", "Watch / Shadow", "Watch / Fold")):
                labels[ix] = "hood"
            if name.startswith(("Watch / Flory", "Watch / Cape hem")):
                labels[ix] = "heraldry"
            if name.startswith(("Watch / Mantilla", "Watch / Cuff", "Watch / Scarf")):
                labels[ix] = "blue"
            if name.startswith(("Watch / Bead", "Watch / Pendant", "Watch / Rosary")):
                labels[ix] = "trim" if name.startswith("Watch / Bead") else "rosary"
        labels[labels == "body"] = "base"
        budgets.update(
            base=[5900, 2100, 1450],
            blue=[1380, 420, 250],
            hood=[1440, 515, 274],
            trim=[2200, 0, 0],
            skirt=[2020, 745, 443],
            weapon=[780, 330, 150],
            rosary=[236, 0, 0],
            heraldry=[599, 233, 96],
        )

    ranks(stage, ROLE, tailor=tailor)

    def team(name, _, m):
        return (m == 0) & name.startswith(
            ("Watch / Mantilla", "Watch / Cuff", "Watch / Scarf", "Watch / Stole")
        )

    transfer(stage, ROLE, uniform=team)


if __name__ == "__main__":
    if "--" in sys.argv:
        from field import bake

        import monk_motion

        stage = Path(sys.argv[-1])
        bake(stage, stage / "issued", ROLE, animation=monk_motion, roster={ROLE: ID}, joints=joints)
    else:
        issue(Path(sys.argv[1]))

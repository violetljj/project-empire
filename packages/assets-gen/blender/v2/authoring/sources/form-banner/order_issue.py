"""With the uv pins in form-oath/issue.ps1 run: python -B order_issue.py STAGE.
Then Blender -b -t 2 --factory-startup -P order_issue.py -- STAGE.
"""

import sys
from pathlib import Path

here = Path(__file__).parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), *(str(here.parent / k) for k in ("form-guard", "form-crown", "form-court"))]

ROLE = "Order"
ID = "v2_hospitaller_standard_west_europe"


def issue(stage):
    from halberd_field import plates
    from ranks import ranks
    from transfer import transfer

    files = plates(stage)
    for suffix in ("Source.json", "Source.npz", ".npz"):
        (stage / ("Spear" + suffix)).replace(stage / (ROLE + suffix))

    def tailor(mesh, labels, budgets):
        g = mesh["groups"]
        labels[(g == "prop_r") & ~mesh["fixed"]] = "pole"
        labels[(g == "skirt") & ~mesh["fixed"]] = "coat"
        for i, (name, _, _) in enumerate(files):
            k = name.removeprefix("Watch / ").split(".")[0]
            for key, items in {
                "cloth": ("Silk",),
                "wings": ("Wing", "Quill", "Spring", "Braid"),
                "phial": ("Aqua", "Ampulla", "Bottle", "Stopper", "Pouch", "Pouch flap", "Strap"),
                "linen": ("Tippet", "Galloon", "Caul", "Wrap"),
                "mantle": ("Yoke", "Guard", "Baldric"),
            }.items():
                if k in items:
                    labels[mesh["obj"] == i] = key
        labels[labels == "body"] = "figure"
        budgets.update(
            figure=[6710, 2640, 1510],
            cloth=[798, 384, 170],
            wings=[740, 231, 125],
            phial=[853, 281, 154],
            pole=[429, 202, 123],
            coat=[1350, 537, 259],
            trim=[2120, 0, 0],
            linen=[1220, 452, 243],
            mantle=[873, 306, 149],
        )

    def uniform(name, mats, mat):
        return (mat == 0) & name.startswith(("Watch / Silk", "Watch / Yoke", "Watch / Guard"))

    ranks(stage, ROLE, tailor=tailor)
    transfer(stage, ROLE, uniform=uniform)


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    if "--" in sys.argv:
        import order_motion
        from field import bake
        from monk_field import joints

        bake(stage, stage / "issued", ROLE, animation=order_motion, roster={ROLE: ID}, joints=joints)
    else:
        issue(stage)

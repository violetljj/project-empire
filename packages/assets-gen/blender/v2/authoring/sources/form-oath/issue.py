"""Link the rigid contacts to the live correction palette, then bake one clock per unit."""

import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from field import bake

ids = {
    "Knight": "v2_knight_west_europe",
    "Warden": "v2_shield_swordsman_west_europe",
    "Levy": "v2_militia_west_europe",
}


def joints(mesh, role):
    """UV1 = two four-bit joint indices, and the second weight. All rigid tools follow palms."""
    p, g = mesh["p"], mesh["groups"]
    x, y, z = p.T
    link = np.ones((len(g), 2), "f")

    def set_link(mask, a, b=None, w=0.0):
        link[mask, 0] = a + 16 * (a if b is None else b)
        link[mask, 1] = np.clip(w[mask], 0, 1) if isinstance(w, np.ndarray) else w

    set_link(slice(None), 1)
    for name in np.unique(g):
        at = g == name
        if role == "Knight":
            if name.startswith(
                (
                    "Destrier",
                    "Saddle",
                    "Stirrups",
                    "Breast",
                    "Barding",
                    "Sabatons",
                    "Poleyn",
                    "Greave",
                    "Cuisse",
                    "Lower",
                    "Skirts",
                )
            ):
                set_link(at, 1)
            elif name.startswith("Bridle"):
                set_link(at, 1, 2, (y + 1.08) / 0.55)
            elif name.startswith(("Panache", "Armet")):
                set_link(at, 3)
            elif name.startswith("Lance"):
                set_link(at, 15)
            elif name.startswith("Gauntlet") or name == "M.Body":
                set_link(at & (x < 0), 15)
                set_link(at & (x >= 0), 2)
            elif name.startswith(("Forearm", "Elbow")) and x[at].mean() < 0:
                set_link(at, 15)
            else:
                set_link(at, 2)
        elif name.startswith(("Escutcheon", "Sword")) or "prop_r" in name:
            set_link(at, 9 if name.startswith("Escutcheon") else 15)
        elif name == "M.Body":
            set_link(at & (z > 1.36), 3)
            for side, hand in [(1, 9), (-1, 15)]:
                # The levy has exposed forearms. Never blend the closed fist with the sleeve.
                fore = at & (z < 1.36) & (x * side > 0)
                if role == "Levy":
                    set_link(fore, hand, hand - 1, (z - 0.96) / 0.17)
                else:
                    set_link(fore, hand)
        elif name.startswith(("Head", "Brow", "Iris", "Spangenhelm", "Chestnut")) or "| head |" in name:
            set_link(at, 3)
        elif name.startswith(("Arm", "Forearm", "Upper arm")) or "upperarm" in name:
            k = 7 if x[at].mean() > 0 else 13
            if name.startswith("Forearm"):
                set_link(at, k + 1)
            else:
                set_link(at, k, 2, (z - 1.33) / 0.17)
        elif name.startswith("Chest") or "spine_" in name:
            set_link(at, 1, 2, (z - 1.0) / 0.3)
    return link


if __name__ == "__main__":
    root, *roles = sys.argv[sys.argv.index("--") + 1 :]
    for role in roles:
        import importlib

        animation = importlib.import_module("canter" if role == "Knight" else "march")
        bake(Path(root), Path(root) / "issued", role, animation=animation, roster=ids, joints=joints)

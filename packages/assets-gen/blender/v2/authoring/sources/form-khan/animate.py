"""Bake each class with its own grip solver and its 30 Hz timing table."""

import sys
from pathlib import Path
import json
import numpy as np
import importlib

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s)) for s in ("guard", "oath", "jade", "court", "crown", "banner")
]
from tribes import catalog
from field import bake


def issue(stage, key, *, pattern=None, drape=None):
    row = pattern if pattern is not None else catalog[key]
    role = row.role
    joints = None
    if key in ("Qiang", "Ji", "HeraldPike"):
        from halberd_grip import bind

        if key == "HeraldPike":
            import shutil

            shutil.copyfile(stage / "HeraldPike.npz", stage / "Spear.npz")
        bind(stage)
        if key == "HeraldPike":
            import heraldpike_motion as moves

            # No mail liner; every visible apron is part of the draped robe.
            moves.liner = np.zeros(len(np.load(stage / "Spear.npz")["p"]), bool)
            with np.load(stage / "Hand.npz") as grip:
                moves.grip.update(dict(grip))
        elif key == "Ji":
            from ji_motion import TwinMoons

            moves = TwinMoons(stage)
        else:
            from qiang_field import Pike

            moves = Pike(stage)
    else:
        moves = importlib.import_module(key.lower() + "_motion")
        if key == "Dun":
            import round_guard as moves
        if key in ("Min", "Dun"):
            from issue import joints
        if key in ("Chan", "Order"):
            from monk_field import joints
        if key in ("Pioneer", "Petard", "Dart"):
            joints = importlib.import_module(key.lower() + "_issue").joints
        if key == "Petard":
            moves.Carrier.limbs = {
                k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_bytes()).items()
            }
            moves.Carrier.ember = np.flatnonzero(
                np.load(stage / "Petard.npz")["groups"] == "Sword • ember"
            )
        if key == "Nu":
            from nu_issue import bind
            from arbalest_issue import joints

            bind(stage)
    if drape is not None:
        moves = drape(moves, stage, role)
    bake(stage, stage / "issued", role, animation=moves, roster={role: row.asset}, joints=joints)


if __name__ == "__main__":
    issue(Path(sys.argv[-2]), sys.argv[-1])

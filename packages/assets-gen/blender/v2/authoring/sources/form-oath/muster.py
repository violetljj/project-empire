"""Use the same evaluated surface extraction as the first two Aegis soldiers."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from extract import extract

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cut import silhouette
from foregrip import fit
import bpy
import json
import numpy as np

source, target, *roles = sys.argv[sys.argv.index("--") + 1 :]
root, stage = Path(source), Path(target)
stage.mkdir(exist_ok=True, parents=True)
for role in roles or ("Warden", "Levy", "Knight"):
    if role != "Knight":
        bpy.ops.wm.open_mainfile(filepath=str(root / (role + ".blend")))
        fit(role)
        bpy.ops.wm.save_as_mainfile(filepath=str(stage / (role + ".blend")))
    extract(root if role == "Knight" else stage, stage, role)

    path = stage / (role + "Source.npz")
    parts = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    with np.load(path) as data:
        batch = dict(data)
    for i, (name, _, _) in enumerate(parts):
        silhouette(name, batch["p" + str(i)], role)
    np.savez(path, **batch)

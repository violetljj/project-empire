"""Use the same evaluated surface extraction as the first two Aegis soldiers."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from extract import extract

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cut import silhouette
import json
import numpy as np

root, stage = map(Path, sys.argv[sys.argv.index("--") + 1 :])
for role in ("Warden", "Levy", "Knight"):
    extract(root, stage, role)

    path = stage / (role + "Source.npz")
    parts = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))
    with np.load(path) as data:
        batch = dict(data)
    for i, (name, _, _) in enumerate(parts):
        silhouette(name, batch["p" + str(i)], role)
    np.savez(path, **batch)

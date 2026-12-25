"""Double the loose cloth sheets before UV packing; don't collapse either into piping at LOD1."""

import json
from contextlib import contextmanager
from unittest.mock import patch

import cage
import numpy as np
import ranks

REAL = ranks.ranks
CUT = cage.build
PANELS = (
    "Saddle • Silk",
    "Barding • Silk drop",
    "Chest | Wolf tails",
)


def double(folder, role):
    path = folder / (role + "Source.json")
    source = path.read_bytes()
    parts = json.loads(source)
    # Reuse Oath's actual cloth lining generator. Restore the semantic names
    # for the VAT layer; skinning may classify a swallowtail as a flag.
    keys = {}
    for item in parts:
        if item[0].startswith(PANELS):
            label = item[0] + " swallowtail"
            keys[label] = item[0]
            item[0] = label
    if not keys:
        return CUT(folder, role)
    path.write_text(json.dumps(parts), encoding="utf8")
    try:
        CUT(folder, role)
    finally:
        path.write_bytes(source)
    cache = folder / (role + ".npz")
    with np.load(cache) as low:
        data = dict(low)
    for label, normal in keys.items():
        data["groups"][data["groups"] == label] = normal
    np.savez(cache, **data)


def woven(folder, role, *, tailor):
    def plates(data, labels, budgets):
        tailor(data, labels, budgets)
        g = data["groups"]
        for key, name, n in [
            ("rug", "Saddle • Silk", 566),
            ("apron", "Barding • Silk drop", 619),
            ("cape", "Chest | Wolf tails", 393),
            ("scarf", "Chest | Cashmere shoulder", 167),
        ]:
            mask = np.char.startswith(g, name) & (data["mat"] == 0)
            if mask.any():
                labels[mask] = key
                budgets[key] = [n, n // 2, n // 3]

    REAL(folder, role, tailor=plates)


@contextmanager
def faced():
    with patch.object(cage, "build", double), patch.object(ranks, "ranks", woven):
        yield

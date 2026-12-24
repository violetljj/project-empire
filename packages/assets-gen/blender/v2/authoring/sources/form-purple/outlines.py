"""Eligibility is measured per connected sheet, then audited by actual GLB indices."""

import json
import struct
from collections import defaultdict
from unittest.mock import patch

import numpy as np
from catalog import unit


def targets(stage, role):
    with np.load(stage / (role + ".npz")) as src:
        g, p = src["groups"], src["p"]
    labels = np.full(len(p), "", dtype="<U22")
    for i in np.unique(g):
        category = ""
        if i.startswith(("Bridle • Lead", "Bridle • Hand")):
            category = "rein" if "Lead" in i else "knot"
        elif i.startswith(("Lance • shaft of", "Lance • shaft spearhead")):
            category = "point" if "spearhead" in i else "haft"
        elif i.startswith(("Sword • hollow", "Lower | prop_r | Hewing")):
            category = "blade"
        elif i.startswith(("Sword • braided", "Lower | prop_r | pear")):
            category = "hilt"
        elif i.startswith("Sword •"):
            category = i.split("• ")[-1].split(".")[0]
        elif i.startswith(("Escutcheon • grip", "Escutcheon • wrapped handle")):
            category = "handle"
        elif i.startswith(("Escutcheon • Beast", "Escutcheon • lacquer bowl")):
            category = "shield"
        elif i.startswith(("Lower | foot", "foot", "Sabatons")):
            category = "boots"
        elif i.startswith("Stirrups"):
            category = "iron"
        elif i.startswith("Chest | reserve"):
            category = "spare"
        elif i in ("hand_l", "hand_r", "string", "arrow", "prop_r", "prop_l"):
            category = i
        if category:
            labels[g == i] = category
    if role in ("Warden", "Levy", "Skirmisher", "Knight", "Arbalest"):
        hand = (g == "M.Body") & (p[:, 2] < (2.25 if role == "Knight" else 1.48))
        if role == "Arbalest":
            from arbalest_stations import FRONT, GRIP, REST

            left = ((p - GRIP) @ (-REST[:, 1])) > FRONT * 0.5
        else:
            left = p[:, 0] > 0
        labels[hand & left] = "hand_l"
        labels[hand & ~left] = "hand_r"
    if role == "Spear":
        parts = json.loads((stage / "SpearSource.json").read_bytes())
        with np.load(stage / "Spear.npz") as mesh:
            for i, (name, _, _) in enumerate(parts):
                for tag in ("Shaft", "Willow", "East crescent", "West crescent"):
                    if tag in name:
                        labels[mesh["obj"] == i] = tag
    return labels


def decode(raw):
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    return size, doc


def report(raw, labels):
    size, doc = decode(raw)
    rows = defaultdict(list)
    for mesh in doc["meshes"]:
        acc = doc["accessors"][mesh["primitives"][0]["indices"]]
        view = doc["bufferViews"][acc["bufferView"]]
        f = np.frombuffer(
            raw, "<u2", acc["count"], 28 + size + view["byteOffset"]
        ).reshape(-1, 3)
        groups, counts = np.unique(labels[f[:, 0]], return_counts=True)
        row = dict(zip(groups, counts))
        for tag in np.unique(labels):
            if tag:
                rows[str(tag)].append(int(row.get(tag, 0)))
    return dict(rows)


def refresh(stage, name):
    import outline

    asset = unit(name)
    root = stage / "issued"
    path = root / "desktop" / (asset + ".glb")
    _, doc = decode(path.read_bytes())
    labels = targets(stage, doc["nodes"][0]["name"])
    normal = outline.sheets

    def measured(p, f):
        area, span, pixels = normal(p, f)
        required = labels[f[:, 0]] != ""
        return np.where(required, np.inf, area), span, pixels

    old = report(path.read_bytes(), labels)
    with patch.object(outline, "sheets", measured):
        outline.refresh(root, asset)
    current = report(path.read_bytes(), labels)
    print("Retained", current, flush=True)
    (stage / "Tiers.json").write_text(
        json.dumps({"before": old, "protected": current}, indent=2)
    )
    assert min(current["hand_l"]) >= 8 and min(current["hand_r"]) >= 8
    for tag, counts in current.items():
        if tag not in ("cheeks", "inlays", "tendons", "tooth"):
            assert min(counts) > 0, (tag, counts)

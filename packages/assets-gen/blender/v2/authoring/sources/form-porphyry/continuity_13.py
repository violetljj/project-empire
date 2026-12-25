"""Protect both hands and every weapon component, then count actual GLB triangles, not budget hints."""

import json
import struct
from unittest.mock import patch

import numpy as np
from continuity import CORE, reinforce
from outlines import report

ROLES = {
    "Doma": "Gong",
    "Siphon": "Yan",
    "Ambrosia": "Yao",
    "Porta": "Ping",
    "Krater": "Lei",
}


def keys(r, g, p):
    if r.mounted:
        parts = {
            "sabre": ["Lance • shaft blade", "Lance • shaft sabre"],
            "spear": ["Lance • shaft of", "Lance • shaft spearhead"],
            "gun": CORE["Long"],
            "bow": CORE["Yu"],
        }[r.tool]
        parts = parts + ["Stirrups", "Sabatons", "Bridle • Hand", "Bridle • Lead"]
        if r.code in ("Brontes", "Tagma", "Aetos"):
            parts += ["Bridle • Sun curb"]
    elif r.code in ROLES:
        parts = CORE[ROLES[r.code]]
    else:
        parts = ["prop_r"]
    masks = {tag: np.char.startswith(g, tag) for tag in parts}
    if r.mounted:
        feet = np.char.startswith(g, "Destrier • Hooves")
        for sign in (-1, 1):
            for front in (False, True):
                masks[f"sole_{sign}_{'fore' if front else 'hind'}"] = (
                    feet & (sign * p[:, 0] > 0) & ((p[:, 1] < 0) == front)
                )
    if r.node in ["Friar", "Regent"]:
        for side in ["l", "r"]:
            masks["hand_" + side] = g == "hand_" + side
    else:
        hands = (g == "M.Body") & (p[:, 2] < (2.25 if r.mounted else 1.464))
        if r.node == "Gunner":
            from gunner_stations import FRONT, GRIP, REST

            left = ((p - GRIP) @ (-REST[:, 1])) > FRONT * 0.5
        else:
            left = p[:, 0] > 0
        masks["hand_l"] = hands & left
        masks["hand_r"] = hands & ~left
    return masks


def profiles(r, g, p):
    """Preserve thumbnail silhouettes. The bag, shafts and fletching share one object.
    Keep ear tips separate from the eyes so that one cannot disguise a missing ear.
    """
    if not r.mounted or r.mount == "camel":
        return {}
    head = np.char.startswith(g, "Destrier • Eyes")
    ears = head & (p[:, 2] > 2.065)
    keep = {
        "ear_l": ears & (p[:, 0] > 0),
        "ear_r": ears & (p[:, 0] < 0),
        "orbit_muzzle": head & ~ears,
        "mane": np.char.startswith(g, "Destrier • Mane"),
        "Bridle • Sun curb": np.char.startswith(g, "Bridle • Sun curb"),
    }
    if r.code == "Toxotes":
        bag = np.char.startswith(g, "Saddle • Birch quiver")
        keep["quiver"] = bag & (p[:, 2] < 1.978)
        keep["shafts"] = bag & (p[:, 2] >= 1.978)
    if r.code == "Tagma":
        keep["crest"] = np.char.startswith(g, "Bridle • Porphyry crest")
        keep["streamers"] = np.char.startswith(g, "Lance • shaft streamers")
    if r.code == "Aetos":
        wings = np.char.startswith(g, "Armet • Porphyry pinion")
        keep["pinion_l"] = wings & (p[:, 0] > 0)
        keep["pinion_r"] = wings & (p[:, 0] < 0)
    return keep


def standard_tip(glb, labels, simplify):
    # A global fit left just two edge-on triangles for the streamers. Carry
    # the middle-tier point and ribbons into both cheap tiers without new VAT.
    data = glb.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    acc = doc["accessors"][doc["meshes"][1]["primitives"][0]["indices"]]
    start = doc["bufferViews"][acc["bufferView"]]["byteOffset"] + acc.get(
        "byteOffset", 0
    )
    faces = np.frombuffer(data, "<u2", acc["count"], 28 + n + start).reshape(-1, 3)
    tip = np.isin(labels, ["streamers", "Lance • shaft spearhead"])
    guide = faces[tip[faces[:, 0]]]
    assert 32 <= len(guide) <= 180

    def cut(*args, **kwargs):
        low = simplify(*args, **kwargs).reshape(-1, 3)
        return np.vstack([low[~tip[low[:, 0]]], guide]).ravel()

    return cut


def recut(stage, r):
    import outline

    low = stage / (r.node + ".npz")
    with np.load(low) as cage:
        g, p = cage["groups"], cage["p"]
    keep = keys(r, g, p)
    keep.update(profiles(r, g, p))
    assert all(mask.any() for mask in keep.values()), (
        list(np.unique(g)),
        {name: int(mask.sum()) for name, mask in keep.items()},
    )
    labels = np.full(len(p), "", dtype="<U50")
    for name, mask in keep.items():
        labels[mask] = name
    root = stage / "issued"
    glb = root / "desktop" / (r.asset + ".glb")
    base = outline.sheets

    def measured(pos, f):
        area, span, visible = base(pos, f)
        return np.where(labels[f[:, 0]] != "", np.inf, area), span, visible

    before = report(glb.read_bytes(), labels)
    cut = standard_tip(glb, labels, outline.cut) if r.code == "Tagma" else outline.cut
    with patch.object(outline, "sheets", measured), patch.object(outline, "cut", cut):
        outline.refresh(root, r.asset)
    reinforce(stage, r.asset, keep)
    current = report(glb.read_bytes(), labels)
    print("GEOMETRY", current, flush=True)
    (stage / "Tiers.json").write_text(
        json.dumps(
            {"before": before, "protected": current}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )
    assert all(min(row) >= 2 for row in current.values())
    assert min(current["hand_l"] + current["hand_r"]) >= 8

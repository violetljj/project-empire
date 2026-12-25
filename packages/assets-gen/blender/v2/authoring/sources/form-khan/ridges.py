"""Distance-only refit. Protect a weapon's small bridges even where the
sixteen-view visibility budget alone would classify them as stitching."""

from pathlib import Path
import ctypes
import json
import struct
import sys
from unittest.mock import patch
import meshoptimizer as mo
import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
from tribes import catalog
import outline


def streams(raw):
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])
    # Index buffers for the close tiers precede the mutable distance indices.
    start = doc["bufferViews"][-2]["byteOffset"]
    return doc["meshes"][:2], doc["accessors"][:-2], raw[28 + n : 28 + n + start]


def rebuild(stage, key, *, pattern=None):
    row = pattern if pattern is not None else catalog[key]
    mesh = np.load(stage / (row.role + ".npz"))
    groups = mesh["groups"]
    source = json.loads((stage / (row.role + "Source.json")).read_bytes())
    names = np.array([r[0] for r in source])
    names = names[np.maximum(mesh["obj"], 0)]
    # Rigid props include arrows and bowstrings generated after the high mesh.
    kit = np.zeros(len(names), bool)
    for token in (
        "Branch",
        "crescent",
        "Willow",
        "Socket",
        "Shaft",
        "pear haft",
        "hook",
        "Bi heart",
        "Bi ring",
        "flights",
        "Vigil / Stave",
        "Vigil / Spar",
        "Vigil / Standard",
        "Vigil / Tamga",
        "quarrel",
        "foregrip",
        "swallow",
        "bowstring",
        "Watch / Ash",
        "Watch / Yard",
        "Watch / Silk",
        "Watch / Spring",
        "Watch / Wing",
        "Watch / Quill",
        "Watch / Aqua",
        "Watch / Ampulla",
        "throwing dart",
        "reserve darts",
        "hollow bevel",
        "grip",
        "Sun / Grip",
        "Sun / Cedar core",
        "Sun / Obsidian",
        "Sun / Binding",
        "trench adze",
        "driving tooth",
        "socket iron",
        "ash helve",
        "Shank",
        "Mandorla",
        "Lotus",
        "split stake",
        "wine staves",
        "bail",
        "ember",
    ):
        kit |= np.char.find(names, token) >= 0
    kit |= np.isin(groups, ["arrow", "string", "hand_l", "hand_r"])
    kit |= ((names == "M.Body") | (names == "F.Body")) & (mesh["p"][:, 2] < 1.384)
    kit |= np.char.startswith(names, "Longbow") | np.char.startswith(names, "Spear •")
    kit |= np.isin(groups, ["prop_r", "prop_l"]) & ~np.char.startswith(names, "Watch /")
    core = kit[mesh["f"][:, 0]]
    # A plume has two skins. Independent visibility scores can select
    # different feathers from each side, even within one crest.
    vanes = np.char.startswith(names[mesh["f"][:, 0]], "Sun / Fan")
    assert np.any(core)

    def cut(pos, normal, uv, faces, target, far, metrics, saddle, cuffs):
        assert np.array_equal(faces, mesh["f"])
        area, span, pixels = metrics
        # Keep two streams disjoint: thin connections cannot collapse into a
        # nearby wrist, a tiny sash cannot absorb a whole finger's error bound.
        visible = (area >= 0.08) | (span >= 0.45) | (pixels >= (410 if far else 112))
        visible |= vanes & (span > 0.09)
        visible |= (pixels > 13) & (span > 0.247) & (area > 0.009)
        if not far:
            visible |= pixels >= 74
        if cuffs:
            visible |= (area >= (0.012 if far else 0.006)) | (span >= (0.158 if far else 0.106))
        attrs = np.ascontiguousarray(np.column_stack((normal, uv)), "f")
        weights = np.array([0.005, 0.005, 0.005, 0.018, 0.018], "f")
        packets = []
        for protected, mask in ((False, visible & ~core), (True, core)):
            portion = 0.28 if protected else 0.72
            lane = np.ascontiguousarray(faces[mask].ravel(), dtype="I")
            dest = np.empty_like(lane)
            error = (0.0057 if far else 0.0035) if protected else (0.0092 if far else 0.0049)
            n = mo.simplify_with_attributes(
                dest,
                lane,
                pos,
                attrs,
                weights,
                target_index_count=min(len(lane), int(target * portion) * 3),
                target_error=ctypes.c_float(error),
            )
            assert n
            packets.append(dest[:n])
        merged = np.concatenate(packets)
        out = np.empty_like(merged)
        mo.optimize_vertex_cache(out, merged, vertex_count=len(pos))
        return out.astype("<u2")

    file = stage / "issued/desktop" / (row.asset + ".glb")
    before = streams(file.read_bytes())
    with patch.object(outline, "cut", cut):
        outline.refresh(stage / "issued", row.asset)
    assert before == streams(file.read_bytes())


if __name__ == "__main__":
    rebuild(Path(sys.argv[-2]), sys.argv[-1])

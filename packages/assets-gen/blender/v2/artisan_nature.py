"""Rebuild authored static resources into a review directory, without touching any manifests.

blender -b -t 2 --factory-startup --python-exit-code 1 -P packages/assets-gen/blender/v2/artisan_nature.py
    -- --out tmp/living-nature/review pine_tree pine_tree_v2 pine_tree_v3

For the rock, supply --scan-root with the local scan folder or the original
3350-triangle v2_rock.glb (e.g. revision fa1c93b8). No download is performed.
"""

import argparse
from pathlib import Path
import sys

import bpy

BIRCH_KEYS = ("birch_tree", "birch_tree_v2", "birch_tree_v3")
PINE_KEYS = ("pine_tree", "pine_tree_v2", "pine_tree_v3")

# Frozen envelopes (width, depth, height), in tiles. Preserve picking and overlap.
SPAN = {
    "gold_mine": (1.8938, 1.4954, .9903),
    "stone_mine": (1.3359, 1.1789, .7070),
    "berry_bush": (1.3315, 1.3412, .9510),
    "shrub": (1.4556, 1.5054, .9719),
    "oak_tree": (4.5315, 4.1720, 2.8054),
    "oak_tree_v2": (3.9851, 3.9630, 3.5864),
    "oak_tree_v3": (3.8478, 4.1059, 3.8992),
    "birch_tree": (2.8244, 2.6695, 3.7509),
    "birch_tree_v2": (2.5527, 2.7163, 4.0370),
    "birch_tree_v3": (2.6781, 2.6621, 4.4733),
    "pine_tree": (3.9161, 3.7488, 3.5935),
    "pine_tree_v2": (3.6074, 3.2576, 4.0758),
    "pine_tree_v3": (3.9449, 3.3754, 3.8890),
    "rock": (1.1800, 1.0200, .8400),
}
# Rich seams have their own silhouette. The additional 1.45 scale is in the
# client so the authored envelopes match the ordinary resources exactly.
for _mine in ("gold_mine", "stone_mine"):
    SPAN["rich_" + _mine] = SPAN[_mine]


def fit(key):
    parts = [part.data for part in bpy.context.scene.objects if part.type == "MESH"]
    for axis, length in enumerate(SPAN[key]):
        coordinates = [v.co[axis] for data in parts for v in data.vertices]
        scale = length / (max(coordinates) - min(coordinates))
        for data in parts:
            for v in data.vertices:
                v.co[axis] *= scale
    for data in parts:
        data.update()


def pine_leader(document, identity):
    # Matching the bounds of the leaf cards alone used to hide a cut-off trunk.
    parts = [part for mesh in document["meshes"] for part in mesh["primitives"]]
    by_name = {document["materials"][p["material"]]["name"]:p for p in parts}
    if len(parts) != 2 or set(by_name) != {"Pine alpha-cut foliage", "Empire PBR/wood_bark"}:
        raise ValueError(f"{identity}: lost a renderer material slot")
    wood = by_name["Empire PBR/wood_bark"]
    return document["accessors"][wood["attributes"]["POSITION"]]["max"][1]


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build import static_model
    from finish import glb_document
    from artisan_nature_oak import oak_key

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scan-root", type=Path)
    parser.add_argument("keys", nargs="+", choices=SPAN)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if "rock" in args.keys and args.scan_root is None:
        parser.error("rock requires --scan-root (local scan folder or untouched GLB)")
    args.out.mkdir(parents=True, exist_ok=True)
    families = (PINE_KEYS, BIRCH_KEYS, tuple(oak_key(i) for i in range(3)))
    for key in args.keys:
        variants = next((group for group in families if key in group), ())
        variant = variants.index(key) if key in variants else 0
        for suffix in (("", "_lod1") if key in variants else ("",)):
            identity = "v2_" + key + suffix
            logical = variants[0] + suffix if key in variants else key
            row, report = static_model(identity, logical, variant, args.out.resolve(), 2, args.scan_root, is_prop=False)
            if tuple(row["footprintTiles"]) != SPAN[key][:2]:
                raise ValueError(f"{identity}: changed horizontal envelope: {row['footprintTiles']}")
            if suffix and report["triangles"] > 900:
                print(f"[art-review] {identity}: over 900 interior triangles")
            if key == "rock" and report["triangles"] > 3350:
                print(f"[art-review] {identity}: over 3350 boulder triangles")
            if key in variants or key == "rock" or key.endswith("_mine"):
                doc = glb_document(args.out / (identity + ".glb"))
                bounds = [doc["accessors"][p["attributes"]["POSITION"]]
                          for mesh in doc["meshes"] for p in mesh["primitives"]]
                height = max(b["max"][1] for b in bounds) - min(b["min"][1] for b in bounds)
                if abs(height - SPAN[key][2]) > .001:
                    raise ValueError(f"{identity}: changed height: {height}")
                if key in (*BIRCH_KEYS, *PINE_KEYS) and "KHR_texture_transform" in doc.get("extensionsUsed", []):
                    raise ValueError(f"{identity}: bark maps must share untransformed UV0")
                if key in PINE_KEYS:
                    if report["triangles"] > (888 if suffix else 3698):
                        print(f"[art-review] {identity}: exceeded original pine reference")
                    leader = pine_leader(doc, identity)
                    if not suffix:
                        edge_leader = leader
                    elif abs(edge_leader-leader) > .04:
                        raise ValueError(f"{identity}: trunk mismatch: {leader} vs {edge_leader}")
            print(row, report, flush=True)

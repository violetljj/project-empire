"""Rebuild authored static resources into a review directory, without touching any manifests.

blender -b -t 2 --factory-startup --python-exit-code 1 -P packages/assets-gen/blender/v2/artisan_nature.py
    -- --out tmp/pass-nature/review gold_mine stone_mine berry_bush shrub oak_tree oak_tree_v2 oak_tree_v3
"""

import argparse
from pathlib import Path
import sys

import bpy

BIRCH_KEYS = ("birch_tree", "birch_tree_v2", "birch_tree_v3")

# Frozen horizontal envelopes, in tiles. Changing art must not change picking or overlap.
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
}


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


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build import static_model
    from finish import glb_document
    from artisan_nature_oak import oak_key

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("keys", nargs="+", choices=SPAN)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.out.mkdir(parents=True, exist_ok=True)
    for key in args.keys:
        variants = BIRCH_KEYS if key in BIRCH_KEYS else [oak_key(i) for i in range(3)]
        variant = variants.index(key) if key in variants else 0
        for suffix in (("", "_lod1") if key in variants else ("",)):
            identity = "v2_" + key + suffix
            logical = variants[0] + suffix if key in variants else key
            row, report = static_model(identity, logical, variant, args.out.resolve(), 2, None, is_prop=False)
            if tuple(row["footprintTiles"]) != SPAN[key][:2]:
                raise ValueError(f"{identity}: changed horizontal envelope: {row['footprintTiles']}")
            if suffix and report["triangles"] > 900:
                raise ValueError(f"{identity}: exceeded interior budget")
            if key in variants:
                doc = glb_document(args.out / (identity + ".glb"))
                bounds = [doc["accessors"][p["attributes"]["POSITION"]]
                          for mesh in doc["meshes"] for p in mesh["primitives"]]
                height = max(b["max"][1] for b in bounds) - min(b["min"][1] for b in bounds)
                if abs(height - SPAN[key][2]) > .001:
                    raise ValueError(f"{identity}: changed crown height: {height}")
                if key in BIRCH_KEYS and "KHR_texture_transform" in doc.get("extensionsUsed", []):
                    raise ValueError(f"{identity}: birch bark maps must share untransformed UV0")
            print(row, report, flush=True)

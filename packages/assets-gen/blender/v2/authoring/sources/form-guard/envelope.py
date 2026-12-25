"""Audit Guard GLBs directly against high-resolution author meshes, not just LOD0.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P envelope.py --
  pairs.json crates/empire-client/assets/models/v2 report_dir [asset-id ...]
The list contains {"id": "v2_...", "model": "path/to/author.blend"} records. Use
the extraction pose. Differences such as a separate display pose need manual review.
Distances are sampled in authoring millimetres. This is not a contact/normal test.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def layers(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])

    def values(index, columns):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]]
        width = np.dtype(dtype).itemsize
        return np.ndarray(
            (accessor["count"], columns),
            dtype,
            raw,
            offset=28 + size + view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
            strides=(view.get("byteStride", columns * width), width),
        )

    if len(doc["meshes"]) != 4:
        raise ValueError(f"{path}: expected four Guard LODs")
    trees = []
    high = None
    for m in doc["meshes"]:
        (primitive,) = m["primitives"]
        p = values(primitive["attributes"]["POSITION"], 3)
        # Inverse of field.coord and the 1:2 asset-root scale.
        vertices = p[:, [0, 2, 1]] * np.array([2, -2, 2], dtype="f")
        faces = values(primitive["indices"], 1).reshape(-1, 3)
        if high is None:
            high = vertices
        elif not np.array_equal(high, vertices):
            raise ValueError(f"{path}: rank changes VAT addresses")
        trees.append(BVHTree.FromPolygons(vertices.tolist(), faces.tolist(), all_triangles=True))
    return hashlib.sha256(raw).hexdigest(), trees, high


def surface(obj):
    # Include extremal vertices of every part, however small the part is relative
    # to the actor. A broken spear can leave four mutually consistent silhouettes.
    mesh = obj.data
    n = len(mesh.vertices)
    points = np.empty((n, 3), "f")
    mesh.vertices.foreach_get("co", points.ravel())
    world = np.array(obj.matrix_world, dtype="f")
    p = points @ world[:3, :3].T + world[:3, 3]
    projection = (
        p
        @ np.array(
            [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1], [1, -1, 1], [1, -1, -1], [-1, -1, 1]],
            dtype="f",
        ).T
    )
    indices = np.unique(
        np.concatenate(
            [projection.argmin(0), projection.argmax(0), np.linspace(0, n - 1, min(48, n), dtype=int)]
        )
    )
    return p[indices].tolist()


def audit(asset, source, path):
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    graph = bpy.context.evaluated_depsgraph_get()
    digest, trees, _ = layers(path)
    records = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        evaluated = obj.evaluated_get(graph)
        if not len(evaluated.data.polygons):
            continue
        points = surface(evaluated)
        gaps = [round(1000 * max(tree.find_nearest(p)[3] for p in points), 1) for tree in trees]
        records.append(dict(name=obj.name, bone=obj.parent_bone, probes=len(points), gapMm=gaps))
    if not records:
        raise ValueError(f"{asset}: no visible author geometry")
    return dict(id=asset, deployment=digest, model=source.name, parts=records)


def measure(asset, path, dest):
    digest, trees, high = layers(path)
    # One sample per distinct LOD0 position. Save supporting vertex IDs so a
    # fitter can preserve an entire island, never an isolated missed triangle.
    _, ids = np.unique(high, axis=0, return_index=True)
    points = high[ids].tolist()
    levels = []
    for rank, tree in enumerate(trees[1:], start=1):
        distances = np.array([tree.find_nearest(p)[3] for p in points]) * 1000
        mask = np.flatnonzero(distances >= 50.0)
        levels.append(
            dict(
                rank=rank,
                peakMm=round(float(np.max(distances)), 2),
                p99Mm=round(float(np.percentile(distances, 99)), 2),
                beyond50=len(mask),
            )
        )
        if dest:
            # Sorted by error, then by the stable lexicographic position key.
            ranked = mask[np.argsort(-distances[mask], kind="stable")]
            levels[-1]["misses"] = [[int(ids[i]), round(float(distances[i]), 2)] for i in ranked]
    return dict(id=asset, source=digest, positions=len(points), levels=levels)


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("pairs", type=Path)
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--tiers", action="store_true", help="Compare all LOD0 vertices against LOD1–3")
    parser.add_argument("--detailed", action="store_true", help="Include vertex IDs for the fitter")
    args = parser.parse_args(argv)
    dest = args.output.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    pairs = json.loads(args.pairs.read_bytes())
    if not pairs or not set(args.ids).issubset(item["id"] for item in pairs):
        raise ValueError("no models or unknown selection")
    for item in pairs:
        key = item["id"]
        if args.ids and key not in args.ids:
            continue
        if not key.startswith("v2_") or not key.replace("_", "").isalnum():
            raise ValueError(key)
        glb = args.models.resolve() / (key + ".glb")
        if args.tiers:
            data = measure(key, glb, args.detailed)
            print("TIERS", key, *(x["peakMm"] for x in data["levels"]), flush=True)
        else:
            data = audit(key, Path(item["model"]).resolve(), glb)
            peak = max(data["parts"], key=lambda r: r["gapMm"][0])
            print("CHECK", key, peak["name"], peak["gapMm"], flush=True)
        (dest / (key + ".json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :])

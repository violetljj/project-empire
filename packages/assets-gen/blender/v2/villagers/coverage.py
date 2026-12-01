"""Measure the visible ownership cloth from the actual positions in the VAT."""

from hashlib import sha256
import json
from math import cos, radians, sin
from pathlib import Path
import struct
import sys

import numpy as np


sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "vat"))
from codec import decode_positions, frame_from_atlas, read_png


SIZE = 384


def triangles(raw, bake):
    end = 20 + struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:end])
    indices, ownership = [], []
    for binding in bake["primitives"]:
        primitive = gltf["meshes"][binding["mesh"]]["primitives"][binding["primitive"]]
        accessor = gltf["accessors"][primitive["indices"]]
        view = gltf["bufferViews"][accessor["bufferView"]]
        offset = end + 8 + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        dtype = {5121: "u1", 5123: "<u2", 5125: "<u4"}[accessor["componentType"]]
        faces = np.frombuffer(raw, dtype=dtype, count=accessor["count"], offset=offset).reshape(-1, 3)
        indices.append(faces.astype(np.int32) + binding["vertexOffset"])
        ownership.append(np.full(len(faces), 2 if binding["isTeamColor"] else 1, dtype=np.uint8))
    return np.concatenate(indices), np.concatenate(ownership)


def project(points, angle):
    azimuth, elevation = radians(angle), radians(35)
    forward = np.array((sin(azimuth)*cos(elevation), sin(elevation), cos(azimuth)*cos(elevation)))
    right = np.array((cos(azimuth), 0, -sin(azimuth)))
    matrix = np.stack((right, np.cross(forward, right), forward), axis=1)
    projected = points @ matrix
    flat = projected[:, :2]
    lo = flat.min(axis=0)
    hi = flat.max(axis=0)
    flat[:] = (flat - (lo+hi)/2) * ((SIZE-4)/(hi-lo).max()) + SIZE/2
    return projected


def visible_fraction(points, indices, owners):
    depth = np.full((SIZE, SIZE), -np.inf, dtype=np.float32)
    mask = np.zeros((SIZE, SIZE), dtype=np.uint8)
    tris = points[indices]
    lows = np.maximum(0, np.floor(tris[..., :2].min(axis=1)).astype(int))
    highs = np.minimum(SIZE, np.ceil(tris[..., :2].max(axis=1)).astype(int))
    for tri, owner, lo, hi in zip(tris, owners, lows, highs, strict=True):
        x0, y0 = lo
        x1, y1 = hi
        if x1 <= x0 or y1 <= y0:
            continue
        a, b, c = tri
        u, v = b-a, c-a
        determinant = u[0]*v[1] - u[1]*v[0]
        if abs(determinant) < 1e-8:
            continue
        x = np.arange(x0, x1)[None, :] + .5 - a[0]
        y = np.arange(y0, y1)[:, None] + .5 - a[1]
        s = (v[1]*x - v[0]*y) / determinant
        t = (u[0]*y - u[1]*x) / determinant
        z = a[2] + s*u[2] + t*v[2]
        window = depth[y0:y1, x0:x1]
        inside = (s >= 0) & (t >= 0) & (s+t <= 1) & (z > window)
        window[inside] = z[inside]
        mask[y0:y1, x0:x1][inside] = owner
    return np.count_nonzero(mask == 2) / np.count_nonzero(mask)


def measure(glb, vat):
    bake = json.loads((vat / "vat.json").read_text(encoding="utf-8"))
    raw = glb.read_bytes()
    if sha256(raw).hexdigest() != bake["sourceSha256"]:
        raise ValueError("VAT source digest mismatch")
    atlas = read_png(vat / "positions.png").reshape(bake["atlas"]["vertexLanes"], bake["frames"], bake["atlas"]["width"], 3)
    low = np.array(bake["bounds"]["min"])
    span = np.array(bake["bounds"]["max"]) - low
    indices, owners = triangles(raw, bake)
    results = []
    for clip in bake["clips"]:
        first = clip["firstFrame"]
        length = clip["frameCount"] - 1
        for frame in (first, first+length//2, first+length):
            points = decode_positions(frame_from_atlas(atlas, frame, bake["vertices"]), low, span)
            for angle in range(0, 360, 45):
                ratio = visible_fraction(project(points, angle), indices, owners)
                results.append({"clip": clip["name"], "frame": frame, "azimuth": angle, "teamFraction": ratio})
    worst = max(results, key=lambda row: row["teamFraction"])
    print(json.dumps({"assetId": bake["assetId"], "elevationDegrees": 35, "samples": len(results), "max": worst}))
    if worst["teamFraction"] > .15:
        raise ValueError(f"Team cloth exceeds 15% of visible area: {worst}")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    measure(Path(args[0]), Path(args[1]))

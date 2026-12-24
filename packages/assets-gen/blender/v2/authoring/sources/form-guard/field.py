"""Emit a single atlas mesh plus the 30 Hz position/normal field used by the native client."""

import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

import bpy
import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parents[4] / "vat")]
from codec import atlas_shape, encode_normals, encode_positions, save_atlas

import motion

ids = {"Spear": "v2_spearman_west_europe", "Archer": "v2_archer_west_europe"}


def coord(a):
    return a[:, [0, 2, 1]].astype("<f4") * np.array([1, 1, -1], dtype="f")


def glb(stage, role, p, n, mesh, skin, rig=None):
    t = mesh["f"]
    uv = mesh["uv"]
    color = np.full((len(p), 4), 255, dtype="B")
    color[:, 0] = skin["team"].astype("B") * 255
    tangent = skin["tan"].copy()
    tangent[:, :3] = coord(tangent)
    P = coord(p) * 0.5
    buf = bytearray()
    views, acc, images, textures = [], [], [], []

    def view(raw):
        buf.extend(bytes(-len(buf) % 4))
        views.append({"buffer": 0, "byteLength": len(raw), "byteOffset": len(buf)})
        buf.extend(raw)
        return len(views) - 1

    def store(arr, typ, ct=5126, **kw):
        acc.append(
            dict(
                bufferView=view(arr.tobytes()),
                componentType=ct,
                type=typ,
                count=len(arr),
                **kw,
            )
        )
        return len(acc) - 1

    attrs = {
        "POSITION": store(P, "VEC3", min=P.min(0).tolist(), max=P.max(0).tolist()),
        "NORMAL": store(coord(n), "VEC3"),
        "TANGENT": store(tangent, "VEC4"),
        "TEXCOORD_0": store(uv.astype("<f4"), "VEC2"),
        "COLOR_0": store(color, "VEC4", 5121, normalized=True),
    }
    if rig is not None:
        attrs["TEXCOORD_1"] = store(rig.astype("<f4"), "VEC2")
    idx = store(t.astype("<u2").ravel(), "SCALAR", 5123)
    for key in ["color", "surface", "normal"]:
        images.append(
            {
                "bufferView": view((stage / (role + "-" + key + ".png")).read_bytes()),
                "mimeType": "image/png",
            }
        )
        textures.append({"source": len(textures), "sampler": 0})
    mat = {
        "name": "MAT_VAT_ATLAS",
        "doubleSided": False,
        "pbrMetallicRoughness": {
            "baseColorTexture": {"index": 0},
            "metallicRoughnessTexture": {"index": 1},
        },
        "occlusionTexture": {"index": 1},
        "normalTexture": {"index": 2},
    }
    prim = {
        "attributes": attrs,
        "indices": idx,
        "material": 0,
        "mode": 4,
        "extras": {
            "empireTeamColorAttribute": "COLOR_0.r",
            "empireFrontVertices": len(p),
            "empireFrontTriangles": len(t),
        },
    }
    # Alternate index lists are not nodes: there is still only one visible
    # mesh, material, animation clock and VAT track per authored vertex.
    meshes = [{"primitives": [prim]}]
    with np.load(stage / (role + "Ranks.npz")) as ranks:
        for level in range(1, 4):
            indices = ranks[f"lod{level}"]
            assert len(p) <= 65535 and indices.max() < len(p)
            index = store(indices.astype("<u2"), "SCALAR", 5123)
            meshes.append(
                {
                    "name": f"GuardLOD{level}",
                    "primitives": [
                        {
                            "attributes": attrs,
                            "indices": index,
                            "material": 0,
                            "mode": 4,
                        }
                    ],
                }
            )
    buf.extend(bytes(-len(buf) % 4))
    obj = {
        "asset": {"version": "2.0", "generator": "Empire / Aegis V2"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": role}],
        "meshes": meshes,
        "accessors": acc,
        "bufferViews": views,
        "buffers": [{"byteLength": len(buf)}],
        "materials": [mat],
        "images": images,
        "textures": textures,
        "samplers": [
            {"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}
        ],
    }
    js = json.dumps(obj, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return (
        struct.pack("<4s4I", b"glTF", 2, len(js) + len(buf) + 28, len(js), 0x4E4F534A)
        + js
        + struct.pack("<II", len(buf), 0x004E4942)
        + buf
    )


def digest(b):
    return sha256(b).hexdigest()


def save(path, d):
    raw = (json.dumps(d, separators=(",", ":")) + "\n").encode()
    path.write_bytes(raw)
    return digest(raw)


def bake(stage, out, role, *, animation=motion, roster=ids, joints=None):
    asset = roster[role]
    if asset == "v2_spearman_west_europe" and animation is motion:
        from spear_cast import Thrust

        animation = Thrust(stage)
    folder = out / "desktop" / "vat" / asset
    folder.mkdir(parents=True, exist_ok=True)
    low = np.load(stage / (role + ".npz"))
    skin = np.load(stage / (role + "Map.npz"))
    p, n, groups = [low[k] for k in ["p", "n", "groups"]]
    rig = joints(low, role) if joints else None
    data = glb(stage, role, p, n, low, skin, rig)
    (out / "desktop" / (asset + ".glb")).write_bytes(data)
    positions, normals, clips = [], [], []
    for clip, seconds in animation.seconds[role].items():
        count = round(seconds * 30) + 1
        loop = clip not in ("attack", "death", "recoil")
        clips.append(
            {
                "name": clip,
                "firstFrame": len(positions),
                "frameCount": count,
                "durationSeconds": seconds,
                "loopByDefault": loop,
            }
        )
        for t in np.linspace(0, 1, count):
            a, b = animation.pose(p, n, groups, role, clip, t)
            positions.append(coord(a) * 0.5)
            normals.append(coord(b))
        if loop:
            assert np.max(np.abs(positions[-count] - positions[-1])) < 1e-5
            positions[-1] = positions[-count]
            normals[-1] = normals[-count]
    a, b = np.array(positions), np.array(normals)
    assert np.isfinite(a).all() and np.isfinite(b).all()
    assert np.max(np.abs(np.linalg.norm(b, axis=2) - 1)) < 0.01
    lo = a.min((0, 1))
    hi = a.max((0, 1))
    packed = encode_positions(a, lo, hi - lo)
    frame_hashes = [
        digest(np.ascontiguousarray(frame, "<u2").tobytes()) for frame in packed
    ]
    width, lanes, height = atlas_shape(len(a), len(p))
    for name, img in [("positions.png", packed), ("normals.png", encode_normals(b))]:
        save_atlas(folder / name, img)
    meta = {
        "formatVersion": 1,
        "assetId": asset,
        "blenderVersion": bpy.app.version_string,
        "sourceSha256": digest(data),
        "fps": 30,
        "vertices": len(p),
        "frames": len(a),
        "primitives": [
            {
                "node": 0,
                "mesh": 0,
                "primitive": 0,
                "positionAccessor": 0,
                "vertexOffset": 0,
                "vertexCount": len(p),
                "isTeamColor": False,
                "teamColorAttribute": "COLOR_0.r",
            }
        ],
        "positionSpace": "glTF asset-root meters (+Y up, +Z forward)",
        "bounds": {"min": lo.tolist(), "max": hi.tolist()},
        "encoding": {
            "range": [0, 65535],
            "positions": "rgb16-unorm",
            "normals": "gray-alpha16-octahedral-unorm",
        },
        "atlas": {
            "width": width,
            "height": height,
            "vertexLanes": lanes,
            "layout": "x=vertexIndex%width, y=(vertexIndex/width)*frames+frameIndex",
        },
        "textureBytes": {
            k: (folder / k).stat().st_size for k in ["positions.png", "normals.png"]
        },
        "gpuBytesRgba16PlusRg16": width * height * 12,
        "clips": clips,
    }
    proof = out / "sources" / "form-guard" / "reference"
    proof.mkdir(parents=True, exist_ok=True)
    save(
        proof / (asset + ".json"),
        {
            "asset": asset,
            "source": digest(data),
            "metadata": save(folder / "vat.json", meta),
            "normals": digest((folder / "normals.png").read_bytes()),
            "samples": frame_hashes,
            "extents": np.round(
                np.concatenate((a.min(1), a.max(1)), axis=1).astype(float), 6
            ).tolist(),
        },
    )
    print(asset, len(p), len(low["f"]), len(a), lo, hi, flush=True)


if __name__ == "__main__":
    stage, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    for role in ids:
        bake(stage, out, role)

"""Reproducible regional timber for the native renderer.

python -B packages/assets-gen/blender/v2/groves/publish.py --out tmp/forest palm bamboo sakura
The three poses of a species, and both levels, share one alpha-cut atlas.
"""
import argparse
from importlib import import_module
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
from bough import Bough, tangents
from woodgrain import dye, unwrap

SPECIES = {"palm": "palm_tree", "bamboo": "bamboo_grove", "sakura": "sakura_tree"}


def atlas(image):
    """Dilate pigment, not coverage. Even a tiny mip mustn't mix black into the twigs."""
    if image.mode != "RGBA":
        raise ValueError("Expected RGBA foliage")
    if max(image.size) > 1024:
        print(f"[art-review] foliage {image.size} vs 1024 reference")
    rgba = np.array(image)
    remaining = rgba[:, :, 3] == 0
    if np.all(remaining) or not np.any(remaining):
        raise ValueError("A spray needs both pigment and clear air")
    mip = image
    while np.any(remaining) and max(mip.size) > 1:
        mip = mip.resize(tuple(max(1, i//2) for i in mip.size), Image.Resampling.BOX)
        sample = np.asarray(mip.resize(image.size, Image.Resampling.NEAREST))
        fill = remaining & (sample[:, :, 3] > 1)
        rgba[fill, :3] = sample[fill, :3]
        remaining[fill] = False
    stream = BytesIO()
    Image.fromarray(rgba).save(stream, "PNG", compress_level=9)
    return stream.getvalue()


def pad(data, char=b'\0'):
    return data + char * (-len(data) % 4)


def model(name, species, g, png, bark):
    """glTF 2.0; no transforms or shared external paths, one draw per material."""
    binary = bytearray()
    views, accessors, parts = [], [], []

    def block(data, target=None):
        view = {"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)}
        if target:
            view["target"] = target
        views.append(view)
        binary.extend(pad(data))
        return len(views) - 1

    def add(arr, layout, bounds=False):
        index = layout == "SCALAR"
        if index:
            arr = arr.astype("<u2" if arr.max() < 65535 else "<u4")
        ac = {"bufferView": block(arr.tobytes(), 34963 if index else 34962),
              "componentType": (5123 if arr.itemsize == 2 else 5125) if index else 5126,
              "type": layout, "count": len(arr)}
        if bounds:
            ac.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        accessors.append(ac)
        return len(accessors) - 1

    stem = unwrap(g.wood)
    for slot, (p, normals, surface, triangles) in enumerate([stem[:4], g.leaves.arrays()]):
        uv = stem[4] if slot == 0 else surface
        attrs = {"POSITION": add(p, "VEC3", True), "NORMAL": add(normals, "VEC3"),
                 "TEXCOORD_0": add(uv, "VEC2"),
                 "TANGENT": add(tangents(p, normals, uv, triangles), "VEC4")}
        if slot == 0:
            attrs["COLOR_0"] = add(np.column_stack((surface, np.ones(len(p), '<f4'))), "VEC4")
        parts.append({"attributes": attrs, "indices": add(triangles, "SCALAR"), "material": slot})

    maps = list(zip(("sprays", "grain", "relief", "orm"), (png, *bark), strict=True))
    images = [{"name": species + " " + key, "mimeType": "image/png", "bufferView": block(data)}
              for key, data in maps]
    doc = {
        "asset": {"generator": "Empire / regional groves", "version": "2.0"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": parts}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}],
        "images": images,
        "samplers": [{"wrapS": wrap, "wrapT": wrap, "magFilter": 9729, "minFilter": 9987}
                     for wrap in (33071, 10497)],
        "textures": [{"sampler": min(i, 1), "source": i} for i in range(len(images))],
        "materials": [
            {"name": species.title() + " wood",
             "normalTexture": {"index": 2}, "occlusionTexture": {"index": 3},
             "pbrMetallicRoughness": {"baseColorTexture": {"index": 1},
                                      "metallicRoughnessTexture": {"index": 3},
                                      "metallicFactor": 0., "roughnessFactor": 1.}},
            {"name": species.title() + " alpha-cut foliage",
             "alphaMode": "MASK", "alphaCutoff": .52, "doubleSided": True,
             "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                      "metallicFactor": 0., "roughnessFactor": .93}},
        ],
    }
    text = pad(json.dumps(doc, separators=(',', ':'), allow_nan=False).encode(), b' ')
    return (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(text) + len(binary), len(text), b'JSON')
            + text + struct.pack('<I4s', len(binary), b'BIN\0') + binary)


def publish(species, out):
    shapes = import_module(species)
    png = atlas(shapes.foliage())
    bark = dye(species)
    base = "v2_" + SPECIES[species]
    group = {}
    for variant in (1, 2, 3):
        for lod in (False, True):
            name = base + ("" if variant == 1 else f"_v{variant}") + ("_lod1" if lod else "")
            g = Bough()
            shapes.build(g, variant, lod)
            xyz = np.asarray(g.wood.points + g.leaves.points)
            print(name, g.tris(), "triangles, span", np.round(np.ptp(xyz, axis=0), 3),
                  "foot", round(float(min(xyz[:, 2])), 4))
            if g.tris() > (1050 if lod else 4300):
                print(f"[art-review] {name}: over canopy reference")
            group[name] = model(name, species, g, png, bark)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in group.items():
        (out / f"{name}.glb").write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("species", choices=SPECIES, nargs="+")
    args = parser.parse_args()
    for key in args.species:
        publish(key, args.out)

"""Retain the small glowing stern ember in the boats' single-material VAT atlas."""

import struct

import imbuf
import numpy as np

from material_atlas import GUTTER
from mesh import plain
from single_mesh import Glb


EMBER = "Stern ember"


def ember_material():
    surface = plain(EMBER, (1., .30, .035), rough=.87)
    shader = surface.node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (1., .23, .018, 1.)
    shader.inputs["Emission Strength"].default_value = 1.
    return surface


def preserve_ember(source, packed, scratch):
    """Write a UV0 emission mask using the packer's preserved source vertex order."""
    atlas = Glb(packed)
    doc = atlas.document
    part, = doc["meshes"][0]["primitives"]
    uvs = atlas.array(part["attributes"]["TEXCOORD_0"])
    material, = doc["materials"]
    base = doc["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    base_png = atlas.view(doc["images"][base["source"]]["bufferView"])
    size = struct.unpack_from(">II", base_png, 16)
    width, height = size
    mask = np.zeros((height, width), dtype=np.uint8)
    offset = 0
    color = None
    for region in source["meshes"][0]["primitives"]:
        count = source["accessors"][region["attributes"]["POSITION"]]["count"]
        surface = source["materials"][region["material"]]
        if surface["name"] == EMBER:
            color = surface["emissiveFactor"]
            tile = uvs[offset:offset + count] * size
            # Each source material owns a disjoint rectangle with its own filter gutter.
            x0, y0 = np.floor(tile.min(axis=0)).astype(int) - GUTTER // 2
            x1, y1 = np.ceil(tile.max(axis=0)).astype(int) + GUTTER // 2
            mask[y0:y1, x0:x1] = 255
        offset += count
    if color is None or not any(color) or offset != len(uvs):
        raise ValueError(f"{packed.name}: missing glowing ember or unexpected packed vertex layout")

    png = scratch / "stern-ember.png"
    buf = imbuf.new(size, planes=24)
    try:
        with buf.with_buffer(write=True) as view:
            pixels = np.asarray(view)
            pixels[:, :, :3] = mask[::-1, :, None]
            pixels[:, :, 3] = 255
        imbuf.write(buf, filepath=str(png))
    finally:
        buf.free()
    # Retain the original vertex/accessor indices used by the skin, animations and VAT.
    doc["bufferViews"] = atlas.source_views.copy()
    doc["accessors"] = atlas.source_accessors
    atlas.binary = bytearray(atlas.source_binary)
    image = len(doc["images"])
    texture = len(doc["textures"])
    doc["images"].append({"name": "Stern ember mask", "mimeType": "image/png",
                          "bufferView": atlas.append(png.read_bytes())})
    doc["textures"].append({"source": image, "sampler": base["sampler"]})
    material.update(emissiveTexture={"index": texture}, emissiveFactor=color)
    atlas.write(packed)

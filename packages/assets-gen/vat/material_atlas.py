"""Pack the source material UV rectangles at their original texel scale."""

from dataclasses import dataclass
import struct

import imbuf
import numpy as np


GUTTER = 32
CLAMP = 33071
REPEAT = 10497


@dataclass
class Tile:
    material: dict
    maps: dict
    width: int
    height: int
    bounds: tuple
    origin: tuple = (0, 0)

    @property
    def size(self):
        x0, y0, x1, y1 = self.bounds
        return x1 - x0 + 2 * GUTTER, y1 - y0 + 2 * GUTTER

    def remap(self, uv, atlas_size):
        return (uv * (self.width, self.height) + self.origin + np.array(
            (GUTTER - self.bounds[0], GUTTER - self.bounds[1])
        )) / atlas_size


def pack(tiles):
    """Fit height-ordered shelves to the smallest block-aligned page."""
    order = sorted(range(len(tiles)), key=lambda i: tiles[i].size[::-1], reverse=True)
    first_width = max(tile.size[0] for tile in tiles)
    align = lambda size: (size + 31) // 32 * 32
    best = None
    for width in range(align(first_width), 4097, 32):
        x = y = shelf = 0
        origins = {}
        for i in order:
            w, h = tiles[i].size
            if x + w > width:
                x, y, shelf = 0, y + shelf, 0
            origins[i] = (x, y)
            x += w
            shelf = max(shelf, h)
        height = align(y + shelf)
        rank = (width * height, max(width, height))
        if height <= 4096 and (best is None or rank < best[0]):
            best = rank, (width, height), origins
    if best is None:
        raise ValueError("Material rectangles do not fit a 4096 × 4096 atlas at source resolution")
    _, size, origins = best
    for i, origin in origins.items():
        tiles[i].origin = origin
    return size


def read_image(glb, scratch, index):
    image = glb.document["images"][index]
    data = glb.view(image["bufferView"])
    if image["mimeType"] != "image/png" or data[24] != 8:
        raise ValueError("Expected embedded eight-bit source PNG maps")
    source = scratch / "source.png"
    source.write_bytes(data)
    buf = imbuf.load(str(source))
    try:
        with buf.with_buffer() as view:
            return np.asarray(view)[::-1].copy()
    finally:
        buf.free()


def make_tile(glb, scratch, material_index, uv, images):
    doc = glb.document
    mat = doc["materials"][material_index]
    pbr = mat.get("pbrMetallicRoughness", {})
    spec = mat.get("extensions", {}).get("KHR_materials_specular", {})
    if (mat.keys() - {"name", "normalTexture", "occlusionTexture", "pbrMetallicRoughness",
                      "extensions", "alphaMode", "alphaCutoff", "doubleSided"}
            or mat.get("extensions", {}).keys() - {"KHR_materials_specular"}
            or spec.keys() - {"specularFactor"}
            or pbr.get("baseColorFactor", [1, 1, 1, 1]) != [1, 1, 1, 1]
            or mat.get("alphaMode", "OPAQUE") not in {"OPAQUE", "MASK"}):
        raise ValueError(f"Unsupported material parameters on {mat['name']}")
    maps = {}
    for key, info in (
        ("base", pbr.get("baseColorTexture")), ("normal", mat.get("normalTexture")),
        ("orm", pbr.get("metallicRoughnessTexture")), ("ao", mat.get("occlusionTexture")),
    ):
        if info is None:
            continue
        if info.get("texCoord", 0) != 0 or "extensions" in info:
            raise ValueError(f"Expected {key} to use untransformed TEXCOORD_0 on {mat['name']}")
        texture = doc["textures"][info["index"]]
        image = texture["source"]
        if image not in images:
            images[image] = read_image(glb, scratch, image)
        sampler = doc["samplers"][texture["sampler"]] if "sampler" in texture else {}
        wrap = tuple(sampler.get(axis, REPEAT) for axis in ("wrapS", "wrapT"))
        if set(wrap) - {CLAMP, REPEAT} or sampler.get("magFilter", 9729) != 9729 or sampler.get("minFilter", 9987) != 9987:
            raise ValueError(f"Unsupported texture sampler on {mat['name']}")
        maps[key] = images[image], wrap
    dimensions = {pixels.shape[:2] for pixels, _ in maps.values()}
    if len(dimensions) > 1 or np.any((uv < 0) | (uv > 1)) or not np.isfinite(uv).all():
        raise ValueError(f"{mat['name']} needs co-sized maps and UVs in [0, 1]")
    height, width = next(iter(dimensions), (1, 1))
    scale = np.array((width, height))
    low = np.floor(uv.min(axis=0) * scale).astype(int)
    high = np.maximum(low + 1, np.ceil(uv.max(axis=0) * scale).astype(int))
    return Tile(mat, maps, width, height, (*low.tolist(), *high.tolist()))


def sample(tile, key, default):
    w, h = tile.size
    if key not in tile.maps:
        return np.broadcast_to(np.array(default, dtype=np.uint8), (h, w, len(default))).copy()
    pixels, (wrap_x, wrap_y) = tile.maps[key]
    x, y = tile.bounds[:2]
    u = np.arange(x - GUTTER, x - GUTTER + w)
    v = np.arange(y - GUTTER, y - GUTTER + h)
    u = u % tile.width if wrap_x == REPEAT else np.clip(u, 0, tile.width - 1)
    v = v % tile.height if wrap_y == REPEAT else np.clip(v, 0, tile.height - 1)
    return pixels[v[:, None], u]


def scaled(values, factor, bias=0):
    return np.rint(values.astype(np.float32) * factor + bias).clip(0, 255).astype(np.uint8)


def tile_pixels(tile, key):
    mat = tile.material
    pbr = mat.get("pbrMetallicRoughness", {})
    if key == "base":
        pixels = sample(tile, "base", (255, 255, 255, 255))
        if mat.get("alphaMode") != "MASK":
            pixels[:, :, 3] = 255
        return pixels
    if key == "normal":
        pixels = sample(tile, "normal", (128, 128, 255, 255))
        scale = mat.get("normalTexture", {}).get("scale", 1)
        if scale != 1:
            pixels[:, :, :2] = scaled(pixels[:, :, :2], scale, 127.5 * (1 - scale))
        return pixels
    pixels = sample(tile, "orm", (255, 255, 255, 255))
    ao = sample(tile, "ao", (255, 255, 255, 255))[:, :, 0]
    strength = mat.get("occlusionTexture", {}).get("strength", 1)
    pixels[:, :, 0] = scaled(ao, strength, 255 * (1 - strength))
    pixels[:, :, 1] = scaled(pixels[:, :, 1], pbr.get("roughnessFactor", 1))
    pixels[:, :, 2] = scaled(pixels[:, :, 2], pbr.get("metallicFactor", 1))
    specular = mat.get("extensions", {}).get("KHR_materials_specular", {}).get("specularFactor", 1)
    pixels[:, :, 3] = round(255 * specular)
    return pixels


def write_atlas(glb, scratch, tiles, size):
    width, height = size
    glb.document["images"], glb.document["textures"] = [], []
    glb.document["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": CLAMP, "wrapT": CLAMP}]
    cutoffs = {tile.material.get("alphaCutoff", 0.5) for tile in tiles if tile.material.get("alphaMode") == "MASK"}
    if len(cutoffs) > 1:
        raise ValueError("A shared material needs a single alpha cutoff")
    defaults = {
        "base": (0, 0, 0, 0 if cutoffs else 255),
        "normal": (128, 128, 255, 255),
        "orm": (255, 255, 0, 255),
    }
    for index, (key, blank) in enumerate(defaults.items()):
        pixels = np.empty((height, width, 4), dtype=np.uint8)
        pixels[:] = blank
        for tile in tiles:
            x, y = tile.origin
            w, h = tile.size
            pixels[y:y + h, x:x + w] = tile_pixels(tile, key)
        path = scratch / f"{key}.png"
        buf = imbuf.new(size, planes=32 if np.any(pixels[:, :, 3] != 255) else 24)
        try:
            with buf.with_buffer(write=True) as view:
                np.asarray(view)[:] = pixels[::-1]
            imbuf.write(buf, filepath=str(path))
        finally:
            buf.free()
        data = path.read_bytes()
        if struct.unpack_from(">II", data, 16) != size:
            raise ValueError(f"Image encoder changed the dimensions of {key}")
        glb.document["images"].append({"name": f"VAT atlas {key}", "mimeType": "image/png", "bufferView": glb.append(data)})
        glb.document["textures"].append({"source": index, "sampler": 0})

    material = {
        "name": "MAT_VAT_ATLAS",
        "doubleSided": any(tile.material.get("doubleSided", False) for tile in tiles),
        "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}},
        "normalTexture": {"index": 1}, "occlusionTexture": {"index": 2},
    }
    if cutoffs:
        material.update(alphaMode="MASK", alphaCutoff=cutoffs.pop())
    if "KHR_materials_specular" in glb.document.get("extensionsUsed", []):
        # glTF reads specular strength from alpha. ORM consumes RGB from the same PNG.
        material["extensions"] = {"KHR_materials_specular": {"specularTexture": {"index": 2}}}
    glb.document["materials"] = [material]

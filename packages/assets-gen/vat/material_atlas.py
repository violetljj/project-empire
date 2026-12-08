"""Pack the sampled parts of the source maps without increasing texel density."""

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import struct

import imbuf
import numpy as np


GUTTER = 16
ATLAS_MATERIAL = "MAT_VAT_ATLAS"
ATLAS_CUTOFF = 0.5
CLAMP = 33071
REPEAT = 10497
SRGB_SLOTS = {"baseColorTexture", "emissiveTexture", "specularColorTexture",
              "sheenColorTexture", "diffuseTexture", "diffuseTransmissionColorTexture",
              "specularGlossinessTexture"}


def bc7_bytes(width, height):
    width, height = ((size + 3) // 4 * 4 for size in (width, height))
    return sum(((max(1, width >> level) + 3) // 4) * ((max(1, height >> level) + 3) // 4) * 16
               for level in range(max(width, height).bit_length()))


def texture_costs(glb):
    """Match desktop image deduplication by PNG content, colour space and alpha coverage."""
    doc = glb.document
    usages = defaultdict(set)

    def visit_slots(fields, coverage):
        for key, info in fields.items():
            if not isinstance(info, dict):
                continue
            if key.endswith("Texture") and "index" in info:
                texture = doc["textures"][info["index"]]
                usages[texture["source"]].add((key in SRGB_SLOTS, coverage if key == "baseColorTexture" else None))
            else:
                visit_slots(info, coverage)

    for mat in doc.get("materials", []):
        coverage = mat.get("alphaCutoff", 0.5) if mat.get("alphaMode") == "MASK" else None
        visit_slots(mat, coverage)
    result = {}
    for index, image in enumerate(doc.get("images", [])):
        raw = glb.view(image["bufferView"])
        if image["mimeType"] != "image/png":
            raise ValueError("Expected the desktop PNG fallback when counting BC7 texture bytes")
        width, height = struct.unpack_from(">II", raw, 16)
        digest = sha256(raw).hexdigest()
        for srgb, coverage in usages.get(index, {(False, None)}):
            result[(digest, srgb, coverage)] = bc7_bytes(width, height)
    return result


@dataclass
class Tile:
    material: dict
    maps: dict
    width: int
    height: int
    bounds: tuple
    origin: tuple = (0, 0)
    gutter: int = GUTTER

    @property
    def size(self):
        x0, y0, x1, y1 = self.bounds
        return x1 - x0 + 2 * self.gutter, y1 - y0 + 2 * self.gutter

    def remap(self, uv, atlas_size):
        return (uv * (self.width, self.height) + self.origin + np.array(
            (self.gutter - self.bounds[0], self.gutter - self.bounds[1])
        )) / atlas_size


def pack(tiles):
    """Fit height-ordered shelves to the smallest block-aligned page."""
    order = sorted(range(len(tiles)), key=lambda i: tiles[i].size[::-1], reverse=True)
    first_width = max(tile.size[0] for tile in tiles)
    align = lambda size: (size + 15) // 16 * 16
    best = None
    for width in range(align(first_width), 4097, 16):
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


def source_map(glb, scratch, info, images):
    doc = glb.document
    texture = doc["textures"][info["index"]]
    image = texture["source"]
    if image not in images:
        images[image] = read_image(glb, scratch, image)
    sampler = doc["samplers"][texture["sampler"]] if "sampler" in texture else {}
    wrap = tuple(sampler.get(axis, REPEAT) for axis in ("wrapS", "wrapT"))
    if set(wrap) - {CLAMP, REPEAT} or sampler.get("magFilter", 9729) != 9729 or sampler.get("minFilter", 9987) != 9987:
        raise ValueError("Unsupported source atlas texture sampler")
    return images[image], wrap


def resize(pixels, size):
    h, w = pixels.shape[:2]
    if (w, h) == size:
        return pixels
    # Low-pass at each mip-sized step before the final fractional resize.
    buf = imbuf.new((w, h), planes=32)
    try:
        with buf.with_buffer(write=True) as view:
            np.asarray(view)[:] = pixels[::-1]
        while min(w // 2 / size[0], h // 2 / size[1]) >= 1:
            w, h = w // 2, h // 2
            buf.resize((w, h), method="BILINEAR")
        if (w, h) != size:
            buf.resize(size, method="BILINEAR")
        with buf.with_buffer() as view:
            return np.asarray(view)[::-1].copy()
    finally:
        buf.free()


def tile_for(mat, maps, uv, density, max_size=None, *, repeat_uv=False, gutter=GUTTER):
    dimensions = {pixels.shape[:2] for pixels, _ in maps.values()}
    if ((not repeat_uv and (len(dimensions) > 1 or np.any((uv < -1e-6) | (uv > 1 + 1e-6))))
            or not np.isfinite(uv).all()):
        raise ValueError(f"{mat.get('name', 'AO')} needs co-sized maps and UVs in [0, 1]")
    h, w = (min(values) for values in zip(*dimensions)) if dimensions else (1, 1)
    if max_size:
        density = min(density, max_size / max(w, h))
    width, height = (max(1, int(v * density)) for v in (w, h))
    resized = {key: (resize(pixels, (width, height)), wrap) for key, (pixels, wrap) in maps.items()}
    scale = np.array((width, height))
    low = np.floor(uv.min(axis=0) * scale).astype(int)
    high = np.maximum(low + 1, np.ceil(uv.max(axis=0) * scale).astype(int))
    return Tile(mat, resized, width, height, (*low.tolist(), *high.tolist()), gutter=gutter)


def make_tile(glb, scratch, material_index, uv, images, density, separate_ao, *, repeat_uv=False, gutter=GUTTER):
    doc = glb.document
    mat = doc["materials"][material_index]
    pbr = mat.get("pbrMetallicRoughness", {})
    spec = mat.get("extensions", {}).get("KHR_materials_specular", {})
    if (mat.keys() - {"name", "normalTexture", "occlusionTexture", "pbrMetallicRoughness",
                      "extensions", "alphaMode", "alphaCutoff", "doubleSided", "emissiveTexture", "emissiveFactor"}
            or mat.get("extensions", {}).keys() - ({"KHR_materials_specular", "KHR_materials_emissive_strength"}
                                                   if repeat_uv else {"KHR_materials_specular"})
            or spec.keys() - {"specularFactor"}
            or mat.get("alphaMode", "OPAQUE") not in ({"OPAQUE", "MASK", "BLEND"} if repeat_uv else {"OPAQUE", "MASK"})):
        raise ValueError(f"Unsupported material parameters on {mat['name']}")
    maps = {}
    for key, info in (
        ("base", pbr.get("baseColorTexture")), ("normal", mat.get("normalTexture")),
        ("orm", pbr.get("metallicRoughnessTexture")), ("ao", mat.get("occlusionTexture")),
    ):
        if info is None or (key == "ao" and separate_ao):
            continue
        if info.get("texCoord", 0) != 0 or "extensions" in info:
            raise ValueError(f"Expected {key} to use untransformed TEXCOORD_0 on {mat['name']}")
        maps[key] = source_map(glb, scratch, info, images)
    return tile_for(mat, maps, uv, density, repeat_uv=repeat_uv, gutter=gutter)


def make_ao_tile(glb, scratch, info, uv, images, density, *, gutter=GUTTER, repeat_uv=False):
    if not info:
        return tile_for({}, {}, uv, 1, gutter=gutter, repeat_uv=repeat_uv)
    if info.get("texCoord", 0) not in {0, 1} or "extensions" in info:
        raise ValueError("Expected an untransformed TEXCOORD_0 or TEXCOORD_1 occlusion map")
    maps = {"ao": source_map(glb, scratch, info, images)}
    return tile_for({"occlusionTexture": info}, maps, uv, density, max_size=256, gutter=gutter, repeat_uv=repeat_uv)


def sample(tile, key, default):
    w, h = tile.size
    if key not in tile.maps:
        return np.broadcast_to(np.array(default, dtype=np.uint8), (h, w, len(default))).copy()
    pixels, (wrap_x, wrap_y) = tile.maps[key]
    x, y = tile.bounds[:2]
    u = np.arange(x - tile.gutter, x - tile.gutter + w)
    v = np.arange(y - tile.gutter, y - tile.gutter + h)
    u = u % tile.width if wrap_x == REPEAT else np.clip(u, 0, tile.width - 1)
    v = v % tile.height if wrap_y == REPEAT else np.clip(v, 0, tile.height - 1)
    return pixels[v[:, None], u]


def scaled(values, factor, bias=0):
    return np.rint(values.astype(np.float32) * factor + bias).clip(0, 255).astype(np.uint8)


def linear_color_factor(pixels, rgb):
    values = np.arange(256) / 255
    linear = np.where(values <= .04045, values / 12.92, ((values + .055) / 1.055) ** 2.4)
    weighted = linear[:, None] * rgb
    srgb = np.where(weighted <= .0031308, weighted * 12.92, 1.055 * weighted ** (1 / 2.4) - .055)
    lut = np.rint(srgb * 255).clip(0, 255).astype(np.uint8)
    return lut[pixels, np.arange(3)]


def tile_pixels(tile, key, *, preserve_blend=False):
    mat = tile.material
    pbr = mat.get("pbrMetallicRoughness", {})
    if key == "base":
        pixels = sample(tile, "base", (255, 255, 255, 255))
        factor = pbr.get("baseColorFactor", [1, 1, 1, 1])
        if factor[:3] != [1, 1, 1]:
            pixels[:, :, :3] = linear_color_factor(pixels[:, :, :3], factor[:3])
        if mat.get("alphaMode", "OPAQUE") == "OPAQUE":
            pixels[:, :, 3] = 255
        else:
            if factor[3] != 1:
                pixels[:, :, 3] = scaled(pixels[:, :, 3], factor[3])
            cut = mat.get("alphaCutoff", ATLAS_CUTOFF)
            if cut != ATLAS_CUTOFF:
                source = pixels[:, :, 3] / 255
                alpha = np.interp(source, [0, cut, 1], [0, ATLAS_CUTOFF, 1])
                pixels[:, :, 3] = np.rint(alpha * 255).astype(np.uint8)
            if mat.get("alphaMode") == "BLEND" and not preserve_blend:
                # Encode ground-edge coverage with a stable ordered pattern in the mask.
                pattern = np.array(((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)))
                rows, cols = np.indices(pixels.shape[:2])
                threshold = (pattern[rows % 4, cols % 4] + .5) * 255 / 16
                pixels[:, :, 3] = np.where(pixels[:, :, 3] > threshold, 255, 0)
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
    if key == "ao":
        return pixels
    pixels[:, :, 1] = scaled(pixels[:, :, 1], pbr.get("roughnessFactor", 1))
    pixels[:, :, 2] = scaled(pixels[:, :, 2], pbr.get("metallicFactor", 1))
    specular = mat.get("extensions", {}).get("KHR_materials_specular", {}).get("specularFactor", 1)
    pixels[:, :, 3] = round(255 * specular)
    return pixels


def write_atlas(glb, scratch, tiles, size, ao_tiles=(), ao_size=None, *,
                material_name=ATLAS_MATERIAL, overlays=None, preserve_blend=False):
    glb.document["images"], glb.document["textures"] = [], []
    glb.document["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": CLAMP, "wrapT": CLAMP}]
    masked = any(tile.material.get("alphaMode", "OPAQUE") != "OPAQUE" for tile in tiles)
    defaults = {
        "base": (0, 0, 0, 0 if masked else 255),
        "normal": (128, 128, 255, 255),
        "orm": (255, 255, 0, 255),
    }
    pages = [(key, blank, tiles, size) for key, blank in defaults.items()]
    if ao_tiles:
        pages.append(("ao", (255, 255, 255, 255), ao_tiles, ao_size))
    for index, (key, blank, page_tiles, size) in enumerate(pages):
        width, height = size
        pixels = np.empty((height, width, 4), dtype=np.uint8)
        pixels[:] = blank
        for tile in page_tiles:
            x, y = tile.origin
            w, h = tile.size
            pixels[y:y + h, x:x + w] = tile_pixels(tile, key, preserve_blend=preserve_blend)
        for tile, channel in (overlays or {}).get(key, ()):
            x, y = tile.origin
            w, h = tile.size
            pixels[y:y + h, x:x + w] = tile_pixels(tile, channel)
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
        "name": material_name,
        "doubleSided": False,
        "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}},
        "normalTexture": {"index": 1}, "occlusionTexture": {"index": 2},
    }
    if preserve_blend and any(tile.material.get("alphaMode") == "BLEND" for tile in tiles):
        material["alphaMode"] = "BLEND"
    elif masked:
        material.update(alphaMode="MASK", alphaCutoff=ATLAS_CUTOFF)
    if ao_tiles:
        material["occlusionTexture"] = {"index": 3, "texCoord": 1}
    if overlays and overlays.get("orm"):
        material["occlusionTexture"]["texCoord"] = 1
    if overlays and overlays.get("base"):
        material.update(emissiveTexture={"index": 0, "texCoord": 2}, emissiveFactor=[1, 1, 1])
    if "KHR_materials_specular" in glb.document.get("extensionsUsed", []):
        # glTF reads specular strength from alpha. ORM consumes RGB from the same PNG.
        material["extensions"] = {"KHR_materials_specular": {"specularTexture": {"index": 2}}}
    glb.document["materials"] = [material]

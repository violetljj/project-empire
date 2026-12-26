"""Separate the BC7 fast path from byte-exact, on-demand portable PNG fallbacks."""
from collections import defaultdict
import hashlib
import json
import posixpath
import re
import shutil
import struct
from urllib.parse import unquote
import zlib

try:
    from compression import zstd
except ImportError:
    zstd = None

MAPPING = "assets/texture-formats.json"
META = '(meta_format_version: "1.0", asset: Load(loader: "empire::MappedGltfLoader", settings: ()))'
KTX_MAGIC = b"\xabKTX 20\xbb\r\n\x1a\n"
SAFE_EXTENSIONS = {"KHR_materials_specular", "KHR_materials_clearcoat",
                   "KHR_materials_emissive_strength", "KHR_texture_transform"}


def slots(material, prefix=""):
    # Mirror collect_slots in empire-client's MappedGltfLoader. Unknown uses,
    # including one remaining PNG slot, mean we must keep the original model.
    if isinstance(material, dict):
        for key, value in material.items():
            name = prefix + key
            if key.endswith("Texture") and isinstance(value, dict) and "index" in value:
                yield name, value["index"]
            else:
                yield from slots(value, name + ".")


def inspect_model(doc, images):
    """Return unique substitutions with their sampler identities, or None for the normal loader."""
    if len(doc.get("buffers", [])) != 1 or "uri" in doc["buffers"][0]:
        return None
    if (set(doc.get("extensionsUsed", [])) | set(doc.get("extensionsRequired", []))) - SAFE_EXTENSIONS:
        return None
    expected = {}
    for entry in images:
        index = entry["imageIndex"]
        if index in expected or not 0 <= index < len(doc.get("images", [])):
            return None  # Different coverage mips can legitimately share one PNG.
        source = doc["images"][index]
        if "bufferView" not in source or source.get("mimeType") != "image/png" or "uri" in source:
            return None
        if not entry.get("pngChunks"):
            return None
        if not re.fullmatch(r"textures/v2/[a-z0-9_-]+\.ktx2", entry["ktx2"]):
            return None
        expected[index] = {(site["materialIndex"], site["slot"]) for site in entry["uses"]}

    actual = defaultdict(set)
    used = set()
    for i, material in enumerate(doc.get("materials", [])):
        for slot, texture in slots(material):
            source = doc["textures"][texture].get("source")
            actual[source].add((i, slot))
            used.add(texture)

    bindings = {}
    for i, texture in enumerate(doc.get("textures", [])):
        index = texture.get("source")
        if index not in expected:
            continue
        if i not in used or expected[index] != actual[index] or "sampler" not in texture:
            return None
        sampler = doc["samplers"][texture["sampler"]]
        if sampler.get("minFilter") != 9987 or sampler.get("magFilter") != 9729 or "extensions" in sampler:
            return None
        wrap = sampler.get("wrapS", 10497), sampler.get("wrapT", 10497)
        if wrap not in {(10497, 10497), (33071, 33071)} or bindings.setdefault(index, wrap) != wrap:
            return None
    return bindings if bindings and bindings.keys() == expected.keys() else None


def candidates(files, models):
    # Bevy caches an external texture by URI. Never merge a clamped texture
    # with a tiled one, even if the source bytes happen to match.
    plans = {}
    samplers = defaultdict(set)
    for model, mapping in models.items():
        name = "assets/" + model
        if name not in files:
            continue
        images = mapping["images"]
        meta = files.get(name + ".meta")
        bindings = None
        # The runtime restores a fallback only for a two-level relative URI.
        if (posixpath.dirname(model) == "models/v2" and meta and meta.read_text(encoding="utf8").strip() == META):
            with files[name].open("rb") as stream:
                header = stream.read(20)
                doc = stream.read(struct.unpack_from("<I", header, 12)[0])
            bindings = inspect_model(json.loads(doc), images)
        for entry in images:
            sampler = bindings[entry["imageIndex"]] if bindings else None
            samplers[entry["ktx2"]].add((sampler, entry["colorSpace"]))
        if bindings:
            plans[model] = (doc, images)
    for model, (doc, images) in plans.items():
        if all(len(samplers[entry["ktx2"]]) == 1 and "assets/" + entry["ktx2"] in files
               for entry in images):
            yield model, doc, images


def check_texture(texture, entry):
    """Validate the byte ranges and contents before making a KTX2 the only BC source."""
    w, h = entry["width"], entry["height"]
    levels = max(w, h).bit_length()
    formats = {"srgb": (146, 43), "linear": (145,)}[entry["colorSpace"]]
    if entry.get("terrain"):
        formats = formats[:1]  # No RGBA8 crown-atlas exception for terrain.
    size = texture.stat().st_size
    with texture.open("rb") as stream:
        fields = struct.unpack("<12s13I2Q", stream.read(80))
        fmt, mode = fields[1], fields[9]
        if (not w or not h or levels != entry["mipLevels"] or fmt not in formats or mode not in (0, 2)
                or (fmt != 43 and (w % 4 or h % 4))
                or fields[:9] != (KTX_MAGIC, fmt, 1, w, h, 0, 0, 1, levels)):
            raise ValueError(f"Expected a complete 2D BC7 or crown texture: {texture}")
        ranges = [(0, 80 + 24 * levels)]
        for off, length in zip(fields[10::2], fields[11::2]):
            if length:
                ranges.append((off, off + length))
        mips = [struct.unpack("<3Q", stream.read(24)) for _ in range(levels)]
        ranges.extend((start, start + length) for start, length, _ in mips)
        ranges.sort()
        if ranges[-1][1] > size or any(left[1] > right[0] for left, right in zip(ranges, ranges[1:])):
            raise ValueError(f"Truncated mip or incomplete/overlapping texture: {texture}")
        stream.seek(fields[10])
        desc = stream.read(24)
        # Vulkan BC7: 4x4 texels/16 bytes. The few readable sRGB crown atlases
        # deliberately use uncompressed RGBA8 texels, not BC7.
        model, block = (1, (0, 0, 0, 0, 4)) if fmt == 43 else (134, (3, 3, 0, 0, 16))
        if (fields[11] < 44 or int.from_bytes(desc[:4], "little") != fields[11] or desc[12] != model
                or desc[14] != (1 if fmt == 145 else 2) or desc[16:21] != bytes(block)):
            raise ValueError(f"Bad KTX2 descriptor: {texture}")
        for start, length, raw in mips:
            expected = w * h * 4 if fmt == 43 else ((w + 3) // 4) * ((h + 3) // 4) * 16
            if not length or raw != expected or (not mode and raw != length):
                raise ValueError(f"Unexpected KTX2 block count: {texture}")
            if mode and zstd:
                stream.seek(start)
                decoder = zstd.ZstdDecompressor()
                data = decoder.decompress(stream.read(length), max_length=raw + 1)
                if len(data) != raw or not decoder.eof or decoder.unused_data:
                    raise ValueError(f"Invalid compressed texture mip: {texture}")
            w, h = max(w // 2, 1), max(h // 2, 1)
    return not mode or zstd is not None


def verified_ground(png, texture, channel):
    """Only the BC7 *release* can omit a terrain fallback. Check every mip first."""
    with png.open("rb") as stream:
        ihdr = stream.read(33)
    if (ihdr[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
            or zlib.crc32(ihdr[12:29]) != int.from_bytes(ihdr[29:], "big")):
        raise ValueError(f"Invalid terrain PNG header: {png}")
    w, h = struct.unpack_from(">II", ihdr, 16)
    return check_texture(texture, {"width": w, "height": h, "mipLevels": max(w, h).bit_length(),
                                   "colorSpace": "srgb" if channel == "basecolor" else "linear", "terrain": True})


def references(value):
    if isinstance(value, dict):
        for k, item in value.items():
            if k == "bufferView":
                yield item
            else:
                yield from references(item)
    elif isinstance(value, list):
        for item in value:
            yield from references(item)


def rewrite(data, raw_json, model, images, files, signature, checked=None):
    """Change only proven image sources. Preserve indices, samplers, UVs and every other buffer view."""
    start = 20 + len(raw_json)
    if data[20:start] != raw_json:
        raise ValueError(f"Model changed while preparing BC assets: {model}")
    length, tag = struct.unpack_from("<I4s", data, start)
    if tag != b"BIN\0" or start + 8 + length != len(data):
        return None
    binary = memoryview(data)[start + 8:]
    doc = json.loads(raw_json)
    removed = set()
    views = doc["bufferViews"]
    for entry in images:
        image = doc["images"][entry["imageIndex"]]
        index = image["bufferView"]
        view = views[index]
        offset = view.get("byteOffset", 0)
        if view["buffer"] != 0 or offset + view["byteLength"] > length:
            return None
        if signature(bytes(binary[offset:offset + view["byteLength"]])) != entry["pngChunks"]:
            return None
        key = (entry["ktx2"], entry["colorSpace"], entry["width"], entry["height"], entry["mipLevels"])
        if checked is None or key not in checked:
            if not check_texture(files["assets/" + entry["ktx2"]], entry):
                return None  # Can't validate compressed mips: keep the complete source model.
            if checked is not None:
                checked.add(key)
        removed.add(index)
        del image["bufferView"], image["mimeType"]
        image["uri"] = posixpath.relpath(entry["ktx2"], posixpath.dirname(model))

    if not removed.isdisjoint(references(doc)):
        return None
    # Same index-preserving four-byte tombstones as the Rust compact_binary.
    result = bytearray(4)
    for i, view in enumerate(views):
        if i in removed:
            views[i] = {"buffer": 0, "byteOffset": 0, "byteLength": 4}
            continue
        offset, size = view.get("byteOffset", 0), view["byteLength"]
        if view["buffer"] != 0 or offset + size > length:
            raise ValueError(f"Bad buffer range in {model}")
        result.extend(bytes(-len(result) % 4))
        view["byteOffset"] = len(result)
        result.extend(binary[offset:offset + size])
    doc["buffers"][0]["byteLength"] = len(result)
    result.extend(bytes(-len(result) % 4))
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    js += b" " * (-len(js) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(result), len(js), b"JSON")
    return header + js + struct.pack("<I4s", len(result), b"BIN\0") + result


def png_pages(original, raw_json, images):
    """Only after rewrite has proven the source, sampler, all uses and all replacement mips."""
    doc = json.loads(raw_json)
    data = memoryview(original)[28 + len(raw_json):]
    pages = []
    for entry in images:
        index = entry["imageIndex"]
        view = doc["bufferViews"][doc["images"][index]["bufferView"]]
        offset = view.get("byteOffset", 0)
        page = data[offset:offset + view["byteLength"]]
        digest = hashlib.sha256(page).hexdigest()
        prefix = "textures/v2/" + digest + "-"
        if not (entry.get("png") or "").startswith(prefix) or not entry["ktx2"].startswith(prefix):
            return None  # Older inventories may not identify the original content-addressed page.
        row = {key: entry[key] for key in ("imageIndex", "ktx2", "pngChunks")}
        pages.append(("assets/textures/fallback/" + digest + ".png", page, dict(row, digest=digest)))
    return pages


def png_exclusions(files, signature):
    """Remove only proven optional texture sources. Keep the universal GLBs,
    their URI-to-PNG table and the exact same PNGs used on a non-BC adapter."""
    from geometry import FRAME, decode
    table = json.loads(files[MAPPING].read_bytes())
    if table.get("schemaVersion") != 1:
        raise ValueError("Unsupported PNG fallback table")
    pending = {k for k in files if k.startswith("assets/") and k.lower().endswith(".ktx2")}
    optional = set()
    checked = {}

    def direct(item):
        return unquote(item.get("uri", "")).split("?", 1)[0].split("#", 1)[0].lower().endswith(".ktx2")

    for name, path in files.items():
        if not name.startswith("assets/") or not name.endswith(".glb"):
            continue
        with path.open("rb") as stream:
            head = stream.read(20)
            if head.startswith(FRAME):
                data = decode(head + stream.read())
                doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
            else:
                doc = json.loads(stream.read(struct.unpack_from("<I", head, 12)[0]))
        model = table["models"].get(name[7:], {})
        for entry in model.get("images", []):
            # Old-style redirection is optional: the original GLB is still intact.
            optional.add("assets/" + entry["ktx2"])
        slots = {i: image["uri"] for i, image in enumerate(doc.get("images", [])) if direct(image)}
        pages = model.get("pngFallbacks", [])
        meta = files.get(name + ".meta")
        if pages and (not meta or meta.read_text(encoding="utf8").strip() != META):
            raise ValueError(f"Missing PNG-aware loader: {name}")
        for page in pages:
            digest, texture = page["digest"], page["ktx2"]
            fallback = "assets/textures/fallback/" + digest + ".png"
            if (not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or not re.fullmatch(r"textures/v2/[a-z0-9_-]+\.ktx2", texture)
                    or slots.pop(page["imageIndex"], None) != "../../" + texture
                    or fallback not in files or "assets/" + texture not in pending):
                raise ValueError(f"Missing or inconsistent PNG fallback: {name}")
            if digest not in checked:
                png = files[fallback].read_bytes()
                if hashlib.sha256(png).hexdigest() != digest:
                    raise ValueError(f"Changed fallback: {fallback}")
                checked[digest] = signature(png)
            if not checked[digest] or checked[digest] != page["pngChunks"]:
                raise ValueError(f"PNG signature mismatch: {name}")
            optional.add("assets/" + texture)
        if slots or any(direct(item) for item in doc.get("buffers", [])):
            raise ValueError(f"Direct KTX2 dependency without a PNG fallback: {name}")

    for k in pending:
        if re.fullmatch(r"assets/materials/terrain_[a-z_]+/(basecolor|normal|orm)\.ktx2", k):
            png = k.removesuffix(".ktx2") + ".png"
            if png not in files or not signature(files[png].read_bytes()):
                raise ValueError(f"Missing terrain PNG: {png}")
        elif k not in optional or not k.startswith("assets/textures/v2/"):
            raise ValueError(f"Unknown KTX2 dependency: {k}")
    return pending


def prepare(files, signature, output=None, *, deploy=False, universal=False, png_only=False,
            pack_vat=False, pack_models=False):
    """Dry-run, write rewritten files for ZIP, or populate a fresh standalone asset root."""
    if png_only and not universal:
        raise ValueError("PNG delivery requires the universal fallbacks")
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
    def stamp(path):
        item = path.stat()
        return item.st_size, item.st_mtime_ns

    generated = {}
    sources = files
    before = {name: stamp(path) for name, path in sources.items()}
    original_sizes = {name: item[0] for name, item in before.items()}
    expected_sizes = original_sizes.copy()

    def replace(name, data):
        expected_sizes[name] = len(data)
        if output is not None:
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(data)
            generated[name] = target

    mapping = json.loads(files[MAPPING].read_bytes())
    models = mapping["models"]
    baked = set()
    compressed = 0
    portable = {}
    checked = set()
    for model, doc, images in candidates(files, models):
        name = "assets/" + model
        original = files[name].read_bytes()
        data = rewrite(original, doc, model, images, files, signature, checked)
        if data is not None and len(data) < len(original):
            pages = png_pages(original, doc, images)
            if not pages:
                continue  # Keep all embedded fallbacks and the ordinary runtime mapping.
            if universal:
                rows = []
                for dest, png, row in pages:
                    if dest not in expected_sizes:
                        replace(dest, png)
                    rows.append(row)
                portable[model] = {"pngFallbacks": rows}
            if pack_models:
                from geometry import encode
                packed = encode(data)
                compressed += len(packed) < len(data)
                data = packed
            replace(name, data)
            baked.add(model)
    if not baked and zstd is None:
        print("[desktop-package] Cannot verify Zstd texture mips; retaining their embedded PNGs.", flush=True)
    elif not baked and not universal:
        raise ValueError("No compatible GLBs in BC deployment")
    mapping["models"] = {k: v for k, v in models.items() if k not in baked and "assets/" + k in files}
    remap_count = len(mapping["models"])
    mapping["models"].update(portable)
    replace(MAPPING, json.dumps(mapping, separators=(",", ":")).encode())

    if png_only:
        # Dry runs inspect the source GLBs; real deliveries inspect the final bytes.
        omitted = png_exclusions({**files, **generated}, signature)
        files = {k: v for k, v in files.items() if k not in omitted}
        for key in omitted:
            del expected_sizes[key]

    if pack_vat:
        from motion import replacements
        if output is None:
            raise ValueError("Packing motion requires a destination")
        shipped = files.copy()
        packed = 0
        for source, name, data in replacements(files):
            if name in expected_sizes:
                raise ValueError(f"Duplicate motion path: {name}")
            replace(name, data)
            if source is not None:
                del shipped[source], expected_sizes[source]
                packed += 1
                if packed % 50 == 0:
                    print(f"[desktop-package] Verified {packed} lossless motion atlases", flush=True)
        files = shipped

    if deploy:
        if output is None:
            raise ValueError("Deployment requires a fresh directory")
        for name, path in files.items():
            if name in generated:
                continue
            dest = output / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with path.open("rb") as source, dest.open("xb") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
            generated[name] = dest
    for name, dest in generated.items():
        if dest.stat().st_size != expected_sizes[name]:
            raise ValueError(f"Unexpected output size: {name}")
    for name, source in sources.items():
        if before[name] != stamp(source):
            raise ValueError(f"Source changed while repacking: {name}")
    total = sum(original_sizes.values())
    saved = total - sum(expected_sizes.values())
    summary = {"profile": "png" if png_only else "universal" if universal else "windows-bc",
               "requires": None if universal else "BC7", "resources": len(expected_sizes),
               "remappedModels": len(baked), "compressedModels": compressed, "runtimeMappings": remap_count,
               "fallbackPngBytes": sum(n for k, n in expected_sizes.items() if k.startswith("assets/textures/fallback/")),
               "motionAtlases": sum(k.endswith(".evat") for k in expected_sizes),
               "motionPages": sum(k.endswith(".evp") for k in expected_sizes),
               "originalMotionBytes": sum(n for k, n in original_sizes.items() if k.startswith("assets/vat/")),
               "motionBytes": sum(n for k, n in expected_sizes.items() if k.startswith("assets/vat/")),
               "originalResourceBytes": total, "resourceBytes": total - saved, "savedBytes": saved,
               "originalGlbBytes": sum(n for k, n in original_sizes.items() if k.endswith(".glb")),
               "glbBytes": sum(n for k, n in expected_sizes.items() if k.endswith(".glb")),
               "originalMappingBytes": original_sizes[MAPPING], "mappingBytes": expected_sizes[MAPPING]}
    mode = "PNG only" if png_only else "Universal PNG fallback" if universal else "BC7 required"
    if output is None:
        mode = "Texture preview only (no geometry or motion compression): " + mode
    motion = f"{summary['motionAtlases']} packed motion atlases" if pack_vat else "motion not repacked"
    print(f"[desktop-package] {mode}. {len(baked)} models ({compressed} packed); {motion}; "
          f"{total:,} -> {total - saved:,} logical resource bytes ({saved/total:.1%} saved).", flush=True)
    if deploy:
        with (output / "ready.json").open("x", encoding="utf8") as stream:
            json.dump(summary, stream, indent=2)
    return {**files, **generated}

"""Prepare BC-capable Windows assets without changing a source model or recompressing a texture."""
from collections import defaultdict
import json
import posixpath
import re
import shutil
import struct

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
        if (model.startswith("models/v2/") and meta and meta.read_text(encoding="utf8").strip() == META):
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
    # Verify we're referencing a complete precomputed mip chain, not a stale
    # output of the same name. BC7 and the uncompressed crown atlas are valid.
    with texture.open("rb") as stream:
        header = stream.read(80)
        magic, fmt, _, w, h, _, _, _, levels = struct.unpack_from("<12s8I", header)
        if (magic != KTX_MAGIC or fmt not in {"srgb": (146, 43), "linear": (145,)}[entry["colorSpace"]]
                or not levels or (w, h, levels) != (entry["width"], entry["height"], entry["mipLevels"])):
            raise ValueError(f"Unexpected BC texture header: {texture}")
        size = texture.stat().st_size
        for _ in range(levels):
            start, length, _ = struct.unpack("<3Q", stream.read(24))
            if not length or start + length > size:
                raise ValueError(f"Truncated mip level in {texture}")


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


def rewrite(data, raw_json, model, images, files, signature):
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
        check_texture(files["assets/" + entry["ktx2"]], entry)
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


def prepare(files, signature, output=None, *, deploy=False):
    """Dry-run, write rewritten files for ZIP, or populate a fresh standalone asset root."""
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
    generated = {}
    original_sizes = {name: path.stat().st_size for name, path in files.items()}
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
    for model, doc, images in candidates(files, models):
        name = "assets/" + model
        original = files[name].read_bytes()
        data = rewrite(original, doc, model, images, files, signature)
        if data is not None and len(data) < len(original):
            replace(name, data)
            baked.add(model)
    if not baked:
        raise ValueError("No compatible GLBs in BC deployment")
    mapping["models"] = {k: v for k, v in models.items() if k not in baked and "assets/" + k in files}
    replace(MAPPING, json.dumps(mapping, separators=(",", ":")).encode())

    if deploy:
        if output is None:
            raise ValueError("BC deployment requires a fresh directory")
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
            raise ValueError(f"Unexpected BC output size: {name}")
    total = sum(original_sizes.values())
    saved = total - sum(expected_sizes.values())
    summary = {"profile": "windows-bc", "requires": "BC7", "resources": len(files),
               "remappedModels": len(baked), "runtimeMappings": len(mapping["models"]),
               "originalResourceBytes": total, "resourceBytes": total - saved, "savedBytes": saved,
               "originalGlbBytes": sum(n for k, n in original_sizes.items() if k.endswith(".glb")),
               "glbBytes": sum(n for k, n in expected_sizes.items() if k.endswith(".glb")),
               "originalMappingBytes": original_sizes[MAPPING], "mappingBytes": expected_sizes[MAPPING]}
    print(f"[desktop-package] BC7 required. {len(baked)} models; "
          f"{total:,} -> {total - saved:,} logical resource bytes ({saved/total:.1%} saved).", flush=True)
    if deploy:
        with (output / "ready.json").open("x", encoding="utf8") as stream:
            json.dump(summary, stream, indent=2)
    return {**files, **generated}

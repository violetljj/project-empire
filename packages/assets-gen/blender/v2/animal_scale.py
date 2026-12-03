"""Apply a uniform unit conversion to a packed, skinned animal GLB."""

import json
import struct


WILD_HORSE_BODY_LENGTH = 1.38
TARGET_LENGTH_TILES = {
    "v2_sheep": .67,
    "v2_gray_wolf": .64,
    "v2_wild_boar": .72,
    "v2_brown_bear": 1.03,
    "v2_ox": 1.33,
    "v2_camel": 1.53,
    "v2_wild_horse": WILD_HORSE_BODY_LENGTH,
    "v2_wild_horse_chestnut": WILD_HORSE_BODY_LENGTH,
    "v2_wild_horse_gray": WILD_HORSE_BODY_LENGTH,
}


def scale_authored_animal(path, body, rig):
    target = TARGET_LENGTH_TILES.get(path.stem)
    if target is None:
        return
    # The grounded authoring frame has -Y forward, with the Tail joint at the tail root.
    nose = min(vertex.co.y for vertex in body.data.vertices)
    tail = rig.data.bones["Tail"].head_local.y
    scale_glb(path, target / (tail - nose))


def scale_glb(path, factor):
    if factor == 1:
        return
    raw = path.read_bytes()
    magic, version, size, json_size, json_kind = struct.unpack_from("<4sIIII", raw)
    if (magic, version, size, json_kind) != (b"glTF", 2, len(raw), 0x4E4F534A):
        raise ValueError(f"{path}: expected a GLB v2 JSON chunk")
    binary_offset = 20 + json_size
    binary_size, binary_kind = struct.unpack_from("<II", raw, binary_offset)
    if binary_kind != 0x004E4942 or binary_offset + 8 + binary_size != size:
        raise ValueError(f"{path}: expected one packed GLB binary chunk")
    document = json.loads(raw[20:binary_offset])
    binary = bytearray(raw[binary_offset + 8:])

    def scale_accessor(index, kind, count, start):
        accessor = document["accessors"][index]
        view = document["bufferViews"][accessor["bufferView"]]
        if accessor["type"] != kind or accessor["componentType"] != 5126 or "sparse" in accessor or view["buffer"] != 0:
            raise ValueError(f"{path}: unsupported {kind} accessor {index}")
        offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0) + 4 * start
        stride = view.get("byteStride", count * 4)
        xyz = struct.Struct("<3f")
        for row in range(accessor["count"]):
            cell = offset + row * stride
            xyz.pack_into(binary, cell, *(coord * factor for coord in xyz.unpack_from(binary, cell)))
        for key in ("min", "max"):
            if key in accessor:
                bound = accessor[key]
                for i in range(start, start + 3):
                    bound[i] = struct.unpack("<f", struct.pack("<f", bound[i] * factor))[0]

    translations = {
        accessor
        for mesh in document["meshes"]
        for primitive in mesh["primitives"]
        for attributes in (primitive["attributes"], *primitive.get("targets", []))
        if (accessor := attributes.get("POSITION")) is not None
    }
    for clip in document["animations"]:
        translations.update(clip["samplers"][channel["sampler"]]["output"]
                            for channel in clip["channels"] if channel["target"]["path"] == "translation")
    for index in translations:
        scale_accessor(index, "VEC3", 3, 0)
    for index in {skin["inverseBindMatrices"] for skin in document["skins"]}:
        scale_accessor(index, "MAT4", 16, 12)
    for node in document["nodes"]:
        if "translation" in node:
            node["translation"] = [value * factor for value in node["translation"]]
        if "matrix" in node:
            node["matrix"][12:15] = [value * factor for value in node["matrix"][12:15]]

    # Geometry and translation magnitudes change together. Rotation, texture and
    # skin-weight accessors, animation times, and vertex order stay untouched.
    encoded = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    header = struct.pack("<4sIIII", b"glTF", 2, 28 + len(encoded) + len(binary),
                         len(encoded), 0x4E4F534A)
    pending = path.with_suffix(".tmp")
    with pending.open("wb") as output:
        output.write(header)
        output.write(encoded)
        output.write(struct.pack("<II", len(binary), 0x004E4942))
        output.write(binary)
    pending.replace(path)

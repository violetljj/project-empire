"""Keep every VAT region as a primitive of the same render mesh in desktop GLB."""

import json
import struct


def flatten_parts(path, regions):
    raw = path.read_bytes()
    json_size = struct.unpack_from("<I", raw, 12)[0]
    document = json.loads(raw[20:20 + json_size])
    nodes = document["nodes"]
    parts = {node["name"]: index for index, node in enumerate(nodes) if "mesh" in node}
    body_index = parts["Body"]
    body = nodes[body_index]
    primitives = []
    unused = set()
    for region in regions:
        index = parts[region]
        node = nodes[index]
        if node.get("skin") != body.get("skin") or node.keys() & {"matrix", "translation", "rotation", "scale"}:
            raise ValueError(f"{path.stem}: {region} is outside the shared bind frame")
        mesh = document["meshes"][node["mesh"]]
        if len(mesh["primitives"]) != 1:
            raise ValueError(f"{path.stem}: {region} must export exactly one material primitive")
        primitive = mesh["primitives"][0]
        primitive.setdefault("extras", {})["empireRegion"] = region
        primitives.append(primitive)
        if index != body_index:
            unused.add(index)
            del node["mesh"]
            del node["skin"]
    body["mesh"] = 0
    document["meshes"] = [{"name": path.stem, "primitives": primitives}]
    for node in nodes:
        if "children" in node:
            node["children"] = [child for child in node["children"] if child not in unused]
    for scene in document["scenes"]:
        scene["nodes"] = [node for node in scene["nodes"] if node not in unused]
    data = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    data += b" " * (-len(data) % 4)
    binary_chunk = raw[20 + json_size:]
    header = struct.pack("<4sIIII", b"glTF", 2, 20 + len(data) + len(binary_chunk), len(data), 0x4E4F534A)
    pending = path.with_suffix(".tmp")
    pending.write_bytes(header + data + binary_chunk)
    pending.replace(path)

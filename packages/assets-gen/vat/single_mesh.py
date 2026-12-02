"""Combine a skinned desktop GLB in source vertex order, then bake its VAT."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "blender")]

from glb_source import BIN_CHUNK, JSON_CHUNK, TEAM_COLOR, TEAM_COLOR_MASK, scene_mesh_nodes
from material_atlas import make_tile, pack, write_atlas


COMPONENTS = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
PILOT_IDS = frozenset(f"v2_{role}_{style}"
                      for style in ("west_europe", "steppe_nomad")
                      for role in ("villager", "spearman", "shield_swordsman"))


class Glb:
    def __init__(self, source):
        self.raw = source.read_bytes()
        _, version, length, size, kind = struct.unpack_from("<4sIIII", self.raw)
        self.document = json.loads(self.raw[20:20 + size])
        end = 20 + size
        binary_size, binary_kind = struct.unpack_from("<II", self.raw, end)
        if (self.raw[:4], version, length, kind, binary_kind, end + 8 + binary_size) != (
            b"glTF", 2, len(self.raw), JSON_CHUNK, BIN_CHUNK, len(self.raw)
        ) or len(self.document["buffers"]) != 1:
            raise ValueError(f"{source}: expected a GLB with one embedded buffer")
        self.source_views = self.document["bufferViews"]
        self.source_accessors = self.document["accessors"]
        self.source_binary = memoryview(self.raw)[end + 8:]
        self.document["bufferViews"] = []
        self.document["accessors"] = []
        self.binary = bytearray()

    def view(self, index):
        view = self.source_views[index]
        start = view.get("byteOffset", 0)
        return self.source_binary[start:start + view["byteLength"]]

    def array(self, index):
        acc = self.source_accessors[index]
        view = self.source_views[acc["bufferView"]]
        if "sparse" in acc or acc.get("normalized"):
            raise ValueError("Expected unpacked, non-sparse character vertex attributes")
        dtype = np.dtype(COMPONENTS[acc["componentType"]])
        width = WIDTHS[acc["type"]]
        return np.ndarray((acc["count"], width), dtype=dtype, buffer=self.view(acc["bufferView"]),
                          offset=acc.get("byteOffset", 0),
                          strides=(view.get("byteStride", width * dtype.itemsize), dtype.itemsize))

    def append(self, data, **properties):
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        views = self.document["bufferViews"]
        views.append({**properties, "buffer": 0, "byteOffset": len(self.binary), "byteLength": len(data)})
        self.binary.extend(data)
        return len(views) - 1

    def accessor(self, data, kind, typename, *, index=False, bounds=False, normalized=False):
        accessors = self.document["accessors"]
        acc = {"bufferView": self.append(data.tobytes(), target=34963 if index else 34962),
               "componentType": kind, "type": typename, "count": len(data)}
        if bounds:
            acc.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        if normalized:
            acc["normalized"] = True
        accessors.append(acc)
        return len(accessors) - 1

    def keep_skin_and_animations(self):
        accessors, views = {}, {}

        def keep(index):
            if index not in accessors:
                acc = self.source_accessors[index].copy()
                old = acc["bufferView"]
                if old not in views:
                    properties = self.source_views[old].copy()
                    del properties["byteLength"]
                    views[old] = self.append(self.view(old), **properties)
                acc["bufferView"] = views[old]
                accessors[index] = len(self.document["accessors"])
                self.document["accessors"].append(acc)
            return accessors[index]

        for skin in self.document.get("skins", []):
            if "inverseBindMatrices" in skin:
                skin["inverseBindMatrices"] = keep(skin["inverseBindMatrices"])
        for clip in self.document["animations"]:
            for sampler in clip["samplers"]:
                for key in ("input", "output"):
                    sampler[key] = keep(sampler[key])

    def write(self, path):
        self.document["buffers"][0]["byteLength"] = len(self.binary)
        header = json.dumps(self.document, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        header += b" " * (-len(header) % 4)
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        with path.open("wb") as stream:
            stream.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(header) + len(self.binary), len(header), JSON_CHUNK))
            stream.write(header)
            stream.write(struct.pack("<II", len(self.binary), BIN_CHUNK))
            stream.write(self.binary)


def merge(glb, mesh, scratch):
    parts = mesh["primitives"]
    semantics = tuple(parts[0]["attributes"])
    required = {"POSITION", "NORMAL", "TEXCOORD_0", "TANGENT", "JOINTS_0", "WEIGHTS_0"}
    arrays, indices, masks = defaultdict(list), [], []
    uv_by_material = defaultdict(list)
    team_vertices = team_triangles = offset = 0
    for part in parts:
        if (set(part["attributes"]) != required or part.get("mode", 4) != 4 or "extensions" in part
                or part.get("targets") or "indices" not in part):
            raise ValueError("Expected indexed, skinned triangle primitives without morph targets")
        for name in semantics:
            arrays[name].append(glb.array(part["attributes"][name]))
        count = len(arrays["POSITION"][-1])
        index = glb.array(part["indices"])
        if len(index) % 3 or int(index.max()) >= count or any(len(arrays[key][-1]) != count for key in semantics):
            raise ValueError("Invalid primitive indices or vertex attribute counts")
        indices.append(index.astype(np.uint32) + offset)
        uv_by_material[part["material"]].append(arrays["TEXCOORD_0"][-1])
        team = glb.document["materials"][part["material"]]["name"] == TEAM_COLOR
        mask = np.full((count, 4), 255, dtype=np.uint8)
        mask[:, 0] = 255 if team else 0
        masks.append(mask)
        if team:
            team_vertices += count
            team_triangles += len(index) // 3
        offset += count
    if not 0 < team_vertices < offset:
        raise ValueError("Expected both team and non-team regions")

    images = {}
    tiles = {i: make_tile(glb, scratch, i, np.concatenate(uv), images) for i, uv in uv_by_material.items()}
    size = pack(list(tiles.values()))
    arrays["TEXCOORD_0"] = [tiles[part["material"]].remap(uv, size).astype("<f4")
                            for part, uv in zip(parts, arrays["TEXCOORD_0"], strict=True)]
    attributes = {}
    for name in semantics:
        original = glb.source_accessors[parts[0]["attributes"][name]]
        if any(glb.source_accessors[part["attributes"][name]]["componentType"] != original["componentType"]
               for part in parts):
            raise ValueError(f"Inconsistent component type for {name}")
        attributes[name] = glb.accessor(np.concatenate(arrays[name]), original["componentType"], original["type"],
                                        bounds=name == "POSITION")
    attributes["COLOR_0"] = glb.accessor(np.concatenate(masks), 5121, "VEC4", normalized=True)
    all_indices = np.concatenate(indices)
    short = offset <= 65535
    mesh["primitives"] = [{"attributes": attributes,
                           "indices": glb.accessor(all_indices.astype("<u2" if short else "<u4"),
                                                   5123 if short else 5125, "SCALAR", index=True, bounds=True),
                           "material": 0, "extras": {"empireTeamColorAttribute": TEAM_COLOR_MASK}}]
    write_atlas(glb, scratch, list(tiles.values()), size)
    return {"sourcePrimitives": len(parts), "vertices": offset, "triangles": len(all_indices) // 3,
            "teamVertices": team_vertices, "teamTriangles": team_triangles, "atlas": size,
            "sourceTexelScale": 1}


def combine(source, destination):
    glb = Glb(source)
    doc = glb.document
    nodes = list(scene_mesh_nodes(doc))
    if (len(nodes) != 1 or len(doc["meshes"]) != 1 or "skin" not in doc["nodes"][nodes[0]]
            or set(doc.get("extensionsUsed", [])) - {"KHR_materials_specular"}):
        raise ValueError(f"{source.stem}: expected one skinned mesh with standard material maps")
    with TemporaryDirectory(prefix=".vat-atlas-", dir=destination.parent) as temporary:
        scratch = Path(temporary)
        report = merge(glb, doc["meshes"][0], scratch)
        glb.keep_skin_and_animations()
        pending = scratch / destination.name
        glb.write(pending)
        pending.replace(destination)
    return report


def main():
    from vat_bake import run

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Directory with multi-primitive authored GLBs")
    parser.add_argument("--output", type=Path, required=True, help="Directory for merged GLBs and vat/<id>/")
    parser.add_argument("ids", nargs="+", choices=sorted(PILOT_IDS))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.source.resolve() == args.output.resolve():
        parser.error("Use a separate output directory to keep the source GLBs")
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        source = args.source / f"{identity}.glb"
        with TemporaryDirectory(prefix=".vat-single-", dir=args.output) as temporary:
            staged = Path(temporary)
            path = staged / source.name
            report = combine(source, path)
            fps = json.loads((args.source / "vat" / identity / "vat.json").read_text(encoding="utf-8"))["fps"]
            run(path, staged / "vat", fps, False)
            destination = args.output / "vat" / identity
            destination.mkdir(parents=True, exist_ok=True)
            for name in ("positions.png", "normals.png", "vat.json"):
                (staged / "vat" / name).replace(destination / name)
            path.replace(args.output / source.name)
        print(json.dumps({"id": identity, "sourceSha256": sha256(source.read_bytes()).hexdigest(), **report}), flush=True)


if __name__ == "__main__":
    main()

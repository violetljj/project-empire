"""Combine a skinned desktop GLB in source vertex order, then bake its VAT."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "blender")]

from glb_source import BIN_CHUNK, JSON_CHUNK, TEAM_COLOR, TEAM_COLOR_MASK, scene_mesh_nodes
from material_atlas import make_ao_tile, make_tile, pack, write_atlas


COMPONENTS = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
PILOT_IDS = frozenset(f"v2_{role}_{style}"
                      for style in ("west_europe", "steppe_nomad")
                      for role in ("villager", "spearman", "shield_swordsman", "archer")) | {
                          "v2_knight_west_europe", "v2_steppe_mangudai_steppe_nomad",
                      }
DEFAULT_SCALE = 0.75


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
        for clip in self.document.get("animations", []):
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


def atlas_uvs(glb, parts, arrays, scratch, density):
    images = {}
    materials = glb.document["materials"]
    separate_ao = any(mat.get("occlusionTexture", {}).get("texCoord", 0) == 1 for mat in materials)
    uv_by_material = defaultdict(list)
    for part, uv in zip(parts, arrays["TEXCOORD_0"], strict=True):
        uv_by_material[part["material"]].append(uv)
    tiles = {i: make_tile(glb, scratch, i, np.concatenate(uv), images, density, separate_ao)
             for i, uv in uv_by_material.items()}
    size = pack(list(tiles.values()))
    if not separate_ao:
        return tiles, size, {}, None

    ao_uvs = defaultdict(list)
    part_uvs = []
    for part, uv in zip(parts, arrays["TEXCOORD_0"], strict=True):
        info = materials[part["material"]].get("occlusionTexture")
        uv1 = part["attributes"].get("TEXCOORD_1")
        if info and info.get("texCoord", 0) == 1:
            if uv1 is None:
                # Shared equipment material on an attachment with no baked AO.
                info = None
            else:
                uv = glb.array(uv1)
        key = part["material"] if info else None
        ao_uvs[key].append(uv)
        part_uvs.append((key, uv))
    ao_tiles = {key: make_ao_tile(glb, scratch, materials[key]["occlusionTexture"] if key is not None else None,
                                  np.concatenate(uv), images, density) for key, uv in ao_uvs.items()}
    ao_size = pack(list(ao_tiles.values()))
    arrays["TEXCOORD_1"] = [ao_tiles[key].remap(uv, ao_size).astype("<f4") for key, uv in part_uvs]
    return tiles, size, ao_tiles, ao_size


def backfaces(front_arrays, masks, source_indices, double_sided, offset):
    """Append one reversed copy with matching skin weights and inverted shading normals."""
    fronts = np.concatenate(source_indices).ravel()
    if not double_sided:
        return front_arrays, masks, fronts, 0, np.empty(0, dtype=np.uint32)
    reversed_faces = np.concatenate(double_sided)[:, [0, 2, 1]]
    vertices, remapped = np.unique(reversed_faces, return_inverse=True)
    for name, source in front_arrays.items():
        back = source[vertices]
        if name == "NORMAL":
            back *= -1
        if name == "TANGENT":
            back[:, 3] *= -1
        front_arrays[name] = np.concatenate((source, back))
    return front_arrays, np.concatenate((masks, masks[vertices])), np.concatenate(
        (fronts, remapped.astype(np.uint32).ravel() + offset)), len(reversed_faces), vertices


def merge(glb, mesh, scratch, density):
    parts = mesh["primitives"]
    semantics = ("POSITION", "NORMAL", "TEXCOORD_0", "TANGENT", "JOINTS_0", "WEIGHTS_0")
    required = set(semantics)
    allowed = required | {"TEXCOORD_1"}
    arrays, indices, masks = defaultdict(list), [], []
    double_sided = []
    team_vertices = team_triangles = offset = 0
    for part in parts:
        if (not required <= part["attributes"].keys() <= allowed or part.get("mode", 4) != 4 or "extensions" in part
                or part.get("targets") or "indices" not in part):
            raise ValueError("Expected indexed, skinned triangle primitives without morph targets")
        for name in semantics:
            arrays[name].append(glb.array(part["attributes"][name]))
        count = len(arrays["POSITION"][-1])
        index = glb.array(part["indices"])
        if len(index) % 3 or int(index.max()) >= count or any(len(arrays[key][-1]) != count for key in semantics):
            raise ValueError("Invalid primitive indices or vertex attribute counts")
        triangles = index.astype(np.uint32).reshape(-1, 3) + offset
        indices.append(triangles)
        material = glb.document["materials"][part["material"]]
        if material.get("doubleSided", False):
            double_sided.append(triangles)
        team = material["name"] == TEAM_COLOR
        mask = np.full((count, 4), 255, dtype=np.uint8)
        mask[:, 0] = 255 if team else 0
        masks.append(mask)
        if team:
            team_vertices += count
            team_triangles += len(index) // 3
        offset += count
    if not 0 < team_vertices < offset:
        raise ValueError("Expected both team and non-team regions")

    tiles, size, ao_tiles, ao_size = atlas_uvs(glb, parts, arrays, scratch, density)
    arrays["TEXCOORD_0"] = [tiles[part["material"]].remap(uv, size).astype("<f4")
                            for part, uv in zip(parts, arrays["TEXCOORD_0"], strict=True)]
    fronts = {name: np.concatenate(chunks) for name, chunks in arrays.items()}
    packed, mask, all_indices, backs, back_sources = backfaces(fronts, np.concatenate(masks), indices, double_sided, offset)
    attributes = {}
    for name, values in packed.items():
        if name == "TEXCOORD_1":
            attributes[name] = glb.accessor(values, 5126, "VEC2")
            continue
        if name == "JOINTS_0":
            kind = 5121 if values.max() <= 255 else 5123
            attributes[name] = glb.accessor(values.astype(COMPONENTS[kind]), kind, "VEC4")
            continue
        original = glb.source_accessors[parts[0]["attributes"][name]]
        if any(glb.source_accessors[part["attributes"][name]]["componentType"] != original["componentType"]
               for part in parts):
            raise ValueError(f"Inconsistent component type for {name}")
        attributes[name] = glb.accessor(values, original["componentType"], original["type"],
                                        bounds=name == "POSITION")
    attributes["COLOR_0"] = glb.accessor(mask, 5121, "VEC4", normalized=True)
    front_faces = sum(len(part) for part in indices)
    short = len(mask) <= 65536
    mesh["primitives"] = [{"attributes": attributes,
                           "indices": glb.accessor(all_indices.reshape(-1, 1).astype("<u2" if short else "<u4"),
                                                   5123 if short else 5125, "SCALAR", index=True, bounds=True),
                           "material": 0, "extras": {"empireTeamColorAttribute": TEAM_COLOR_MASK,
                                                      "empireFrontVertices": offset, "empireFrontTriangles": front_faces}}]
    write_atlas(glb, scratch, list(tiles.values()), size, list(ao_tiles.values()), ao_size)
    return {"sourcePrimitives": len(parts), "frontVertices": offset, "vertices": len(mask),
            "singleSidedTriangles": front_faces - backs, "doubleSidedTriangles": backs,
            "triangles": front_faces + backs,
            "teamVertices": team_vertices, "teamTriangles": team_triangles, "atlas": size,
            "aoAtlas": ao_size, "sourceTexelScale": density}, back_sources


def combine(source, destination, density=DEFAULT_SCALE):
    return combine_with_layout(source, destination, density)[0]


def combine_with_layout(source, destination, density):
    glb = Glb(source)
    doc = glb.document
    nodes = list(scene_mesh_nodes(doc))
    if (len(nodes) != 1 or len(doc["meshes"]) != 1 or "skin" not in doc["nodes"][nodes[0]]
            or set(doc.get("extensionsUsed", [])) - {"KHR_materials_specular"}):
        raise ValueError(f"{source.stem}: expected one skinned mesh with standard material maps")
    with TemporaryDirectory(prefix=".vat-atlas-", dir=destination.parent) as temporary:
        scratch = Path(temporary)
        report, back_sources = merge(glb, doc["meshes"][0], scratch, density)
        glb.keep_skin_and_animations()
        pending = scratch / destination.name
        glb.write(pending)
        pending.replace(destination)
    return report, back_sources


def expand_exact_vat(reference, target, model, old, back_sources):
    """Reuse a hash-matched bake, appending the exact reversed side poses."""
    from codec import atlas_shape, decode_normals, encode_normals, read_png, save_atlas

    n, frames = old["vertices"], old["frames"]
    layout = old["atlas"]
    target.mkdir()
    for name, channels in (("positions.png", 3), ("normals.png", 2)):
        path = reference / name
        if path.stat().st_size != old["textureBytes"][name]:
            raise ValueError(f"{path}: size differs from the reference bake")
        src = read_png(path).reshape(layout["vertexLanes"], frames, layout["width"], channels)
        src = src.transpose(1, 0, 2, 3).reshape(frames, -1, channels)[:, :n]
        back = src[:, back_sources]
        if channels == 2:
            back = encode_normals(-decode_normals(back))
        save_atlas(target / name, np.concatenate((src, back), axis=1))
    glb = Glb(model)
    doc = glb.document
    node, = scene_mesh_nodes(doc)
    mesh = doc["nodes"][node]["mesh"]
    vertices = n + len(back_sources)
    width, lanes, height = atlas_shape(frames, vertices)
    # Leave measured source interpolation metrics intact and identify their vertex range.
    old["measurementVertexCount"] = n
    old["vertices"] = vertices
    old["sourceSha256"] = sha256(glb.raw).hexdigest()
    old["primitives"] = [{
        "node": node, "mesh": mesh, "primitive": 0,
        "positionAccessor": doc["meshes"][mesh]["primitives"][0]["attributes"]["POSITION"],
        "vertexOffset": 0, "vertexCount": vertices, "isTeamColor": False,
        "teamColorAttribute": TEAM_COLOR_MASK,
    }]
    old["atlas"].update(width=width, height=height, vertexLanes=lanes)
    old["gpuBytesRgba16PlusRg16"] = width * height * 12
    old["textureBytes"] = {name: (target / name).stat().st_size for name in old["textureBytes"]}
    (target / "vat.json").write_text(json.dumps(old, indent=2) + "\n", encoding="utf-8")


def main():
    from vat_bake import run

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Directory with multi-primitive authored GLBs")
    parser.add_argument("--output", type=Path, required=True, help="Directory for merged GLBs and vat/<id>/")
    parser.add_argument("--scale", type=float, default=DEFAULT_SCALE, help="Maximum fraction of the source texel density")
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.source.resolve() == args.output.resolve():
        parser.error("Use a separate output directory to keep the source GLBs")
    if not (0 < args.scale <= 1) or not all(re.fullmatch(r"v2_[a-z0-9_]+", identity) for identity in args.ids):
        parser.error("Expected v2 unit IDs and a texel scale in (0, 1]")
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        source = args.source / f"{identity}.glb"
        with TemporaryDirectory(prefix=".vat-single-", dir=args.output) as temporary:
            staged = Path(temporary)
            path = staged / source.name
            report, back_sources = combine_with_layout(source, path, args.scale)
            reference = args.source / "vat" / identity
            old = json.loads((reference / "vat.json").read_text(encoding="utf-8"))
            if len(old["primitives"]) != report["sourcePrimitives"] or old["vertices"] != report["frontVertices"]:
                raise ValueError(f"{identity}: reference VAT does not match the source geometry")
            digest = sha256(source.read_bytes()).hexdigest()
            if old["sourceSha256"] == digest and all((reference / name).is_file() for name in ("positions.png", "normals.png")):
                expand_exact_vat(reference, staged / "vat", path, old.copy(), back_sources)
            else:
                run(path, staged / "vat", old["fps"], False)
            baked = json.loads((staged / "vat/vat.json").read_text(encoding="utf-8"))
            clip_ranges = lambda meta: [(clip["name"], clip["firstFrame"], clip["frameCount"]) for clip in meta["clips"]]
            if clip_ranges(old) != clip_ranges(baked):
                raise ValueError(f"{identity}: action names or sample counts changed")
            destination = args.output / "vat" / identity
            destination.mkdir(parents=True, exist_ok=True)
            for name in ("positions.png", "normals.png", "vat.json"):
                (staged / "vat" / name).replace(destination / name)
            path.replace(args.output / source.name)
        print(json.dumps({"id": identity, "sourceSha256": digest, **report}), flush=True)


if __name__ == "__main__":
    main()

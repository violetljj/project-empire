"""Pack styled building geometry into shared single-sided desktop atlases."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vat"))

from glb_source import TEAM_COLOR, TEAM_COLOR_MASK, scene_mesh_nodes
from building_emission import pack_constant_emission
from material_atlas import REPEAT, make_ao_tile, make_tile, pack, source_map, texture_costs, tile_for, write_atlas
from single_mesh import Glb, backfaces


MATERIAL_NAME = "MAT_BUILDING_ATLAS"
GUTTER = 8
STYLE = re.compile(r"v2_[a-z0-9_]+_(west_europe|steppe_nomad|east_asia|desert_oasis)(?:_[a-z0-9_]+)?")
STRUCTURE_ATTRIBUTES = {"POSITION", "NORMAL", "TANGENT", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0"}
ROTOR_PIVOT = np.array((0, 1.79, .81))
MILL_DRIVES = {
    "v2_mill_east_asia": ("MillWaterwheel", np.array((.715, .57, .055))),
    "v2_mill_desert_oasis": ("MillWindcatcher", np.array((-.20, 1.35, 0.))),
}


@dataclass
class Part:
    material: int
    streams: dict
    indices: np.ndarray


def repeat_axes(doc, mat):
    pbr = mat["pbrMetallicRoughness"]
    slots = (pbr.get("baseColorTexture"), pbr.get("metallicRoughnessTexture"), mat.get("normalTexture"))
    uses = []
    for slot in slots:
        if not slot:
            continue
        uses.append(texture_repeat_axes(doc, slot))
    return np.all(uses, axis=0) if uses else None


def texture_repeat_axes(doc, slot):
    texture = doc["textures"][slot["index"]]
    sampler = doc["samplers"][texture["sampler"]] if "sampler" in texture else {}
    return [sampler.get(axis, REPEAT) == REPEAT for axis in ("wrapS", "wrapT")]


def building_attribute(glb, name, index):
    accessor = glb.source_accessors[index]
    if name != "COLOR_0" or not accessor.get("normalized"):
        return glb.array(index)
    # Blender 5.3 exports linear surface wear as normalized unsigned RGBA.
    dtype = np.dtype({5121: "u1", 5123: "<u2"}[accessor["componentType"]])
    if accessor["type"] != "VEC4" or "sparse" in accessor:
        raise ValueError("Expected dense normalized RGBA surface wear")
    view = glb.source_views[accessor["bufferView"]]
    values = np.ndarray((accessor["count"], 4), dtype=dtype, buffer=glb.view(accessor["bufferView"]),
                        offset=accessor.get("byteOffset", 0),
                        strides=(view.get("byteStride", 4 * dtype.itemsize), dtype.itemsize))
    return values.astype("<f4") / np.float32(np.iinfo(dtype).max)


def compact_part(glb, primitive, faces):
    attrs, mat_id = primitive["attributes"], primitive["material"]
    source = {name: building_attribute(glb, name, index) for name, index in attrs.items()}
    surface = source["TEXCOORD_0"]
    material = glb.document["materials"][mat_id]
    axes = repeat_axes(glb.document, material)
    shifts = np.floor(surface[faces].min(axis=1)).astype(np.int32) * axes if axes is not None else np.zeros(
        (len(faces), 2), dtype=np.int32)
    # Each triangle keeps its exact UV gradient and material phase. Split only when
    # adjoining triangles need different integer periods inside the packed tile.
    ao_slot = material.get("occlusionTexture")
    ao_shifts = np.zeros_like(shifts)
    if ao_slot and ao_slot.get("texCoord", 0) == 1:
        ao_axes = texture_repeat_axes(glb.document, ao_slot)
        ao_shifts = np.floor(source["TEXCOORD_1"][faces].min(axis=1)).astype(np.int32) * ao_axes
    corners = np.column_stack((faces.ravel(), np.repeat(np.column_stack((shifts, ao_shifts)), 3, axis=0)))
    used, indices = np.unique(corners, axis=0, return_inverse=True)
    attributes = {key: value[used[:, 0]] for key, value in source.items()}
    if axes is None:
        attributes["TEXCOORD_0"].fill(0)
    else:
        attributes["TEXCOORD_0"] = (attributes["TEXCOORD_0"] - used[:, 1:3]).astype("<f4")
    attributes["TEXCOORD_1"] = (attributes["TEXCOORD_1"] - used[:, 3:5]).astype("<f4")
    attributes["COLOR_1"] = attributes.pop("COLOR_0")
    return Part(mat_id, attributes, indices.reshape(-1, 3).astype(np.uint32))


def driven_faces(identity, mat, positions):
    if identity in MILL_DRIVES and mat.startswith("Mill drive/"):
        return MILL_DRIVES[identity][0], np.ones(len(positions), dtype=bool)
    if identity.endswith("_flagged") and (mat == TEAM_COLOR or mat.startswith("MAT_HERALDRY_")):
        return "BannerCloth", np.ones(len(positions), dtype=bool)
    if identity != "v2_mill_west_europe":
        return None, None
    if mat == "Empire PBR/cloth_linen":
        return "WindmillRotor", np.ones(len(positions), dtype=bool)
    if mat != "Empire PBR/wood_old_planks":
        return None, None
    local = positions - ROTOR_PIVOT
    angles = (np.arange(4) + .27) * np.pi / 2
    axes = np.stack((np.sin(angles), np.cos(angles)), axis=1)
    along = local[..., :2] @ axes.T
    across = local[..., :2] @ (axes[:, ::-1] * (1, -1)).T
    on_arm = (along >= -.045) & (along <= .875) & (np.abs(across) < .044) & (np.abs(local[..., 2:]) < .04)
    return "WindmillRotor", on_arm.all(axis=1).any(axis=1)


def collect_parts(glb, identity):
    doc = glb.document
    groups = defaultdict(list)
    for node in scene_mesh_nodes(doc):
        for prim in doc["meshes"][doc["nodes"][node]["mesh"]]["primitives"]:
            if (set(prim["attributes"]) != STRUCTURE_ATTRIBUTES or prim.get("mode", 4) != 4
                    or prim.get("targets") or "indices" not in prim):
                raise ValueError(f"{identity}: unexpected static primitive layout")
            faces = glb.array(prim["indices"]).reshape(-1, 3)
            mat = doc["materials"][prim["material"]]
            positions = glb.array(prim["attributes"]["POSITION"])
            name, selected = driven_faces(identity, mat["name"], positions[faces])
            if selected is not None and selected.any():
                groups[node, name].append(compact_part(glb, prim, faces[selected]))
                faces = faces[~selected]
            if len(faces):
                groups[node, None].append(compact_part(glb, prim, faces))
    return groups


def texture_key(info):
    if not info:
        return None
    return info["index"], info.get("strength", 1), info.get("texCoord", 0)


def layout(glb, parts, scratch, density):
    images = {}
    materials = glb.document["materials"]
    body_uv = defaultdict(list)
    ao_uv = defaultdict(list)
    emit_uv = defaultdict(list)
    emits = {}
    for part in parts:
        mat = materials[part.material]
        uv = part.streams["TEXCOORD_0"]
        body_uv[part.material].append(uv)
        ao = texture_key(mat.get("occlusionTexture"))
        ao_uv[ao].append(part.streams["TEXCOORD_1"] if ao and ao[2] == 1 else uv)
        if "emissiveTexture" in mat:
            emits[part.material] = mat
            emit_uv[part.material].append(uv)
    primary = {}
    for material, uvs in body_uv.items():
        mat = materials[material]
        axes = repeat_axes(glb.document, mat)
        scale = density if axes is not None and axes.any() else min(1, density * 3)
        primary[material] = make_tile(glb, scratch, material, np.concatenate(uvs), images, scale,
                                      True, repeat_uv=True, gutter=GUTTER)
    ao_tiles = {}
    for key, uvs in ao_uv.items():
        info = {"index": key[0], "strength": key[1], "texCoord": key[2]} if key else None
        uv = np.concatenate(uvs)
        if key and key[2] == 0:
            maps = {"ao": source_map(glb, scratch, info, images)}
            ao_tiles[key] = tile_for({"occlusionTexture": info}, maps, uv, density,
                                     repeat_uv=True, gutter=GUTTER)
        else:
            if not key:
                uv = np.zeros_like(uv)
            ao_tiles[key] = make_ao_tile(glb, scratch, info, uv, images, min(.5, density * 2), gutter=GUTTER, repeat_uv=True)
    emission = {}
    if emits:
        emission[None] = tile_for({"pbrMetallicRoughness": {"baseColorFactor": [0, 0, 0, 1]}},
                                  {}, np.zeros((1, 2)), 1, gutter=GUTTER)
        for key, mat in emits.items():
            pixels = source_map(glb, scratch, mat["emissiveTexture"], images)
            factor = [*mat["emissiveFactor"], 1]
            emission[key] = tile_for({"pbrMetallicRoughness": {"baseColorFactor": factor}},
                                     {"base": pixels}, np.concatenate(emit_uv[key]), density,
                                     repeat_uv=True, gutter=GUTTER)
    size = pack([*primary.values(), *ao_tiles.values(), *emission.values()])
    for part in parts:
        streams = part.streams
        uv = streams["TEXCOORD_0"]
        ao = texture_key(materials[part.material].get("occlusionTexture"))
        source_uv = (streams["TEXCOORD_1"] if ao[2] == 1 else uv) if ao else np.zeros_like(uv)
        streams["TEXCOORD_0"] = primary[part.material].remap(uv, size).astype("<f4")
        streams["TEXCOORD_1"] = ao_tiles[ao].remap(source_uv, size).astype("<f4")
        if emission:
            tile = emission.get(part.material, emission[None])
            streams["TEXCOORD_2"] = tile.remap(uv if part.material in emission else np.zeros_like(uv), size).astype("<f4")
    overlays = {"orm": [(tile, "ao") for tile in ao_tiles.values()],
                "base": [(tile, "base") for tile in emission.values()]}
    return primary, size, overlays


def write_mesh(glb, parts, materials, pivot):
    chunks = defaultdict(list)
    masks, indices, backs = [], [], []
    offset = 0
    for part in parts:
        streams = part.streams
        positions = streams["POSITION"]
        mat = materials[part.material]
        for key, value in streams.items():
            chunks[key].append((positions - pivot).astype("<f4") if key == "POSITION" and pivot is not None else value)
        count = len(positions)
        mask = np.full((count, 4), 255, dtype=np.uint8)
        if mat["name"] != TEAM_COLOR:
            mask[:, 0] = 0
        masks.append(mask)
        index = part.indices + offset
        indices.append(index)
        if mat.get("doubleSided", False):
            backs.append(index)
        offset += count
    packed, mask, packed_indices, back_count, _ = backfaces(
        {key: np.concatenate(values) for key, values in chunks.items()}, np.concatenate(masks), indices, backs, offset)
    attributes = {key: glb.accessor(value, 5126, f"VEC{value.shape[1]}", bounds=key == "POSITION")
                  for key, value in packed.items()}
    attributes["COLOR_0"] = glb.accessor(mask, 5121, "VEC4", normalized=True)
    short = len(mask) <= 65536
    index = glb.accessor(packed_indices.reshape(-1, 1).astype("<u2" if short else "<u4"),
                         5123 if short else 5125, "SCALAR", index=True, bounds=True)
    return {"attributes": attributes, "indices": index, "material": 0, "extras": {
        "empireTeamColorAttribute": TEAM_COLOR_MASK, "empireFrontVertices": offset,
        "empireFrontTriangles": len(packed_indices) // 3 - back_count,
    }}


def atlas_building(source, output, density):
    glb = Glb(source)
    doc = glb.document
    if doc.get("skins") or set(doc.get("extensionsUsed", [])) - {"KHR_materials_emissive_strength"}:
        raise ValueError(f"{source.stem}: expected the unpacked static GLB")
    materials = doc["materials"]
    primitive_before = sum(len(mesh["primitives"]) for mesh in doc["meshes"])
    before_triangles = sum(glb.source_accessors[part["indices"]]["count"] // 3
                           for mesh in doc["meshes"] for part in mesh["primitives"])
    groups = collect_parts(glb, source.stem)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".building-atlas-", dir=output.parent) as work:
        scratch = Path(work)
        primary, size, overlays = layout(glb, [part for group in groups.values() for part in group], scratch, density)
        doc["meshes"] = []
        independent = []
        for (node_id, child_name), parts in groups.items():
            node = doc["nodes"][node_id]
            pivot = None
            if child_name:
                xyz = np.concatenate([part.streams["POSITION"] for part in parts])
                pivot = ROTOR_PIVOT if child_name == "WindmillRotor" else (xyz.min(axis=0) + xyz.max(axis=0)) * .5
                if source.stem in MILL_DRIVES:
                    pivot = MILL_DRIVES[source.stem][1]
                child = {"name": child_name, "translation": pivot.tolist()}
                node.setdefault("children", []).append(len(doc["nodes"]))
                doc["nodes"].append(child)
                node = child
                independent.append(child_name)
            node["mesh"] = len(doc["meshes"])
            primitive = write_mesh(glb, parts, materials, pivot)
            doc["meshes"].append({"name": node["name"], "primitives": [primitive]})
        front_count = sum(mesh["primitives"][0]["extras"]["empireFrontTriangles"] for mesh in doc["meshes"])
        if front_count != before_triangles:
            raise ValueError(f"{source.stem}: expected {before_triangles} original triangles, got {front_count}")
        glb.keep_skin_and_animations()
        write_atlas(glb, scratch, list(primary.values()), size, material_name=MATERIAL_NAME, overlays=overlays)
        pack_constant_emission(glb, scratch, primary.values(), size)
        pending = scratch / output.name
        doc["asset"].setdefault("extras", {})["empireBuildingAtlas"] = {
            "sourceSha256": sha256(glb.raw).hexdigest(), "frontTriangles": front_count,
            "sourcePrimitives": primitive_before, "independentNodes": independent,
        }
        glb.write(pending)
        pending.replace(output)
    return {"name": source.stem, "beforePrimitives": primitive_before, "afterPrimitives": len(doc["meshes"]),
            "size": size, "density": density, "nodes": independent,
            "ditheredBlend": any(mat.get("alphaMode") == "BLEND" for mat in materials)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=.20)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.source.resolve() == args.output.resolve() or not 0 < args.scale <= 1:
        parser.error("Expected a separate output directory and a texel scale in (0, 1]")
    for identity in args.ids:
        if not STYLE.fullmatch(identity):
            parser.error(f"Expected a styled v2 building ID, got {identity}")
        source, dest = (root / f"{identity}.glb" for root in (args.source, args.output))
        record = atlas_building(source, dest, args.scale)
        record["beforeBytes"] = sum(texture_costs(Glb(source)).values())
        record["afterBytes"] = sum(texture_costs(Glb(dest)).values())
        print(json.dumps(record, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

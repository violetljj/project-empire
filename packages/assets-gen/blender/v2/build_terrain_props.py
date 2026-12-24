"""Generate and pack the launch-map terrain props into single-primitive desktop sources."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "vat")]

from finish import pack_png_textures, verify_glb
from material_atlas import make_tile, pack, write_atlas
from mesh import activate
from single_mesh import Glb, backfaces
from terrain_prop_foliage import island_edge_shrub, reed_clump, tall_grass_clump
from terrain_prop_rocks import gold_vein_outcrop, layered_cliff, pebble_shore


AUTHORING = HERE / "authoring" / "terrain-props"
FAMILIES = json.loads((AUTHORING / "manifest.json").read_text(encoding="utf-8"))
VARIANTS = {f"v2_{model}": (family, i) for family in FAMILIES for i, model in enumerate(family["variants"])}
BUILDERS = {function.__name__: function for function in
            (reed_clump, pebble_shore, gold_vein_outcrop, layered_cliff, tall_grass_clump, island_edge_shrub)}


def export_source(identity, family, index, target):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    key = family["family"]
    argument = family["variants"][index].removeprefix(key + "_") if key == "layered_cliff" else index
    BUILDERS[key](argument)
    objects = list(bpy.context.scene.objects)
    # The feathered ground plane is the first draw before the embedded cobbles.
    activate(*objects[1:], objects[0])
    if len(objects) > 1:
        bpy.ops.object.join()
    body = bpy.context.object
    body.name = identity
    datum = min(vertex.co.z for vertex in body.data.vertices)
    for vertex in body.data.vertices:
        vertex.co.z -= datum
    triangulation = body.modifiers.new("Export tangents on explicit triangles", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=triangulation.name)
    pack_png_textures(512)
    bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_vertex_color="NONE", export_animations=False, export_skins=False)


def merge_atlas(source, destination, scratch, *, wind, feather):
    glb = Glb(source)
    doc = glb.document
    mesh, = doc["meshes"]
    geometry = [node for node in doc["nodes"] if "mesh" in node]
    node, = geometry
    if node.keys() & {"translation", "rotation", "scale", "matrix"}:
        raise ValueError("Terrain prop must be in its grounded authoring frame")
    sources = mesh["primitives"]
    semantics = ["POSITION", "NORMAL", "TANGENT", "TEXCOORD_0"] + (["TEXCOORD_1"] if wind else [])
    buckets = defaultdict(list)
    indices, two_sided = [], []
    offset = 0
    for primitive in sources:
        attributes = primitive["attributes"]
        if attributes.keys() != set(semantics):
            raise ValueError(f"Unexpected terrain prop streams {list(attributes)}")
        for semantic in semantics:
            buckets[semantic].append(glb.array(attributes[semantic]))
        tri = glb.array(primitive["indices"]).reshape(-1, 3).astype(np.uint32) + offset
        indices.append(tri)
        if doc["materials"][primitive["material"]].get("doubleSided"):
            two_sided.append(tri)
        offset += len(buckets["POSITION"][-1])

    uses = defaultdict(list)
    for primitive, uv in zip(sources, buckets["TEXCOORD_0"], strict=True):
        uses[primitive["material"]].append(uv)
    images = {}
    tiles = {slot: make_tile(glb, scratch, slot, np.concatenate(uv), images, 1, False,
                             repeat_uv=feather, gutter=8) for slot, uv in uses.items()}
    size = pack(list(tiles.values()))
    buckets["TEXCOORD_0"] = [tiles[primitive["material"]].remap(uv, size).astype("<f4")
                             for primitive, uv in zip(sources, buckets["TEXCOORD_0"], strict=True)]
    arrays = {name: np.concatenate(rows) for name, rows in buckets.items()}
    packed, _, triangles, back_count, _ = backfaces(arrays, np.empty((offset, 0), dtype=np.uint8),
                                                   indices, two_sided, offset)
    attrs = {name: glb.accessor(values, 5126, f"VEC{values.shape[1]}", bounds=name == "POSITION")
             for name, values in packed.items()}
    short = triangles.max() < 65535
    mesh["primitives"] = [{"attributes": attrs, "mode": 4, "material": 0,
                           "indices": glb.accessor(triangles.astype("<u2" if short else "<u4").reshape(-1, 1),
                                                   5123 if short else 5125, "SCALAR", index=True, bounds=True)}]
    doc["asset"].setdefault("extras", {})["empireTerrainProp"] = {
        "sourceSha256": sha256(glb.raw).hexdigest(), "wind": "TEXCOORD_1.u" if wind else None,
        "frontTriangles": len(triangles)//3 - back_count, "backTriangles": back_count,
    }
    write_atlas(glb, scratch, list(tiles.values()), size, material_name="MAT_TERRAIN_ATLAS",
                preserve_blend=feather)
    glb.write(destination)


def build(identity, output):
    family, variant = VARIANTS[identity]
    with TemporaryDirectory(prefix=".terrain-prop-", dir=output) as folder:
        scratch = Path(folder)
        raw = scratch / "source.glb"
        packed = scratch / (identity + ".glb")
        export_source(identity, family, variant, raw)
        merge_atlas(raw, packed, scratch, wind=family["wind"], feather=family["family"] == "pebble_shore")
        _, report = verify_glb(packed, family["triangleLimit"])
        packed.replace(output / packed.name)
    print(f"[blender-gen] {identity}: {report['triangles']} / {family['triangleLimit']} triangles, one terrain atlas", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=AUTHORING)
    parser.add_argument("ids", nargs="+", choices=VARIANTS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        build(identity, args.output)


if __name__ == "__main__":
    main()

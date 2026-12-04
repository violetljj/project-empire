"""Build, skin, atlas and VAT-bake selected vertical-slice vessels. Pass IDs after --."""

import argparse
import importlib
import json
from math import atan2, degrees
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]
from finish import attach_geometry_ao, bake_scene_geometry, bake_surface_repeats, pack_png_textures, verify_glb
from mesh import UV_SURFACE, activate
from single_mesh import combine
from units_build import TEXTURE_FILES, bake_vat
from vessel_ember import preserve_ember
from vessel_motion import CLIPS, animate, make_rig


AUTHORING = HERE / "authoring/desktop"
LENGTHS = json.loads((HERE.parents[1] / "src/v2/vessel-lengths.json").read_text(encoding="utf8"))
PILOTS = {"v2_fishing_boat_west_europe": "task264_fishing",
          "v2_war_galley_steppe_nomad": "task264_steppe_galley",
          "v2_cannon_galleon_west_europe": "task264_galleon"}
VESSELS = {}
for key in LENGTHS:
    for culture in ("west_europe", "steppe_nomad"):
        identity = f"v2_{key}_{culture}"
        if culture == "west_europe":
            family = "task264_west_fleet"
        elif key in ("fishing_boat", "transport_ship"):
            family = "task264_steppe_workboats"
        else:
            family = "task264_steppe_warfleet"
        VESSELS[identity] = (PILOTS.get(identity, family), key)


def surface_coordinates(obj):
    """Fit each surface swatch to a square, preserving aspect and the authored plank directions."""
    uv = obj.data.uv_layers[UV_SURFACE]
    uv_data = np.empty(len(uv.data)*2, dtype=np.float32)
    uv.data.foreach_get("uv", uv_data)
    pairs = uv_data.reshape(-1, 2)
    for slot in range(len(obj.data.materials)):
        loops = [i for face in obj.data.polygons if face.material_index == slot for i in face.loop_indices]
        if not loops:
            continue
        coords = pairs[loops]
        lo, hi = coords.min(axis=0), coords.max(axis=0)
        if np.any(lo < 0) or np.any(hi > 1):
            size = max(1., float(max(hi-lo)))
            pairs[loops] = ((coords-(hi+lo)/2)/size + .5).clip(0., 1.)
    uv.data.foreach_set("uv", uv_data)


def assemble(identity, fittings):
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assignment = {}
    for name, _, moving in fittings:
        for obj in moving:
            if obj in assignment:
                raise ValueError(f"{identity}: object {obj.name} assigned twice")
            assignment[obj] = name
    for obj in parts:
        obj.vertex_groups.new(name=assignment.get(obj, "Hull")).add(range(len(obj.data.vertices)), 1, "REPLACE")
    activate(*parts)
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = identity
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    tri = obj.modifiers.new("Stable triangle order", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri.name)
    # These meshes include their inner hulls and sail backs, or model thin cloth explicitly.
    for mat in obj.data.materials:
        mat.use_backface_culling = True
    bake_surface_repeats(obj)
    surface_coordinates(obj)
    return obj


def build(identity, scratch, threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    module_name, key = VESSELS[identity]
    module = importlib.import_module(module_name)
    pilot = identity in PILOTS
    moves = module.MOVES if pilot else module.MOVES[key]
    if set(moves) != set(CLIPS):
        raise ValueError(f"{identity}: each exported clip needs a review caption")
    fittings = module.build() if pilot else module.build(key)
    model = assemble(identity, fittings)
    ramp_drop = 0.
    for name, pivot, _ in fittings:
        if name == "Ramp":
            group = model.vertex_groups[name].index
            ramp = [v.co for v in model.data.vertices if any(g.group == group for g in v.groups)]
            # The transverse hinge stays aboard as the forward edge lowers to deck height.
            lip = min(ramp, key=lambda point: point.y)
            ramp_drop = degrees(atan2(lip.z - pivot[2], pivot[1] - lip.y))
    # The modelling plane and rig origin both mark the waterline. Scale about this plane.
    longitudinal = [vertex.co.y for vertex in model.data.vertices]
    scale = LENGTHS[key] / (max(longitudinal) - min(longitudinal))
    model.data.transform(Matrix.Scale(scale, 4))
    model.data.update()
    pivots = [(name, Vector(pivot) * scale) for name, pivot, _ in fittings]
    mask = scratch / "geometry.png"
    bake_scene_geometry(model, mask, resolution=512, ao_strength=.68)
    attach_geometry_ao(model, mask)
    rig = make_rig(model, pivots)
    # Specify the new ships' recoil as a fraction of their full length, in rig units.
    kick_fraction = .06 if key in ("fishing_boat", "transport_ship") else .075
    kick = None if pilot else (max(longitudinal) - min(longitudinal)) * kick_fraction
    animate(rig, key, scale, kick, ramp_drop)
    pack_png_textures(512)
    unpacked = scratch / "materials" / (identity+".glb")
    unpacked.parent.mkdir()
    bpy.ops.export_scene.gltf(filepath=str(unpacked), export_format="GLB", export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_vertex_color="NONE", export_animation_mode="ACTIONS",
                              export_force_sampling=True, export_skins=True)
    original, _ = verify_glb(unpacked, 6000)
    if not any(mat["name"] == "MAT_TEAM_COLOR" for mat in original["materials"]):
        raise ValueError(f"{identity}: authored sail/flag team material missing")
    packed = scratch / (identity+".glb")
    report = combine(unpacked, packed, density=.58)
    if key == "demolition_raft":
        preserve_ember(original, packed, scratch)
    document, _ = verify_glb(packed, 6000)
    primitive, = document["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    if (set(a["name"] for a in document["animations"]) != set(CLIPS)
            or set(k for k in attrs if k.startswith("TEXCOORD")) != {"TEXCOORD_0", "TEXCOORD_1"}
            or primitive["extras"]["empireTeamColorAttribute"] != "COLOR_0.r"):
        raise ValueError(f"{identity}: missing required VAT, UV or team contract")
    bounds = document["accessors"][attrs["POSITION"]]
    length = bounds["max"][2] - bounds["min"][2]
    if abs(length - LENGTHS[key]) > .001:
        raise ValueError(f"{identity}: exported length {length:.4f}, expected {LENGTHS[key]:.3f}")
    if not -.30 <= bounds["min"][1] < 0 < bounds["max"][1]:
        raise ValueError(f"{identity}: expected shallow displacement at the waterline")
    bake_root = scratch / "vat"
    bake_vat(packed, archive=bake_root, desktop=bake_root)
    dest = AUTHORING / "vat" / identity
    dest.mkdir(parents=True, exist_ok=True)
    for file in TEXTURE_FILES:
        (bake_root / identity / file).replace(dest / file)
    packed.replace(AUTHORING / packed.name)
    print(f"VESSEL {identity}: {report['triangles']} triangles, min={bounds['min']} max={bounds['max']}, "
          f"{report['teamTriangles']} team triangles, six clips", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--scratch", type=Path, default=HERE.parents[3]/"tmp/task-264/build")
    parser.add_argument("ids", nargs="+", choices=sorted(VESSELS))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.scratch.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(dir=args.scratch) as work:
            build(identity, Path(work), args.threads)

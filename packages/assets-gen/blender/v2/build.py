"""Build the first Blackwood desktop models and the heraldry contract samples."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from finish import attach_geometry_ao, bake_scene_geometry, bake_surface_repeats, export_glb, join_architecture, verify_glb
from heraldry import TEAM_MATERIAL, build_samples, check_samples
import slice_building_craft
import nature
import props
import units_build
import steppe_buildings
import steppe_nomad
import west_buildings
import west_europe

ASSETS = Path(__file__).resolve().parents[3] / "client" / "public" / "assets" / "models" / "v2"
CIVS = {"west_europe":west_europe, "steppe_nomad":steppe_nomad}
VILLAGES = {"west_europe":west_buildings, "steppe_nomad":steppe_buildings}


def heraldry_id(style):
    return f"v2_heraldry_{style}"


def reset_stage(threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads


def building_mesh(spec, review, threads):
    reset_stage(threads)
    identity, style = spec["id"], spec["archStyle"]
    footprint, logical = spec["footprintTiles"], spec["logicalKey"]
    review.mkdir(parents=True,exist_ok=True)
    if logical == "town_center":
        CIVS[style].town_center(footprint, spec["age"], review)
    elif logical == "farm":
        slice_building_craft.farm(style, footprint, review)
    elif logical in ("palisade_wall", "palisade_gate"):
        gate = logical == "palisade_gate"
        slice_building_craft.palisade(style, footprint, review, gate=gate, flagged=gate)
    elif logical == "stone_wall" and style == "west_europe":
        west_buildings.build(logical, footprint, review, flagged=False)
    elif logical == "house" and style == "west_europe":
        west_buildings.build(logical, footprint, review, variant=spec.get("variant", ""))
    else:
        VILLAGES[style].build(logical, footprint, review)
    model = join_architecture(identity)
    dimensions = tuple(max(v.co[axis] for v in model.data.vertices) - min(v.co[axis] for v in model.data.vertices)
                       for axis in (0,1))
    if any(abs(actual-required)>1e-4 for actual,required in zip(dimensions,footprint,strict=True)):
        raise ValueError(f"{identity}: model {dimensions} differs from the data footprint {footprint}")
    return model, dimensions


def team_primitives(glb):
    team = {index for index,pbr in enumerate(glb["materials"]) if pbr["name"] == TEAM_MATERIAL}
    return sum(p["material"] in team for entry in glb["meshes"] for p in entry["primitives"])


def game_model(spec, output, threads):
    identity, style = spec["id"], spec["archStyle"]
    logical = spec["logicalKey"]
    model, dimensions = building_mesh(spec, output/"review", threads)
    ao = output / f"{identity}_ao_curve.png"
    cottage_cover = style == "west_europe" and logical in {"house", "lumber_camp"}
    if cottage_cover:
        bake_surface_repeats(model)
    resolution = 1024 if logical == "town_center" else 768 if cottage_cover else 512
    bake_scene_geometry(model,ao, resolution=resolution, ao_strength=.53 if cottage_cover else 1.0)
    attach_geometry_ao(model,ao)
    filename = output / f"{identity}.glb"
    export_glb(filename)
    glb, report = verify_glb(filename,spec["triangleLimit"],has_baked_geometry=True)
    if cottage_cover and "KHR_texture_transform" in glb.get("extensionsUsed", ()):
        raise ValueError(f"{identity}: bake surface tiling in its UV to keep the AO atlas independent")
    teams = team_primitives(glb)
    if teams < 1:
        raise ValueError(f"{identity}: missing player-color geometry")
    manifest = {key:value for key,value in spec.items() if key not in {"triangleLimit", "variant"}} | {
        "url":f"/assets/models/v2/{identity}.glb", "expectsTeamColor":True, "expectedAnimations":[], "scale":1,
    }
    report.update(logicalKey=logical,archStyle=style,geometryMap=ao.name,teamPrimitives=teams,
                  measuredFootprint=[round(size,6) for size in dimensions])
    return manifest, report


def static_model(identity, logical, variant, output, threads, scan_root, *, is_prop):
    reset_stage(threads)
    if is_prop:
        review = output/"review"
        review.mkdir(exist_ok=True)
        props.build(logical,review)
    else:
        nature.build(logical,variant,scan_root)
    tree = next((s for s in nature.TREE_SPECIES if logical in (s+"_tree", s+"_tree_lod1")), None)
    model = join_architecture(identity, keep_origin=tree is not None)
    if tree:
        from tree_bark import root_patina
        root_patina(model, tree)
    dimensions = tuple(max(v.co[axis] for v in model.data.vertices) - min(v.co[axis] for v in model.data.vertices)
                       for axis in (0,1))
    if is_prop or logical in {"gold_mine", "stone_mine"}:
        ao = output / f"{identity}_ao_curve.png"
        bake_scene_geometry(model,ao,resolution=512)
        attach_geometry_ao(model,ao)
    filename = output/f"{identity}.glb"
    export_glb(filename, max_resolution=768)
    glb, report = verify_glb(filename,4500,has_baked_geometry=is_prop or logical in {"gold_mine", "stone_mine"})
    manifest = {
        "id":identity, "logicalKey":logical, "archStyle":"generic", "category":"resource",
        "url":f"/assets/models/v2/{identity}.glb", "footprintTiles":[round(size,4) for size in dimensions],
        "expectsTeamColor":logical=="flagpole", "expectedAnimations":[], "scale":1,
    }
    teams = team_primitives(glb)
    if manifest["expectsTeamColor"] and teams<1:
        raise ValueError(f"{identity}: missing player-color geometry")
    report.update(logicalKey=logical, variant=variant+1,teamPrimitives=teams)
    if logical in nature.SCAN_IDS:
        report["source"] = f"https://polyhaven.com/a/{nature.SCAN_IDS[logical]}"
    return manifest, report


def proof_model(style, output, threads):
    reset_stage(threads)
    identity = heraldry_id(style)
    review = output / "review"
    review.mkdir(parents=True,exist_ok=True)
    build_samples(style,review / f"emblem_{style}.png")
    filename = review / f"{identity}.glb"
    export_glb(filename,tangents=False)
    model, report = verify_glb(filename,6000)
    return report | check_samples(model,style) | {"archStyle":style,"reviewOnly":True}


def read_index(filename, field):
    if not filename.is_file():
        return {}
    document = json.loads(filename.read_text(encoding="utf-8"))
    return {row["id"]: row for row in document[field]}


def write_json(filename, document):
    pending = filename.with_suffix(".tmp")
    pending.write_text(json.dumps(document,indent=2)+"\n",encoding="utf-8")
    pending.replace(filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ASSETS)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--scan-root",type=Path,required=True)
    parser.add_argument("--building-specs",type=json.loads,required=True,
                        help="Building recipes with footprints resolved from @empire/data")
    parser.add_argument("--layout-only",action="store_true")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("ids",nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    buildings = {row["id"]:row for row in args.building_specs}
    proof = {heraldry_id(style):style for style in CIVS}
    statics = {f"v2_{kind}_tree{suffix}{level}":(f"{kind}_tree{level}", variant, False)
               for kind in nature.TREE_SPECIES for variant,suffix in enumerate(("","_v2","_v3"))
               for level in ("", "_lod1")}
    statics.update({f"v2_{key}":(key,0,False) for key in nature.NATURE_KEYS})
    statics.update({f"v2_{key}":(key,0,True) for key in props.PROP_KEYS})
    names = tuple(buildings) + tuple(proof) + tuple(statics) + units_build.UNIT_IDS
    selected = args.ids or names
    if unknown := set(selected)-set(names):
        parser.error(f"Unknown assets: {', '.join(sorted(unknown))}")
    selected = tuple(identity for identity in selected if identity not in args.exclude)
    target = args.output.resolve()
    target.mkdir(parents=True,exist_ok=True)
    manifest_path = target/"manifest.json"
    report_path = target/"reports.json"
    models, reports = read_index(manifest_path,"models"), read_index(report_path,"assets")
    scratch = Path(__file__).resolve().parents[4]/"tmp"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="asset-v2-",dir=scratch) as work:
        temp = Path(work)
        for identity in selected:
            if args.layout_only:
                if identity in buildings:
                    _, dimensions=building_mesh(buildings[identity],temp/"review",args.threads)
                    print(f"[blender-gen] Layout {identity} {dimensions}",flush=True)
                continue
            if identity in buildings:
                entry, info = game_model(buildings[identity],temp,args.threads)
                models[entry["id"]] = entry
            elif identity in statics:
                logical,variant,is_prop = statics[identity]
                entry, info = static_model(identity,logical,variant,temp,args.threads,args.scan_root,is_prop=is_prop)
                if not logical.endswith("_lod1"):
                    models[entry["id"]] = entry
            elif identity in units_build.UNIT_IDS:
                entry, info = units_build.build_unit(identity,temp,args.threads)
                models[entry["id"]] = entry
            else:
                info = proof_model(proof[identity],temp,args.threads)
            reports[info["id"]] = info
            print(f"[blender-gen] {info}",flush=True)
        if args.layout_only:
            return
        for identity in selected:
            if identity in units_build.UNIT_IDS:
                units_build.bake_vat(temp/f"{identity}.glb")
        for generated in temp.rglob("*"):
            if generated.is_file():
                destination = target/generated.relative_to(temp)
                destination.parent.mkdir(parents=True,exist_ok=True)
                generated.replace(destination)
    document = {"formatVersion":1, "generatedAt":datetime.now(timezone.utc).isoformat(),
                "blenderVersion":bpy.app.version_string, "models":list(models.values()),"textures":{},"icons":{}}
    write_json(manifest_path,document)
    write_json(report_path,{"assets":list(reports.values())})


if __name__ == "__main__":
    main()

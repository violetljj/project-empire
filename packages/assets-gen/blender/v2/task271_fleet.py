"""Build a national vessel from the original waterline rig and measure its published mesh."""
import argparse
from hashlib import sha256
import json
from math import atan2, degrees
from pathlib import Path
from shutil import copy2
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

import bpy
from mathutils import Matrix, Vector
from build_slice_vessels import assemble
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from vat_bake import run as bake_vat
from vessel_ember import preserve_ember
from vessel_motion import CLIPS, animate, make_rig

ROOT=HERE.parents[3]
DEFAULT_OUTPUT=HERE/"authoring/desktop"
SCRATCH=ROOT/"tmp/task-271/full/mobile"
LENGTHS={**json.loads((HERE.parents[1]/"src/v2/vessel-lengths.json").read_text()),"treasure_junk":3.0,"mamluk_dhow":2.3,"viking_longboat":2.64,"dromon_fire_ship":2.47}
PURPOSE={"fishing_boat":"Net fishing with an animated dipping net.","transport_ship":"Open landing deck and hinged bow boarding ramp.",
         "war_galley":"Light oared fighting galley with a bow display fixture.","fire_ship":"Low fast ship with a bronze figurehead.",
         "demolition_raft":"Short disposable platform carrying large sealed decorative ceramic jars.",
         "cannon_galleon":"Heavy broadside gunship; the starboard display group recoils.",
         "treasure_junk":"High-capacity imperial three-masted junk with a stern gallery and a broadside.",
          "mamluk_dhow":"Lean merchant fighting dhow with a long lateen sail and forward archer platform.",
         "viking_longboat":"Narrow clinker longship with open dragon prow, shield row and wool square sail.",
         "dromon_fire_ship":"Double-banked imperial dromon, lion prow, high aftercastle and imperial awning."}


def build(identity,output,stage,threads):
    style=next(v for v in ("east_asia","desert_oasis","nordic_viking","meso_sun","byzantine_med","ironforge_guild") if identity.endswith("_"+v))
    key=identity.removeprefix("v2_").removesuffix("_"+style)
    if key not in LENGTHS or (key=="treasure_junk" and style!="east_asia") or (key=="mamluk_dhow" and style!="desert_oasis"):
        raise ValueError(f"Unknown national ship: {identity}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    if style=="east_asia":
        import task271_fleet_east as factory
    elif style=="desert_oasis":
        import task271_fleet_desert as factory
    if key=="viking_longboat":
        if style!="nordic_viking":
            raise ValueError(f"Longboat is not registered for {style}")
        from task274_pilot_longboat import longboat
        groups=longboat()
    elif style in {"nordic_viking","meso_sun"}:
        from task274_full_fleet import build as build_fleet
        groups=build_fleet(key,style=="nordic_viking")
    elif style in {"byzantine_med","ironforge_guild"}:
        from task274_fourth_fleet import build as build_fleet
        groups=build_fleet(key,style)
    else:
        groups=factory.build(key)
    model=assemble(identity,groups)
    model.data.name=identity+" surface"
    longitudinal=[v.co.y for v in model.data.vertices]
    extent=max(longitudinal)-min(longitudinal)
    scale=LENGTHS[key]/extent
    ramp=0.
    if key=="transport_ship":
        pivot=next(Vector(p) for name,p,_ in groups if name=="Ramp")
        group=model.vertex_groups["Ramp"].index
        lip=min((v.co for v in model.data.vertices if any(g.group==group for g in v.groups)),key=lambda v:v.y)
        ramp=degrees(atan2(lip.z-pivot.z,pivot.y-lip.y))
    model.data.transform(Matrix.Scale(scale,4))
    model.data.update()
    ao=stage/"ao.png"
    bake_scene_geometry(model,ao,resolution=512,ao_strength=.68)
    attach_geometry_ao(model,ao)
    rig=make_rig(model,[(n,Vector(p)*scale) for n,p,_ in groups])
    motion_key={"treasure_junk":"cannon_galleon","mamluk_dhow":"war_galley","viking_longboat":"war_galley",
                "dromon_fire_ship":"fire_ship"}.get(key,key)
    kick=None if motion_key=="cannon_galleon" else extent*(.055 if key in ("fishing_boat","transport_ship") else .073)
    animate(rig,motion_key,scale,kick,ramp)
    pack_png_textures(512)
    raw=stage/"source.glb"
    bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",export_yup=True,export_tangents=True,
                             export_texcoords=True,export_vertex_color="NONE",export_skins=True,
                             export_animation_mode="ACTIONS",export_force_sampling=True)
    source,_=verify_glb(raw,6000)
    packed=stage/(identity+".glb")
    report=combine(raw,packed,density=.58)
    if key=="demolition_raft":
        preserve_ember(source,packed,stage)
    sizes=limit_material_atlases(packed)
    doc,counts=verify_glb(packed,6000)
    primitive,=doc["meshes"][0]["primitives"]
    attrs=primitive["attributes"]
    bounds=doc["accessors"][attrs["POSITION"]]
    lo,hi=bounds["min"],bounds["max"]
    if (counts["uvSets"]!=2 or not report["teamTriangles"] or set(a["name"] for a in doc["animations"])!=set(CLIPS)
            or abs(hi[2]-lo[2]-LENGTHS[key])>.001 or not -.30<=lo[1]<0<hi[1]
            or primitive["extras"]["empireTeamColorAttribute"]!="COLOR_0.r"):
        raise ValueError(f"Invalid waterline/length/team/UV/action contract: {identity}")
    bake=stage/"vat"
    try:
        bake_vat(packed,bake,30,False)
    except ValueError:
        copy2(packed,stage.parent/(identity+"-failed.glb"))
        raise
    meta=json.loads((bake/"vat.json").read_bytes())
    publish(packed,bake,output)
    return {**counts,"sha256":sha256(packed.read_bytes()).hexdigest(),"purpose":PURPOSE[key],"clips":meta["clips"],
            "frames":meta["frames"],"fps":meta["fps"],"length":hi[2]-lo[2],"width":hi[0]-lo[0],"draft":-lo[1],
            "teamTriangles":report["teamTriangles"],"maps":sizes,"joints":[name for name,_,_ in groups],
            "rampDegrees":ramp,"source":"TASK-264 waterline rig, hull/deck/oar helpers, custom national shipyard forms."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids",nargs="+")
    parser.add_argument("--output",type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument("--scratch",type=Path,default=SCRATCH)
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True,exist_ok=True)
    args.scratch.mkdir(parents=True,exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(dir=args.scratch,prefix=identity+"-") as temp:
            result=build(identity,args.output,Path(temp),args.threads)
        (args.scratch/(identity+".json")).write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
        print(identity,result["sha256"],result["triangles"],flush=True)


if __name__=="__main__":
    main()

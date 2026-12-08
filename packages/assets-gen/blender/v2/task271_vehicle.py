"""Build the six game siege-carriage variants and the Xuan-Yao civilian ox wagon."""
import argparse
from hashlib import sha256
import json
from math import pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

import bpy
from mathutils import Vector
from build_slice_vessels import assemble
from finish import attach_geometry_ao,bake_scene_geometry,pack_png_textures,verify_glb
from mesh import activate
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task271_vehicle_frames import donor_parts,frame
from unit_motion import Pose
from vat_bake import run as bake_vat
from villagers.mounted_workwear import mount_rig

ART=HERE/"authoring/desktop"
SCRATCH=HERE.parents[3]/"tmp/task-271/full/mobile"
SPEED={"battering_ram":1.20,"bombard_cannon":1.28,"mangonel":1.20,"springald":1.52,"trebuchet":1.30,
       "organ_gun":1.56}
PURPOSE={"battering_ram":"Covered, four-wheeled ram cart with a swinging blunt display log.",
         "bombard_cannon":"Heavy open artillery carriage; original blunt display piece recoils.",
         "springald":"Low, wide siege cart with a transverse recurved display prop.",
         "trebuchet":"Tall wooden siege tower and long animated scenic arm.",
         "mangonel":"Low wheeled thrower and visible stone cargo.",
         "organ_gun":"Broad bank of blunt cast-iron display pipes behind a guild-painted shield."}


def travel(rig,key,frames):
    rig.animation_data_create()
    p=Pose(rig)
    clips={"idle":45,"walk":frames,"run":frames,"attack":36,"death":46}
    for name,last in clips.items():
        p.begin(name)
        for i in range(last+1):
            t=i/last
            a=t*tau
            jolt=sin(pi*min(1,max(0,(t-.22)/.53)))**2 if name=="attack" else 0
            for bone in p.bones:
                if bone.name.startswith("Wheel"):
                    p.turn(bone.name,i,360*t if name in ("walk","run") else 0)
            p.turn("Flag",i,4*sin(a),3.5*sin(a),6*sin(a))
            p.turn("Mechanism",i,{"battering_ram":-5,"mangonel":-52,"trebuchet":-60,
                                 "springald":-6,"bombard_cannon":-7}[key]*jolt)
            p.move("Mechanism",i,0,(-.115 if key=="battering_ram" else .052 if key in ("springald","bombard_cannon") else 0)*jolt,0)
            if name=="death":
                f=t*t*(3-2*t)
                p.turn("Hull",i,5*f,41*f,-3*f)
                p.turn("Flag",i,19*f,22*f)
        p.ease()
        if name=="death":
            # The body joint is named Hull by the shared pallet assembler.
            b=p.bones["Hull"]
            heights=[]
            model=next(o for o in rig.children if o.type=="MESH")
            for i in range(last+1):
                bpy.context.scene.frame_set(i)
                pts=model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
                heights.append(-min(v.co.z for v in pts))
            for i,z in enumerate(heights):p.move("Hull",i,0,0,z)
            p.ease()
    p.clear()
    bpy.context.scene.frame_set(0)


def export_pack(identity,model,rig,stage,expected):
    model.name=identity
    model.data.name=identity+" surface"
    activate(model)
    ao=stage/"vehicle-ao.png"
    bake_scene_geometry(model,ao,resolution=512,ao_strength=.67)
    attach_geometry_ao(model,ao)
    pack_png_textures(768)
    activate(model,rig)
    raw=stage/"raw.glb"
    bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",use_selection=True,export_yup=True,
         export_tangents=True,export_vertex_color="NONE",export_force_sampling=True,export_animation_mode="ACTIONS")
    verify_glb(raw,6000)
    path=stage/(identity+".glb")
    merged=combine(raw,path,density=.70)
    sizes=limit_material_atlases(path)
    doc,counts=verify_glb(path,6000)
    prim,=doc["meshes"][0]["primitives"]
    if (counts["uvSets"]!=2 or not merged["teamTriangles"] or {c["name"] for c in doc["animations"]}!=set(expected)
            or prim["extras"]["empireTeamColorAttribute"]!="COLOR_0.r"):
        raise ValueError(f"{identity}: invalid vehicle UVs, shader or action set")
    vat=stage/"vat"
    bake_vat(path,vat,30,False)
    metadata=json.loads((vat/"vat.json").read_bytes())
    return path,vat,{**counts,"sha256":sha256(path.read_bytes()).hexdigest(),"clips":metadata["clips"],
                     "frames":metadata["frames"],"fps":metadata["fps"],"maps":sizes,"teamTriangles":merged["teamTriangles"]}


def build(identity,output,stage,threads):
    if identity in {"v2_trade_cart_east_asia","v2_trade_cart_meso_sun","v2_trade_cart_byzantine_med",
                    "v2_trade_cart_ironforge_guild"}:
        from task271_vehicle_cart import build_cart
        return build_cart(identity,output,stage,threads,export_pack)
    style=next(st for st in ("east_asia","desert_oasis","nordic_viking","meso_sun","byzantine_med",
                             "ironforge_guild") if identity.endswith("_"+st))
    key=identity.removeprefix("v2_").removesuffix("_"+style)
    if key not in SPEED or (style=="desert_oasis" and key!="battering_ram"):
        raise ValueError(f"Unexpected vehicle identity: {identity}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    carriage="bombard_cannon" if key=="organ_gun" else key
    donor=ART/("v2_"+carriage+"_west_europe.glb")
    groups,frames,radius=donor_parts(donor,carriage,SPEED[key])
    pivot=next(p for n,p,_ in groups if n=="Mechanism")
    if key=="organ_gun":
        from task274_fourth_carriages import organ_face
        organ_face(groups)
    groups.append(frame(carriage,style=="east_asia",pivot,style=style))
    model=assemble(identity,groups)
    bind={"Hull":(Vector(),None),**{n:(Vector(p),"Hull") for n,p,_ in groups}}
    rig=mount_rig(identity,bind,model)
    travel(rig,carriage,frames)
    path,vat,record=export_pack(identity,model,rig,stage,("idle","walk","run","attack","death"))
    publish(path,vat,output)
    return {**record,"speed":SPEED[key],"purpose":PURPOSE[key],"cycleSeconds":frames/30,
            "wheelRadius":radius,"distancePerTurn":2*pi*radius,"source":donor.name,
            "sourceSha256":sha256(donor.read_bytes()).hexdigest()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids",nargs="+")
    parser.add_argument("--output",type=Path,default=ART)
    parser.add_argument("--scratch",type=Path,default=SCRATCH)
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True,exist_ok=True)
    args.scratch.mkdir(parents=True,exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(dir=args.scratch,prefix=identity+"-") as temp:
            record=build(identity,args.output,Path(temp),args.threads)
        (args.scratch/(identity+".json")).write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
        print(identity,record["sha256"],record["triangles"],flush=True)

"""Build either national foot roster with an anatomical uniform and archived role equipment."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
sys.dont_write_bytecode=True

import bpy
import numpy as np
from mathutils import Matrix,Vector
from finish import attach_geometry_ao,bake_scene_geometry,pack_png_textures,verify_glb
from single_mesh import Glb,combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_line import finish_skin
from task271_foot_clothes import build as dress
from task271_foot_fit import FITTED_ROLES,fit_deep_poses
from task271_foot_mesh import assemble,joint_names,read_issued
from task271_foot_source import archived,copy_actions,copy_walk_legs
from villagers.aegis_infantry import use_team_material
from villagers.body import select
from vat_bake import run as bake


def bind_fit(glb,rig):
    skin=glb.document["skins"][0];names=joint_names(glb.document)
    acc=glb.source_accessors[skin["inverseBindMatrices"]]
    matrices=np.frombuffer(glb.view(acc["bufferView"]),dtype="<f4",count=16*len(names),offset=acc.get("byteOffset",0)).reshape(-1,4,4)
    def point(name):
        x,y,z=np.linalg.inv(matrices[names.index(name)].T)[:3,3]
        return Vector((x,-z,y))
    pelvis,head=[rig.data.bones[k].head_local for k in ("Pelvis","Head")]
    scale=(point("Head")-point("Pelvis")).length/(head-pelvis).length
    return Matrix.Translation(point("Pelvis")-scale*pelvis)@Matrix.Scale(scale,4)


def build_unit(identity,raw_dir,threads=2,wardrobe=False):
    raw_dir=Path(raw_dir).resolve()
    raw_dir.mkdir(exist_ok=True,parents=True)
    if identity.endswith("_east_asia"):role,culture=identity[3:-len("_east_asia")],"east_asia"
    elif identity.endswith("_desert_oasis"):role,culture=identity[3:-len("_desert_oasis")],"desert_oasis"
    else:raise ValueError(f"Not a TASK-271 national foot unit: {identity}")
    donor_role="heavy_crossbowman" if role=="repeater_crossbowman" else role
    previous=archived("v2_"+donor_role+"_west_europe",raw_dir)
    ref=Glb(previous)
    issued=read_issued(ref,donor_role)
    issued_faces=sum(len(t) for _,t,_ in issued)
    if wardrobe:
        issued=read_issued(ref,donor_role,replace_shield=culture=="desert_oasis",
                           keep_shield_neutral=culture=="east_asia",neutral_banner=culture=="desert_oasis")
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    base=bpy.data.objects["Human base surface"];rig=base.parent
    rig.animation_data_clear()
    rig.data.pose_position="REST"
    fitting=bind_fit(ref,rig)
    import task274_foot_livery as livery
    model=dress(rig,base,role,culture=="east_asia",issued_faces,ref,fitting,livery if wardrobe else None)
    bpy.data.objects.remove(base,do_unlink=True)
    use_team_material(model)
    finish_skin(model,rig)
    for obj in (model,rig):obj.data.transform(fitting)
    ao=raw_dir/"field-ao.png"
    bake_scene_geometry(model,ao,resolution=512,ao_strength=.63)
    attach_geometry_ao(model,ao)
    select(model,rig)
    pack_png_textures(768)
    garment=raw_dir/"uniform.glb"
    bpy.ops.export_scene.gltf(filepath=str(garment),export_format="GLB",use_selection=True,
        export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,export_animations=False)
    raw=raw_dir/(identity+".glb")
    assemble(previous,garment,identity,raw,issued)
    if wardrobe:
        copy_actions(raw,HERE/"authoring/desktop"/(identity+".glb"))
    elif role=="repeater_crossbowman":
        copy_walk_legs(raw,archived("v2_hand_cannoneer_west_europe",raw_dir))
    if wardrobe or (culture=="east_asia" and role in FITTED_ROLES):
        fit_deep_poses(raw,issued)
    print("Assembled uniform and",issued_faces,"issued triangles for",identity,flush=True)
    return raw


def build(identity,output,threads=2,wardrobe=False):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="national-foot-",dir=output) as tmp:
        stage=Path(tmp);raw=build_unit(identity,stage/"source",threads,wardrobe)
        packed=stage/(identity+".glb")
        details=combine(raw,packed)
        if details["doubleSidedTriangles"] or not details["teamTriangles"]:
            raise ValueError(f"Invalid cloth facing or dye: {details}")
        limit_material_atlases(packed)
        _,counts=verify_glb(packed,6000)
        print("Foot assembly",identity,counts,flush=True)
        bake(packed,stage/"vat",30,False)
        publish(packed,stage/"vat",output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("ids",nargs="+");p.add_argument("--threads",type=int,default=2)
    p.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    p.add_argument("--livery",action="store_true",help="Re-tailor the issue dress using the checked-in action tracks")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    for key in args.ids:build(key,args.output,args.threads,args.livery)

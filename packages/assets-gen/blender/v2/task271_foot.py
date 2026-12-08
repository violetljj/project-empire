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


def build_unit(identity,raw_dir,threads=2,wardrobe=False,*,pace=None):
    raw_dir=Path(raw_dir).resolve()
    raw_dir.mkdir(exist_ok=True,parents=True)
    cultures=("east_asia","desert_oasis","nordic_viking","meso_sun","ironforge_guild","byzantine_med")
    culture=next((style for style in cultures if identity.endswith("_"+style)),None)
    if culture is None:
        raise ValueError(f"Unknown national foot unit: {identity}")
    role=identity.removeprefix("v2_").removesuffix("_"+culture)
    guild=identity=="v2_hand_cannoneer_guard_ironforge_guild"
    fourth=culture in {"ironforge_guild","byzantine_med"} and not guild
    third_pair=culture in cultures[2:4]
    if guild:
        donor_role="hand_cannoneer"
    elif third_pair:
        from task274_full_people import Issue, SHIELDED, SPECIAL
        donor_role=SPECIAL.get(role,role)
    else:
        donor_role="heavy_crossbowman" if role=="repeater_crossbowman" else role
    previous=archived("v2_"+donor_role+"_west_europe",raw_dir)
    ref=Glb(previous)
    issued=read_issued(ref,donor_role)
    issued_faces=sum(len(t) for _,t,_ in issued)
    if third_pair:
        issued=read_issued(ref,donor_role,replace_shield=donor_role in SHIELDED,
                           replace_weapon=role in {"frost_berserker","saga_champion"})
    elif fourth:
        from task274_full_people import SHIELDED
        issued=read_issued(ref,donor_role,replace_shield=donor_role in SHIELDED,keep_shield_neutral=True)
    elif wardrobe:
        issued=read_issued(ref,donor_role,replace_shield=culture=="desert_oasis",
                           keep_shield_neutral=culture=="east_asia",neutral_banner=culture=="desert_oasis")
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    base=bpy.data.objects["Human base surface"];rig=base.parent
    rig.animation_data_clear()
    rig.data.pose_position="REST"
    fitting=bind_fit(ref,rig)
    if guild:
        from task274_guild_guard import GuildGuard
        livery=GuildGuard(culture,role,rig,ref,fitting)
    elif fourth:
        from task274_fourth_people import FourthFoot
        livery=FourthFoot(culture,role,rig,ref,fitting)
    elif third_pair:
        livery=Issue(culture,role,rig,ref,fitting)
    elif wardrobe:
        import task274_foot_livery as livery
    else:
        livery=None
    model=dress(rig,base,donor_role if third_pair or guild else role,culture=="east_asia",issued_faces,ref,fitting,livery)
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
    if (third_pair or guild or fourth) and pace is not None:
        from task274_pilot_warriors import pose_asset
        pose_asset(raw,pace,raw_dir)
    elif wardrobe:
        copy_actions(raw,HERE/"authoring/desktop"/(identity+".glb"))
    elif role=="repeater_crossbowman":
        copy_walk_legs(raw,archived("v2_hand_cannoneer_west_europe",raw_dir))
    if third_pair or guild or fourth or wardrobe or (culture=="east_asia" and role in FITTED_ROLES):
        fit_deep_poses(raw,issued)
    print("Assembled uniform and",issued_faces,"issued triangles for",identity,flush=True)
    return raw


def build(identity,output,threads=2,wardrobe=False,*,pace=None):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="national-foot-",dir=output) as tmp:
        stage=Path(tmp);raw=build_unit(identity,stage/"source",threads,wardrobe,pace=pace)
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
    p.add_argument("--pace",type=float,help="Movement reference in tiles per second")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    for key in args.ids:build(key,args.output,args.threads,args.livery,pace=args.pace)

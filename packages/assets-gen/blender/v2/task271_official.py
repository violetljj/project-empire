"""Build + bake the Xuanyao ward official, a civilian with a winged cap and tax register."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
sys.dont_write_bytecode = True

import bpy
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_b4 import finish_kit
from task269_b4_motion import resample
from task269_line import COMMON, finish_skin
from task269_sources import motion_source
from task271_official_clothes import PIGMENTS, belt, court_trim, leggings, robe, sleeve
from task271_official_gear import gauze_hat, hip_gear, printed_leaf, register, streamers
import task271_official_hem as skirt
from task271_official_motion import INTERVALS, carry_register, compatibility_run, patrol
from unit_mesh import UnitMesh
from vat_bake import run as bake_vat
from villagers.aegis_infantry import use_team_material, wardrobe
from villagers.aegis_infantry_gear import palm
from villagers.body import body_subset, head_proportions, merge, select, shell, soften_skin, transfer_weights
from villagers.build import fit_rig, verify
from villagers.mounted_workwear import reduce
from villagers.motion import _read_clips, retarget_villager
from villagers.textiles import SWATCH, assign_atlas, make_atlas

IDENTITY = "v2_ward_official_east_asia"
DEFAULT = HERE/"authoring/desktop"


def face_and_hands(base):
    bones=base.parent.data.bones
    tags=[]
    for face in base.data.polygons:
        x,y,z=face.center
        side="L" if x>0 else "R"
        elbow,wrist=(bones[f"{joint}.{side}"].head_local for joint in ("Fore","Hand"))
        arm=wrist-elbow
        hand=abs(x)>.27 and z>.72 and (face.center-elbow).dot(arm)>.62*arm.length_squared
        head=1.502<z<1.740 and abs(x)<.145
        tags.append(None if hand or head else "covered")
    skin=body_subset(base,tags,skin=True)
    soften_skin(skin)
    return skin


def outfit(base, rig):
    rig.data.pose_position="REST"
    for vertex in base.data.vertices:
        vertex.co=head_proportions(vertex.co)
    base.data.update()
    skin=face_and_hands(base)
    footwear=wardrobe("aegis-villager-workwear.blend",("06 Boots",),rig)["06 Boots"]
    # Lasted leather feet use the anatomical sole; all visible clothes, headwear,
    # heraldry and equipment above the shins are freshly cut for this national role.
    for shoe in footwear:
        reduce(shoe,215)
    with patch.dict(SWATCH,PIGMENTS):
        cloth=make_atlas("Pleated Xuanyao court silks",(
            "cinnabar","cinnabar_edge","ochre_silk","cloud","legcloth"))
        dye,cells=make_atlas("Rank silk",["team"],team=True)
        coat=robe(rig,cloth,dye)
        pieces=[coat,*[sleeve(rig,s,cloth,coat,dye) for s in ("L","R")],
                *[leggings(rig,s,cloth) for s in ("L","R")]]
        kit=UnitMesh("Xuanyao gauze, lacquer, paper and woven gilt")
        dyed=UnitMesh("Player-dyed rank squares")
        court_trim(kit,coat,dyed)
        belt(kit)
        gauze_hat(kit)
        pieces.append(printed_leaf(register(kit),rig))
        hip_gear(kit)
        gear=finish_kit(kit,rig)
        team=finish_kit(dyed,rig)
        team.data.materials[0]=dye
        lower=[coat]
        for rows in streamers(coat):
            faces=[(3*r+c,3*r+c+1,3*r+c+4,3*r+c+3)
                   for r in range(5) for c in (0,1)]
            ribbon=shell("Paired waist pendants in court dye",rows,[f[::-1] for f in faces])
            ribbon.data.materials.append(dye)
            transfer_weights(coat,ribbon)
            # The points were laid from the waist down, so the face normal points outward.
            assign_atlas(ribbon,["team"]*len(faces),None,"skirt",cells,rows)
            ribbon.parent=rig
            pieces.append(ribbon)
            lower.append(ribbon)
        skirt.attach(rig,lower)
    for obj in [*pieces,*footwear,gear,team,skin]:
        obj.data.calc_loop_triangles()
    fitted=sum(len(o.data.loop_triangles) for o in [*pieces,*footwear,gear,team])
    print("Court budget:",fitted,"cut +",len(skin.data.loop_triangles),"skin",flush=True)
    reduce(skin, min(5850-fitted,len(skin.data.loop_triangles)))
    rig["right_grip_point"]=tuple(palm("R"))
    rig["left_grip_point"]=tuple(palm("L"))
    bpy.data.objects.remove(base,do_unlink=True)
    model=merge([*pieces,*footwear,gear,team,skin])
    use_team_material(model)
    return model


def build_unit(raw_dir,threads=2):
    raw_dir=Path(raw_dir)
    raw_dir.mkdir(exist_ok=True,parents=True)
    # This new unit has no legacy authored motion. Reuse the released civil
    # standing/death cadence, not another nation's costume or weapon.
    donor=motion_source("v2_monk_west_europe",raw_dir)
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    base=bpy.data.objects["Human base surface"]
    rig=base.parent
    rig.animation_data_clear()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    motions,hips=_read_clips(donor,scene,names=COMMON,feet_only=True)
    motions["walk"]=resample(motions["walk"],INTERVALS)
    motions["walk"][-1]=(INTERVALS+1,motions["walk"][0][1],motions["walk"][0][2])
    motions["attack"]=resample(motions["idle"],39)
    scene.frame_set(1)
    model=outfit(base,rig)
    model.name=IDENTITY
    finish_skin(model,rig)
    fit_rig(model,rig)
    bake_scene_geometry(model,raw_dir/"court-ao.png",resolution=512,ao_strength=.64)
    attach_geometry_ao(model,raw_dir/"court-ao.png")
    rig.data.pose_position="POSE"
    retarget_villager(rig,model,donor,clips=(motions,hips),names=COMMON,feet_only=True)
    patrol(rig,model)
    carry_register(rig)
    skirt.walk(rig)
    compatibility_run(rig)
    select(model,rig)
    pack_png_textures(768)
    raw=raw_dir/(IDENTITY+".glb")
    bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",use_selection=True,
        export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,
        export_force_sampling=True,export_animation_mode="ACTIONS",export_anim_slide_to_zero=True)
    verify(raw,IDENTITY,COMMON,"CivilRankPanel")
    return raw


def build(output_dir=DEFAULT, threads=2):
    output_dir=Path(output_dir).resolve()
    output_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output_dir,prefix="official-stage-") as scratch:
        stage=Path(scratch)
        raw=build_unit(stage/"source",threads)
        packed=stage/(IDENTITY+".glb")
        details=combine(raw,packed)
        if details["doubleSidedTriangles"] or not details["teamTriangles"]:
            raise ValueError(f"Invalid civil-rank mask or thin faces: {details}")
        sizes=limit_material_atlases(packed)
        _,counts=verify_glb(packed,6000)
        print("Court assembly:",counts,sizes,flush=True)
        bake_vat(packed,stage/"vat",30,False)
        publish(packed,stage/"vat",output_dir)
    return output_dir/(IDENTITY+".glb")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=DEFAULT)
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.output,args.threads)

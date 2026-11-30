"""Compare exported unit revisions at the same world scale and fixed animation poses."""

from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
from gen_portraits import draw_text, load_fonts, to_imbuf
from glb_source import BlenderSource, annotate_glb
from inspect_asset import GAME_DIRECTION, pbr_studio, team_paint
from units_review import composite

SAMPLES=(("idle",.16,False),("run",.13,True),("run",.43,True),
         ("run",.72,True),("attack",.49,False),("death",.98,True))
TILE=158
HIGH=135
PIXELS_PER_TILE=70
TARGETS=(
    ("v2_villager_west_europe","Aegis villager"),
    ("v2_shield_swordsman_west_europe","Aegis sword & shield"),
    ("v2_knight_west_europe","Aegis knight"),
    ("v2_steppe_mangudai_steppe_nomad","Steppe mounted archer"),
)


def bind_landmarks(source):
    names=("Head","Chest","Arm.L","Arm.R","Fore.L","Fore.R","Thigh.L","Thigh.R","Shin.L","Shin.R",
           "Withers","HorseHead","Front.L","Front.R","Hind.L","Hind.R")
    rig=next(obj for obj in source.scene.objects if obj.type=="ARMATURE")
    return {name:[round(component,5) for component in rig.matrix_world @ rig.data.bones[name].head_local]
            for name in names if name in rig.data.bones}


def sample_sheet(glb, work, threads):
    marked=work/"marked.glb"
    count,lengths,_,_=annotate_glb(glb,marked)
    source=BlenderSource(marked,count,30)
    landmarks=bind_landmarks(source)
    stage=bpy.data.scenes.new("Action inspection stage")
    paint=team_paint("Inspected royal blue", "#2b6cb0")
    records=[]
    for i,(clip,fraction,side) in enumerate(SAMPLES):
        source.select_clip(clip)
        seconds=lengths[clip]*fraction
        positions,_=source.sample(seconds)
        deps=bpy.context.evaluated_depsgraph_get()
        direction=Vector((1,0,.04)) if side else GAME_DIRECTION
        axes=(-direction).to_track_quat("-Z","Y").to_matrix().transposed()
        placement=Matrix.Translation(((i+.5)*TILE,HIGH*.26,0)) @ Matrix.Scale(PIXELS_PER_TILE,4) @ axes.to_4x4()
        for part in source.parts:
            evaluated=part.object.evaluated_get(deps)
            mesh=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=deps)
            copy=bpy.data.objects.new(part.object.name,mesh)
            stage.collection.objects.link(copy)
            copy.matrix_world=placement @ evaluated.matrix_world
            for slot in copy.material_slots:
                if slot.material and slot.material.name.split(".")[0]=="MAT_TEAM_COLOR":
                    slot.link="OBJECT"
                    slot.material=paint
        records.append({"clip":clip,"fraction":fraction,"seconds":round(seconds,5),
                        "lowestPointMeters":round(float(positions[:,1].min()),5)})
    bpy.context.window.scene=stage
    pbr_studio(stage)
    width=len(SAMPLES)*TILE
    camera=bpy.data.objects.new("Same-scale camera",bpy.data.cameras.new("Same-scale camera"))
    stage.collection.objects.link(camera)
    camera.location=(width/2,HIGH/2,400)
    camera.data.type="ORTHO"
    camera.data.ortho_scale=width
    camera.data.clip_end=1000
    stage.camera=camera
    stage.render.engine="CYCLES"
    stage.cycles.samples=6
    stage.cycles.use_denoising=True
    stage.cycles.max_bounces=3
    stage.render.threads_mode="FIXED"
    stage.render.threads=threads
    stage.render.resolution_x,stage.render.resolution_y=width,HIGH
    stage.render.resolution_percentage=100
    stage.render.film_transparent=True
    stage.render.image_settings.file_format="PNG"
    stage.render.image_settings.color_mode="RGBA"
    stage.render.filepath=str(work/"action_strip.png")
    bpy.ops.render.render(write_still=True,scene=stage.name)
    buffer=imbuf.load(stage.render.filepath)
    try:
        with buffer.with_buffer() as view:
            strip=np.asarray(view)[::-1].copy()
    finally:
        buffer.free()
    if not np.all([part[...,3].any() for part in np.split(strip,len(SAMPLES),axis=1)]):
        raise ValueError(f"Missing a rendered pose of {glb.stem}")
    return strip,records,landmarks


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--before",type=Path,required=True)
    parser.add_argument("--after",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--threads",type=int,default=2)
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    args=parser.parse_args(argv)
    args.output.mkdir(parents=True,exist_ok=True)
    label=190
    width=label+len(SAMPLES)*TILE+20
    height=106+len(TARGETS)*2*HIGH+22
    board=np.full((height,width,4),255,np.uint8)
    board[...,:3]=(231,225,206)
    board[:70,:,:3]=(36,45,44)
    fonts=load_fonts()
    labels=[(fonts[1],23,20,30,(241,229,199),"Blackwood character motion / fixed camera and scale"),
            (fonts[1],13,20,55,(220,205,180),"Captured from the exported animation clips")]
    for i,(clip,fraction,_) in enumerate(SAMPLES):
        labels.append((fonts[2],13,label+i*TILE+12,92,(70,73,68),f"{clip} {fraction:.0%}"))
    inspection=[]
    with TemporaryDirectory(prefix="blackwood-poses-") as tmp:
        for row,(identity,title) in enumerate(TARGETS):
            for offset,(folder,round_name) in enumerate(((args.before,"Initial"),(args.after,"Refined"))):
                strip, poses, landmarks=sample_sheet((folder/f"{identity}.glb").resolve(),Path(tmp),args.threads)
                y=106+(row*2+offset)*HIGH
                board[y:y+HIGH,:,:3]=(244,237,220) if offset else (233,225,202)
                board[y+int(HIGH*.74),label:-20,:3]=(199,187,159)
                composite(board,strip,label,y)
                labels.extend(((fonts[1],15,20,y+41,(48,53,49),title),
                               (fonts[1],13,20,y+60,(89,88,77),round_name)))
                inspection.append({"asset":identity,"version":round_name,"poses":poses,"bindLandmarksMeters":landmarks})
                print("MOTION REVIEW",identity,round_name,flush=True)
    buf=to_imbuf(board)
    for item in labels:
        draw_text(buf,*item)
    imbuf.write(buf,filepath=str(args.output/"unit-motion.png"))
    buf.free()
    (args.output/"unit-motion.json").write_text(json.dumps(inspection,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()

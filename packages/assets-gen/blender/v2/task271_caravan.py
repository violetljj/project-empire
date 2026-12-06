"""Build and publish the oasis economic trade cart: one real pack dromedary."""
import argparse
from hashlib import sha256
import json
from math import cos, pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

import bpy
import animal_camel as camel
from finish import verify_glb
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_b7 import export, merge_rig
from task269_b8_camel import camel_body, write_anim
from task271_caravan_gear import packing
from unit_motion import Pose
from units_motion import ground_collapse
from vat_bake import run as bake_vat
from villagers.textiles import make_atlas

ID = "v2_trade_cart_desert_oasis"
SPEED = 2.00
FPS = 30
PACE_FRAMES = 16
CLIPS = {"idle":66, "walk":PACE_FRAMES, "gather":57, "build":43, "attack":32, "death":49}


def contact(legs,heights,phase,walking,fold):
    targets={}
    for name,(_,hip,_,_,_,ankle,az) in legs.items():
        t=(phase-(0 if name.endswith("L") else .5))%1
        swing=max(0,(t-.375)/.625)
        # Opposite sides are half a cycle apart. A loaded pad travels backwards
        # at simulation speed, and the unweighted pair retraces smoothly.
        offset=SPEED*(PACE_FRAMES/FPS)*(t-.1875-swing+sin(tau*swing)/tau)
        y=hip+.25*(ankle-hip)+offset if walking else ankle
        if fold:
            y+=fold*(.072 if name.startswith("Fore") else -.09)
        up=.100*sin(pi*swing)**2 if walking else 0
        targets[name]=(y,az-heights[name]+up,0)
    return targets


def animate(rig,legs,heights):
    rig.animation_data_create()
    p=Pose(rig)
    bones={bone.name:bone for bone in p.bones}
    bones["Torso"]=p.bones["Withers"]
    for clip,last in CLIPS.items():
        p.begin(clip)
        for frame in range(last+1):
            t=frame/last
            a=t*tau
            walk=clip=="walk"
            fold=min(1,t/.83) if clip=="death" else 0
            fold=fold*fold*(3-2*fold)
            wave=sin(a)
            settle=sin(pi*t)**2
            weight=-.057+.012*cos(2*a) if walk else -.017+.004*wave
            if fold:
                weight-=.325*fold
            camel._fit_soles(bones,legs,contact(legs,heights,t,walk,fold),weight)
            reach=35*settle if clip=="gather" else 0
            flinch=sin(pi*min(t*2.6,1))**2 if clip=="attack" else 0
            adjustment=settle if clip=="build" else 0
            p.turn("CamelNeck",frame,reach-12*flinch+17*fold+(3.6 if walk else 1.2)*sin(2*a),
                   0,6*adjustment)
            p.turn("NeckMid",frame,.62*reach-5*flinch+14*fold-1.4*sin(2*a))
            p.turn("NeckUpper",frame,-.22*reach+5*flinch-8*fold)
            p.turn("CamelHead",frame,-.46*reach-4*fold+1.4*wave,0,3.1*wave+4*adjustment)
            p.turn("Jaw",frame,(5.5 if clip=="gather" else 1.2)*(.5-.5*cos(4*a)))
            p.turn("EarL",frame,0,0,7*max(0,sin(a+.45))**4+11*flinch)
            p.turn("EarR",frame,0,0,-7*max(0,sin(a-.83))**4-8*flinch)
            p.turn("Tail",frame,0,8*wave+22*fold,2*sin(2*a))
            # Hangs pivot from the upper inner edge of each bale, on its own rail.
            for sign,joint in ((-1,"PannierL"),(1,"PannierR")):
                sway=(2.3 if walk else .45)*sin(a+.18*sign)
                pitch=(2.1 if walk else .6)*sin(2*a-.75*sign)
                p.turn(joint,frame,pitch+sign*2.8*adjustment,sign*sway,0)
            p.turn("MerchantSign",frame,-2+2.0*sin(2*a-.4),4.5*sin(a-.65),2.0*sin(a+.21))
            write_anim(p,frame)
        p.ease()
        if clip=="death":
            ground_collapse(p,last)
            p.ease()
    p.clear()
    bpy.context.scene.frame_set(0)


def build(output_dir,*,threads=2):
    output_dir=Path(output_dir).resolve()
    output_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output_dir,prefix=".oasis-stage-") as tmp:
        stage=Path(tmp)
        bind,legs,heights,_=camel_body(stage)
        body=bpy.data.objects["Dromedary · source hide"]
        for obj in list(bpy.context.scene.objects):
            if obj!=body:
                bpy.data.objects.remove(obj,do_unlink=True)
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        scene=bpy.context.scene
        scene.render.fps=FPS
        scene.render.threads_mode,scene.render.threads="FIXED",threads
        dye,_=make_atlas("Woven caravan dye",("team",))
        gear=packing(body,bind,dye,stage)
        model,rig=merge_rig(ID,[body,*gear],bind,dye,stage,{})
        animate(rig,legs,heights)
        raw=stage/"source.glb"
        export(model,rig,raw)
        packed=stage/(ID+".glb")
        report=combine(raw,packed)
        sizes=limit_material_atlases(packed)
        doc,counts=verify_glb(packed,6000)
        primitive,=doc["meshes"][0]["primitives"]
        if (not report["teamTriangles"] or counts["uvSets"]!=2
                or primitive["extras"]["empireTeamColorAttribute"]!="COLOR_0.r"
                or {a["name"] for a in doc["animations"]}!=set(CLIPS)):
            raise ValueError("Oasis caravan: incomplete team, UV or economic action contract")
        vat=stage/"vat"
        bake_vat(packed,vat,FPS,False)
        publish(packed,vat,output_dir)
        print(json.dumps({**counts,"sha256":sha256(packed.read_bytes()).hexdigest(),
                          "teamTriangles":report["teamTriangles"],"materialMaps":sizes}),flush=True)
    return output_dir/(ID+".glb")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True,help="Published model and vat/ directory")
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.root,threads=args.threads)

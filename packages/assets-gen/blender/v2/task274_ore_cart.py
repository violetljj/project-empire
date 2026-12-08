"""Horse-drawn timber flanged mine wagon, for the Ironforge street pilot."""
import argparse
from math import cos, pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
sys.dont_write_bytecode=True

from build_slice_vessels import surface_coordinates
from finish import verify_glb
from mesh import beam, box, mesh, plain
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_b7 import export, merge_rig
from task269_scout import seat_hock_weights
from unit_mounted_motion import hoof_binds, mounted_idle, plant
from unit_motion import Pose
from vat_bake import run as bake
from villagers.mounted_workwear import load_horse
from villagers.textiles import make_atlas

IDENTITY="v2_horse_ore_cart_ironforge_guild"
SPEED=2.0
RIM=SPEED*18/30/tau
GAUGE=.222


def rigid(obj,joint):
    obj.vertex_groups.new(name=joint).add(list(range(len(obj.data.vertices))),1.,"REPLACE")
    return obj


def bodywork(bind,dye):
    wood=plain("Fired oak cut along grain",(.282,.182,.107),.81)
    edge=plain("Worn endgrain of the flanges",(.25,.136,.073),.73)
    ore=plain("Sedimentary crushed ironstone",(.256,.204,.160),.91)
    plank=plain("Brick-washed ore tub",(.29,.097,.055),.79)
    parts=[]
    pivot=(0,1.02,RIM)
    bind["Cart"]=(Vector(pivot),"Root")
    def b(name,center,size,surface):
        x,y,z=center
        parts.append(rigid(box(name,(x,y,z+.123),size,surface,bevel=0),"Cart"))
    b("Underframe of timber ore bed",(0,1.03,.275),(.399,.709,.110),wood)
    b("Wide tray of rough ore",(0,1.07,.341),(.499,.68,.077),ore)
    for side in (-1,1):
        b("Deep plank side of mine tub",(side*.248,1.064,.387),(.055,.677,.286),plank)
        b("Pale wood capping and nailed boards",(side*.261,1.064,.533),(.075,.714,.066),wood)
        b("Dye panel on wagon flank",(side*.283,1.06,.394),(.023,.272,.131),dye)
        for i in range(3):
            b("Oak upright",(side*.272,.810+i*.249,.376),(.072,.065,.259),wood)
        parts.append(rigid(beam("Two sprung timber tow shafts",(side*.187,.873,.414),
              (side*.211,-.082,.529),.055,.062,wood,bevel=.008),"Cart"))
    for i,y in enumerate((.764,1.37)):
        b("High ore tub end",(0,y,.407),(.488,.058,.297),plank)
        for side in (-1,1):
            x=side*GAUGE
            joint=f"Axle{i}.{side}"
            bind[joint]=(Vector((x,y,RIM)),"Cart")
            # One solid flanged ring: four cross sections instead of twelve
            # intersecting bevel boxes. The rim radius matches the wheel clock.
            # A circular rolling fit even between baked frames: with 36 rim
            # segments, the largest change in rolling height is below .001 tile.
            n=36
            rings=((-1,RIM*.70),(-1,RIM),(1,RIM),(1,RIM*.70))
            vertices=[(x+sign*.028,y+r*cos(tau*j/n),RIM+r*sin(tau*j/n))
                      for sign,r in rings for j in range(n)]
            faces=[(row*n+j,row*n+(j+1)%n,((row+1)%4)*n+(j+1)%n,((row+1)%4)*n+j)
                   for row in range(4) for j in range(n)]
            parts.append(rigid(mesh("Thick solid wooden flange",vertices,faces,edge),joint))
            for j in range(4):
                a=tau*j/4
                spoke=(x,y+RIM*.8*cos(a),RIM+RIM*.8*sin(a))
                parts.append(rigid(beam("Oak wheel spoke",(x,y,RIM),spoke,.039,.041,wood,bevel=0),joint))
            parts.append(rigid(box("Wood axle boss",(x,y,RIM),(.106,.094,.092),wood,bevel=0),joint))
    leather=plain("Brown oiled breastcollar",(.104,.064,.047),.78)
    b("Leather breastcollar into the shafts",(0,-.073,.422),(.43,.050,.059),leather)
    for i in range(7):
        x,y,z=(i%3-1)*.139,.864+i*.077,.586+.017*(i%3)
        vertices=[]
        for taper,h in ((.71,-.035),(1.,.011),(.42,.063+.008*(i%3))):
            for j in range(5):
                a=tau*j/5+.61*i
                r=taper*(.058+.013*cos(3*a+i))
                vertices.append((x+r*cos(a),y+1.13*r*sin(a),z+h+(j%2)*.009))
        faces=[tuple(range(4,-1,-1)),tuple(range(10,15))]
        faces.extend((r+j,r+(j+1)%5,r+5+(j+1)%5,r+5+j) for r in (0,5) for j in range(5))
        parts.append(rigid(mesh("Faceted lump of rough ironstone",vertices,faces,ore),"Cart"))
    return parts


def trot(pose):
    binds=hoof_binds(pose)
    intervals=12
    stance=.30
    for frame in range(37):
        t=(frame%intervals)/intervals
        w=tau*t
        pitch=1.22*cos(2*w-.21)
        surge=.005*sin(2*w)
        heave=-.024-.008*cos(2*w)
        pose.move("Withers",frame,y=surge,z=heave)
        pose.turn("Withers",frame,pitch)
        pose.turn("HorseNeck",frame,-.5*pitch)
        pose.turn("HorseHead",frame,3.0*sin(2*w-.5))
        pose.turn("Tail",frame,-2.7-4*cos(w),0,10*sin(w))
        for name in binds:
            lag=.5 if name in ("Hind.L","Front.R") else 0
            phase=(t-lag)%1
            swing=max(0.,(phase-stance)/(1-stance))
            offset=SPEED*intervals/30*(phase-stance/2-swing+sin(tau*swing)/tau)
            lift=sin(pi*swing)**2
            fold=2+29*lift if name.startswith("Front") else -4-29*lift
            plant(pose,name,frame,binds[name],pitch,surge,heave,offset,.057*lift,fold)
        for i in range(2):
            for side in (-1,1):
                pose.turn(f"Axle{i}.{side}",frame,360*frame/18)
    pose.ease()


def build(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",2,30
    horse,bind,_=load_horse(False)
    seat_hock_weights(horse)
    dye,_=make_atlas("Guild wagon cloth",("team",))
    parts=[horse,*bodywork(bind,dye)]
    # Bake local object transforms once before joining. The rig and the
    # board/wheel polygons share the same centered drawbridge coordinate frame.
    points=[obj.matrix_world@v.co for obj in parts for v in obj.data.vertices]
    shift=Vector((0,-(min(p.y for p in points)+max(p.y for p in points))/2,0))
    for obj in parts:
        obj.data.transform(Matrix.Translation(shift)@obj.matrix_world)
        obj.matrix_world=Matrix.Identity(4)
    bind={name:(p+shift,parent) for name,(p,parent) in bind.items()}
    output.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=output,prefix="ore-wagon-") as temp:
        work=Path(temp)
        model,rig=merge_rig(IDENTITY,parts,bind,dye,work,{})
        surface_coordinates(model)
        rig.animation_data_create()
        pose=Pose(rig)
        pose.begin("idle")
        mounted_idle(pose,"trade_cart")
        pose.ease()
        pose.begin("walk")
        trot(pose)
        pose.clear()
        scene.frame_set(0)
        raw=work/"raw.glb"
        export(model,rig,raw)
        packed=work/(IDENTITY+".glb")
        details=combine(raw,packed)
        if not details["teamTriangles"]:
            raise ValueError("Missing cart-side guild dye")
        limit_material_atlases(packed)
        verify_glb(packed,6000)
        bake(packed,work/"vat",30,False)
        publish(packed,work/"vat",output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.output.resolve())

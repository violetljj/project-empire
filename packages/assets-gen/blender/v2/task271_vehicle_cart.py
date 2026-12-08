"""Xuan-Yao ox cart: original animal and stake-wagon, lacquered silk crates and reed hood."""
from hashlib import sha256
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Matrix,Vector
import animal_camel
import animal_ox
from author_land_animals import bind,import_body
from build_slice_vessels import surface_coordinates
from building_fittings import team_cloth
from finish import bake_surface_repeats
from mesh import activate,plain,tube
from sheep_motion import clear_pose,eased
from task264_galleon import DECK,LINEN,OAK,bar,board,spar
from task264_land_cart import lower,rigid
from task264_land_output import publish
from task264_west_cart import SIZE,WHEEL_Z,harness,iron_tyre_floor,prepare_wagon,wheel_rig
from task271_fleet_forms import canopy,ensign

CLIPS={"idle":54,"walk":27,"gather":48,"build":46,"attack":30,"death":48}


def goods(solaris=False):
    red=plain("Lacquered warehouse chest",(.31,.063,.032),.71)
    if solaris:
        from mesh import profile_z
        pottery=plain("Sun-cured clay transport amphora",(.42,.162,.068),.81)
        for x in (-.179,.151):
            for y in (-.058,.242,.53):
                profile_z("Tied clay cargo jar",[(.070,.70),(.098,.76),(.099,.91),(.052,.961),(.051,1.003)],
                          pottery,center=(x,y),sides=9,cap=True)
        board("Jar tying frame",(0,.24,.737),(.66,.73,.061),OAK)
        ensign(.69,.75,1.341,False,x=-.302,l=.27)
        return
    # Front chest of silk bolts and rear stacks under a woven rain hood. Do not
    # reuse the Aegis barrels or the steppe felt-covered household wagon.
    board("Lacquered silk merchant chest",(0,.148,.862),(.70,.43,.323),red)
    board("Dyed brocade chest lid",(0,.148,1.036),(.73,.457,.042),team_cloth())
    for x in (-.265,.265):
        board("Chest binding",(x,.148,1.060),(.038,.465,.010),OAK)
    for i in range(4):
        x=(i-1.5)*.15
        spar("Dyed bolts of silk",(x,.41,.809),(x,.83,.809),.085,.086,
             team_cloth() if i in (0,2) else LINEN,9)
    before=set(bpy.context.scene.objects)
    canopy(.589,.34,.47,.73,1.015,True)
    roof=next(o for o in set(bpy.context.scene.objects)-before if o.name.startswith("Woven shade over aft platform"))
    # The wagon's small canopy does not need the ship-sized panel subdivisions.
    # Leave the sourced ox, tyres, timberwork and their skin weights untouched.
    activate(roof)
    decimate=roof.modifiers.new("Fit the small wagon canopy","DECIMATE")
    decimate.ratio=.53
    decimate.delimit={'MATERIAL'}
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    ensign(.66,.75,1.321,True,x=-.31,l=.27)


def animate(rig,legs,sole_floor,body,sole,tyre):
    rig.animation_data_create()
    bones=rig.pose.bones
    for bone in bones:bone.rotation_mode="XYZ"
    for clip,last in CLIPS.items():
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        for f in range(last+1):
            clear_pose(bones)
            t=f/last
            a=tau*t
            if clip=="walk":
                stride=2*t
                targets={}
                for name,(_,hip,_,_,_,ankle,z) in legs.items():
                    phase=(stride+animal_ox.PHASE[name])%1
                    duty=.41
                    swing=max(0,(phase-duty)/(1-duty))
                    dy=.9*(phase-duty/2-swing+sin(tau*swing)/tau)
                    targets[name]=(hip+.19*(ankle-hip)+dy,z-sole_floor[name]+.069*sin(pi*swing)**2,0)
                animal_camel._fit_soles(bones,legs,targets,-.063+.008*cos(4*a))
                bones["Neck"].rotation_euler.x=.057*sin(4*a)
                bones["Head"].rotation_euler.x=-.031*sin(4*a+.35)
                for name in ("WheelL","WheelR"):
                    bones[name].rotation_euler.x=a
            elif clip=="death":
                lower(bones,legs,eased(min(1,t/.83)))
            else:
                press=sin(pi*t)**2
                rest={n:(s[-2],s[-1]-sole_floor[n],0) for n,s in legs.items()}
                animal_camel._fit_soles(bones,legs,rest,-.018+.004*sin(a))
                bones["Neck"].rotation_euler.x=.021*sin(a)
                if clip=="gather":
                    bones["Neck"].rotation_euler.x+=.23*press
                    bones["Jaw"].rotation_euler.x=-.13*press*(.5+.5*cos(4*a))
                elif clip=="build":
                    bones["Head"].rotation_euler.z=.15*press
                elif clip=="attack":
                    bones["Nape"].rotation_euler.x=-.20*press
            bones["Tail"].rotation_euler.y+=.075*sin(a)
            bones["Cart"].location.z=-tyre(bones["WheelR"].rotation_euler.x)
            if clip=="death":
                bpy.context.view_layer.update()
                evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
                bones["Torso"].location.z-=min(v.co.z for v in evaluated.vertices)
            for bone in bones:
                bone.keyframe_insert("rotation_euler",frame=f,group=bone.name)
                if bone.name in ("Torso","Cart"):
                    bone.keyframe_insert("location",frame=f,group=bone.name)
    rig.animation_data.action=None
    clear_pose(bones)
    bpy.context.scene.frame_set(0)


def build_cart(identity,output,stage,threads,packer):
    source=Path(__file__).resolve().parent/"authoring/sources/ox/raw.glb"
    body=import_body(source,animal_ox)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    rig,legs,sole,floor=bind(body,identity,animal_ox)
    yoke=rig.data.bones["Neck"].head_local.y+.055
    z=animal_ox.SHOULDER_HEIGHT-.010
    wagon,transform=prepare_wagon(max(v.co.y for v in body.data.vertices),yoke,z)
    wheel_rig(rig,transform)
    before=set(scene.objects)
    if identity.endswith(("_byzantine_med","_ironforge_guild")):
        from task274_fourth_carriages import trade_goods
        trade_goods(identity.endswith("_byzantine_med"))
    else:
        goods(identity.endswith("_meso_sun"))
    freight=sorted((o for o in set(scene.objects)-before if o.type=="MESH"),key=lambda o:o.name)
    for obj in freight:
        obj.data.transform(transform)
        rigid(obj,"Cart",list(range(len(obj.data.vertices))))
    before=set(scene.objects);harness(yoke,z)
    straps=sorted((o for o in set(scene.objects)-before if o.type=="MESH"),key=lambda o:o.name)
    for obj in straps:rigid(obj,"Torso",list(range(len(obj.data.vertices))))
    animate(rig,legs,floor,body,sole,iron_tyre_floor(wagon,rig))
    activate(wagon,*freight,*straps,body)
    bpy.ops.object.join()
    y=[v.co.y for v in body.data.vertices]
    shift=Matrix.Translation((0,-(min(y)+max(y))/2,0))
    body.data.transform(shift)
    rig.data.transform(shift)
    mod=body.modifiers.new("Stable wagon triangles","TRIANGULATE")
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for m in body.data.materials:m.use_backface_culling=True
    bake_surface_repeats(body)
    surface_coordinates(body)
    path,vat,record=packer(identity,body,rig,stage,CLIPS)
    publish(path,vat,output)
    return {**record,"speed":2.,"cycleSeconds":.9,"gaitCycles":2,"advance":1.8,
            "wheelRadius":SIZE*WHEEL_Z,"distancePerTurn":tau*SIZE*WHEEL_Z,
            "purpose":"National freight loaded on the original ox-drawn, wooden stake wagon.",
            "source":"authoring/sources/ox/raw.glb + TASK-250 v2_cart","sourceSha256":sha256(source.read_bytes()).hexdigest()}

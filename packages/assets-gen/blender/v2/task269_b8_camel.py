"""True source dromedary, independent four-pad lateral pace and fit behind its hump."""
from math import cos, pi, sin, tau

import bpy
from mathutils import Matrix, Vector

import animal_camel as camel
import author_land_animals as animals
import task269_b7 as cavalry
import task269_b7_gear as gear
import task269_mangudai as steppe
from animal_scale import TARGET_LENGTH_TILES
from finish import verify_glb
from task269_skirmisher_livery import chevrons
from unit_mesh import UnitMesh
from unit_motion import Pose
from units_motion import ground_collapse
from villagers import mounted_workwear as mount
from villagers.body import transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.mounted_workwear_tack import palm, solid_parts, strap
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree


PACE_FRAMES=16


def camel_body(scratch):
    body=animals.import_body(mount.AUTHORING/"sources/camel/raw.glb",camel)
    mount.reduce(body,2850)
    old,legs,_,heights=animals.bind(body,"camel",camel)
    # Retain every animal skin weight; distinguish camel skull from human Head.
    aliases={"Torso":"Withers","Head":"CamelHead","Neck":"CamelNeck"}
    rename=lambda name:aliases.get(name,name)
    bind={"Root":(Vector(),None)}
    for bone in old.data.bones:
        bind[rename(bone.name)]=(bone.head_local.copy(),rename(bone.parent.name) if bone.parent else "Root")
    # Use exactly the civilian dromedary's nose-to-tail-root world units.
    # The rider stays human-sized; scale only the source animal and its pivots.
    nose=min(v.co.y for v in body.data.vertices)
    factor=TARGET_LENGTH_TILES["v2_camel"]/(bind["Tail"][0].y-nose)
    body.data.transform(Matrix.Scale(factor,4))
    bind={name:(p*factor,parent) for name,(p,parent) in bind.items()}
    legs={name:tuple(v*factor for v in limb) for name,limb in legs.items()}
    heights={name:h*factor for name,h in heights.items()}
    for original,name in aliases.items():body.vertex_groups[original].name=name
    body.modifiers.clear()
    body.parent=None
    body.name="Dromedary · source hide"
    cache=scratch/"bound-camel.blend"
    bpy.data.libraries.write(str(cache),{body},fake_user=True)
    return bind,legs,heights,cache


def flank_felts(body,tree,dyed,undyed):
    """Two woven skirts hang from the saddle, leaving the single hump exposed."""
    result=[]
    for side in (-1,1):
        normal=Vector((side,0,0))
        rows=[]
        for i in range(10):
            t=i/9
            y=-.13+.55*t
            upper=.83+.042*sin(pi*t)
            lower=.53+.074*(2*t-1)**2
            row=[]
            for j in range(6):
                z=upper+(lower-upper)*j/5
                origin=Vector((side*.36,y,z))
                hit=tree.ray_cast(origin,-normal,.72)[0]
                # Below the belly's turn, cloth falls under its own weight
                # rather than drawing tightly under the animal like body paint.
                if hit is None:
                    if not row:
                        raise ValueError(f"Camel saddle felt has no attachment at {(side,y,z)}")
                    x=side*row[-1].x
                else:
                    x=max(side*hit.x+.016,side*row[-1].x-.012 if row else 0.)
                row.append(Vector((side*x,y,z)))
            rows.append(row)
        felt=panel_mesh("Caravan saddle felt · swept flank",rows)
        felt.data.materials.append(dyed)
        for face in felt.data.polygons:
            if face.normal.dot(normal)<0: face.flip()
        felt.data.update()
        transfer_weights(body,felt)
        fitted=surface_tree(felt)
        def stitch(x,z):
            y=.045+side*x*.053
            origin=Vector((side*.39,y,.686+z*.043))
            spot=fitted.ray_cast(origin,-normal,.46)[0]
            return spot+.0025*normal
        tamga=chevrons("Caravan felt · paired ivory chevrons",stitch,undyed,cloth=felt)
        result.extend((felt,tamga))
    return result


def saddle_tack(body,bind,frames,seat,dyed):
    tree=surface_tree(body)
    rows=[]
    for i in range(8):
        y=seat.y-.130+.274*i/7
        row=[]
        for j in range(13):
            rad=(j-6)*.27
            axis=Vector((sin(rad),0,cos(rad)))
            center=Vector((0,y,bind["Withers"][0].z-.012))
            hit=tree.ray_cast(center+.65*axis,-axis,.91)[0]
            if hit is None:raise ValueError("Dromedary half-blanket lies off source barrel")
            row.append(hit+.012*axis)
        rows.append(row)
    rug=panel_mesh("Dromedary caravan · striped saddle felt",rows)
    rug.data.materials.append(dyed)
    edge,_=make_atlas("Natural-streak felt",("felt",))
    rug.data.materials.append(edge)
    for f in rug.data.polygons:
        normal=f.center-Vector((0,f.center.y,bind["Withers"][0].z-.012))
        if f.normal.dot(normal)<0:f.flip()
        if abs(f.center.y-seat.y-.08)<.013: f.material_index=1
    rug.data.update()
    transfer_weights(body,rug)
    kit=UnitMesh("High hump saddle and cheek bands")
    seatbrush=kit.brush("Withers")
    for y,h in ((seat.y-.054,.023),(seat.y+.068,.043)):
        seatbrush.loft([(0,y,seat.z-.072,.10,.030),(0,y,seat.z+.001,.092,.026),
                        (0,y+.002,seat.z+h,.069,.018)],"hide",8)
    seatbrush.loft([(0,seat.y,seat.z-.036,.103,.094),
                    (0,seat.y,seat.z+.003,.087,.087)],"belt",10)
    cowhead=kit.brush("CamelHead")
    muzzle=bind["Jaw"][0]+Vector((0,-.025,-.005))
    # Fit the noseband to the actual muzzle cross section and not to the
    # forward-facing horse's poll positions.
    loops=[]
    for dy in (-.007,.007):
        band=[]
        for i in range(12):
            angle=tau*i/12
            ray=Vector((cos(angle),0,sin(angle)))
            p=muzzle+Vector((0,dy,0))
            hit=tree.ray_cast(p+.16*ray,-ray,.36)[0]
            if hit is None:raise ValueError("Muzzle band misses dromedary")
            band.append(hit+.003*ray)
        loops.append(band)
    cowhead.sections(loops,"belt",(False,False))
    leather,_=make_atlas("Camel soft bridle",("belt",))
    parts=[rug,*flank_felts(body,tree,dyed,edge)]
    for i,s in ((0,1),(6,-1)):
        bit=loops[0][i]
        ear=bind["EarR" if s==1 else "EarL"][0]
        cowhead.rod(bit,ear,.0055,.007,"hide",5)
        grip=palm(frames,"L")+Vector((s*.003,0,0))
        parts.append(strap("Camel woven rein",(bit,bit.lerp(grip,.46)+Vector((s*.018,0,-.045)),grip),
               (.010,.008,.010),({"CamelHead":1},{"CamelHead":.53,"Hand.L":.47},{"Hand.L":1}),leather))
    return parts,kit


def write_anim(pose,frame):
    for bone in pose.bones:
        if bone.name=="Root" or bone.name.startswith(("Finger","Thumb","Foot.","Thigh.","Shin.")):continue
        bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=bone.name)
    pose.bones["Withers"].keyframe_insert(data_path="location",frame=frame,group="Withers")


def camel_animations(rig,legs,heights,speed):
    rig.animation_data_create()
    p=Pose(rig)
    # The reviewed source's four individual ankle stations and ten neck/ear
    # joints are retained. Expose its names to the original leg reach solver.
    bones={b.name:b for b in p.bones}
    bones.update(Torso=p.bones["Withers"],Neck=p.bones["CamelNeck"],Head=p.bones["CamelHead"])
    def feet(phase,walking):
        targets={}
        for name,(_,hip,_,_,_,ankle,az) in legs.items():
            t=(phase-(0 if name.endswith("L") else .5))%1
            swing=max(0,(t-.375)/.625)
            # Constant return velocity while loaded. The smooth retrace folds
            # the fore and hind limbs on one side together, not diagonally.
            offset=speed*(PACE_FRAMES/30)*(t-.1875-swing+sin(tau*swing)/tau)
            mid=hip+.25*(ankle-hip)
            y=mid+offset if walking else ankle
            rise=.100*sin(pi*swing)**2 if walking else 0
            targets[name]=(y,az-heights[name]+rise,0)
        return targets
    for clip,frames in (("idle",62),("walk",PACE_FRAMES),("run",PACE_FRAMES),("attack",32),("death",38)):
        p.begin(clip)
        for f in range(frames+1):
            phase=f/frames
            a=phase*tau
            stride=clip in ("walk","run")
            rise=-.058+.014*cos(2*a) if stride else -.016+.003*sin(a)
            camel._fit_soles(bones,legs,feet(phase,stride),rise)
            p.turn("CamelNeck",f,(3.8 if stride else 1.3)*sin(2*a))
            p.turn("NeckMid",f,(2 if stride else .8)*-sin(2*a-.25))
            p.turn("CamelHead",f,(4 if stride else 2)*sin(a+.3))
            p.turn("EarL",f,0,0,7*max(0,sin(a+.5))**4)
            p.turn("EarR",f,0,0,-7*max(0,sin(a-.9))**4)
            p.turn("Tail",f,0,8*sin(a-.3),4*sin(a))
            p.turn("Chest",f,3+2*sin(2*a),0,(4.5 if stride else 1)*sin(a))
            p.turn("Head",f,-2+1.7*cos(2*a))
            if clip=="run": p.turn("Spine",f,6+2*sin(a))
            if clip=="attack":
                wind=max(0,sin(pi*min(1,phase/.4)))
                hit=sin(pi*max(0,min(1,(phase-.38)/.54)))**2
                p.turn("Arm.R",f,-25*wind+38*hit,6*hit,-12*hit)
                p.turn("Fore.R",f,-14*wind+17*hit)
                p.turn("Hand.R",f,-27*hit)
                p.turn("Chest",f,-6*wind+13*hit,0,-8*hit)
                p.turn("CamelNeck",f,4*wind-8*hit)
            elif clip=="death":
                fall=min(1,phase/.87);fall=fall*fall*(3-2*fall)
                p.turn("Root",f,5*fall,79*fall,-4*fall)
                p.turn("CamelNeck",f,31*fall,0,-9*fall)
                p.turn("NeckMid",f,18*fall)
                p.turn("Chest",f,-19*fall,15*fall,-9*fall)
                p.turn("Arm.R",f,4*fall,0,17*fall)
                for name in legs:
                    bones[name].rotation_euler.x+=.53*fall
                    bones[name+"Shin"].rotation_euler.x-=1.19*fall
            write_anim(p,f)
        p.ease()
        if clip=="death":
            ground_collapse(p,frames)
            p.ease()
    p.clear()
    bpy.context.scene.frame_set(0)


def build_camel(identity,speed,raw,scratch,threads):
    bind,legs,heights,cache=camel_body(scratch)
    human,donor=cavalry.open_human(threads)
    dye,_=make_atlas("Caravan cavalry dye",("team",))
    rider=steppe.uniform(donor,human,dye)
    bpy.data.objects.remove(human,do_unlink=True)
    with bpy.data.libraries.load(str(cache),link=False) as (src,dst):
        dst.objects=["Dromedary · source hide"]
    body,=dst.objects
    bpy.context.scene.collection.objects.link(body)
    for act in list(bpy.data.actions):bpy.data.actions.remove(act)
    tree=surface_tree(body)
    # Dromedary saddle sits behind the conspicuous single hump.
    # The captured hump crests at Y=.29. Seat the rider on the falling
    # back behind it (Y=.51), not across that crest as on a horse's barrel.
    y=bind["Withers"][0].y+.34
    top=tree.ray_cast(Vector((0,y,1.7)),Vector((0,0,-1)),2)[0]
    seat=top+Vector((0,0,.020))
    mount.seat_rider(donor,True)
    joints,frames=mount.bake_seat(donor,rider,seat)
    bind.update(joints)
    tack,rigging=saddle_tack(body,bind,frames,seat,dye)
    grip=palm(frames,"R")
    kit=[gear.source_lance(grip),*solid_parts(gear.helmet(frames,False,True),False,scratch),
         *solid_parts(rigging,False,scratch)]
    model,rig=cavalry.merge_rig(identity,[body,*rider,*tack,*kit],bind,dye,scratch,{})
    camel_animations(rig,legs,heights,speed)
    out=raw/(identity+".glb")
    cavalry.export(model,rig,out)
    verify_glb(out,6000)
    return out

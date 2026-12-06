"""A planted civilian patrol and a two-hand, non-combat tax inspection."""
from math import cos, pi, sin, sqrt, tau
import bpy
from mathutils import Quaternion, Vector

from villagers.body import ease
from villagers.motion import _curve_interpolation, _lowest, _place_end, _soles


SPEED = 1.36
INTERVALS = 20
SIDES = ("L","R")


def patrol(rig, model):
    scene, anim = bpy.context.scene, rig.animation_data
    strip = anim.nla_tracks["walk"].strips[0]
    anim.action, anim.action_slot = strip.action, strip.action_slot
    bones = rig.pose.bones
    root=bones["Root"]
    legs={s:tuple(bones[f"{part}.{s}"] for part in ("Thigh","Shin","Foot")) for s in SIDES}
    soles=_soles(model,feet_only=True)
    patches={s:[i for i in ids if model.data.vertices[i].co.z < .012] for s,ids in soles.items()}
    centers={s:sum(model.data.vertices[i].co.y for i in ids)/len(ids) for s,ids in patches.items()}
    poses=[]
    for tick in range(INTERVALS+1):
        scene.frame_set(tick+1)
        step,limits={},[]
        for s,(hip,knee,foot) in legs.items():
            t=(tick/INTERVALS+(.5 if s=="L" else 0))%1
            stride=SPEED*INTERVALS/30
            # Eight planted intervals per foot, one whole 30 Hz sample in
            # flight at each exchange. Stationary support still uses the real sole.
            stance=.40
            sweep=t-stance/2
            rise=0.
            if t>stance:
                u=(t-stance)/(1-stance)
                arch=max(0.,sin(pi*u))
                sweep=.5*stance*cos(pi*u)+.024*sin(tau*u)*(1-arch)**5
                rise=.052*arch**.55
            offset=sweep*stride
            target=foot.bone.head_local+Vector((0,offset,rise))
            chain=(knee.head-hip.head).length+(foot.head-knee.head).length-.004
            delta=hip.head-target
            limits.append(root.head.z+sqrt(max(0,chain*chain-delta.x**2-delta.y**2))-delta.z)
            step[s]=(target,centers[s]+offset,rise)
        bob=.005*(1-cos(2*tau*tick/INTERVALS))
        poses.append((step,min(limits),bob))
    floor=min(limit-bob for _,limit,bob in poses)
    basis_up=root.bone.matrix_local.to_quaternion().inverted()@Vector((0,0,1))
    graph=bpy.context.evaluated_depsgraph_get()
    for frame,(step,reach_limit,bob) in enumerate(poses,1):
        scene.frame_set(frame)
        rise = .024*sin(tau*(frame-1)/INTERVALS)**2
        root.location+=basis_up*(min(reach_limit,floor+bob+rise)-root.head.z)
        root.keyframe_insert("location",frame=frame,group=root.name)
        bpy.context.view_layer.update()
        for s,leg in legs.items():
            _place_end(leg,step[s][0],pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
        bpy.context.view_layer.update()
        for _ in range(2):
            posed=model.evaluated_get(graph)
            for s,leg in legs.items():
                mean=sum(posed.data.vertices[i].co.y for i in patches[s])/len(patches[s])
                correction=Vector((0,step[s][1]-mean,step[s][2]-_lowest(posed,soles[s])))
                _place_end(leg,leg[-1].head+correction,pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
            bpy.context.view_layer.update()
        for leg in legs.values():
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
    _curve_interpolation(anim)
    anim.action=None
    scene.frame_set(1)


def carry_register(rig):
    scene,anim=bpy.context.scene,rig.animation_data
    bones=rig.pose.bones
    arms={s:tuple(bones[f"{part}.{s}"] for part in ("Arm","Fore","Hand")) for s in SIDES}
    chest=bones["Chest"]
    for clip in ("idle","walk","attack"):
        strip=anim.nla_tracks[clip].strips[0]
        anim.action,anim.action_slot=strip.action,strip.action_slot
        count=round(strip.action_frame_end-strip.action_frame_start)
        for tick in range(count+1):
            frame=tick+1
            scene.frame_set(frame)
            t=tick/count
            scan=ease(.06,.38,t)*(1-ease(.65,.94,t)) if clip=="attack" else 0.
            chest_skin=chest.matrix@chest.bone.matrix_local.inverted()
            bob=.006*sin(tau*t) if clip=="walk" else .002*sin(tau*t)
            for side,arm in arms.items():
                left=side=="L"
                # Offset from the fitted chest in game tiles; left palm supports a
                # stitched tax register, right index comes across the printed rows.
                x=.060-.020*scan if left else -.080+.070*scan
                y=-.101-.020*scan if left else -.050-.077*scan
                z=-.060+.074*scan if left else -.095+.127*scan
                palm_target=chest.head+chest_skin.to_quaternion()@Vector((x,y,z+(bob if left else -bob)))
                hand=arm[-1]
                grip=Vector(rig["left_grip_point" if left else "right_grip_point"])
                turn=chest_skin.to_quaternion() @ Quaternion((1,0,0),-.22*scan if left else -.35*scan)
                wrist=palm_target-turn@(grip-hand.bone.head_local)
                _place_end(arm,wrist,pole=Vector((.85 if left else -.85,.20,-.76)),
                           end_rotation=turn@hand.bone.matrix_local.to_quaternion())
                for bone in arm:
                    bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
            if scan:
                head=bones["Head"]
                head.rotation_quaternion=Quaternion((1,0,0),.14*scan)@head.rotation_quaternion
                head.keyframe_insert("rotation_quaternion",frame=frame,group=head.name)
        _curve_interpolation(anim)
        anim.action=None
    scene.frame_set(1)

def compatibility_run(rig):
    """There is no charge or sprint command for an official; keep the civilian carry."""
    tracks=rig.animation_data.nla_tracks
    walk,run=(tracks[name].strips[0] for name in ("walk","run"))
    old=run.action
    action=walk.action.copy()
    run.action=action
    run.action_slot=action.slots[0]
    run.action_frame_start,run.action_frame_end=walk.action_frame_start,walk.action_frame_end
    bpy.data.actions.remove(old)
    action.name="run"

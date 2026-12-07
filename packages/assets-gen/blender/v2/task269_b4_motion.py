"""Tile-speed IK: plant an actual sole patch and compensate the deformed boot at every sample."""
from math import cos, pi, sin, sqrt, tau
import bpy
from mathutils import Vector
from villagers.motion import SIDES, UP, _curve_interpolation, _lowest, _place_end, _soles

def resample(frames, intervals):
    result = []
    for tick in range(intervals+1):
        at = (len(frames)-1)*tick/intervals
        i = int(at)
        a,b = frames[i],frames[min(i+1,len(frames)-1)]
        t = at-i
        pose = {name:(r.slerp(b[1][name][0],t),p.lerp(b[1][name][1],t),s.lerp(b[1][name][2],t))
                for name,(r,p,s) in a[1].items()}
        result.append((tick+1,pose,{side:a[2][side]*(1-t)+b[2][side]*t for side in SIDES}))
    return result

def sole_offset(phase,speed,intervals,stance,king,royal_stride=False,upright=False):
    travel = speed*intervals/30
    reach = travel*stance/2
    if phase <= stance:
        return -reach+travel*phase,0.
    u = (phase-stance)/(1-stance)
    arch = max(0.,sin(pi*u))
    roll = travel*(1-stance)*sin(tau*u)/tau*(1-arch)**(10 if royal_stride else 4)
    if royal_stride:
        return reach*cos(pi*u)+roll,.047*arch**.26+.018*arch
    if upright:
        return reach*cos(pi*u)+.61*roll,.063*arch**.67
    return reach*cos(pi*u)+roll,(.027 if king else .089)*arch**(.93 if king else .79)

def march(rig,body,speed,*,king=False,polearm=False,clip="walk",upright=False):
    royal_stride = king and clip=="walk"
    intervals = (18 if royal_stride else 21) if king else 20
    # At actual king speed the foot moves 0.0967 tiles per sample. Four planted
    # intervals keep full foot travel inside the original anatomical leg span.
    stance = (4/18 if royal_stride else .57) if king else (min(.215,.232/(speed*intervals/30)) if upright else .30)
    scene = bpy.context.scene
    anim = rig.animation_data
    strip = anim.nla_tracks[clip].strips[0]
    anim.action,anim.action_slot = strip.action,strip.action_slot
    root = rig.pose.bones["Root"]
    local_up = root.bone.matrix_local.to_quaternion().inverted() @ UP
    legs = {s:tuple(rig.pose.bones[f"{k}.{s}"] for k in ("Thigh","Shin","Foot")) for s in SIDES}
    soles = _soles(body,feet_only=True)
    patches = {s:[i for i in indices if body.data.vertices[i].co.z < .012] for s,indices in soles.items()}
    centers = {s:sum(body.data.vertices[i].co.y for i in p)/len(p) for s,p in patches.items()}
    contacts = []
    for tick in range(intervals+1):
        scene.frame_set(1+tick)
        poses,limits = {},[]
        for s,(thigh,shin,foot) in legs.items():
            phase = (tick/intervals + (.5 if s == "L" else 0))%1
            back,lift = sole_offset(phase,speed,intervals,stance,king and not royal_stride,royal_stride,upright)

            ankle = foot.bone.head_local+Vector((0,back,lift))
            poses[s] = ankle,centers[s]+back,lift
            reach = (shin.head-thigh.head).length+(foot.head-shin.head).length-.004
            d = thigh.head-ankle
            limits.append(root.head.z+sqrt(max(0,reach*reach-d.x*d.x-d.y*d.y))-d.z)
        bob = (.008 if royal_stride else .0018 if king else .0031 if upright else .006)*(1-cos(2*tau*(tick/intervals-stance/2)))
        contacts.append((poses,min(limits),bob))
    base = min(limit-bob for _,limit,bob in contacts)
    scene.frame_set(1)
    held = ["Spine","Chest","Clavicle.R","Arm.R","Fore.R","Hand.R"]
    if king:
        held.extend(("Clavicle.L","Arm.L","Fore.L","Hand.L"))
    steady = {name:rig.pose.bones[name].rotation_quaternion.copy() for name in held}
    arm = tuple(rig.pose.bones[f"{joint}.R"] for joint in ("Arm","Fore","Hand"))
    graph = bpy.context.evaluated_depsgraph_get()
    for frame,(poses,_,bob) in enumerate(contacts,1):
        scene.frame_set(frame)
        root.location += local_up*(base+bob-root.head.z)
        root.keyframe_insert("location",frame=frame,group="Root")
        for name,home in steady.items():
            bone = rig.pose.bones[name]
            bone.rotation_quaternion = home.slerp(bone.rotation_quaternion,.20 if king else .38)
            bone.keyframe_insert("rotation_quaternion",frame=frame,group=name)
        bpy.context.view_layer.update()
        if polearm:
            _place_end(arm,arm[-1].head+Vector((-.005,-.042,.086)),pole=Vector((-.20,.32,-1)))
            for bone in arm:
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
        for side,leg in legs.items():
            _place_end(leg,poses[side][0],pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
        bpy.context.view_layer.update()
        for _ in range(2):
            mesh = body.evaluated_get(graph)
            for side,leg in legs.items():
                _,target_y,height = poses[side]
                y = sum(mesh.data.vertices[i].co.y for i in patches[side])/len(patches[side])
                shift = Vector((0,target_y-y,height-_lowest(mesh,soles[side])))
                _place_end(leg,leg[-1].head+shift,pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
            bpy.context.view_layer.update()
        for leg in legs.values():
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
    _curve_interpolation(anim)
    anim.action = None
    scene.frame_set(1)


def cradle(rig):
    """Both wrists follow the actual chest-bound basket, not the donor's old barrel."""
    scene=bpy.context.scene
    anim=rig.animation_data
    chest=rig.pose.bones["Chest"]
    arms={s:tuple(rig.pose.bones[f"{joint}.{s}"] for joint in ("Arm","Fore","Hand")) for s in SIDES}
    for clip in ("idle","walk","run","attack"):
        strip=anim.nla_tracks[clip].strips[0]
        anim.action,anim.action_slot=strip.action,strip.action_slot
        for frame in range(1,round(strip.action_frame_end)+1):
            scene.frame_set(frame)
            for side,arm in arms.items():
                local=chest.bone.head_local+Vector(rig["cradle_"+side])
                target=chest.matrix@chest.bone.matrix_local.inverted()@local
                pole=Vector((.72 if side=="L" else -.72,.32,-.60))
                _place_end(arm,target,pole=pole)
                for bone in arm:
                    bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
        _curve_interpolation(anim)
        anim.action=None
    scene.frame_set(1)

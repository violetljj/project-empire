"""Mounted archery poses for the actual hand sockets, flexible bow and string."""
from math import radians, sin, tau

import bpy
from mathutils import Matrix, Quaternion, Vector

from task269_core_archer_motion import segment
from task269_core_knight import heavy_canter
from task269_scout_motion import shift_24hz_to_30hz
from unit_motion import Pose, idle
from unit_mounted_motion import mounted_attack
from units_motion import collapse, ground_collapse, place_hand
from villagers.body import ease


SPEED = 3.46  # Desktop registry: 173 millitiles per 50 ms, no Mangudai regiment.
SHELF = Vector((-.006,.018,.054))  # At the upper, inner edge of the wooden grip.
SHOT = ((0,0,0),(6,.12,0),(12,.66,0),(16,.82,0),(18,.80,.04),
        (20,.23,.32),(23,0,.25),(29,0,.09),(33,0,0))


def rotated(bone,rotation,frame,cache):
    old=cache.get(bone.name)
    angles=rotation.to_euler("XYZ",old) if old is not None else rotation.to_euler("XYZ")
    cache[bone.name]=angles.copy()
    bone.rotation_euler=angles
    bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=bone.name)


def span(bone,a,b,f,cache,radius=1.,stretch=True):
    segment(bone,a,b,{},stretch=stretch,radius=radius)
    rotated(bone,bone.rotation_quaternion,f,cache)
    for prop in ("scale","location"):
        bone.keyframe_insert(data_path=prop,frame=f,group=bone.name)


def shot(pose,grips,middle,rear,pinch):
    bones=pose.bones
    for f,draw,release in SHOT:
        pose.turn("Chest",f,-3*draw+2*release,3*draw,-12*draw)
        pose.turn("Head",f,2*draw,1.5*draw,13*draw)
        pose.turn("HorseNeck",f,3*draw-2*release)
        pose.turn("Pennant",f,-8*draw+6*release,0,8*draw)
    mounted_attack(pose,"steppe_mangudai",SHOT)
    pose.ease()
    cache={}
    for f in range(34):
        bpy.context.scene.frame_set(f)
        lead=ease(0,12,f)*(1-ease(22,33,f))
        draw=ease(6,16,f)
        taut=draw*(1-ease(18,20,f))
        chest=bones["Chest"]
        torso=chest.matrix @ chest.bone.matrix_local.inverted()
        # Raise the fully supported bow on the rider's left. Counter-rotate
        # the palm relative to the forearm so the grip never spins away.
        target=grips["L"]+Vector((.050,-.024,.076))*lead
        wrist=place_hand(pose,f,"L",grips["L"],target)
        rotation=Quaternion((0,1,0),radians(-6)*lead)
        rotated(bones["Hand.L"],wrist.inverted() @ rotation,f,cache)
        bpy.context.view_layer.update()
        left=bones["Hand.L"]
        hand=left.matrix @ left.bone.matrix_local.inverted()
        brace=hand @ middle
        head=bones["Head"]
        cheek=head.matrix @ head.bone.matrix_local.inverted() @ (head.bone.head_local + Vector((-.033,-.039,.025)))
        home=torso @ grips["R"]
        draw_to=home.lerp(brace,ease(0,6,f)).lerp(cheek,draw)
        draw_to+=Vector((-.021,.018,.009))*ease(18,21,f)*(1-ease(23,30,f))
        draw_to=draw_to.lerp(home,ease(22,33,f))
        place_hand(pose,f,"R",grips["R"],torso.inverted() @ draw_to)
        bpy.context.view_layer.update()
        r=bones["Hand.R"]
        fingers=r.matrix @ r.bone.matrix_local.inverted() @ pinch
        caught=ease(3,6,f)*(1-ease(18,20,f))
        nock=brace.lerp(fingers,caught)
        for label in ("Upper","Lower"):
            limb=bones[label+"Limb"]
            axis=(limb.bone.tail_local-limb.bone.head_local).normalized().cross(rear).normalized()
            local=limb.bone.matrix_local.to_quaternion().inverted() @ axis
            rotated(limb,Quaternion(local,.26*taut),f,cache)
        bpy.context.view_layer.update()
        for label in ("Upper","Lower"):
            cord=bones[label+"String"]
            limb=bones[label+"Limb"]
            tip=limb.matrix @ limb.bone.matrix_local.inverted() @ cord.bone.head_local
            span(cord,tip,nock,f,cache)
        arrow=bones["NockedArrow"]
        shelf=hand @ (grips["L"]+SHELF)
        axis=(shelf-nock).normalized()
        radius=1-.999*ease(18,20,f)*(1-ease(28,32,f))
        span(arrow,nock,nock+axis*arrow.bone.length,f,cache,radius,False)
    pose.ease()


def hide_arrow(pose,first,last):
    for f in (first,last):
        pose.key("NockedArrow","scale",f,(.001,.001,.001))


def settle_mount(pose,last,rear):
    hand=pose.bones["Hand.L"]
    pelvis=pose.bones["Pelvis"]
    model,=[obj for obj in pose.rig.children if obj.type=="MESH"]
    legs={g.index for g in model.vertex_groups if g.name.startswith(("Front.","Hind."))}
    hooves=[v.index for v in model.data.vertices if v.co.z<.10 and any(
        g.group in legs and g.weight>.5 for g in v.groups)]
    def axes(vertical,back):
        up=vertical.normalized()
        depth=(back-up*up.dot(back)).normalized()
        return Matrix((depth,up.cross(depth),up)).transposed()
    upper,lower=(pose.bones[k+"Limb"].bone.tail_local for k in ("Upper","Lower"))
    aligned=(axes(Vector((-.16,-.986,.014)),Vector((1,0,.1))) @ axes(upper-lower,rear).transposed()).to_quaternion()
    rest=hand.bone.matrix_local.to_quaternion()
    angles={}
    for f in range(1,last+1):
        bpy.context.scene.frame_set(f)
        moving=hand.parent.matrix.to_quaternion() @ hand.parent.bone.matrix_local.to_quaternion().inverted()
        turn=(moving.inverted() @ aligned)
        rotated(hand,rest.inverted() @ Quaternion().slerp(turn,ease(10,20,f)) @ rest,f,angles)
        pelvis.location=Vector()
        bpy.context.view_layer.update()
        surface=model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
        gap=min(surface[i].co.z for i in hooves)-min(v.co.z for v in surface)
        slip=ease(15,25,f)
        # Slide off the left flank as the saddle rolls. The hand and bow lie
        # outside the horse and the rider's boot must not prop it in the air.
        offset=Vector((.047*slip,0,max(0.,gap)*slip))
        parent=pelvis.parent.matrix @ pelvis.parent.bone.matrix_local.inverted() @ pelvis.bone.matrix_local
        pelvis.location=parent.to_3x3().inverted() @ offset
        pelvis.keyframe_insert(data_path="location",frame=f,group=pelvis.name)
    pose.ease()


def animate(rig,palms,middle,rear,pinch):
    rig.animation_data_create()
    pose=Pose(rig)
    pose.begin("idle")
    idle(pose,"steppe_mangudai",True)
    hide_arrow(pose,1,73)
    for f,lift in ((1,0),(19,9),(35,-12),(51,8),(73,0)):
        pose.turn("Pennant",f,lift,0,-.72*lift)
    pose.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    for name in ("walk","run"):
        pose.begin(name)
        heavy_canter(pose,SPEED)
        for f in range(13):
            phase=tau*(f%12)/12
            sway=sin(phase-.62)
            pose.turn("Pennant",f,(-11 if name=="walk" else -18)+7*sway,0,9*sin(phase-.33))
            if name=="run":
                # Same real ground speed in this roster; the ready gallop
                # folds the bow-arm in and posts the rider lower than Move.
                pose.turn("Spine",f,7+1.5*sway)
                pose.turn("Arm.L",f,-2+2*sway,0,2.5*sway)
        hide_arrow(pose,0,12)
        pose.ease()
    pose.begin("attack")
    shot(pose,palms,middle,rear,pinch)
    pose.begin("death")
    last=collapse(pose,True)
    hide_arrow(pose,1,last)
    pose.ease()
    settle_mount(pose,last,rear)
    ground_collapse(pose,last)
    pose.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    pose.clear()
    bpy.context.scene.frame_set(0)

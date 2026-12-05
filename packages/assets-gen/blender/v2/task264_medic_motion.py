"""Retarget the steppe gait and fall, then articulate the standard and the medic's free hand."""

from math import atan2, radians, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from task264_medic_gear import POCKET_MOUTH
from villagers.body import GAME_SCALE, ease, fit
from villagers.garments import GRIP
from villagers.motion import _curve_interpolation, _place_end, _read_clips, _target_rotation, retarget_villager


CLIPS = ("idle", "walk", "gather", "build", "attack", "death")
SOURCE = Path(__file__).resolve().parents[4] / "packages/client/public/assets/models/v2/v2_villager_steppe_nomad.glb"
UP = Vector((0, 0, 1))
FORWARD = Vector((0, -1, 0))
X = Vector((1, 0, 0))
HOLD = Vector((-.373, -.164, 1.075))


def base_motion(rig, body, source=SOURCE):
    # Keep the recorded foot contacts and side fall. Assistance uses the breathing
    # stance as its base: a medic neither chops wood nor swings at the patient.
    samples, hips = _read_clips(source, bpy.context.scene, names=("idle","walk","death"), feet_only=True)
    idle = samples["idle"]
    for name, count in (("gather",49),("build",55),("attack",45)):
        samples[name] = [(i+1, *idle[round(i*(len(idle)-1)/(count-1))][1:])
                         for i in range(count)]
    rig["right_grip_point"] = tuple(rig.data.bones["WorkTool"].head_local)
    retarget_villager(rig, body, source, clips=(samples,hips), names=CLIPS, feet_only=True)


def envelope(phase, a=.09, b=.38, c=.66, d=.97):
    return ease(a,b,phase)*(1-ease(c,d,phase))


def turn_world(bone, axis, degrees):
    target = Quaternion(axis,radians(degrees)) @ bone.matrix.to_quaternion()
    _target_rotation(bone,bone.parent.matrix.to_quaternion(),target)


def hand_frame(rest, side, fingers, palm):
    """A palm direction plus a fingertip direction fixes the otherwise ambiguous wrist roll."""
    wrist = rest["Hand."+side].head_local
    along = (rest["Fingers."+side].head_local-wrist).normalized()
    thumb = rest["Thumb."+side].head_local-wrist
    normal = along.cross(thumb).normalized() * (1 if side=="L" else -1)
    toward = Vector(fingers).normalized()
    aim = along.rotation_difference(toward)
    old = aim @ normal
    desired = Vector(palm)
    desired = (desired-toward*desired.dot(toward)).normalized()
    angle = atan2(toward.dot(old.cross(desired)),old.dot(desired))
    return Quaternion(toward,angle) @ aim


def reach(limb, rest_palm, target, delta, pole):
    wrist = limb[-1]
    wrist_target = target-delta @ (rest_palm-wrist.bone.head_local)
    _place_end(limb,wrist_target,pole=pole,end_rotation=delta@wrist.bone.matrix_local.to_quaternion())


def key_rotation(bones, frame):
    for bone in bones:
        bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)


def assist_posture(rig, name, amount, frame):
    if name not in ("gather","build","attack"):
        return
    bones = rig.pose.bones
    spine, chest, neck = (bones[n] for n in ("Spine","Chest","Neck"))
    # On the treatment gesture, lower the pelvis and solve back to the two
    # original foot contacts; the knees soften rather than sliding the boots.
    if name=="build" and amount>0:
        legs = [tuple(bones[joint+"."+side] for joint in ("Thigh","Shin","Foot")) for side in ("L","R")]
        contacts = [(limb[-1].head.copy(),limb[-1].matrix.to_quaternion()) for limb in legs]
        root = bones["Root"]
        root.location -= root.bone.matrix_local.to_quaternion().inverted()@UP * (.043*amount)
        root.keyframe_insert("location",frame=frame,group=root.name)
        bpy.context.view_layer.update()
        for leg,(target,rot) in zip(legs,contacts,strict=True):
            _place_end(leg,target,pole=FORWARD,end_rotation=rot)
            key_rotation(leg,frame)
        bpy.context.view_layer.update()
    pitch, turn, gaze = {"gather": (11,11,17), "build": (25,5,13), "attack": (-4,-8,-3)}[name]
    turn_world(spine,X,.46*pitch*amount)
    bpy.context.view_layer.update()
    turn_world(chest,X,.54*pitch*amount)
    bpy.context.view_layer.update()
    turn_world(chest,UP,turn*amount)
    bpy.context.view_layer.update()
    turn_world(neck,X,gaze*amount)
    key_rotation((spine,chest,neck),frame)
    bpy.context.view_layer.update()


def left_gesture(name, phase, chest, pack, shift, relaxed, inside_bag, treating, signaling):
    step = sin(tau*phase)
    target = chest @ (Vector((.345,-.088 + (.106*step if name=="walk" else 0),.967))*GAME_SCALE+shift)
    turn = chest.to_quaternion() @ relaxed
    if name=="gather":
        # The fingertips find the bag opening, then clear it before the elbow lowers.
        take = envelope(phase,.07,.34,.47,.84)
        lift = envelope(phase,.45,.63,.72,.93)
        mouth = pack @ ((POCKET_MOUTH+Vector((.009,-.027,.071)))*GAME_SCALE+shift)
        target = target.lerp(mouth,take)
        target = target.lerp(chest @ (Vector((.250,-.264,1.253))*GAME_SCALE+shift),lift)
        turn = turn.slerp(pack.to_quaternion()@inside_bag,take)
        turn = turn.slerp(chest.to_quaternion()@treating,lift*.83)
    elif name in ("build","attack"):
        amount = envelope(phase)
        if name=="build":
            palm = Vector((.245,-.461,1.115))
            pose = treating
        else:
            palm = Vector((.435,-.205,1.625))
            pose = signaling
        target = target.lerp(chest@(palm*GAME_SCALE+shift),amount)
        turn = turn.slerp(chest.to_quaternion()@pose,amount)
    return target,turn


def fallen_flag(axis, grip_height, offsets, amount):
    # Rotate around the banner's span so the shaft *and the cloth* settle flat.
    # A single low corner should not prop up the wearer's entire body.
    near_flat = Quaternion(axis,radians(90))
    def clearance(rotation):
        local_up = rotation.inverted()@UP
        return float((offsets@np.asarray(local_up)).min())+grip_height
    start = Quaternion(axis,radians(90*amount))
    horizontal = clearance(near_flat)
    if horizontal<.003:
        return near_flat
    if clearance(start)<.003:
        valid,invalid = near_flat,start
    elif amount>.80:
        end = Quaternion(axis,radians(145))
        if clearance(end)<.003:
            valid,invalid = near_flat,end
        else:
            return start.slerp(end,ease(.80,1,amount))
    else:
        return start
    for _ in range(11):
        middle = valid.slerp(invalid,.5)
        if clearance(middle)>=.003:
            valid = middle
        else:
            invalid = middle
    if amount>.80:
        return start.slerp(valid,ease(.80,1,amount)) if clearance(start)>=.003 else valid
    return valid


def animate(rig, body, *, source=SOURCE):
    """Create six 30 fps actions on the fitted anatomical rig; +Z up and -Y facing."""
    scene = bpy.context.scene
    scene.render.fps = 30
    rig.data.pose_position = "POSE"
    base_motion(rig,body,source)
    anim = rig.animation_data
    bones,rest = rig.pose.bones,rig.data.bones
    tool,root,chest,spine = (bones[n] for n in ("WorkTool","Root","Chest","Spine"))
    arms = {s:tuple(bones[n+"."+s] for n in ("Arm","Fore","Hand")) for s in ("L","R")}
    grip = tool.bone.head_local.copy()
    shift = grip-fit(GRIP)*GAME_SCALE
    lhand = rest["Hand.L"].head_local.lerp(rest["Fingers.L"].head_local,.74)
    lay = hand_frame(rest,"L",(.17,-.18,-1),(-1,-.16,.02))
    scoop = hand_frame(rest,"L",(-.04,.16,-1),(-1,-.18,0))
    nurse = hand_frame(rest,"L",(-.10,-1,-.27),(.15,-.22,.98))
    beckon = hand_frame(rest,"L",(.20,-.13,.98),(.13,-1,-.12))
    held = hand_frame(rest,"R",(.50,-.89,-.13),(.86,.50,.05))
    all_offsets, figure, support = [],[],[]
    group = body.vertex_groups["WorkTool"].index
    upper_limb = {g.index for g in body.vertex_groups
                  if g.name.partition(".")[0] in {"Arm","Fore","Hand","Fingers","Thumb"}}
    for vertex in body.data.vertices:
        if any(weight.group==group and weight.weight>.5 for weight in vertex.groups):
            all_offsets.append(tuple(vertex.co-grip))
        else:
            figure.append(vertex.index)
            dominant = max(vertex.groups,key=lambda value:value.weight)
            if dominant.group not in upper_limb:
                support.append(vertex.index)
    offsets = np.array(all_offsets)
    # Use the cloth itself to find its long horizontal direction; the circular pole is symmetric.
    lateral = offsets[np.linalg.norm(offsets[:,:2],axis=1).argmax(),:2]
    axis = Vector((float(lateral[0]),float(lateral[1]),0)).normalized()
    if axis.x<0:
        axis = -axis
    local_up = root.bone.matrix_local.to_quaternion().inverted()@UP
    dep = bpy.context.evaluated_depsgraph_get()
    for track in anim.nla_tracks:
        name = track.name
        strip = track.strips[0]
        anim.action,anim.action_slot = strip.action,strip.action_slot
        first,last = (round(value) for value in strip.action.frame_range)
        previous = {}
        for frame in range(first,last+1):
            scene.frame_set(frame)
            phase = (frame-first)/(last-first)
            f = envelope(phase)
            assist_posture(rig,name,f,frame)
            if name=="death":
                model = body.evaluated_get(dep)
                # Solve from the flank, satchels and boots before placing either
                # hand; otherwise the settled body can balance on the low wrist.
                root.location -= local_up * min(model.data.vertices[i].co.z for i in support)
                root.keyframe_insert("location",frame=frame,group=root.name)
                bpy.context.view_layer.update()
            torso = chest.matrix @ chest.bone.matrix_local.inverted()
            pack = spine.matrix @ spine.bone.matrix_local.inverted()
            body_turn = torso.to_quaternion()
            wobble = sin(tau*phase)
            point = HOLD.copy()
            if name=="walk":
                point.y -= .032*wobble
                point.z += .013*wobble
            elif name=="build":
                point.x -= .031*f
                point.z += .108*f
            spot = torso @ (point*GAME_SCALE+shift)
            palm_turn = body_turn@held
            local_target,left_turn = left_gesture(name,phase,torso,pack,shift,lay,scoop,nurse,beckon)
            if name=="death":
                settle = ease(.29,.82,phase)
                # The free hand breaks the fall in front of the chest then lies
                # palm-down; the upper arm lowers the standard beside it.
                for side,point,x,y,z in (("R",spot,-.031,-.045,.039),("L",local_target,.025,-.117,.032)):
                    shoulder = arms[side][0].head
                    point[:] = point.lerp(Vector((shoulder.x+x,shoulder.y+y,z)),settle)
                low_palm = hand_frame(rest,"L",(.76,-.61,-.04),(.04,.02,-1))
                left_turn = left_turn.slerp(low_palm,settle)
            reach(arms["R"],grip,spot,palm_turn,body_turn@Vector((-.72,.14,-1)))
            reach(arms["L"],lhand,local_target,left_turn,body_turn@Vector((.74,.12,-1)))
            bpy.context.view_layer.update()
            if name=="death":
                # Ground the posed body first, then point the standard: neither needs to float.
                model = body.evaluated_get(dep)
                root.location -= local_up * min(model.data.vertices[i].co.z for i in figure)
                root.keyframe_insert("location",frame=frame,group=root.name)
                bpy.context.view_layer.update()
                flag_turn = fallen_flag(axis,tool.head.z,offsets,ease(.055,.90,phase))
            else:
                sway = (2.4 if name=="walk" else .7)*wobble
                flag_turn = Quaternion((0,1,0),radians(-4+sway)) @ Quaternion(X,radians(1.2+sway*.43))
            _target_rotation(tool,arms["R"][-1].matrix.to_quaternion(),flag_turn@tool.bone.matrix_local.to_quaternion())
            keyed = (*arms["R"], *arms["L"], tool)
            for bone in keyed:
                if bone.name in previous:
                    bone.rotation_quaternion.make_compatible(previous[bone.name])
                previous[bone.name] = bone.rotation_quaternion.copy()
            key_rotation(keyed,frame)
        _curve_interpolation(anim)
        anim.action = None
    scene.frame_set(1)
    for bone in bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return CLIPS

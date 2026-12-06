"""Attach the arrow nock, flex the source limbs and release the drawn bow without a string seam."""
import bpy
from mathutils import Quaternion, Vector

from villagers.body import ease
from villagers.motion import _curve_interpolation, _place_end, _target_rotation


def segment(bone,start,end,previous,*,stretch=True,radius=1.):
    """Place the bone's local +Y on the requested segment in armature space."""
    parent = bone.parent
    parent_delta = parent.matrix @ parent.bone.matrix_local.inverted()
    inverse = (parent_delta @ bone.bone.matrix_local).inverted()
    local = inverse @ start
    axis = inverse @ end-local
    rotation = Vector((0,1,0)).rotation_difference(axis.normalized())
    if bone.name in previous:
        rotation.make_compatible(previous[bone.name])
    previous[bone.name] = rotation.copy()
    bone.location = local
    bone.rotation_quaternion = rotation
    bone.scale = Vector((radius,axis.length/bone.bone.length if stretch else 1.,radius))


def key(bone,frame,channels):
    for channel in channels:
        bone.keyframe_insert(channel,frame=frame,group=bone.name)


def shot(rig):
    anim = rig.animation_data
    strip = anim.nla_tracks["attack"].strips[0]
    anim.action,anim.action_slot = strip.action,strip.action_slot
    bones = rig.pose.bones
    left = bones["Hand.L"]
    right = tuple(bones[name+".R"] for name in ("Arm","Fore","Hand"))
    hand = right[-1]
    finger = hand.bone.matrix_local.inverted() @ Vector(rig["bow_draw_point"])
    palm = Vector(rig["bow_grip_point"])
    rest_offset = Vector(rig.get("arrow_rest_offset", (0,0,.022)))
    arrow = bones["NockedArrow"]
    mid = arrow.bone.head_local
    # When the character has a raised rest, nock opposite it on the relaxed
    # string. Using the original grip-height midpoint tips the parked arrow into the hood.
    span = bones["UpperString"].bone.head_local-bones["LowerString"].bone.head_local
    brace_point = mid+rig.get("arrow_nock_rise",0.)*span.normalized()
    rear = (mid-palm)
    rear.z = 0
    rear.normalize()
    previous = {}
    first,last = (round(v) for v in strip.action.frame_range)
    carry_arm = [bones[n+".L"] for n in ("Arm","Fore","Hand")]
    lowered = []
    if "arrow_rest_offset" in rig:
        # The western wrist hangs beside the quiver at rest. For the one-arrow
        # shot keep the bow in front of the quilt, at a low ready, until recovery.
        bpy.context.scene.frame_set(first+8)
        lowered = [b.rotation_quaternion.copy() for b in carry_arm]
    bpy.context.scene.frame_set(first)
    chest = bones["Chest"]
    home = chest.matrix.inverted() @ (hand.matrix @ finger)
    home_turn = chest.matrix.to_quaternion().inverted() @ hand.matrix.to_quaternion()
    carried = {b.name:(b.matrix.to_quaternion(),b.tail-b.head) for b in right[:2]}
    idle_turns = {b.name:b.matrix.to_quaternion() for b in right[:2]}
    for frame in range(first,last+1):
        bpy.context.scene.frame_set(frame)
        phase = (frame-first)/(last-first)
        draw = ease(.15,.48,phase)*(1-ease(.54,.62,phase))
        pickup = ease(.00,.15,phase)
        catch = ease(.10,.17,phase)*(1-ease(.54,.62,phase))
        carry_weight = 1-ease(.04,.18,phase)+ease(.59,.80,phase)
        if lowered and carry_weight:
            for bone,carry_rotation in zip(carry_arm,lowered):
                bone.rotation_quaternion = bone.rotation_quaternion.slerp(carry_rotation,carry_weight)
                key(bone,frame,("rotation_quaternion",))
            bpy.context.view_layer.update()
        delta = left.matrix @ left.bone.matrix_local.inverted()
        brace = delta @ brace_point
        head = bones["Head"]
        headrot = head.matrix.to_quaternion() @ head.bone.matrix_local.to_quaternion().inverted()
        cheek = head.head + headrot @ Vector((-.031,-.021,.024))
        hand_draw = ease(.15,.48,phase)
        desired = (chest.matrix@home).lerp(brace,pickup).lerp(cheek,hand_draw)
        recover = ease(.64,.98,phase)
        desired = desired.lerp(chest.matrix@home,recover)
        # Fingers arrive at the undrawn string, then lead it back to the cheek;
        # after release the freely recovering hand no longer drags the string.
        wrist = chest.matrix.to_quaternion() @ home_turn
        _place_end(right,desired - wrist@finger,pole=Vector((-.86,.37,.16)),end_rotation=wrist)
        bpy.context.view_layer.update()
        # Preserve roll by parallel transport along the actual elbow/wrist path.
        # The old donor changes elbow plane during nocking; copying its twist
        # here would rotate the fingers through the bow between two VAT frames.
        directions = [b.tail-b.head for b in right[:2]]
        for bone,direction in zip(right,directions):
            last_turn,last_axis = carried[bone.name]
            turn = last_axis.rotation_difference(direction) @ last_turn
            carried[bone.name] = (turn,direction)
            settle = ease(.90,1.,phase)
            if settle:
                turn = turn.slerp(idle_turns[bone.name],settle)
            _target_rotation(bone,bone.parent.matrix.to_quaternion(),turn)
            bpy.context.view_layer.update()
        _target_rotation(hand,hand.parent.matrix.to_quaternion(),wrist)
        bpy.context.view_layer.update()
        for bone in right:
            key(bone,frame,("rotation_quaternion",))
        nock = brace.lerp(hand.matrix @ finger,catch)
        for name in ("Upper","Lower"):
            limb = bones[name+"Limb"]
            local = limb.bone.matrix_local
            toward = (limb.bone.tail_local-limb.bone.head_local).normalized()
            rotation_axis = local.to_quaternion().inverted() @ toward.cross(rear).normalized()
            limb.rotation_quaternion = Quaternion(rotation_axis,.245*draw)
            key(limb,frame,("rotation_quaternion",))
        bpy.context.view_layer.update()
        for name in ("Upper","Lower"):
            limb = bones[name+"Limb"]
            string = bones[name+"String"]
            tip = limb.matrix @ limb.bone.matrix_local.inverted() @ string.bone.head_local
            segment(string,tip,nock,previous)
            key(string,frame,("location","rotation_quaternion","scale"))
        shelf = delta @ (palm+rest_offset)
        forward = (shelf-nock).normalized()
        # Only collapse the cross section for projectile handoff: the vertex path
        # stays continuous instead of pulling the visible point backwards by a shaft length.
        radius = 1 - .999*ease(.56,.62,phase)*(1-ease(.84,.94,phase))
        segment(arrow,nock,nock+forward*arrow.bone.length,previous,stretch=False,radius=radius)
        key(arrow,frame,("location","rotation_quaternion","scale"))
    _curve_interpolation(anim)
    anim.action = None
    # The four reserve arrows are already modelled in the quiver. Between attacks
    # park the hidden fifth arrow at the string nock, inside the existing silhouette.
    for name in ("idle","walk","run","death"):
        strip = anim.nla_tracks[name].strips[0]
        anim.action,anim.action_slot = strip.action,strip.action_slot
        for f in (round(strip.action.frame_range[0]),round(strip.action.frame_range[1])):
            bpy.context.scene.frame_set(f)
            arrow.scale = Vector((.0011,.0011,.0011))
            key(arrow,f,("scale",))
        _curve_interpolation(anim)
        anim.action = None

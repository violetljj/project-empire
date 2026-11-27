"""Nocked carry poses, taken from the first lift of each fitted attack, in chest space."""
from math import sqrt
import bpy
from mathutils import Matrix, Vector
from gen_m9_organic_core import ARCHER_STRING_REST, BODY_SCALE, GRIPS


READY = {'archer':8, 'royal_longbowman':5, 'cavalry_archer':6,
         'nomad_horse_archer':6, 'steppe_mangudai':6}


def grips(kind, bones):
    root = bones['Root'].bone.head_local
    if kind == 'archer':
        return (root+BODY_SCALE*Vector(GRIPS[kind]['R']),
                root+BODY_SCALE*Vector(ARCHER_STRING_REST))
    if kind == 'royal_longbowman':
        return root+Vector((-.13,-.11,.49)), bones['Nock'].bone.head_local
    if kind == 'cavalry_archer':
        seat = bones['Chest'].bone.head_local - Vector((0,0,.035))
        palm = seat + Vector((.035,-.103,.219))
    else:
        seat = bones['Chest'].bone.head_local - Vector((0,.005,.025))
        palm = seat + Vector((.033,-.094,.195))
    return palm, (bones['UpperString'].bone.head_local+bones['LowerString'].bone.head_local)*.5


def fit_bow_guard(rig, kind):
    if kind not in READY:
        return
    bones, scene = rig.pose.bones, bpy.context.scene
    arm, fore, chest = bones['Arm.R'], bones['Fore.R'], bones['Chest']
    bow = bones.get('BowGrip') or bones['Fore.L']
    fittings = [bones['Nock']] if 'Nock' in bones else [bones['UpperString'],bones['LowerString']]
    arms = [arm,fore,bones['Arm.L'],bones['Fore.L']]
    carry = arms + ([bow] if bow.name == 'BowGrip' else []) + fittings
    for bone in carry:
        bone.matrix_basis = Matrix.Identity(4)
        if bone.name in ('UpperString','LowerString','BowGrip'):
            bone.rotation_mode = 'QUATERNION'
    rig.animation_data.action = bpy.data.actions['attack']
    scene.frame_set(READY[kind])
    palm, rest = grips(kind, bones)
    inv = chest.matrix.inverted()
    shoulder, elbow = inv @ arm.head, inv @ fore.head
    fingers = inv @ fore.matrix @ fore.bone.matrix_local.inverted() @ palm
    neutral = inv @ bow.matrix @ bow.bone.matrix_local.inverted() @ rest
    upper, lower = elbow-shoulder, fingers-elbow
    u, v = upper.length, lower.length
    # Rest the fingers on a lightly loaded string. A short arm can draw the
    # string slightly farther; the elbow always retains a bend.
    target = neutral.lerp(fingers, .09)
    if (target-shoulder).length > (u+v)*.97:
        near, far = 0., 1.
        for _ in range(14):
            mix = (near+far)*.5
            if (neutral.lerp(fingers,mix)-shoulder).length > (u+v)*.97:
                near = mix
            else:
                far = mix
        target = neutral.lerp(fingers,far)
    direction = target-shoulder
    span = direction.length
    axis = direction.normalized()
    pole = (upper - axis*axis.dot(upper)).normalized()
    along = (u*u-v*v+span*span)/(2*span)
    aim_upper = axis*along + pole*sqrt(max(0.,u*u-along*along))
    aim_lower = direction-aim_upper
    upper_q = upper.rotation_difference(aim_upper) @ (inv @ arm.matrix).to_quaternion()
    fore_q = lower.rotation_difference(aim_lower) @ (inv @ fore.matrix).to_quaternion()
    arm_rest = (chest.bone.matrix_local.inverted() @ arm.bone.matrix_local).to_quaternion()
    fore_rest = (arm.bone.matrix_local.inverted() @ fore.bone.matrix_local).to_quaternion()
    arm.rotation_euler = (arm_rest.inverted() @ upper_q).to_euler()
    fore.rotation_euler = (fore_rest.inverted() @ upper_q.inverted() @ fore_q).to_euler()
    # Both knots must actually meet the fingertip, including bows with slanted limbs.
    for bone in fittings:
        parent = bone.parent
        basis = inv @ parent.matrix @ parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
        tip = basis.inverted() @ target
        if bone.name == 'Nock':
            bone.location = tip
        else:
            old = bone.bone.matrix_local.inverted() @ rest
            stretch = tip.length/old.length
            bone.rotation_quaternion = old.rotation_difference(tip)
            bone.scale = (stretch,)*3
    sockets = {b.name:b.matrix_basis.copy() for b in carry}
    for name in ('idle','walk'):
        action = bpy.data.actions[name]
        rig.animation_data.action = action
        for bone in carry:
            mode = bone.rotation_mode
            loc, rot, scale = sockets[bone.name].decompose()
            # Keep the existing matched shoulder translations (the carry bounce).
            if bone.name not in ('Arm.R','Arm.L'):
                bone.location = loc
                bone.keyframe_insert(data_path='location',frame=1,group=bone.name)
            if mode == 'QUATERNION':
                bone.rotation_quaternion = rot
                path = 'rotation_quaternion'
            else:
                bone.rotation_euler = rot.to_euler(mode)
                path = 'rotation_euler'
            bone.keyframe_insert(data_path=path,frame=1,group=bone.name)
            bone.scale = scale
            bone.keyframe_insert(data_path='scale',frame=1,group=bone.name)
    rig.animation_data.action = None
    for bone in bones:
        bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)

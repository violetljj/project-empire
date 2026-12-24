"""Aim in body space, not by shared local Euler angles. Retarget to each rest frame."""

from math import radians

import bpy
from mathutils import Quaternion, Vector

POSES = {1: "Stand", 31: "Step", 61: "Carry", 91: "Reach", 121: "Stand"}
X = Vector((1, 0, 0))


def mount(rig, sex):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    for side in ("l", "r"):
        palm = bones["hand_" + side]
        socket = bones.new("prop_" + side)
        socket.parent = palm
        socket.head = palm.head.lerp(bones["middle_01_" + side].head, 0.65) + Vector(
            (-0.023 if side == "l" else 0.023, 0, -0.012)
        )
        socket.tail = socket.head + (bones["index_01_" + side].head - bones["pinky_01_" + side].head)
        socket.use_deform = False
    for name, link, pt in [
        ("pack", "spine_03", (0, 0.114, 1.32) if sex == "M" else (0, 0.098, 1.22)),
        ("crown", "head", (0, -0.04, 1.78 if sex == "M" else 1.67)),
        ("belt", "pelvis", (0, -0.15, 1.05) if sex == "M" else (0, -0.15, 0.98)),
    ]:
        bone = bones.new(name)
        bone.head = pt
        bone.tail = Vector(pt) + Vector((0, 0, 0.045))
        bone.use_deform = False
        bone.parent = bones[link]
    bpy.ops.object.mode_set(mode="OBJECT")
    for label in ("Body", "Fingers", "Mounts"):
        rig.data.collections.new(label)
    for b in rig.data.bones:
        label = (
            "Mounts"
            if b.name in ("prop_l", "prop_r", "belt", "pack", "crown")
            else ("Fingers" if b.name.startswith(("index", "middle", "thumb", "ring", "pinky")) else "Body")
        )
        rig.data.collections[label].assign(b)
        b.color.palette = {"Mounts": "THEME09", "Body": "THEME04", "Fingers": "THEME03"}[label]


def pose(rig, state, *, edition=1):
    bones = rig.pose.bones
    absolute = {}

    def rest(n):
        return rig.data.bones[n]

    def rotate(n, rot):
        b = bones[n]
        parent = absolute.get(b.parent.name, Quaternion()) if b.parent else Quaternion()
        basis = rest(n).matrix_local.to_quaternion()
        q = basis.inverted() @ parent.inverted() @ rot @ basis
        b.rotation_mode = "QUATERNION"
        if q.dot(b.rotation_quaternion) < 0:
            q.negate()
        b.rotation_quaternion = q
        absolute[n] = rot

    def aim(n, vec):
        rotate(n, (rest(n).tail_local - rest(n).head_local).rotation_difference(Vector(vec)))

    def turn(n, x, y=0, z=0):
        rotate(
            n,
            Quaternion((0, 0, 1), radians(z))
            @ Quaternion((0, 1, 0), radians(y))
            @ Quaternion(X, radians(x)),
        )

    step, load, reach = state == "Step", state == "Carry", state == "Reach"
    pitch = 13 if load else 5 if step else -3 if reach else 0
    twist = -9 if step else 8 if reach else 0
    for name, s in [
        ("pelvis", 0.0),
        ("spine_01", 0.25),
        ("spine_02", 0.62),
        ("spine_03", 1.0),
        ("clavicle_l", 1.0),
        ("clavicle_r", 1.0),
        ("neck_01", 0.72),
        ("head", 0.35),
    ]:
        turn(name, pitch * s, 0, twist * s)
    if reach:
        turn("clavicle_l", -2, -15, 4)
    for side, sign in [("l", 1), ("r", -1)]:
        s = "_" + side
        upper, fore, hand = "upperarm" + s, "lowerarm" + s, "hand" + s
        # Elbows slightly behind the torso; ulnar side towards the ground.
        u, l = (0.26, 0.12, -1), (0.21, -0.235, -1)
        if load:
            u, l = (0.44, 0.13, -1), (-0.48, -0.95, 0.43)
        if reach:
            u, l = (
                ((0.39, -1, 0.84), (-0.1, -0.73, 1))
                if sign == 1
                else ((0.34, 0.17, -1), (-0.04, -0.56, -1))
            )
        if step:
            u, l = (
                ((0.18, 0.60, -1), (0.11, 0.21, -1))
                if sign == 1
                else ((0.17, -0.32, -1), (-0.12, -1, -0.53))
            )
        aim(upper, (u[0] * sign, *u[1:]))
        aim(fore, (l[0] * sign, *l[1:]))
        # Align metacarpals separately; the imported hand bone points toward the thumb.
        axis = rest("middle_01" + s).head_local - rest(hand).head_local
        direction = Vector((l[0] * sign, l[1], l[2])).normalized()
        q = axis.rotation_difference(direction)
        side_vec = rest("index_01" + s).head_local - rest("pinky_01" + s).head_local
        across = q @ side_vec
        across = (across - direction * direction.dot(across)).normalized()
        target = Vector((-0.12 * sign, -0.4 if load else -1, 1 if (load or reach) else 0.23))
        target = (target - target.dot(direction) * direction).normalized()
        turn_hand = across.rotation_difference(target)
        orient = turn_hand @ q
        if edition == 2:
            from anatomy import wrist_rotation

            orient = wrist_rotation(axis, direction, absolute[fore], orient)
        rotate(hand, orient)
        for finger in ("index", "middle", "ring", "pinky", "thumb"):
            for j in range(1, 4):
                n = finger + "_0" + str(j) + s
                parent = absolute[bones[n].parent.name]
                curl = (19, 28, 13)[j - 1] if load else (1, 4, 1)[j - 1]
                if finger == "thumb":
                    curl = 0
                if edition == 2:
                    from anatomy import finger_rotation

                    rotate(n, finger_rotation(n, parent, bones, sign, load, rig))
                else:
                    rotate(n, Quaternion((0, 1, 0), radians(sign * curl)) @ parent)
        if step and sign == 1:
            aim("thigh" + s, (0.012, -0.89, -1))
            aim("calf" + s, (0.018, 0.29, -1))
            turn("foot" + s, 8)
        else:
            aim("thigh" + s, (0.02 * sign, -0.32 if load else -0.11, -1))
            aim("calf" + s, (0.035 * sign, 0.26 if load else 0.045, -1))
            turn("foot" + s, 0, 0, sign * 3)
        rotate("ball" + s, absolute["foot" + s])
    bones["Root"].location = (0, 0, 0)
    bpy.context.view_layer.update()


def animate(rig, body, *, edition=1):
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 121
    scene.render.fps = 30
    for frame, label in POSES.items():
        scene.timeline_markers.new(label, frame=frame)
        pose(rig, label, edition=edition)
        root = rig.pose.bones["Root"]
        evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        sole = min(v.co.z for v in evaluated.data.vertices)
        root.location = root.bone.matrix_local.to_quaternion().inverted() @ Vector((0, 0, -sole))
        root.keyframe_insert("location", frame=frame)
        for b in rig.pose.bones:
            if b.bone.use_deform:
                b.keyframe_insert("rotation_quaternion", frame=frame, group=b.name)
    act = rig.animation_data.action
    act.name = "Fit | 01 Stand   31 Step   61 Carry   91 Reach"
    act.use_fake_user = True
    scene.frame_set(1)

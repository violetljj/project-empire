"""Retarget the western villager's seven clips to the supplied anatomical rig."""

from math import radians, sqrt

import bpy
from mathutils import Matrix, Quaternion, Vector


CLIPS = ("idle", "walk", "run", "attack", "gather", "build", "death")
MOTION_FPS = 30
SIDES = ("L", "R")
UP = Vector((0, 0, 1))
ARM_BIAS = {
    "L": Quaternion((0, 1, 0), radians(16)),
    "R": Quaternion((0, 1, 0), radians(-17)),
}
GRIP = {
    "Fingers.R": Quaternion((1, 0, 0), radians(-56)),
    "Thumb.R": Quaternion((0, 1, 0), radians(14)),
    "Fingers.L": Quaternion((1, 0, 0), radians(-9)),
}
TOUCH_MARGIN = .004


def _axes(rig):
    return {bone.name: bone.matrix_local.to_quaternion() for bone in rig.data.bones}


def _soles(body, *, feet_only=False):
    floor = min(vertex.co.z for vertex in body.data.vertices)
    height = max(vertex.co.z for vertex in body.data.vertices) - floor
    sole_max = floor + .08 * height
    soles = {side: [] for side in SIDES}
    foot_groups = {group.index: group.name[-1] for group in body.vertex_groups
                   if group.name in {f"{joint}.{side}" for joint in ("Foot","Shin") for side in SIDES}}
    for vertex in body.data.vertices:
        if vertex.co.z > sole_max:
            continue
        if feet_only:
            # A spear ferrule can sit as low as a boot in the bind pose.
            dominant = max(vertex.groups, key=lambda item: item.weight, default=None)
            if dominant is None or dominant.group not in foot_groups:
                continue
            side = foot_groups[dominant.group]
        else:
            side = "L" if vertex.co.x > 0 else "R"
        soles[side].append(vertex.index)
    return soles


def _lowest(pose, indices):
    world = pose.matrix_world
    return min((world @ pose.data.vertices[index].co).z for index in indices)


def _read_clips(path, scene, *, names=CLIPS, feet_only=False):
    existing_objects = set(bpy.data.objects)
    existing_actions = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True)
    imported = set(bpy.data.objects) - existing_objects
    source = next(obj for obj in imported if obj.type == "ARMATURE")
    body = next(obj for obj in imported if obj.type == "MESH" and obj.parent == source)
    soles = _soles(body, feet_only=feet_only)
    hips = source.data.bones["Thigh.L"].head_local.z
    animation = source.animation_data
    tracks = {track.name: track.strips[0] for track in animation.nla_tracks if len(track.strips) == 1}
    for track in animation.nla_tracks:
        track.mute = True
    clips = {}
    rest = _axes(source)
    try:
        for name in names:
            strip = tracks[name]
            animation.action = strip.action
            animation.action_slot = strip.action_slot
            first, last = (round(frame) for frame in (strip.action_frame_start, strip.action_frame_end))
            samples = []
            for frame in range(first, last + 1):
                scene.frame_set(frame)
                poses = {}
                for bone in source.pose.bones:
                    axis = rest[bone.name]
                    rotation = bone.matrix.to_quaternion() @ axis.inverted()
                    translation = axis @ bone.location
                    poses[bone.name] = rotation, translation, bone.scale.copy()
                posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
                contact = {side: _lowest(posed, indices) for side, indices in soles.items()}
                samples.append((frame - first + 1, poses, contact))
            clips[name] = samples
    finally:
        for obj in imported:
            bpy.data.objects.remove(obj, do_unlink=True)
        for action in set(bpy.data.actions) - existing_actions:
            bpy.data.actions.remove(action)
    return clips, hips


def _rotation(name, samples, parent_delta, contact, clip):
    if name == "Spine":
        root = samples["Root"][0]
        lean = root.inverted() @ samples["Chest"][0]
        return root @ Quaternion().slerp(lean, .30)
    if name == "Hand.R" and "WorkTool" in samples:
        twist = samples["Fore.R"][0].inverted() @ samples["WorkTool"][0]
        return parent_delta @ twist
    if name == "WorkTool":
        return parent_delta
    if name.startswith("Foot.") and clip != "death":
        side = name[-1]
        stance = 1 - max(0.0, min(1.0, contact[side] / .022))
        flatten = {"walk": .76, "run": .53}.get(clip, 1.0)
        sole_normal = parent_delta @ UP
        flat = sole_normal.rotation_difference(UP) @ parent_delta
        return parent_delta.slerp(flat, stance * flatten)
    if name in samples:
        delta = samples[name][0]
        stem, _, side = name.partition(".")
        if stem in {"Arm", "Fore"}:
            delta = delta @ ARM_BIAS[side]
        return delta
    return parent_delta @ GRIP.get(name, Quaternion())


def _bake_pose(rig, rest, samples, frame, unit_ratio, previous, contact, clip):
    world_deltas = {}
    for bone in rig.pose.bones:
        name = bone.name
        parent_delta = world_deltas[bone.parent.name] if bone.parent else Quaternion()
        delta = _rotation(name, samples, parent_delta, contact, clip)
        world_deltas[name] = delta
        axis = rest[name]
        local = axis.inverted() @ parent_delta.inverted() @ delta @ axis
        if name in previous:
            local.make_compatible(previous[name])
        previous[name] = local.copy()
        bone.rotation_quaternion = local
        bone.keyframe_insert("rotation_quaternion", frame=frame, group=name)
        if name in {"Root", "Chest", "Thigh.L", "Thigh.R"}:
            bone.location = axis.inverted() @ (unit_ratio * samples[name][1])
            bone.keyframe_insert("location", frame=frame, group=name)
        if name == "Chest":
            spread = sum(samples[name][2] - Vector((1, 1, 1))) / 3.0
            bone.scale = (1 + spread,) * 3
            bone.keyframe_insert("scale", frame=frame, group=name)


def _target_rotation(bone, parent_rotation, rotation):
    offset = bone.parent.bone.matrix_local.to_quaternion().inverted() @ bone.bone.matrix_local.to_quaternion()
    local = offset.inverted() @ parent_rotation.inverted() @ rotation
    local.make_compatible(bone.rotation_quaternion)
    bone.rotation_quaternion = local


def _place_foot(leg, correction):
    thigh, shin, foot = leg
    upper = shin.head - thigh.head
    lower = foot.head - shin.head
    a, b = upper.length, lower.length
    target = foot.head + UP * correction
    direction = (target - thigh.head).normalized()
    distance = max(abs(a - b) + .0001, min(a + b - .0001, (target - thigh.head).length))
    along = (a * a + distance * distance - b * b) / (2 * distance)
    bend = upper - direction * upper.dot(direction)
    if bend.length_squared < 1e-8:
        bend = Vector((direction.x * direction.y, direction.y ** 2 - 1, direction.y * direction.z))
    new_upper = direction * along + bend.normalized() * sqrt(max(0.0, a * a - along * along))
    new_lower = direction * distance - new_upper
    thigh_rotation = upper.rotation_difference(new_upper) @ thigh.matrix.to_quaternion()
    shin_rotation = lower.rotation_difference(new_lower) @ shin.matrix.to_quaternion()
    foot_rotation = foot.matrix.to_quaternion()
    _target_rotation(thigh, thigh.parent.matrix.to_quaternion(), thigh_rotation)
    _target_rotation(shin, thigh_rotation, shin_rotation)
    _target_rotation(foot, shin_rotation, foot_rotation)


def _stance_root(legs, placement):
    """Keep enough knee reach to place both ankles at the recorded sole heights."""
    limits = []
    for side, (thigh, shin, foot) in legs.items():
        upper = shin.head - thigh.head
        lower = foot.head - shin.head
        reach = upper.length + lower.length - .0001
        flat = foot.head - thigh.head
        slack = sqrt(max(0.0, reach ** 2 - flat.x ** 2 - flat.y ** 2))
        limits.append(flat.z + placement[side] + slack)
    mean = sum(placement.values()) / len(placement)
    return min(mean, *limits)


def _floor_keys(rig, body, scene, samples, clip, soles, unit_ratio):
    root = rig.pose.bones["Root"]
    local_up = root.bone.matrix_local.to_quaternion().inverted() @ UP
    legs = {side: tuple(rig.pose.bones[f"{name}.{side}"] for name in ("Thigh", "Shin", "Foot")) for side in SIDES}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for frame, _, contact in samples:
        scene.frame_set(frame)
        posed = body.evaluated_get(depsgraph)
        if clip == "death":
            offset = -_lowest(posed, range(len(body.data.vertices)))
            root.location += local_up * offset
            root.keyframe_insert("location", frame=frame, group="Root")
            continue
        threshold = .002 if clip == "run" and min(contact.values()) > .002 else TOUCH_MARGIN
        floor = {side: height * unit_ratio if height > threshold else 0.0 for side, height in contact.items()}
        placement = {side: floor[side] - _lowest(posed, indices) for side, indices in soles.items()}
        root.location += local_up * _stance_root(legs, placement)
        root.keyframe_insert("location", frame=frame, group="Root")
        bpy.context.view_layer.update()
        for _ in range(2):
            posed = body.evaluated_get(depsgraph)
            for side, indices in soles.items():
                error = floor[side] - _lowest(posed, indices)
                if abs(error) > .00015:
                    _place_foot(legs[side], error)
            bpy.context.view_layer.update()
        for leg in legs.values():
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)


def _curve_interpolation(animation):
    bag = animation.action.layers[0].strips[0].channelbag(animation.action_slot)
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def retarget_villager(rig, body, source_path, *, clips=None, names=CLIPS, feet_only=False):
    """Generate body-bound actions on a +Z-up, -Y-forward unit with applied transforms."""
    scene = bpy.context.scene
    scene.render.fps = MOTION_FPS
    samples, original_hips = (clips if clips is not None
                              else _read_clips(source_path, scene, names=names, feet_only=feet_only))
    rest = _axes(rig)
    ratio = rig.data.bones["Thigh.L"].head_local.z / original_hips
    animation = rig.animation_data_create()
    old_action = animation.action
    animation.action = None
    for track in list(animation.nla_tracks):
        animation.nla_tracks.remove(track)
    if old_action is not None and old_action.name == "Joint range check":
        bpy.data.actions.remove(old_action)
    soles = _soles(body, feet_only=feet_only)
    for name in names:
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"
            bone.matrix_basis = Matrix.Identity(4)
        action = bpy.data.actions.new(name)
        animation.action = action
        previous = {}
        for frame, pose, contact in samples[name]:
            _bake_pose(rig, rest, pose, frame, ratio, previous, contact, name)
        _floor_keys(rig, body, scene, samples[name], name, soles, ratio)
        _curve_interpolation(animation)
        slot = animation.action_slot
        animation.action = None
        track = animation.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 1, action)
        strip.action_slot = slot
        track.mute = True
    scene.frame_set(1)
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return names

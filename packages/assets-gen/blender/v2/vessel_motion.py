"""Animate a hull and its fittings in the waterline coordinate frame (+Z up)."""

from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Vector

from mesh import activate


CLIPS = {"idle": 80, "walk": 48, "gather": 64, "build": 56, "attack": 36, "death": 78}


def make_rig(model, pivots):
    data = bpy.data.armatures.new("Vessel skeleton")
    rig = bpy.data.objects.new("Waterline rig", data)
    bpy.context.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, pivot in [("Hull", (0, 0, 0)), *pivots]:
        bone = data.edit_bones.new(name)
        bone.head = Vector(pivot)
        bone.tail = bone.head + Vector((0, .08, 0))
        if name != "Hull":
            bone.parent = data.edit_bones["Hull"]
    bpy.ops.object.mode_set(mode="OBJECT")
    model.parent = rig
    model.modifiers.new("Rigid hull and working fittings", "ARMATURE").object = rig
    return rig


def recoil(t):
    """Hold, kick on frame 13 of 37, then settle before the clip loops."""
    if t <= .20 or t >= .80:
        return 0.
    fraction = (t - .20) / (1/3 - .20) if t < 1/3 else (.80 - t) / (.80 - 1/3)
    return fraction * fraction * (3 - 2 * fraction)


def hull_pose(clip, t, key, stern_kick):
    angle = tau*t
    if clip == "death":
        # A terminal pose, held by the runtime after the last sample.
        fall = t*t*(3-2*t)
        return (8*fall, 48*fall, -4*fall), (0, .04*fall, -1.7*fall)
    if clip == "attack" and stern_kick is not None:
        kick = recoil(t)
        return (-3.8*kick, 0, 0), (0, stern_kick*kick, 0)
    if clip == "attack" and key == "war_galley":
        kick = recoil(t)
        return (-3.8*kick, 0, 0), (0, .20*kick, 0)
    if clip == "attack" and key == "cannon_galleon":
        kick = recoil(t)
        return (0, -5.5*kick, 0), (-.22*kick, 0, 0)
    pitch, roll, heave = {"idle": (1.8, 2.6, .028), "walk": (4, 5, .066),
                          "gather": (2.3, 5, .04), "build": (2, 3, .027),
                          "attack": (4, 6, .051)}[clip]
    strike = sin(pi*t)**4 if clip == "attack" else 0
    turn = (9 if key == "fishing_boat" else 3) * strike
    return (pitch*sin(angle), roll*sin(angle+.5), turn), (0, -.075*strike, heave*sin(angle))


def fitting_pose(name, clip, t, key, ramp_drop):
    phase = tau*t
    strength = {"idle": .19, "walk": 1., "gather": .68, "build": .48, "attack": 1.24,
                "death": .25*(1-t)}[clip]
    if name.startswith("Oar"):
        if clip != "walk":
            return (0, 0, 0)
        side = -1 if name.startswith("OarL") else 1
        return (0, side*17*strength*sin(phase), side*26*strength*cos(phase))
    if name == "BowRig":
        return (-4*recoil(t) if clip == "attack" else 0, 0, 0)
    if name == "Nozzle":
        return (-7*recoil(t) if clip == "attack" else 1.5*strength*sin(phase), 0, 0)
    if name == "Cargo":
        return (-6*recoil(t), 0, 0) if clip == "attack" else (0, 2*strength*sin(phase), 0)
    if name == "Ramp":
        return ((ramp_drop*(.5-.5*cos(phase)) if clip in ("gather", "build") else 0), 0, 0)
    if name in ("BroadsideR", "BroadsideL"):
        return (0, 0, 0)
    if name.startswith("Sail"):
        return (3*strength*sin(phase), 0, 8*strength*sin(phase+.22))
    if name == "Helm":
        return (0, 0, (15 if clip == "walk" else 8)*sin(phase))
    if name == "Flag":
        return (7*sin(phase), 5*sin(phase+.2), (10+8*strength)*sin(2*phase))
    if name == "Work":
        effort = .5-.5*cos(phase)
        if key == "fishing_boat":
            return (0, (-38 if clip in ("gather", "build") else -5)*effort, 0)
        if key == "cannon_galleon":
            return (0, 0, (90 if clip in ("gather", "build") else 5)*sin(phase))
        return (7*strength*sin(phase), 0, 0)
    raise ValueError(f"Unmapped moving fitting {name}")


def animate(rig, key, scale, stern_kick=None, ramp_drop=0.):
    rig.animation_data_create()
    bones = rig.pose.bones
    for bone in bones:
        bone.rotation_mode = "XYZ"
    for clip, intervals in CLIPS.items():
        action = bpy.data.actions.new(clip)
        action.use_fake_user = True
        rig.animation_data.action = action
        for i in range(intervals+1):
            t = i/intervals
            rotation, offset = hull_pose(clip, t, key, stern_kick)
            hull = bones["Hull"]
            hull.location = Vector(offset) * scale
            hull.keyframe_insert(data_path="location", frame=i+1, group="Hull")
            for bone in bones:
                if bone.name in ("BowRig", "Nozzle", "BroadsideR"):
                    kick = recoil(t) if clip == "attack" else 0.
                    # Starboard fires out to +X. Its fittings and hull both kick to port.
                    offset = (-.14*kick, 0, 0) if bone.name == "BroadsideR" else (0, .14*kick, 0)
                    bone.location = Vector(offset) * scale
                    bone.keyframe_insert(data_path="location", frame=i+1, group=bone.name)
                angles = rotation if bone == hull else fitting_pose(bone.name, clip, t, key, ramp_drop)
                bone.rotation_euler = tuple(radians(a) for a in angles)
                bone.keyframe_insert(data_path="rotation_euler", frame=i+1, group=bone.name)
    rig.animation_data.action = None
    for bone in bones:
        bone.matrix_basis.identity()
        bone.location = (0, 0, 0)
        bone.rotation_euler = (0, 0, 0)
    bpy.context.scene.frame_set(1)

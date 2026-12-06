from math import cos, radians, tau
from bisect import bisect_left

import bpy
from mathutils import Matrix, Quaternion

from villagers.body import GAME_SCALE, select
from villagers.motion import _curve_interpolation, _target_rotation


SIDES = ("L", "R")
# Five transverse construction lines, from turned hem to belt. In game tiles.
HEIGHTS = (.192, .240, .285, .335, .385)
# Front knee allowance, rear allowance, hem hike, crosswise fullness.
CUT = ((.51, -.015, .070, .94),
       (.67, -.020, .050, .97),
       (.94, -.018, .031, 1.02),
       (1.0, -.014, .005, 1.04),
       (.39, -.006, .000, 1.00))


def fit_royal_cloth(rig, coat, mantle, embroidery, ground):
    """A child of each original influence preserves its complete skin in non-walk clips."""
    bindings = {}
    for vertex in coat.data.vertices:
        zone = bisect_left(HEIGHTS, (vertex.co.z-ground)*GAME_SCALE)
        if zone == len(HEIGHTS):
            continue
        for source in vertex.groups:
            if source.weight > 0:
                name = coat.vertex_groups[source.group].name
                bindings.setdefault((zone, name), []).append((vertex.index, source.weight))

    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for side in SIDES:
        thigh = rig.data.edit_bones["Thigh."+side]
        proxy = rig.data.edit_bones.new("RoyalMantle."+side)
        proxy.head, proxy.tail, proxy.roll = thigh.head.copy(), thigh.tail.copy(), thigh.roll
        proxy.parent = thigh
    for zone, name in bindings:
        proxy = rig.data.edit_bones.new(f"RoyalGore{zone}.{name}")
        # World-aligned rest axes let all panels use one distortion-free elliptical
        # cross section, including the inner turned seam and its outer fabric.
        proxy.head, proxy.tail = (0,0,0), (0,.10,0)
        proxy.parent = rig.data.edit_bones[name]
    bpy.ops.object.mode_set(mode="OBJECT")

    for side in SIDES:
        for piece in (mantle, embroidery):
            piece.vertex_groups["Thigh."+side].name = "RoyalMantle."+side
    for (zone, name), weighted in bindings.items():
        proxy = coat.vertex_groups.new(name=f"RoyalGore{zone}.{name}")
        coat.vertex_groups[name].remove([index for index, _ in weighted])
        for index, weight in weighted:
            proxy.add([index], weight, "REPLACE")


def step_cloth(rig):
    scene = bpy.context.scene
    animation = rig.animation_data
    strip = animation.nla_tracks["walk"].strips[0]
    animation.action, animation.action_slot = strip.action, strip.action_slot
    period = round(strip.action_frame_end-strip.action_frame_start)
    bones = rig.pose.bones
    gores = [(bone, int(bone.name[9])) for bone in bones if bone.name.startswith("RoyalGore")]

    def skin(bone):
        return bone.matrix @ bone.bone.matrix_local.inverted()

    legs = {side: [] for side in SIDES}
    for tick in range(period):
        scene.frame_set(1+tick)
        for side in SIDES:
            legs[side].append(skin(bones["Thigh."+side]).to_quaternion())

    for tick in range(period+1):
        scene.frame_set(1+tick)
        torso = skin(bones["Spine"])
        wind = Quaternion((1,0,0), radians(13-3*cos(2*tau*tick/period)))
        for side, turns in legs.items():
            thigh = bones["Thigh."+side]
            mantle = bones["RoyalMantle."+side]
            delta = wind @ torso.to_quaternion().slerp(turns[(tick-2)%period], .16)
            _target_rotation(mantle, thigh.matrix.to_quaternion(),
                             delta @ mantle.bone.matrix_local.to_quaternion())
            mantle.keyframe_insert("rotation_quaternion", frame=1+tick, group=mantle.name)

        # Carry the front wool up and over the advancing knee rather than kicking
        # the whole hem sideways with the thigh. The back stays under the mantle.
        knee = bones["Pelvis"].head.y-min(bones["Shin."+side].head.y for side in SIDES)
        cross_sections = []
        for reach, back, lift, width in CUT:
            front = reach*max(.04, knee-.025)
            section = Matrix.Diagonal((width, 1+(front+back)/.15, 1., 1.))
            section.translation = (0, (back-front)/2, lift)
            cross_sections.append(torso @ section)
        for bone, zone in gores:
            bone.matrix_basis = bone.bone.convert_local_to_pose(
                cross_sections[zone] @ bone.bone.matrix_local, bone.bone.matrix_local,
                parent_matrix=bone.parent.matrix, parent_matrix_local=bone.parent.bone.matrix_local,
                invert=True)
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(channel, frame=1+tick, group=bone.name)
    _curve_interpolation(animation)
    animation.action = None
    for bone, _ in gores:
        bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)

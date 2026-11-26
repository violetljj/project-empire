"""Hand-keyed performances for the imperial siege miniature, authored at 24 fps."""

from math import radians, sin, tau

import bpy
from mathutils import Matrix

from unit_motion import ground_fall


WHEELS = ("WheelFrontL", "WheelFrontR", "WheelRearL", "WheelRearR")


def animate_trebuchet(rig):
    scene = bpy.context.scene
    scene.render.fps = 24
    animation = rig.animation_data_create()
    bones = rig.pose.bones

    def reset_pose():
        animation.action = None
        for bone in bones:
            bone.rotation_mode = "XYZ"
            bone.matrix_basis = Matrix.Identity(4)

    def start(name):
        reset_pose()
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        animation.action = action

    def turn(joint, frame, pitch=0, roll=0, yaw=0):
        bone = bones[joint]
        bone.rotation_euler = tuple(radians(angle) for angle in (pitch, roll, yaw))
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=joint)

    def move(joint, frame, x=0, y=0, z=0):
        bone = bones[joint]
        bone.location = (x, y, z)
        bone.keyframe_insert(data_path="location", frame=frame, group=joint)

    def suspended(frame, pitch, chest_swing, pouch_swing):
        # Both ornaments inherit the arm; author their visible swing in the frame of the tower.
        turn("Arm", frame, pitch)
        turn("Counterweight", frame, chest_swing - pitch)
        turn("Sling", frame, pouch_swing - pitch)

    def standards(frame, fold, gust):
        turn("BannerL", frame, fold + .65 * gust, -.60 * gust, .37 * gust)
        turn("BannerR", frame, fold + .40 * gust, .85 * gust, -.50 * gust)

    def travel_pose(frame, folded, sway=0, jolt=0):
        # One set of end poses for pack → walk → unpack, including the drum and both flags.
        suspended(frame, -35 * folded + 1.4 * jolt,
                  5 * folded + 3.5 * sway, -33 * folded + 8 * sway)
        standards(frame, -43 * folded, 9 * sway + 2 * jolt)
        turn("Drum", frame, -78 * folded + 3 * jolt)
        turn("Chassis", frame, .45 * jolt, .60 * sway)

    start("idle")
    for frame, breeze, afterswing in ((1, 0, 0), (10, .72, .25), (22, -.48, .83),
                                    (33, .86, -.58), (42, -.31, .21), (49, 0, 0)):
        standards(frame, 1.7 * afterswing, 13 * breeze)
        suspended(frame, 0, 1.5 * afterswing, 6 * breeze)

    for name in ("pack", "unpack"):
        start(name)
        # Reverse the same pose sequence so both clips hand over exactly at the rig pivots.
        for frame, folded in ((1, 0), (5, .05), (11, .27), (20, .78),
                              (26, 1), (30, 1)):
            travel_pose(frame if name == "pack" else 31 - frame, folded)

    start("walk")
    for step in range(9):
        frame = 1 + 3 * step
        phase = tau * step / 8
        travel_pose(frame, 1, sin(phase), sin(2 * phase))
        for joint in WHEELS:
            turn(joint, frame, 45 * step)
    # Export short forward quaternion arcs across 180°; cubic Euler tangents reverse a wheel.
    channelbag = animation.action.layers[0].strips[0].channelbag(animation.action_slot)
    for curve in channelbag.fcurves:
        if curve.group.name in WHEELS:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    ground_fall(rig, 25)

    # Each row is a drawn silhouette. The heavy chest settles first and the narrow
    # sling and banner tails follow through for several more frames.
    attack = (
        (1, 0, 0, 0, 0, 0), (9, -17, 3, -6, 4, -23), (16, -28, 5, -10, 6, -48),
        (21, -28, 1, -6, 3, -48), (25, 36, -15, -39, -14, 26),
        (28, 31, -7, 19, -23, 20), (33, 18, 9, 27, 15, 10),
        (39, -3, 3, -13, -8, -3), (44, 0, -2, 5, 4, 0), (49, 0, 0, 0, 0, 0),
    )
    fire = (
        (1, 0, 0, 0, 0, 0), (6, -16, 3, -5, 4, -27), (8, -18, 3, -7, 5, -30),
        (12, 36, -14, -36, -17, 26), (15, 26, -3, 24, -21, 14),
        (20, 7, 7, 15, 13, 4), (25, -1, -2, -8, -5, -1), (30, 0, 0, 0, 0, 0),
    )
    for name, poses in (("attack", attack), ("fire", fire)):
        start(name)
        for frame, pitch, chest, pouch, flutter, drum in poses:
            suspended(frame, pitch, chest, pouch)
            standards(frame, 0, flutter)
            turn("Drum", frame, drum)

    start("death")
    # The painted tower tips onto its flank as one rigid carving. The final hold
    # lets a one-shot playback keep the broken silhouette on the battlefield.
    for frame, topple, impact in ((1, 0, 0), (8, .07, -.08), (15, .37, .10),
                                  (21, .89, .80), (24, 1, 1), (28, .94, .44),
                                  (34, 1, .78), (40, 1, .72), (46, 1, .72)):
        turn("Crown", frame, 6 * topple, 87 * topple, 7 * topple)
        move("Crown", frame, x=.085 * topple, y=.036 * impact)
        turn("Chassis", frame, 3 * impact, 5 * topple)
        for joint in WHEELS:
            side = 1 if joint.endswith("R") else -1
            pitch = 19 if joint.startswith("WheelFront") else -11
            turn(joint, frame, pitch * topple, side * 56 * topple)
        suspended(frame, -35 * topple, 11 * impact, -29 * impact)
        standards(frame, 48 * topple, 26 * impact)
        turn("Drum", frame, -93 * topple)
    ground_fall(rig, 46)
    reset_pose()
    scene.frame_set(1)

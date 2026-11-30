"""Animate the shared Blackwood bind poses, keeping bows and their strings together."""

from math import cos, pi, sin, tau

import bpy
from mathutils import Quaternion, Vector

from unit_ground_actions import ground_stance
from unit_mounted_motion import BEATS, hoof_binds, mounted_attack, plant
from unit_motion import Pose, STRIKE, attack, idle, work


def walking(pose, role):
    last = 37
    armed = role in ("archer", "spearman", "shield_swordsman")
    for f in range(1, last + 1, 3):
        theta = tau * ((f - 1) % (last - 1)) / (last - 1)
        sway = sin(theta)
        pose.move("Root", f, .008 * sway, z=-.025 + .005 * cos(2 * theta))
        pose.turn("Root", f, 0, .7 * sway, 2.0 * sway)
        pose.turn("Chest", f, 5 + 1.2 * cos(2 * theta), -1.5 * sway, -6.0 * sway)
        pose.turn("Head", f, -3.5, .6 * sway, 4.1 * sway)
        if role != "archer":
            for side, sign in (("L", -1), ("R", 1)):
                arm = sign * (11 if armed else 23) * sway
                pose.turn(f"Arm.{side}", f, arm)
                pose.turn(f"Fore.{side}", f, -arm * .56 - (2 if armed else 8))

    def steps(frame, side):
        phase = ((frame - 1) / (last - 1) + (.5 if side == "L" else 0)) % 1
        if phase < .61:
            return 0, -.108 + .216 * phase / .61, 0
        lift = (phase - .61) / .39
        return 0, .108 * cos(pi * lift), .062 * sin(pi * lift) ** 2

    ground_stance(pose, last, steps)
    return last


def running(pose, role):
    last = 25
    hands_free = role == "villager"
    for f in range(1, last + 1, 2):
        theta = tau * ((f - 1) % (last - 1)) / (last - 1)
        sway = sin(theta)
        pose.move("Root", f, .012 * sway, z=-.018 - .025 * cos(2 * theta))
        pose.turn("Root", f, 2, 2.9 * sway, -4.5 * sway)
        pose.turn("Chest", f, 13, -3.5 * sway, 8.5 * sway)
        pose.turn("Head", f, -10.5, 1.2 * sway, -4.5 * sway)
        if role != "archer":
            for side, sign in (("L", -1), ("R", 1)):
                swing = sign * (23 if hands_free else 15) * sway
                pose.turn(f"Arm.{side}", f, swing - (7 if hands_free else 2))
                pose.turn(f"Fore.{side}", f, -swing * .61 - (6 if hands_free else 3))

    def steps(frame, side):
        phase = ((frame - 1) / (last - 1) + (.5 if side == "L" else 0)) % 1
        if phase < .43:
            return 0, -.167 + .334 * phase / .43, 0
        swing = (phase - .43) / .57
        return 0, .167 * cos(pi * swing), .109 * sin(pi * swing) ** 2

    ground_stance(pose, last, steps)
    return last


def walk_mount(pose):
    last = 37
    # The lateral four-beat walk keeps a support hoof through the cycle.
    feet = {"Hind.R": 0, "Front.R": .25, "Hind.L": .50, "Front.L": .75}
    binds = hoof_binds(pose)
    for frame in range(1, last + 1):
        t = ((frame - 1) % (last - 1)) / (last - 1)
        theta = tau * t
        pitch = 2.1 * cos(2 * theta - .3)
        surge, heave = .009 * cos(2 * theta), -.019 + .008 * sin(2 * theta)
        pose.move("Withers", frame, y=surge, z=heave)
        pose.turn("Withers", frame, pitch)
        pose.turn("HorseHead", frame, -5 * sin(2 * theta), 0, 1.5 * sin(theta))
        pose.turn("Tail", frame, 8 * sin(theta + .2), 0, 11 * sin(theta))
        pose.turn("Chest", frame, -pitch * .7, 1.8 * sin(theta), 0)
        pose.turn("Head", frame, pitch * .4, -1.6 * sin(theta), 0)
        for name, phase in feet.items():
            u = (t - phase) % 1
            lift = sin(pi * (u - .62) / .38) ** 2 if u > .62 else 0
            stride = -cos(pi * u / .62) if u < .62 else cos(pi * (u - .62) / .38)
            depth = binds[name][-1]
            plant(pose, name, frame, binds[name], pitch, surge, heave, stride * .20 * depth, .14 * depth * lift)
    return last


def run_mount(pose, role):
    pony = role == "steppe_mangudai"
    last = 23 if pony else 27
    binds = hoof_binds(pose)
    for frame in range(1, last + 1):
        t = ((frame - 1) % (last - 1)) / (last - 1)
        theta = tau * t
        pitch = (-5.1 if pony else -4.4) * cos(theta - .47)
        surge = -.013 * sin(theta)
        heave = -.024 + .014 * (1 - cos(theta))
        flight = .033 * sin(pi * (t - .86) / .14) ** 2 if t > .86 else 0
        pose.move("Root", frame, z=flight)
        pose.move("Withers", frame, y=surge, z=heave)
        pose.turn("Withers", frame, pitch)
        pose.turn("HorseHead", frame, 10 * sin(theta - .82), 0, 1.5 * cos(theta))
        pose.turn("Tail", frame, -7 - 12 * cos(theta - .73), 0, 19 * sin(theta - .8))
        for name, beat in BEATS:
            u = (t - beat) % 1
            stance = .34 if pony else .38
            recovery = max(0, (u - stance) / (1 - stance))
            lift = sin(pi * recovery) ** 2
            sweep = -1 + 2 * u / stance if u < stance else cos(pi * recovery)
            distance = binds[name][-1]
            hoof_rise = distance * (.175 if pony else .155) * lift
            # Keep the planted carpus and hock close to extension. A gradual fold
            # through recovery avoids crushing the weighted knee crease.
            bend = (3 + 36 * lift) if name.startswith("Front") else (-4 - 33 * lift)
            plant(pose, name, frame, binds[name], pitch, surge, heave, .28 * distance * sweep, hoof_rise, bend)
        post = .5 - .5 * cos(theta - .48)
        pose.move("Chest", frame, y=-.010 * post, z=.019 * post)
        pose.turn("Chest", frame, 7 - 1.10 * pitch, 1.8 * cos(theta - .33), -3.0 * sin(theta))
        pose.turn("Head", frame, -4 + .54 * pitch, -.9 * cos(theta), 2.2 * sin(theta))
        for side in ("L", "R"):
            pose.move(f"Thigh.{side}", frame, y=-.010 * post, z=.019 * post)
            pose.turn(f"Thigh.{side}", frame, -5 * post)
            pose.turn(f"Shin.{side}", frame, 8 * post)
        if not pony:
            give = cos(theta - .62)
            pose.turn("Arm.L", frame, 4.1 * give)
            pose.turn("Fore.L", frame, -3.6 * give)
            pose.turn("Arm.R", frame, 5.7 * cos(theta - .91))
            pose.turn("Fore.R", frame, -3.4 * cos(theta - 1.10))
    return last


def place_hand(pose, frame, side, grip, target):
    upper, lower = (pose.bones[f"{name}.{side}"] for name in ("Arm", "Fore"))
    origin = upper.bone.head_local
    a = lower.bone.head_local - origin
    b = grip - lower.bone.head_local
    toward = target - origin
    ray = toward.normalized()
    pole = a - ray * ray.dot(a)
    if pole.length_squared < 1e-8:
        side_axis = Vector((1 if side == "L" else -1, 0, 0))
        pole = side_axis - ray * ray.dot(side_axis)
    reach = min(a.length + b.length - .0001, max(abs(a.length - b.length) + .0001, toward.length))
    along = (reach * reach + a.length_squared - b.length_squared) / (2 * reach)
    raise_elbow = max(0, a.length_squared - along * along) ** .5
    upper_arm = ray * along + pole.normalized() * raise_elbow
    forearm = ray * reach - upper_arm
    q = a.rotation_difference(upper_arm)
    r = b.rotation_difference(forearm)
    pose.key(upper.name, "rotation_euler", frame, q.to_euler("XYZ"))
    pose.key(lower.name, "rotation_euler", frame, (q.inverted() @ r).to_euler("XYZ"))
    return r


def shoot(pose, mounted, grips, height, shift):
    palms = {side: point + Vector((0, 0, height)) + shift for side, point in grips.items()}
    for frame, draw, release in STRIKE:
        aim = min(1, draw + release)
        pose.turn("Chest", frame, -5 * aim, 4 * aim, -17 * aim)
        pose.turn("Head", frame, 3 * aim, 0, 19 * aim)
        left = palms["L"] + Vector((-.047 * aim, -.110 * aim, .092 * aim))
        right = palms["R"] + Vector((-.067 * draw, .052 * draw + .030 * release, .112 * draw + .065 * release))
        wrist = place_hand(pose, frame, "L", palms["L"], left)
        place_hand(pose, frame, "R", palms["R"], right)
        cant = Quaternion((0, 1, 0), -.18 * aim)
        pose.key("BowGrip", "rotation_euler", frame, (wrist.inverted() @ cant).to_euler("XYZ"))
    last = STRIKE[-1][0]
    if mounted:
        mounted_attack(pose, "steppe_mangudai", STRIKE)
    else:
        ground_stance(pose, last)
    return last


def follow_bowstring(pose, grips, height, shift, last):
    bow, hand = (pose.bones[name] for name in ("BowGrip", "Fore.R"))
    point = grips["R"] + Vector((0, 0, height)) + shift
    hold = hand.bone.matrix_local.inverted() @ point
    neutral = bow.bone.matrix_local.inverted() @ point
    tips = [(pose.bones[name], bow.bone.matrix_local.inverted() @ pose.bones[name].bone.head_local)
            for name in ("UpperString", "LowerString")]
    for frame in range(1, last + 1):
        bpy.context.scene.frame_set(frame)
        contact = bow.matrix.inverted() @ (hand.matrix @ hold)
        blend = 1 if frame < 15 else max(0, 1 - (frame - 14) / 2)
        if frame > 20:
            blend = (frame - 20) / (last - 20)
        end = neutral.lerp(contact, blend)
        for bone, tip in tips:
            rest, pull = neutral - tip, end - tip
            pose.key(bone.name, "rotation_euler", frame, rest.rotation_difference(pull).to_euler("XYZ"))
            pose.key(bone.name, "scale", frame, (pull.length / rest.length,) * 3)


def sword_swing(pose):
    last = 35
    for f, wind, hit in ((1, 0, 0), (6, .41, 0), (12, 1, 0), (15, .76, .19),
                         (19, 0, 1), (22, 0, .90), (29, 0, .28), (last, 0, 0)):
        pose.move("Root", f, -.013 * wind + .016 * hit, .023 * wind - .052 * hit, -.022 * (wind + hit))
        pose.turn("Chest", f, -8 * wind + 14 * hit, -4 * wind + 9 * hit, -36 * wind + 24 * hit)
        pose.turn("Arm.R", f, -54 * wind - 22 * hit, -18 * wind + 10 * hit, -26 * wind + 24 * hit)
        pose.turn("Fore.R", f, -29 * wind + 56 * hit, -14 * wind + 12 * hit)
        pose.turn("Arm.L", f, -12 * wind - 17 * hit, 4 * wind - 8 * hit)
        pose.turn("Head", f, 3 * wind - 9 * hit, 2 * wind - 7 * hit, 21 * wind - 11 * hit)

    def advance(frame, side):
        if side == "R" or frame < 9:
            return 0, 0, 0
        if frame < 19:
            t = (frame - 9) / 10
            return 0, -.083 * (.5 - .5 * cos(pi * t)), .025 * sin(pi * t) ** 2
        t = (frame - 19) / (last - 19)
        return 0, -.083 * (.5 + .5 * cos(pi * t)), .022 * sin(pi * t) ** 2

    ground_stance(pose, last, advance)
    return last


def collapse(pose, mounted):
    last = 43 if mounted else 35
    for f, support, roll in ((1, 0, 0), (7, .40, .01), (13, 1, .15), (19, .73, .62),
                              (25, .47, 1), (31, .24, .98), (last, .24, 1)):
        pose.turn("Root", f, 13 * support + 6 * roll, (81 if mounted else 86) * roll, -11 * roll)
        pose.move("Root", f, -.071 * roll, -.037 * roll, -.031 * support)
        pose.turn("Chest", f, 14 * support + 11 * roll, 6 * roll, 16 * roll)
        pose.turn("Head", f, -9 * support - 22 * roll, 7 * roll, -8 * roll)
        pose.turn("Arm.R", f, -15 * support + 37 * roll, -13 * roll)
        pose.turn("Fore.R", f, 21 * roll, 39 * roll)
        pose.turn("Arm.L", f, -30 * support + 25 * roll, 8 * roll)
        pose.turn("Thigh.R", f, 30 * support - 18 * roll)
        pose.turn("Shin.R", f, 43 * support + 17 * roll)
        pose.turn("Thigh.L", f, -19 * support + 16 * roll)
        pose.turn("Shin.L", f, 38 * support + 14 * roll)
        if mounted:
            pose.turn("Withers", f, 3.5 * support + 5.0 * roll)
            pose.turn("HorseHead", f, 23 * support + 10 * roll, -13 * roll, -8 * roll)
            pose.turn("Tail", f, -8 * support + 19 * roll, 0, 28 * roll)
            for name, _ in BEATS:
                side = -1 if name.endswith(".R") else 1
                front = name.startswith("Front")
                pose.turn(name, f, (21 if front else -25) * support + side * 11 * roll)
                pose.turn(f"{name}.lower", f, (52 if front else -45) * support + (9 if front else -25) * roll)
    return last


def ground_collapse(pose, last):
    """Ground the falling pose using equipment as well as the weighted body."""
    objects = [obj for obj in pose.rig.children if obj.type == "MESH"]
    root = pose.bones["Root"]
    frames = []
    for f in range(1, last + 1):
        bpy.context.scene.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        lowest = min(v.co.z for obj in objects for v in obj.evaluated_get(deps).data.vertices)
        frames.append((f, (*root.location[:2], root.location.z - lowest)))
    for f, location in frames:
        pose.key("Root", "location", f, location)


def hold_work_recovery(pose, scale):
    data = pose.rig.animation_data
    curves = data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            key.co.x = 1 + (key.co.x - 1) * scale
        curve.update()


def animate(rig, role, height, grips, shift):
    mounted = height > 0
    clips = ("idle", "walk", "run", "attack", "death")
    if role == "villager":
        clips += ("gather", "build")
    bpy.context.scene.render.fps = 24
    rig.animation_data_create()
    pose = Pose(rig)
    for action in clips:
        pose.begin(action)
        if action == "idle":
            idle(pose, role, mounted)
            last = 73
        elif action == "walk":
            last = walk_mount(pose) if mounted else walking(pose, role)
        elif action == "run":
            last = run_mount(pose, role) if mounted else running(pose, role)
        elif action == "attack":
            if role in ("archer", "steppe_mangudai"):
                last = shoot(pose, mounted, grips, height, shift)
                follow_bowstring(pose, grips, height, shift, last)
            elif role == "shield_swordsman":
                last = sword_swing(pose)
            else:
                attack(pose, "scout_cavalry" if mounted else role, mounted)
                last = STRIKE[-1][0]
        elif action == "death":
            last = collapse(pose, mounted)
        else:
            work(pose, action == "build")
            last = 31 if action == "build" else STRIKE[-1][0]
        for i in range(5):
            theta = tau * i / 4
            pose.turn("Pennant", round(1 + (last - 1) * i / 4),
                      4 * sin(theta), 5.5 * sin(theta), 5.0 * (1 - cos(theta)))
        pose.ease()
        if action == "death":
            ground_collapse(pose, last)
            pose.ease()
        elif action in ("build", "gather"):
            hold_work_recovery(pose, 1.30 if action == "build" else 1.25)
            pose.ease()
    pose.clear()
    bpy.context.scene.frame_set(1)
    return clips

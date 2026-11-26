"""Pose libraries for the six rigid-weight characters. Actions export on a single armature."""

from math import cos, pi, radians, sin

import bpy
from mathutils import Matrix, Vector


def ground_fall(rig, last_frame):
    """Keep the contact point on the ground as it moves from feet to equipment/body."""
    mesh = next(child for child in rig.children if child.type == "MESH")
    root = rig.pose.bones["Root"]
    adjustments = []
    for frame in range(1,last_frame+1):
        bpy.context.scene.frame_set(frame)
        posed = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        ground = min(v.co.z for v in posed.data.vertices)
        adjustments.append((frame, root.location.z-ground))
    for frame, height in adjustments:
        root.location.z = height
        root.keyframe_insert(data_path="location", frame=frame, group="Root")


def animate_archer_contact(rig):
    """Bake the two ends of the string against the animated fingers during contact."""
    from hero_figures import ARCHER_GRIP, ARCHER_STRING_JOIN

    bones = rig.pose.bones
    hand, bow = bones["Fore.R"], bones["Fore.L"]
    origin = bones["Root"].bone.head_local
    hand_grip = hand.bone.matrix_local.inverted() @ (origin + Vector(ARCHER_GRIP))
    bow_inverse = bow.bone.matrix_local.inverted()
    neutral = bow_inverse @ (origin + Vector(ARCHER_STRING_JOIN))
    tips = [(bones[name], bow_inverse @ bones[name].bone.head_local)
            for name in ("UpperString", "LowerString")]

    for frame in range(1, 31):
        bpy.context.scene.frame_set(frame)
        grip = bow.matrix.inverted() @ (hand.matrix @ hand_grip)
        contact = min(1., max(0., (frame-1)/8), max(0., (20-frame)/3))
        target = neutral.lerp(grip, contact * contact * (3 - 2 * contact))
        for bone, tip in tips:
            rest, posed = neutral-tip, target-tip
            bone.rotation_euler = rest.rotation_difference(posed).to_euler("XYZ")
            # Both halves lie along their local Z axes in the bind pose.
            bone.scale = (1., 1., posed.length/rest.length)
            bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
            bone.keyframe_insert(data_path="scale", frame=frame, group=bone.name)


def animate_unit(rig, kind, mounted):
    scene = bpy.context.scene
    scene.render.fps = 24
    rig.animation_data_create()
    bones = rig.pose.bones

    def start(name):
        rig.animation_data.action = None
        for bone in bones:
            bone.rotation_mode = "XYZ"
            bone.matrix_basis = Matrix.Identity(4)
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action

    def turn(name, frame, x=0, y=0, z=0):
        bone = bones[name]
        bone.rotation_euler = tuple(radians(v) for v in (x,y,z))
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=name)

    def move(name, frame, x=0, y=0, z=0):
        bone = bones[name]
        bone.location = (x,y,z)
        bone.keyframe_insert(data_path="location", frame=frame, group=name)

    start("idle")
    for frame, breath, glance in [(1,0,0),(13,1,1),(25,0,.3),(37,.55,-.8),(49,0,0)]:
        turn("Chest",frame,-2.4*breath,0,1.7*glance)
        turn("Head",frame,1.0*breath,0,7.5*glance)
        turn("Fore.R",frame,2.5*breath)
        if mounted:
            turn("HorseHead",frame,-3.5*breath,0,-3*glance)
            turn("Tail",frame,3*breath,7*glance)

    start("walk")
    for step in range(9):
        frame = 1 + step*3
        phase = step*pi/4
        if mounted:
            for station, offset in [("Front",0),("Hind",pi+.30)]:
                for suffix, side_offset in [("R",0),("L",pi-.14)]:
                    t = phase + offset + side_offset
                    leg = station+"."+suffix
                    turn(leg,frame,27*sin(t))
                    bend = max(0,cos(t))*(30 if station=="Front" else -31)
                    turn(leg+".lower",frame,bend)
            move("Withers",frame,z=.013*(1-cos(phase*2)))
            turn("HorseHead",frame,3.8*sin(phase*2))
            turn("Tail",frame,-8*cos(phase*2))
            turn("Chest",frame,3*sin(phase*2))
            turn("Arm.R",frame,-4*sin(phase*2))
        else:
            move("Chest",frame,z=.008*(1-cos(phase*2)))
            turn("Chest",frame,1,0,4*cos(phase))
            turn("Head",frame,-1,0,-3*cos(phase))
            for direction, suffix in [(-1,"R"),(1,"L")]:
                turn("Thigh."+suffix,frame,direction*25*sin(phase))
                turn("Shin."+suffix,frame,20*max(0, direction*cos(phase)))
                turn("Arm."+suffix,frame,-direction*12*sin(phase))

    start("attack")
    if kind == "archer":
        # Raise, draw through the chest, hold for a beat, release, lower.
        for frame, lift, draw in [(1,0,0),(7,.8,.1),(14,1,1),(17,1,1),(19,.97,-.12),(30,0,0)]:
            turn("Chest",frame,-4*lift,0,-22*lift)
            turn("Head",frame,3*lift,0,18*lift)
            turn("Arm.L",frame,-54*lift,0,8*lift)
            turn("Fore.L",frame,43*lift)
            turn("Arm.R",frame,-30*lift-25*draw,-39*draw,-52*draw)
            turn("Fore.R",frame,-37*draw,-25*draw,53*draw)
        animate_archer_contact(rig)
    elif kind in {"scout_cavalry","spearman"}:
        for frame, aim, drive in [(1,0,0),(8,1,-.3),(14,1,1),(17,1,.85),(29,0,0)]:
            turn("Chest",frame,7*drive,0,10*aim)
            turn("Arm.R",frame,-43*aim-32*drive)
            turn("Fore.R",frame,93*aim)
            turn("Arm.L",frame,-11*aim)
            if mounted:
                turn("HorseHead",frame,-6*drive)
    else:
        for frame, wind, hit in [(1,0,0),(9,1,0),(14,.1,1),(18,0,.7),(29,0,0)]:
            turn("Chest",frame,-9*wind+12*hit,0,-19*wind+19*hit)
            turn("Arm.R",frame,-105*wind-32*hit,7*wind,15*hit)
            turn("Fore.R",frame,-17*wind+76*hit)
            turn("Arm.L",frame,-18*wind-8*hit)
            turn("Head",frame,5*wind-7*hit,0,10*wind)
            if mounted:
                turn("HorseHead",frame,-5*wind+4*hit)

    start("death")
    for frame, t, drag in [(1,0,0),(7,.12,-.05),(15,.56,.21),(22,1,1),(28,.96,.92),(34,.97,.94)]:
        turn("Root",frame,6*t,88*t,-4*t)
        move("Root",frame,z=(.135 if mounted else .111)*t)
        turn("Chest",frame,14*drag,0,11*drag)
        turn("Head",frame,-18*drag)
        turn("Arm.R",frame,32*drag,-16*drag)
        if mounted:
            turn("HorseHead",frame,14*drag,0,-9*drag)
            for suffix, sign in [("L",1),("R",-1)]:
                turn("Front."+suffix,frame,sign*28*drag)
                turn("Hind."+suffix,frame,-sign*29*drag)
        else:
            turn("Thigh.R",frame,-24*drag)
            turn("Shin.R",frame,43*drag)
            turn("Thigh.L",frame,13*drag)
    ground_fall(rig,34)
    if kind == "villager":
        start("gather")
        for frame, bend, lift in [(1,0,0),(9,.7,1),(16,1,0),(21,.9,.05),(33,0,0)]:
            turn("Chest",frame,26*bend)
            turn("Head",frame,14*bend)
            turn("Arm.R",frame,-78*lift-19*bend)
            turn("Fore.R",frame,-16*lift+73*bend)
            turn("Arm.L",frame,-35*bend)
        start("build")
        for frame, lift, tap in [(1,0,0),(7,1,0),(11,0,1),(16,.72,0),(20,0,1),(27,0,0)]:
            turn("Chest",frame,9*tap,0,-6*lift)
            turn("Arm.R",frame,-86*lift-33*tap)
            turn("Fore.R",frame,68*tap)
            turn("Arm.L",frame,-22*tap)
            turn("Head",frame,5*tap)

    rig.animation_data.action = None
    for bone in bones:
        bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)

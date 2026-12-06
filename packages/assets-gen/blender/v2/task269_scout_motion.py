"""30 Hz support-phase targets for an authored scout's horse and seated rider."""
from math import cos, pi, sin, tau

import bpy

from unit_motion import Pose, idle
from unit_mounted_motion import BEATS, hoof_binds, mounted_attack, plant
from units_motion import collapse, ground_collapse


# Unformed desktop scout: 145 milli/tick, +10% Steppe cavalry, rounded to
# 160 milli/tick at 20 ticks/s. The flank formation bonus is not baked in.
SCOUT_SPEED = 3.20
WALK_FRAMES = 12
ATTACK = ((0,0,0),(5,.36,0),(11,1,0),(14,.55,.25),(17,0,1),
          (20,0,.88),(26,0,.27),(33,0,0))


def gait(pose, running, speed=SCOUT_SPEED):
    frames = 16 if running else WALK_FRAMES
    support = .27 if running else .32
    distance = speed * frames / 30
    beats = BEATS if running else (("Hind.R",0),("Front.L",.035),("Hind.L",.50),("Front.R",.535))
    binds = hoof_binds(pose)
    for frame in range(frames + 1):
        t = (frame % frames) / frames
        angle = tau*t
        if running:
            pitch = -4.6*cos(angle-.42)
            surge = -.014*sin(angle)
            heave = -.048+.021*(1-cos(angle))
            post = .5-.5*cos(angle-.5)
        else:
            pitch = 1.7*cos(2*angle-.24)
            surge = .006*sin(2*angle)
            heave = -.041-.010*cos(2*angle-.32)
            post = .5-.5*cos(2*angle-.30)
        pose.move("Withers",frame,y=surge,z=heave)
        pose.turn("Withers",frame,pitch)
        pose.turn("HorseNeck",frame,-.6*pitch)
        pose.turn("HorseHead",frame,(6.8 if running else 3.6)*sin((1 if running else 2)*angle-.58))
        pose.turn("Tail",frame,-3-6*cos(angle),0,(16 if running else 9)*sin(angle-.45))
        pose.turn("Chest",frame,(5 if running else 2)-.83*pitch,1.4*sin(angle),-2.4*sin(angle))
        pose.turn("Head",frame,-1+.36*pitch,-sin(angle),2.3*sin(angle))
        pose.turn("Arm.R",frame,3.8*cos(angle-.7))
        pose.turn("Fore.R",frame,-3.1*cos(angle-.85))
        for name, beat in beats:
            u = (t-beat)%1
            if u < support:
                offset = distance*(u-support/2)
                rise = 0
            else:
                swing = (u-support)/(1-support)
                # The toe moves continuously through the instant of lift/landing.
                cycle = swing-sin(tau*swing)/tau
                offset = distance*(u-support/2-cycle)
                rise = sin(pi*swing)**2
            # Roll the fetlock as it leaves the ground, not during weight bearing.
            knee = 3+36*rise if name.startswith("Front") else -4-31*rise
            plant(pose,name,frame,binds[name],pitch,surge,heave,offset,
                  (.108 if running else .072)*rise,knee)
        pose.move("Chest",frame,y=-.004*post,z=.007*post)
    pose.ease()


def mount_swing(pose):
    # A scouting cut to the rider's right, not the long thrust of an armored lancer.
    for f,wind,hit in ATTACK:
        pose.turn("Chest",f,-4*wind+9*hit,-4*wind+6*hit,-20*wind+16*hit)
        pose.turn("Arm.R",f,-24*wind+18*hit,17*wind-11*hit,-20*wind-25*hit)
        pose.turn("Fore.R",f,-17*wind+20*hit,9*wind-22*hit,8*wind)
        pose.turn("Hand.R",f,7*wind-21*hit,2*wind,-10*hit)
        pose.turn("Head",f,2*wind-5*hit,0,9*wind-10*hit)
        pose.turn("Arm.L",f,-4*wind+3*hit)
    mounted_attack(pose,"scout_cavalry",ATTACK)
    pose.ease()


def shift_24hz_to_30hz(action):
    bag = action.layers[0].strips[0].channelbag(action.slots[0])
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.co.x = (key.co.x-1)*1.25
        curve.update()


def motions(rig, speed=SCOUT_SPEED):
    bpy.context.scene.render.fps=30
    rig.animation_data_create()
    p=Pose(rig)
    p.begin("idle")
    idle(p,"scout_cavalry",True)
    p.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    for name in ("walk","run"):
        p.begin(name)
        gait(p,name=="run",speed)
    p.begin("attack")
    mount_swing(p)
    p.begin("death")
    last=collapse(p,True)
    p.ease()
    ground_collapse(p,last)
    p.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    p.clear()
    bpy.context.scene.frame_set(0)

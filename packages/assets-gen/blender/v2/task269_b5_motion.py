"""Two-handed carried silhouettes, with the visible string midpoint animated on both halves."""
from math import radians, sin, tau

import bpy
from mathutils import Quaternion, Vector

from task269_core_archer_motion import key, segment
from villagers.body import GAME_SCALE, ease
from villagers.motion import _curve_interpolation, _place_end


def cradle(rig, model, gun):
    anim = rig.animation_data
    bones = rig.pose.bones
    stock = bones["DisplayStock"]
    chest = bones["Chest"]
    fore = Vector((0,-1,0))
    up = Vector((0,0,1))
    arms = {s:tuple(bones[k+"."+s] for k in ("Arm","Fore","Hand")) for s in ("L","R")}
    palms = {s:arms[s][-1].bone.matrix_local.inverted() @ Vector(rig[label+"_grip_point"])
             for s,label in (("L","left"),("R","right"))}
    groups = {g.index for g in model.vertex_groups if g.name.startswith(("Display","Prod.","Cord."))}
    prop_surface = [v.co.copy() for v in model.data.vertices if any(g.group in groups for g in v.groups)]
    for clip in ("idle","walk","run","attack","death"):
        strip=anim.nla_tracks[clip].strips[0]
        anim.action,anim.action_slot=strip.action,strip.action_slot
        previous={}
        first,last=map(round,strip.action.frame_range)
        for frame in range(first,last+1):
            bpy.context.scene.frame_set(frame)
            phase=(frame-first)/(last-first)
            aim=kick=catch=draw=0.
            if clip=="attack":
                aim=ease(.06,.40,phase)*(1-ease(.61,.95,phase))
                kick=ease(.48,.54,phase)*(1-ease(.54,.75,phase))
                catch=ease(.04,.19,phase)*(1-ease(.30,.42,phase))
                draw=ease(.09,.32,phase)*(1-ease(.49,.56,phase))
            bob=sin(tau*phase)*(.006 if clip=="run" else .002 if clip=="idle" else 0.)
            # Trail the prop across the dyed vest when carried, then point out of the torso in aim.
            yaw = radians(22*(1-aim)+3*aim)
            pitch = radians(22*(1-aim)+3*aim-(9 if gun else 4)*kick)
            rotation = Quaternion(up,yaw) @ Quaternion(Vector((1,0,0)),pitch)
            stock.rotation_quaternion = stock.bone.matrix_local.to_quaternion().inverted() @ rotation @ stock.bone.matrix_local.to_quaternion()
            shift=Vector((0,-.010*aim+.019*kick,.034*aim+bob))
            if gun:
                # Present the grip in front of the quilt instead of burying the rear
                # palm inside it. The support hand stays near the wood, behind the metal.
                shift+=Vector((-.010,-.052,0))
            stock.location=stock.bone.matrix_local.to_quaternion().inverted()@shift
            bpy.context.view_layer.update()
            delta=stock.matrix@stock.bone.matrix_local.inverted()
            if clip=="death":
                # Keep the fallen body on its authored support, but let the prop settle on
                # the floor. In this clip the cord is slack, so all parts share the stock transform.
                depth = min((delta@p).z for p in prop_surface)
                if depth<.0003:
                    axes = chest.matrix@chest.bone.matrix_local.inverted()@stock.bone.matrix_local
                    stock.location += axes.to_3x3().inverted()@(up*(.0003-depth))
                    bpy.context.view_layer.update()
                    delta=stock.matrix@stock.bone.matrix_local.inverted()
            key(stock,frame,("location","rotation_quaternion"))
            center=stock.bone.head_local
            def at(forward,height=0,across=0):
                return delta@(center+GAME_SCALE*Vector((across,-forward,height)))
            for side,arm in arms.items():
                left = side=="L"
                if gun:
                    target=at(.147,-.036,.023) if left else at(-.059,-.031,-.042)
                else:
                    target=at(.225,-.032,-.002) if left else at(-.12,-.030,-.018)
                if not gun and not left:
                    target=target.lerp(at(.211-.235*draw,.075,-.020),catch)
                hand=arm[-1]
                rest=hand.bone.matrix_local.to_quaternion()
                direction=(hand.bone.tail_local-hand.bone.head_local).normalized()
                fingers=Vector((-.17 if left else .14,-.78,-.48)).normalized()
                hand_turn=delta.to_quaternion()@direction.rotation_difference(fingers)@rest
                wrist=target-hand_turn@palms[side]
                pole=chest.matrix.to_quaternion()@chest.bone.matrix_local.to_quaternion().inverted()@Vector((.85 if left else -.85,.28,-.93))
                _place_end(arm,wrist,pole=pole,end_rotation=hand_turn)
                for bone in arm:
                    if bone.name in previous:
                        bone.rotation_quaternion.make_compatible(previous[bone.name])
                    previous[bone.name]=bone.rotation_quaternion.copy()
                    key(bone,frame,("rotation_quaternion",))
            if not gun:
                nock=at(.214-.238*draw,.055)
                for side in ("L","R"):
                    prod=bones["Prod."+side]
                    base=delta@prod.bone.head_local
                    tip=delta@prod.bone.tail_local+delta.to_quaternion()@Vector((0,.020*draw,0))
                    segment(prod,base,tip,previous,stretch=True)
                    key(prod,frame,("location","rotation_quaternion","scale"))
                    cord=bones["Cord."+side]
                    segment(cord,tip,nock,previous)
                    key(cord,frame,("location","rotation_quaternion","scale"))
                bolt=bones["DisplayBolt"]
                release=ease(.50,.62,phase) if clip=="attack" else 0.
                # The runtime supplies the missile. Keep this one bolt only until it clears the prop.
                radius=max(.006,1-ease(.54,.64,phase)) if clip=="attack" else 1.
                axis=delta.to_quaternion()@fore
                start=nock+axis*.10*release
                segment(bolt,start,start+axis*bolt.bone.length*radius,previous,radius=radius)
                key(bolt,frame,("location","rotation_quaternion","scale"))
        _curve_interpolation(anim)
        anim.action=None
    bpy.context.scene.frame_set(1)

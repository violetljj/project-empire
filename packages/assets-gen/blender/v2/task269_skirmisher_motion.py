"""Fit a moving-ground contact cycle and a visible throw/rearm to the old five tracks."""
from math import cos,pi,sin

import bpy
from mathutils import Quaternion, Vector

from villagers.body import ease
from villagers.motion import _curve_interpolation, _lowest, _place_end, _soles, _target_rotation

SPEED = 1.92             # 96 millitiles / 50-ms simulation tick
WALK_INTERVALS = 20      # 180 steps/minute at a fixed 30 fps; one same-foot cycle
STRIDE = SPEED*WALK_INTERVALS/30
PLANT = .35              # alternate 7-frame plants and 3-frame flight transitions


def gait(phase):
    if phase <= PLANT:
        return STRIDE*(phase-.5*PLANT),0
    swing = (phase-PLANT)/(1-PLANT)
    # Smooth toe-off and pickup: the shoe initially continues backwards and approaches
    # the next touchdown already travelling at the belt speed, rather than reversing there.
    smooth = swing*swing*(3-2*swing)
    offset = STRIDE*(PLANT*(.5-smooth)+(1-PLANT)*swing*(1-swing)*(1-2*swing))
    return offset,.130*sin(pi*swing)**1.05


def fit_walk(rig,body,strip):
    scene = bpy.context.scene
    anim = rig.animation_data
    old_first,old_last = anim.action.frame_range
    bag = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
    for curve in bag.fcurves:
        for key in curve.keyframe_points:
            key.co.x = 1+(key.co.x-old_first)*WALK_INTERVALS/(old_last-old_first)
        curve.update()
    strip.action_frame_end = 1+WALK_INTERVALS
    strip.frame_end = 1+WALK_INTERVALS
    root = rig.pose.bones["Root"]
    legs = {s:tuple(rig.pose.bones[f"{n}.{s}"] for n in ("Thigh","Shin","Foot")) for s in ("L","R")}
    soles = _soles(body,feet_only=True)
    patches = {s:[i for i in indices if body.data.vertices[i].co.z < .012] for s,indices in soles.items()}
    rest = {s:sum(body.data.vertices[i].co.y for i in patch)/len(patch) for s,patch in patches.items()}
    graph = bpy.context.evaluated_depsgraph_get()
    samples = []
    scene.frame_set(1)
    steady = {n:rig.pose.bones[n].rotation_quaternion.copy()
              for n in ("Spine","Chest","Clavicle.L","Arm.L","Fore.L","Hand.L")}
    for index in range(WALK_INTERVALS+1):
        frame = index+1
        scene.frame_set(frame)
        for n,home in steady.items():
            bone = rig.pose.bones[n]
            bone.rotation_quaternion = home.slerp(bone.rotation_quaternion,.22)
            bone.keyframe_insert("rotation_quaternion",frame=frame,group=n)
        bpy.context.view_layer.update()
        targets,heights,along_targets = {},{},{}
        for side,leg in legs.items():
            phase = (index/WALK_INTERVALS + (.5 if side=="R" else 0))%1
            along,z = gait(phase)
            target = leg[-1].bone.head_local+Vector((0,along,z))
            targets[side],heights[side],along_targets[side] = target,z,rest[side]+along
        # Hold a low, nearly level seat through the spring phase: the knees gather
        # under it in flight instead of pulling the torso down to meet their reach.
        pelvis = rig.pose.bones["Pelvis"]
        height = .251+.007*cos(4*pi*(index/WALK_INTERVALS-.44))
        root.location += root.bone.matrix_local.to_quaternion().inverted()@Vector((0,0,height-pelvis.head.z))
        root.keyframe_insert("location",frame=frame,group="Root")
        bpy.context.view_layer.update()
        for side,leg in legs.items():
            _place_end(leg,targets[side],pole=Vector((0,-1,.1)),
                       end_rotation=leg[-1].bone.matrix_local.to_quaternion())
        bpy.context.view_layer.update()
        for _ in range(4):
            deformed = body.evaluated_get(graph)
            for side,leg in legs.items():
                dz = heights[side]-_lowest(deformed,soles[side])
                patch = patches[side]
                y = sum(deformed.data.vertices[i].co.y for i in patch)/len(patch)
                _place_end(leg,leg[-1].head+Vector((0,along_targets[side]-y,dz)),pole=Vector((0,-1,.1)),
                           end_rotation=leg[-1].bone.matrix_local.to_quaternion())
            bpy.context.view_layer.update()
        deformed = body.evaluated_get(graph)
        for side,leg in legs.items():
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
            if heights[side] < .00001:
                # All sole vertices share this planted orientation. Track a fixed vertex,
                # not the lowest-vertex identity (which can change as a mesh deforms).
                patch = patches[side]
                y = sum(deformed.data.vertices[i].co.y for i in patch)/len(patch)
                samples.append((index,side,round(index*SPEED/30-y,5),
                                round(_lowest(deformed,soles[side]),5)))
    for side in legs:
        print(f"[skirmisher] walk stance (frame0, side, world forward, sole height) {side}: "
              f"{[s for s in samples if s[1]==side]}",flush=True)
    _curve_interpolation(anim)


def arc(phase,keys):
    for (a,point),(b,next_point) in zip(keys,keys[1:]):
        if phase <= b:
            return Vector(point).normalized().slerp(Vector(next_point).normalized(),ease(a,b,phase))
    return Vector(keys[-1][1])


READY = ((-.41,.035,-.91),(-.15,-.89,.42),(-.53,-.75,.40))
CAST = (
    (0,READY),
    (.27,((-.73,.61,.31),(-.33,.03,.94),(-.20,-.94,.29))),
    (.39,((-.68,.65,.34),(-.29,.29,.91),(-.13,-.98,.14))),
    (.56,((-.29,-.90,.27),(-.16,-.96,.20),(-.12,-.99,.08))),
    (.65,((-.34,-.90,-.21),(-.21,-.96,-.10),(-.20,-.98,-.01))),
    (.84,((-.62,.20,-.10),(-.35,-.17,.91),(-.34,-.69,.64))),
    (1,READY))


def fit_carry(rig,carry,name):
    scene = bpy.context.scene
    anim = rig.animation_data
    first,last = (round(v) for v in anim.action.frame_range)
    arm,elbow,hand = [rig.pose.bones[n+".R"] for n in ("Arm","Fore","Hand")]
    prop = rig.pose.bones["Javelin"]
    # A body's shoulder, elbow and palm need a common roll reference. Passing an IK pole
    # through the reaching wrist gave the old elbow two valid, opposite twist solutions.
    rest_axes = (elbow.bone.head_local-arm.bone.head_local,
                 hand.bone.head_local-elbow.bone.head_local,carry)
    keys = [[(p,v[j]) for p,v in CAST] for j in range(3)]
    previous = {}
    for frame in range(first,last+1):
        scene.frame_set(frame)
        phase = (frame-first)/(last-first)
        for j,bone in enumerate((arm,elbow,hand)):
            direction = arc(phase,keys[j]) if name=="attack" else Vector(READY[j])
            if name in ("walk","run"):
                swing = .53 if name=="walk" else 1
                direction.y += swing*(.08 if j==1 else .12)*sin(2*pi*phase)
                direction.z += swing*.035*cos(2*pi*phase)
            elif name=="idle":
                direction.z += .025*sin(2*pi*phase)
            target = rest_axes[j].rotation_difference(direction)@bone.bone.matrix_local.to_quaternion()
            _target_rotation(bone,bone.parent.matrix.to_quaternion(),target)
            if j in previous:
                q = bone.rotation_quaternion.copy()
                q.make_compatible(previous[j])
                bone.rotation_quaternion = q
            previous[j] = bone.rotation_quaternion.copy()
            bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
            bpy.context.view_layer.update()
        # Reduce radial thickness only during the visual projectile handoff. The fitted
        # shaft's longitudinal dimension never shortens, including interpolated frames.
        flash = ease(.54,.60,phase)*(1-ease(.79,.86,phase)) if name=="attack" else 0
        width = 1-.999*flash
        prop.scale = (width,1,width)
        prop.keyframe_insert("scale",frame=frame,group=prop.name)
    _curve_interpolation(anim)


def animate(rig,body,carry):
    anim = rig.animation_data
    for clip in ("idle","walk","run","attack"):
        strip = anim.nla_tracks[clip].strips[0]
        anim.action,anim.action_slot = strip.action,strip.action_slot
        if clip=="walk":
            fit_walk(rig,body,strip)
        fit_carry(rig,carry,clip)
        anim.action = None
    for bone in rig.pose.bones:
        bone.scale = (1,1,1)
        bone.rotation_quaternion = Quaternion()
    print(f"[skirmisher] walk: {WALK_INTERVALS+1} samples; {SPEED} tiles/s, {STRIDE:.3f} tiles/cycle",flush=True)

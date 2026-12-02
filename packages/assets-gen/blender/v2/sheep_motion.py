"""In-place four-beat walk, grazing and a planted one-shot fall."""

from math import acos, atan2, cos, hypot, pi, sin, tau

import bpy
from mathutils import Matrix

CLIPS = {"idle": 60, "walk": 22, "run": 16, "gather": 88, "death": 32}
PHASE = {"HindL": 0, "ForeL": .23, "HindR": .50, "ForeR": .73}


def eased(t):
    t = max(0,min(1,t))
    return t*t*(3-2*t)


def clamp(value, low, high):
    return max(low,min(high,value))


def folded_leg(pose, name, stance, y, z, tip):
    _,hip,hip_z,knee,knee_z,ankle,ankle_z = stance
    first = hypot(knee-hip,knee_z-hip_z)
    second = hypot(ankle-knee,ankle_z-knee_z)
    target = clamp(hypot(y-hip,z-hip_z),abs(first-second)+.001,first+second-.001)
    toward = atan2(z-hip_z,y-hip)
    spread = acos(clamp((first*first+target*target-second*second)/(2*first*target),-1,1))
    rest_angles = atan2(knee_z-hip_z,knee-hip), atan2(ankle_z-knee_z,ankle-knee)
    knee_direction = -1 if rest_angles[0] < atan2(ankle_z-hip_z,ankle-hip) else 1
    proximal = toward+knee_direction*spread
    distal = atan2(target*sin(toward)-first*sin(proximal),target*cos(toward)-first*cos(proximal))
    hip_rotation, shin_rotation = proximal-rest_angles[0], distal-rest_angles[1]
    pose[name].rotation_euler.x = hip_rotation
    pose[name+"Shin"].rotation_euler.x = shin_rotation-hip_rotation
    pose[name+"Hoof"].rotation_euler.x = tip-shin_rotation


def rest_motion(pose, phase):
    breath = sin(2*phase)
    pose["Torso"].scale = (1+.006*breath,1,1+.010*breath)
    pose["Neck"].rotation_euler = (.033*sin(phase),.014*sin(2*phase),.036*sin(phase+.2))
    pose["Head"].rotation_euler.x = .023*cos(phase)
    pose["Jaw"].rotation_euler.x = -.023*(.5+.5*sin(phase*5))**3
    pose["EarL"].rotation_euler.z = .19*max(0,sin(phase+.45))**6
    pose["EarR"].rotation_euler.z = -.17*max(0,sin(phase-1.08))**6
    pose["Tail"].rotation_euler.y = .075*sin(2*phase)


def walk_motion(pose, t, legs, scale):
    phase = tau*t
    rise = scale*(-.014+.008*(1-cos(phase*4))/2)
    pose["Torso"].location.z = rise
    pose["Neck"].rotation_euler.x = .063*sin(phase*2+.46)
    pose["Head"].rotation_euler.x = -.036*sin(phase*2+.46)
    pose["Tail"].rotation_euler.y = .12*sin(phase+.5)
    if bell := pose.get("Bell"):
        bell.rotation_euler.x = .20*sin(phase*2-.77)
    pose["EarL"].rotation_euler.y = .090*sin(phase*2)
    pose["EarR"].rotation_euler.y = -.090*sin(phase*2-1.2)
    for name,stance in legs.items():
        offset = (t+PHASE[name])%1
        stance_end = .61
        step = scale*(.078 if name.startswith("Fore") else .091)
        ankle, ankle_z = stance[-2:]
        if offset < stance_end:
            y = ankle+step*(2*offset/stance_end-1)
            z, tip = ankle_z-rise, 0
        else:
            swing = (offset-stance_end)/(1-stance_end)
            y = ankle+step*(1-2*eased(swing))
            z = ankle_z-rise+scale*.066*sin(pi*swing)**1.35
            tip = -.19*sin(tau*swing)
        folded_leg(pose,name,stance,y,z,tip)


def run_motion(pose, t, legs, scale):
    phase = tau*t
    rise = scale*(-.028+.066*(1-cos(phase*2))/2)
    pose["Torso"].location.z = rise
    pose["Neck"].rotation_euler.x = .13*sin(phase+.25)
    pose["Head"].rotation_euler.x = -.09*sin(phase+.25)
    pose["Tail"].rotation_euler.x = .14*sin(phase+.8)
    shifts = {"ForeL": 0, "ForeR": .09, "HindL": .50, "HindR": .59}
    for name, stance in legs.items():
        offset = (t + shifts[name]) % 1
        ankle, ankle_z = stance[-2:]
        stride = scale*(.126 if name.startswith("Fore") else .138)
        if offset < .35:
            y = ankle + stride*(2*offset/.35 - 1)
            z, tip = ankle_z - rise, 0
        else:
            swing = (offset - .35)/.65
            y = ankle + stride*(1 - 2*eased(swing))
            z = ankle_z - rise + scale*.125*sin(pi*swing)**1.25
            tip = -.30*sin(tau*swing)
        folded_leg(pose, name, stance, y, z, tip)


def graze_motion(pose, t, neck_pitch):
    down = eased(t/.24)*eased((1-t)/.24)
    searching = sin(tau*2*t)
    pose["Neck"].rotation_euler = (neck_pitch*down+.024*searching*down,0,.10*searching*down)
    pose["Head"].rotation_euler.x = .15*down+.027*down*sin(tau*5*t)
    pose["Jaw"].rotation_euler.x = -.074*down*(.5+.5*sin(tau*10*t))
    if bell := pose.get("Bell"):
        bell.rotation_euler.x = -1.22*down+.13*searching*down
    pose["EarL"].rotation_euler.z = .115*down*searching
    pose["EarR"].rotation_euler.z = -.12*down*sin(tau*2*t+.9)


def fall_motion(pose, t, legs, scale):
    buckle = eased((t-.03)/.40)
    roll = eased((t-.24)/.55)
    pose["Torso"].rotation_euler = (.075*buckle,-1.55*roll,-.13*roll)
    pose["Torso"].location.x = scale*.21*roll
    pose["Neck"].rotation_euler = (.47*buckle-.33*roll, .19*roll, -.11*roll)
    pose["Head"].rotation_euler.x = -.14*buckle+.39*roll
    pose["EarL"].rotation_euler.y = .28*roll
    pose["EarR"].rotation_euler.y = -.29*roll
    if bell := pose.get("Bell"):
        bell.rotation_euler.x = -.23*roll
    for name,stance in legs.items():
        fore = name.startswith("Fore")
        _,_,hip_z,_,_,ankle,ankle_z = stance
        shift = scale*(.085 if fore else -.074)
        inside = 1.0 if name.endswith("L") else .88
        folded_leg(pose,name,stance,ankle+shift*buckle,
                   ankle_z+(hip_z-scale*.085-ankle_z)*buckle*inside, -.22*buckle)


def clear_pose(pose):
    for bone in pose:
        bone.matrix_basis = Matrix.Identity(4)


def animate_sheep(rig, model, *, legs, scale, neck_pitch):
    scene = bpy.context.scene
    pose = rig.pose.bones
    for bone in pose:
        bone.rotation_mode = "XYZ"
    rig.animation_data_create()
    for name,length in CLIPS.items():
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action
        for sample in range(length+1):
            t = sample/length
            clear_pose(pose)
            if name == "idle":
                rest_motion(pose,tau*t)
            elif name == "walk":
                walk_motion(pose,t,legs,scale)
            elif name == "run":
                run_motion(pose,t,legs,scale)
            elif name == "gather":
                graze_motion(pose,t,neck_pitch)
            else:
                fall_motion(pose,t,legs,scale)
                bpy.context.view_layer.update()
                posed = model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
                pose["Torso"].location.z -= min(vertex.co.z for vertex in posed.vertices)
            frame = sample+1
            for bone in pose:
                bone.keyframe_insert("rotation_euler",frame=frame,group=bone.name)
            pose["Torso"].keyframe_insert("location",frame=frame,group="Torso")
            pose["Torso"].keyframe_insert("scale",frame=frame,group="Torso")
    rig.animation_data.action = None
    clear_pose(pose)
    scene.frame_set(1)
    return tuple(CLIPS)

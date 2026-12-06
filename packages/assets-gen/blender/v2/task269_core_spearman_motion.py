"""Marching-ground contacts and preservation of the released anatomical rig's other clips."""

from math import cos, sqrt, tau

import bpy
from mathutils import Vector

from regiment_rig import retain_streams
from single_mesh import Glb
from task269_militia import STANCE, WALK_INTERVALS, SPEED as LEVY_SPEED, ankle_offset
from villagers.motion import SIDES, UP, _curve_interpolation, _lowest, _place_end, _soles


SPEED = 2.00  # 100 milli-tiles per tick, 20 Hz; ordinary unmodified Move.


def march(rig,body):
    scene = bpy.context.scene
    anim = rig.animation_data
    strip = anim.nla_tracks["walk"].strips[0]
    anim.action,anim.action_slot = strip.action,strip.action_slot
    root = rig.pose.bones["Root"]
    local_up = root.bone.matrix_local.to_quaternion().inverted() @ UP
    legs = {s:tuple(rig.pose.bones[f"{k}.{s}"] for k in ("Thigh","Shin","Foot")) for s in SIDES}
    soles = _soles(body,feet_only=True)
    patches = {s:[i for i in indices if body.data.vertices[i].co.z < .012] for s,indices in soles.items()}
    centers = {s:sum(body.data.vertices[i].co.y for i in p)/len(p) for s,p in patches.items()}
    contacts = []
    for tick in range(WALK_INTERVALS+1):
        scene.frame_set(1+tick)
        poses,limits = {},[]
        for s,(thigh,shin,foot) in legs.items():
            phase = (tick/WALK_INTERVALS + (.5 if s == "L" else 0))%1
            back,lift = ankle_offset(phase)
            back *= SPEED/LEVY_SPEED
            # The quicker pikeman rolls clear of the floor more promptly at either
            # end of flight, without changing the crown of the swing or the leg reach.
            lift = .089*(lift/.089)**.63
            ankle = foot.bone.head_local+Vector((0,back,lift))
            poses[s] = ankle,centers[s]+back,lift
            reach = (shin.head-thigh.head).length+(foot.head-shin.head).length-.004
            d = thigh.head-ankle
            limits.append(root.head.z+sqrt(max(0,reach*reach-d.x*d.x-d.y*d.y))-d.z)
        bob = .007*(1-cos(2*tau*(tick/WALK_INTERVALS-STANCE/2)))
        contacts.append((poses,min(limits),bob))
    base = min(limit-bob for _,limit,bob in contacts)
    scene.frame_set(1)
    steady = {name:rig.pose.bones[name].rotation_quaternion.copy()
              for name in ("Spine","Chest","Clavicle.R","Arm.R","Fore.R","Hand.R")}
    arm = tuple(rig.pose.bones[f"{joint}.R"] for joint in ("Arm","Fore","Hand"))
    graph = bpy.context.evaluated_depsgraph_get()
    for frame,(poses,_,bob) in enumerate(contacts,1):
        scene.frame_set(frame)
        root.location += local_up*(base+bob-root.head.z)
        root.keyframe_insert("location",frame=frame,group="Root")
        for name,home in steady.items():
            bone = rig.pose.bones[name]
            bone.rotation_quaternion = home.slerp(bone.rotation_quaternion,.38)
            bone.keyframe_insert("rotation_quaternion",frame=frame,group=name)
        bpy.context.view_layer.update()
        # Hiking the elbow carries the butt clear of both boots during the lowered
        # suspension. Keep the wrist orientation: shaft and fingertips rise as one.
        _place_end(arm,arm[-1].head+Vector((-.005,-.042,.086)),pole=Vector((-.20,.32,-1)))
        for bone in arm:
            bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
        for side,leg in legs.items():
            _place_end(leg,poses[side][0],pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
        bpy.context.view_layer.update()
        for _ in range(2):
            mesh = body.evaluated_get(graph)
            for side,leg in legs.items():
                _,target_y,height = poses[side]
                y = sum(mesh.data.vertices[i].co.y for i in patches[side])/len(patches[side])
                shift = Vector((0,target_y-y,height-_lowest(mesh,soles[side])))
                _place_end(leg,leg[-1].head+shift,pole=Vector((0,-1,.05)),end_rotation=leg[-1].bone.matrix_local.to_quaternion())
            bpy.context.view_layer.update()
        for leg in legs.values():
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
    _curve_interpolation(anim)
    anim.action = None
    scene.frame_set(1)


def retain_other_actions(raw,reference):
    """Transfer raw accessor streams, not a Blender re-sample of cyclic or held poses."""
    out,old = Glb(raw),Glb(reference)
    retain_streams(out)
    nodes = {n["name"]:i for i,n in enumerate(out.document["nodes"])}
    accessors = {}
    def transfer(index):
        if index not in accessors:
            a = old.source_accessors[index].copy()
            view = a["bufferView"]
            properties = {k:v for k,v in old.source_views[view].items() if k not in ("buffer","byteOffset","byteLength")}
            a["bufferView"] = out.append(old.view(view),**properties)
            accessors[index] = len(out.document["accessors"])
            out.document["accessors"].append(a)
        return accessors[index]
    for action in old.document["animations"]:
        if action["name"] == "walk":
            continue
        for sampler in action["samplers"]:
            sampler["input"] = transfer(sampler["input"])
            sampler["output"] = transfer(sampler["output"])
        for channel in action["channels"]:
            node = old.document["nodes"][channel["target"]["node"]]["name"]
            channel["target"]["node"] = nodes[node]
        out.document["animations"].append(action)
    out.write(raw)

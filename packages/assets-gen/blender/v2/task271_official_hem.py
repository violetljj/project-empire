"""Let the sewn ends of the patrol robe travel over (not through) the advancing knee."""
from math import sqrt
import bpy
from mathutils import Matrix, Vector
from villagers.body import GAME_SCALE, select
from villagers.motion import _curve_interpolation


# Rest heights in the costume's metres; actual ring dimensions in game tiles.
# The first band includes BOTH sides of the turned hem.
COURSES=((.64,.59,.101,.071,.070),(.79,.72,.100,.072,.069),
         (.92,.84,.098,.070,.064),(1.00,.963,.085,.064,.057),
         (1.075,1.048,.076,.059,.053))


def attach(rig, pieces):
    groups={}
    for obj in pieces:
        for vertex in obj.data.vertices:
            zone=next((i for i,course in enumerate(COURSES) if vertex.co.z<course[0]),None)
            if zone is None:
                continue
            for weight in vertex.groups:
                if weight.weight:
                    name=obj.vertex_groups[weight.group].name
                    groups.setdefault((zone,name),{}).setdefault(obj,[]).append((vertex.index,weight.weight))
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for zone,name in groups:
        bone=rig.data.edit_bones.new(f"CourtGore{zone}.{name}")
        bone.head,bone.tail=(0,0,0),(0,.10,0)
        bone.parent=rig.data.edit_bones[name]
    bpy.ops.object.mode_set(mode="OBJECT")
    for (zone,name),pieces in groups.items():
        for obj,items in pieces.items():
            target=obj.vertex_groups.new(name=f"CourtGore{zone}.{name}")
            obj.vertex_groups[name].remove([i for i,_ in items])
            for i,w in items:
                target.add([i],w,"REPLACE")


def walk(rig):
    scene,anim=bpy.context.scene,rig.animation_data
    strip=anim.nla_tracks["walk"].strips[0]
    anim.action,anim.action_slot=strip.action,strip.action_slot
    bones=rig.pose.bones
    gores=[(b,int(b.name[9])) for b in bones if b.name.startswith("CourtGore")]
    spine=bones["Spine"]
    for frame in range(1,round(strip.action_frame_end)+1):
        scene.frame_set(frame)
        torso=spine.matrix@spine.bone.matrix_local.inverted()
        local=torso.inverted()
        legs=[[local@bones[f"{joint}.{side}"].head for joint in ("Thigh","Shin","Foot")]
              for side in ("L","R")]
        transforms=[]
        for region,(_,height,rx,front,back) in enumerate(COURSES):
            y0=.012
            h=height*GAME_SCALE
            # Hit-test the outer cloth course against two padded capsules at its
            # actual worn height, in torso space. The two legs therefore fit the
            # same fabric ring; the back does not mirror the leading knee.
            lift=(.027,.022,.012,.004,0)[region]
            f,b=front,back
            for leg in legs:
                for a,c in zip(leg,leg[1:]):
                    reach=.038
                    # A course is a strip, not a line. Include its two sewn
                    # boundaries so a near-horizontal thigh cannot emerge
                    # between adjacent sampled heights during the handover.
                    for offset in (-.047,-.023,0.,.023,.047):
                        level=h+lift+offset
                        if level<min(a.z,c.z)-reach or level>max(a.z,c.z)+reach:
                            continue
                        dz=c.z-a.z
                        t=max(0.,min(1.,(level-a.z)/dz)) if abs(dz)>.0001 else .5
                        pt=a.lerp(c,t)
                        radius=sqrt(max(0.,reach*reach-(level-pt.z)**2))
                        radial=sqrt(max(.25,1-(abs(pt.x)/(rx*1.15))**2))
                        f=max(f,(y0-pt.y+radius+.012)/radial)
                        b=max(b,(pt.y-y0+radius+.012)/radial)
            # Keep the waist inside its belt; the lower courses fan out freely.
            allowance=(1,1,1,.80,.12)[region]
            f=front+max(0.,f-front)*allowance
            b=back+(.030+max(0.,b-back))*allowance
            scale=(f+b)/(front+back)
            warp=Matrix.Diagonal((1+.19*allowance,scale,1.,1.))
            warp.translation=Vector((0,y0-f-scale*(y0-front),lift))
            transforms.append(torso@warp)
        for bone,zone in gores:
            bone.matrix_basis=bone.bone.convert_local_to_pose(
                transforms[zone]@bone.bone.matrix_local,bone.bone.matrix_local,
                parent_matrix=bone.parent.matrix,parent_matrix_local=bone.parent.bone.matrix_local,
                invert=True)
            for channel in ("location","rotation_quaternion","scale"):
                bone.keyframe_insert(channel,frame=frame,group=bone.name)
    _curve_interpolation(anim)
    anim.action=None
    for bone,_ in gores:
        bone.matrix_basis=Matrix.Identity(4)
    scene.frame_set(1)

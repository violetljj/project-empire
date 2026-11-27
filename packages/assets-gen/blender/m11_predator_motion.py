"""A planted four-beat gait and species-specific, keyed strikes on the predator rig."""

from math import acos, atan2, cos, hypot, pi, sin, tau

import bpy
from mathutils import Matrix


def animate(rig,kind,size):
    bones=rig.pose.bones
    bpy.context.scene.render.fps=24
    rig.animation_data_create()
    for bone in bones: bone.rotation_mode='XYZ'
    boar=kind=='wild_boar'
    bear=kind=='brown_bear'
    cat=kind=='desert_lion'

    def key(name,channel,value,f):
        bone=bones[name]
        setattr(bone,channel,value)
        bone.keyframe_insert(channel,frame=f,group=name)

    def turn(name,x,y,z,f):
        key(name,'rotation_euler',(x,y,z),f)

    def move(name,x,y,z,f):
        key(name,'location',(x*size,y*size,z*size),f)

    def begin(name):
        for bone in bones: bone.matrix_basis=Matrix.Identity(4)
        action=bpy.data.actions.new(name)
        action.use_fake_user=True
        rig.animation_data.action=action

    begin('idle')
    for j in range(17):
        t=tau*(j%16)/16
        f=1+j*5
        breath=.011*sin(t)
        key('Spine','scale',(1+breath,1,1+.6*breath),f)
        turn('Neck',(.08 if boar else .04)*sin(t),0,.105*sin(t),f)
        turn('Head',.041*cos(2*t),.037*sin(t),.082*sin(t+.38),f)
        turn('Tail',.06*sin(t),0,(.08 if bear else .14)*sin(t),f)
        turn('TailTip',.07*cos(t+.20),0,.18*sin(t-.52),f)
        for s,ear in ((-1,'EarL'),(1,'EarR')):
            flick=max(0,cos(t+s*.77))**6
            turn(ear,.13*flick,s*.23*flick,s*.15*flick,f)

    begin('walk')
    duration=34 if bear else 26 if boar else 23
    stride=(.100 if boar or bear else .143)*size
    for j in range(17):
        t=tau*(j%16)/16
        f=1+j*duration/16
        bob=(-.017+.010*cos(2*t))*size
        key('Root','location',(0,0,bob),f)
        turn('Spine',.017*cos(2*t),.025*cos(t),.026*sin(t),f)
        turn('Neck',.06*sin(2*t),0,-.033*sin(t),f)
        turn('Head',.038*cos(2*t),0,-.025*sin(t),f)
        turn('Tail',.08*sin(2*t),0,.15*cos(t),f)
        turn('TailTip',.11*sin(2*t-.32),0,.23*cos(t-.48),f)
        for s,side in ((-1,'L'),(1,'R')):
            for fore in (True,False):
                name=('Fore' if fore else 'Hind')+side
                phase=t+(0 if s<0 else pi)+(0 if fore else pi+.44)
                lift=max(0,-sin(phase))
                hip,knee,ankle=(bones[b].bone.head_local for b in (name,name+'Shank',name+'Paw'))
                p,q=knee-hip,ankle-knee
                dy=ankle.y-hip.y-stride*cos(phase)
                dz=ankle.z-hip.z-bob+(.065 if bear else .094)*size*lift**1.5
                distance=hypot(dy,dz)
                cosine=(p.length_squared+distance**2-q.length_squared)/(2*p.length*distance)
                upper=atan2(dy,-dz)+(1 if fore else -1)*acos(min(1,max(-1,cosine)))
                lower=atan2(dy-p.length*sin(upper),-dz-p.length*cos(upper))
                u,v=upper-atan2(p.y,-p.z),lower-atan2(q.y,-q.z)
                turn(name,u,0,0,f)
                turn(name+'Shank',v-u,0,0,f)
                turn(name+'Paw',-.97*v-.12*lift,0,0,f)

    begin('attack')
    # Shoulder check/tusk scoop, wolf snap, heavy bear swat and feline forepaw pounce.
    for f,load,impact in ((1,0,0),(7,.56,0),(12,1,0),(16,0,1),(20,0,.65),(29,0,0)):
        turn('Spine',(.19 if bear else .09)*load-(.09 if boar else .14)*impact,
             .10*load if bear else 0,.17*(load-impact) if bear or cat else 0,f)
        move('Root',0,.055*load-(.15 if boar else .11)*impact,-.048*load+.022*impact,f)
        turn('Neck',(.30 if boar else -.15)*load+(-.57 if boar else .26)*impact,0,-.11*impact if bear else 0,f)
        turn('Head',.13*load+(-.17 if boar else .19)*impact,0,.09*impact,f)
        turn('Jaw',(.14 if boar else .45)*load+.09*impact,0,0,f)
        for s,side in ((-1,'L'),(1,'R')):
            fore='Fore'+side
            swing=(.69 if bear and s>0 else .42 if cat else .18)
            turn(fore,-swing*load+.22*impact,0,s*.10*load if bear else 0,f)
            turn(fore+'Shank',.69*swing*load-.16*impact,0,0,f)
            turn('Hind'+side,.17*load-.32*impact,0,0,f)
        turn('Tail',-.22*load+.26*impact,0,-.23*impact,f)
        turn('TailTip',.17*load,0,.29*impact,f)

    begin('death')
    for f,t,roll in ((1,0,0),(6,.13,.03),(14,.47,.32),(24,.87,.88),(33,1,.97),(43,1,1)):
        # Fold the legs before rolling; the ribs support the final lateral resting pose.
        turn('Root',-.16*sin(pi*t),1.46*roll,.11*t,f)
        move('Root',.047*t,.043*t,-(.021 if bear or boar else .110)*t,f)
        turn('Spine',.12*t,-.067*t,.08*t,f)
        turn('Neck',.20*t,-.19*roll,.16*t,f)
        turn('Head',.21*t,0,-.22*roll,f)
        turn('Jaw',.18*sin(pi*t)+.055*t,0,0,f)
        for s,side in ((-1,'L'),(1,'R')):
            for fore in (True,False):
                name=('Fore' if fore else 'Hind')+side
                turn(name,(.58 if fore else -.59)*t,s*.18*t,0,f)
                turn(name+'Shank',(-.83 if fore else .94)*t,0,0,f)
                turn(name+'Paw',.22*t,0,0,f)
        turn('Tail',.32*t,0,-.35*roll,f)
        turn('TailTip',-.26*t,0,.53*roll,f)
    rig.animation_data.action=None
    for bone in bones: bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)

"""Re-author Saint's walking, breathing and work loops on the issued rig.

The glTF world frame is right-handed, +Y up, +Z toward the viewer. Ground
contacts are solved here, never in the renderer. All original clip durations,
sample rates and sampler indices are retained.
"""
from math import cos, sin, tau, sqrt, radians

import numpy as np
from mathutils import Quaternion, Vector

from regiment_rig import node_matrices, source_keys, xyzw

X, Y, Z = (Vector(axis) for axis in ((1,0,0), (0,1,0), (0,0,1)))


def turn(x=0, y=0, z=0):
    return Quaternion(Y, radians(y)) @ Quaternion(X, radians(x)) @ Quaternion(Z, radians(z))


def smooth(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def beat(t, times, values):
    """Relaxed holds; lift, accelerate, brake and recover at separate rates."""
    for i, end in enumerate(times[1:]):
        if t <= end:
            return values[i] + (values[i+1]-values[i])*smooth((t-times[i])/(end-times[i]))
    return values[-1]


def step(t, fast):
    # Heel strike -> flat foot -> toe pivot -> rear shoe lifts -> heel swings through.
    stance = .43 if fast else .56
    travel = .207 if fast else .183
    if t < stance:
        reach = travel * (.5-t/stance)
        lift = 0.
        tilt = -10*(1-smooth(t/.09)) + (36 if fast else 22)*smooth((t-stance+.14)/.14)
    else:
        f=(t-stance)/(1-stance)
        reach = travel * (-.5 + smooth(f)) - .032*sin(tau*f)
        lift = (.098 if fast else .048)*sin(f*tau/2)**1.6*(1.2-.65*f)
        tilt = beat(f,(0,.21,.8,1),(36 if fast else 22, 52 if fast else 29,-10,-10))
    return reach, lift, tilt


def author(glb, *, stoop=0., load_width=0., knee_flex=0., carriage=0., frame=None):
    doc=glb.document
    absolute, parents=node_matrices(doc)
    by_name={node['name']:i for i,node in enumerate(doc['nodes'])}
    names=[doc['nodes'][i]['name'] for i in doc['skins'][0]['joints']]
    rest={k:absolute[by_name[k]].to_quaternion() for k in names}
    center={k:absolute[by_name[k]].translation for k in names}
    if frame:
        center=frame.fit_joints(center)
    standing,_=node_matrices(doc,source_keys(glb,'idle',0.))
    base={k:standing[by_name[k]].to_quaternion() for k in names}
    part=doc['meshes'][0]['primitives'][0]
    a=part['attributes']
    points=glb.array(a['POSITION'])
    soles={}
    for sign in (1,-1):
        sole=points[(points[:,0]*sign>0)&(points[:,1]<.026)]
        if frame:
            sole=frame.leg(sole*1000)*.001
        soles[sign]=[Vector(p) for p in sole]

    def joint_rotations(clip,t):
        if frame and clip in ('gather','build'):
            # A shorter wind-up on the young body, a longer recovery on the elder.
            t+=.032*carriage*sin(tau*t)
        phase=t*tau
        strides=clip in ('walk','run')
        fast=clip=='run'
        if fast:
            phase*=2 # run holds two shorter strides in the issued second
        inhale=sin(phase-.35)
        sway, lean, twist = .011*sin(phase), 7+1.45*inhale, -6+3*sin(phase+.2)
        gaze=beat(t,(0,.2,.34,.52,.76,1),(-3,-3,19,17,-4,-3))
        pitch = 1+3*sin(phase-1)
        squat=.012+.002*cos(phase)
        sway+=.012
        if clip=='idle':
            gaze+=carriage*(13+6*inhale)
            twist+=carriage*7
            sway+=carriage*.009
            pitch+=carriage*3*sin(phase+.3)
            if frame:
                sway+=.005*sin(phase-1.25)
                lean+=1.4*cos(phase+.63)
                twist+=3.6*sin(phase-.5)
        reach, load, settle = 0., 0., 0.
        if strides:
            sway=.011*sin(phase-.04)
            lean=(16 if fast else 11)+1.6*cos(2*phase)
            twist=(10 if fast else 8)*cos(phase-.55)
            pitch=3 if fast else 1.8
            gaze=2*sin(phase-.75)
            squat=(.017+.022*cos(2*phase-1.3)) if fast else .012+.009*cos(2*phase-.55)
        elif clip in ('build','gather'):
            # The hand reaches its mark first; the body settles a beat later.
            times=(0,.12,.38,.46,.61,.70,.86,1)
            reach=beat(t,times,(0,10,102,108,45,39,9,0))
            if clip=='build':
                reach=beat(t,(0,.17,.31,.44,.58,.7,.88,1),(0,65,92,43,80,33,9,0))
            load=beat(t,times,(0,.15,1,1,0,0,0,0))
            settle=beat(t,times,(0,.14,0,0,.92,1,.21,0))
            lean=7-10*load+32*settle
            twist=-4-14*load+24*settle
            pitch=15-11*load+6*settle
            gaze=-12+6*load+6*settle
            sway=.016*load-.02*settle
            squat=.013+.046*settle
            if frame:
                # Hips drive the stroke. Eyes lead, shoulders follow and the
                # knees absorb the weight a few frames after the hand lands.
                drive=beat(t,(0,.15,.33,.43,.585,.68,.87,1),(0,-.12,-.25,.08,1,.91,.14,0))
                reset=beat(t,(0,.29,.51,.65,.80,.93,1),(0,.14,0,.12,1,.33,0))
                lean=10-6*load+29*drive+6*reset
                twist=-7-17*load+28*drive-4*reset
                pitch=16+.28*lean-6*load+5*reset
                sway=.019*load-.023*drive-.004*reset
                gaze=-6-7*load+7*drive
                squat=.015+.036*settle+.009*reset
        # Keep the foot solver in charge of ground contacts in all three builds.
        lean+=stoop*(1.-.7*settle)
        pitch+=stoop*.42
        squat+=knee_flex
        pelvis=turn(0,-.55*twist,-145*sway)
        world={k:rest[k].copy() for k in names}
        world['Pelvis']=pelvis@rest['Pelvis']
        coords={}
        targets={}
        # Solve both legs against the same root height; support leg wins.
        for side,sign in (('L',1),('R',-1)):
            key='Foot.'+side
            if strides:
                z,lift,tilt=step((phase/tau+(0 if sign>0 else .5))%1.,fast)
            else:
                z,lift,tilt=sign*(.028 if clip=='idle' else -.048),0,0
            rotate=turn(tilt,-sign*(4 if strides else 7))
            height=lift-min((rotate@(pt-center[key])).y for pt in soles[sign])
            ankle=Vector((sign*(.051 if strides else .063),height,-.020+z))
            targets[side]=ankle,rotate
            hip=center['Pelvis']+pelvis@(center['Thigh.'+side]-center['Pelvis'])+sway*X
            dist=hip-ankle
            reach_limit=.2950
            if frame:
                knee=center['Shin.'+side]
                reach_limit=(center['Thigh.'+side]-knee).length+(knee-center[key]).length-.002
            squat=max(squat, dist.y-sqrt(reach_limit**2-dist.x**2-dist.z**2))
        offset=Vector((sway,-squat,.006*settle))
        coords['Root']=center['Root']+offset
        for side,sign in (('L',1),('R',-1)):
            a,b,c,d=[k+'.'+side for k in ('Thigh','Shin','Foot','Toes')]
            ankle,rotate=targets[side]
            hip=center['Pelvis']+offset+pelvis@(center[a]-center['Pelvis'])
            axis=ankle-hip
            u=axis.normalized()
            pole=Vector((.09*sign,0,1))
            bend=(pole-pole.dot(u)*u).normalized()
            upper,lower=center[b]-center[a],center[c]-center[b]
            mid=(upper.length_squared-lower.length_squared+axis.length_squared)/(2*axis.length)
            knee=hip+mid*u+sqrt(max(0.,upper.length_squared-mid**2))*bend
            world[a]=upper.rotation_difference(knee-hip)@rest[a]
            world[b]=lower.rotation_difference(ankle-knee)@rest[b]
            world[c]=rotate@rest[c]
            world[d]=rotate@rest[d]
        chest=turn(lean,twist,85*sway)
        world['Spine']=turn(lean*.6,.4*twist,32*sway)@rest['Spine']
        if frame and clip in ('gather','build'):
            world['Spine']=turn(lean*.53+4*settle,.3*twist+4*drive,55*sway)@rest['Spine']
        world['Chest']=chest@rest['Chest']
        world['Neck']=turn(.6*lean+.4*pitch,.4*gaze+.6*twist,55*sway)@rest['Neck']
        world['Head']=turn(pitch,gaze,1.7*inhale)@rest['Head']
        for side,sign in (('L',1),('R',-1)):
            world['Clavicle.'+side]=chest@rest['Clavicle.'+side]
            if frame:
                lift = -sign*1.4*sin(phase-.35*sign)
                forward=2.0*inhale
                if strides:
                    forward=sign*(6 if fast else 3.7)*cos(phase-.28)
                    lift+=1.65*cos(2*phase-.7)
                elif clip!='idle':
                    lift+=(11*load-3*settle if sign<0 else 4*settle)
                    forward=9*drive if sign<0 else 7*(1-settle)
                world['Clavicle.'+side]=chest@turn(0,-sign*forward,sign*lift)@rest['Clavicle.'+side]
            upper,lower,hand='Arm.'+side,'Fore.'+side,'Hand.'+side
            swing=-4+2*sin(phase-.35*sign)
            elbow=(16 if sign<0 else 9)+1.5*inhale
            wrist=0.
            if clip=='idle' and sign>0:
                elbow+=12*abs(carriage)
                swing-=8*abs(carriage)
            if strides:
                swing=-sign*(28 if fast else 18 if sign>0 else 13)*cos(phase-.35)
                swing*=1+.23*carriage
                elbow=(40 if fast else 14 if sign>0 else 23)+swing*.24
                wrist=4*sign*sin(phase-.52)
            elif clip!='idle':
                if sign<0:
                    swing=.81*reach
                    elbow=9+.22*reach+.14*load
                    wrist=-5*load+35*settle
                else:
                    swing=-18*load+18*settle
                    elbow=12+18*load
                    if frame:
                        # Gather stalks with the free hand, withdraw to make
                        # room for the working arm, then reach out again.
                        gather=beat(t,(0,.18,.37,.56,.73,.9,1),(.48,1,.76,0,.23,.37,.48))
                        swing=-17+41*gather+7*reset
                        elbow=19+26*gather+14*settle
                        wrist=12*gather-8*reset
            # Extend away from the hip at the bottom of the swing.
            out=sign*(1.6+1.8*cos(radians(swing))+load_width)
            if frame and clip=='idle':
                # Let the elbow settle beside the newly fitted shirt.
                out-=sign*(3.5+2*carriage)
            world[upper]=turn(-swing,.5*twist,out*.57)@base[upper]
            yaw=.5*twist
            if frame and sign>0 and clip in ('build','gather'):
                yaw-=24*gather
                out+=10*drive
            fore=turn(-swing-elbow,yaw,out)
            world[lower]=fore@base[lower]
            hand_rotation=turn(-swing-elbow+wrist,yaw,out)
            world[hand]=hand_rotation@base[hand]
            world['Thumb.'+side]=hand_rotation@base['Thumb.'+side]
            world['Fingers.'+side]=hand_rotation@turn(0,0,-sign*(80 if sign<0 else 20))@base['Fingers.'+side]
            if sign<0:
                # Handle axis lies across the palm, not along the wrist.
                grip=world[hand]@rest[hand].inverted()
                axis=Vector((-.26,.947,.27)).normalized()
                world['WorkTool']=grip@turn(34)@axis.rotation_difference(Z)
        return coords,world

    for action in doc['animations']:
        clip=action['name']
        if clip not in ('idle','walk','run','build','gather'):
            continue
        frames={}
        clock=max((s["input"] for s in action["samplers"]),key=lambda i:len(glb.array(i)))
        ticks=glb.array(clock).ravel()
        # Some donor clips start at 1/30 instead of zero. Give synthesized
        # motion a complete cycle, not a held first frame and a seam jump.
        if frame and ticks[0]>0:
            ticks=np.insert(ticks,0,0.)
            spec=dict(glb.source_accessors[clock],count=len(ticks),min=[0.],
                      bufferView=glb.append(ticks.astype('<f4').tobytes()))
            clock=len(doc['accessors'])
            doc['accessors'].append(spec)
        for ch in action['channels']:
            i=ch['target']['node']
            name=doc['nodes'][i]['name']
            path=ch['target']['path']
            if path=='scale':
                continue
            sampler=action['samplers'][ch['sampler']]
            if frame:
                # Frozen donor channels used STEP. Once animated, they must
                # interpolate at subframes just like the original moving joints.
                sampler['interpolation']='LINEAR'
            acc=glb.source_accessors[sampler['output']]
            view=glb.source_views[acc['bufferView']]
            data=np.empty((len(ticks),4 if path=='rotation' else 3),dtype='<f4')
            last=None
            for k,time in enumerate(ticks):
                t=float(time/ticks[-1])
                if t not in frames:
                    frames[t]=joint_rotations(clip,t)
                coords,world=frames[t]
                if path=='translation':
                    data[k]=coords.get(name,doc['nodes'][i]['translation'])
                else:
                    parent=doc['nodes'][parents[i]]['name']
                    q=world.get(parent,Quaternion()).inverted()@world[name]
                    q.normalize()
                    if last and q.dot(last)<0:
                        q.negate()
                    data[k]=xyzw(q)
                    last=q
            start=view['byteOffset']+acc.get('byteOffset',0)
            # Export originally optimised some frozen rotations down to two
            # keys. The pelvis and neck are no longer frozen. Fill them from
            # the same clock as the ankles before baking, not after.
            if len(data)!=acc['count']:
                sampler["input"]=clock
                view=glb.append(data.tobytes())
                spec=acc.copy()
                spec.update(count=len(data),bufferView=view,byteOffset=0)
                sampler['output']=len(glb.document['accessors'])
                glb.document['accessors'].append(spec)
            else:
                glb.binary[start:start+data.nbytes]=data.tobytes()

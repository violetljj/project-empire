"""Weapon-space posing. Keep the original release clock and item attachments.

The old Hand joint doubled as a tool socket. A bow may need more than a
quarter turn to track the arrow; a human wrist must not take that rotation.
"""
from copy import deepcopy
from math import asin, degrees, radians, sin, sqrt, tanh
import numpy as np
from mathutils import Quaternion, Vector
from regiment_rig import node_matrices, quaternion, source_keys, xyzw
from task271_foot_mesh import components



def ease(t, a, b):
    x = min(1.,max(0.,(t-a)/(b-a)))
    return x*x*(3.-2.*x)


def stream(g, vectors, kind):
    a = np.asarray(vectors,dtype="<f4")
    if not np.isfinite(a).all():
        raise ValueError("Non-finite animation")
    idx=len(g.document["accessors"])
    g.document["accessors"].append(dict(bufferView=g.append(a.tobytes()),componentType=5126,
                                       count=len(a),type=kind))
    return idx


def track(g, clip, clock, node, attr, values):
    if attr=="rotation":
        for i in range(1,len(values)):
            if values[i].dot(values[i-1])<0:
                values[i].negate()
        output=stream(g,[xyzw(q.normalized()) for q in values],"VEC4")
    else:
        output=stream(g,[list(p) for p in values],"VEC3")
    sampler=len(clip["samplers"])
    clip["samplers"].append(dict(input=clock,output=output,interpolation="LINEAR"))
    target=dict(node=node,path=attr)
    ch=next((c for c in clip["channels"] if c["target"]==target),None)
    if ch is None:
        clip["channels"].append(dict(target=target,sampler=sampler))
    else:
        ch["sampler"]=sampler


def reach(world, parent, nodes, side, target, pole, orient=None):
    """Two-link placement. Project unreachable targets; never lengthen the arm."""
    arm,fore,hand=[nodes[n+"."+side] for n in ("Arm","Fore","Hand")]
    s,e,w=[world[i].translation for i in (arm,fore,hand)]
    u,v=e-s,w-e
    d=target-s
    a,b=u.length,v.length
    r=min(a+b-.0015,max(abs(a-b)+.004,d.length))
    f=d.normalized()
    h=(a*a+r*r-b*b)/(2*r)
    k=(pole-f*pole.dot(f)).normalized()
    raised=f*h+k*sqrt(max(0.,a*a-h*h))
    lower=f*r-raised
    qa=u.rotation_difference(raised)@world[arm].to_quaternion()
    qf=v.rotation_difference(lower)@world[fore].to_quaternion()
    result={arm:world[parent[arm]].to_quaternion().inverted()@qa,fore:qa.inverted()@qf}
    if orient is not None:
        result[hand]=qf.inverted()@orient
    return result


def tip_axis(g, arrays, names):
    a=g.document["meshes"][0]["primitives"][0]["attributes"]
    w=g.array(a["WEIGHTS_0"])
    j=arrays["JOINTS_0"]
    pts=arrays["POSITION"][(j[np.arange(len(w)),w.argmax(1)]==names.index("Hand.R"))]
    if np.ptp(pts[:,1])<.55:
        return None
    # Isolate the long connected pole. A lance is often two long rings
    # with *no* intermediate points; cropping the ends fits the socket
    # decoration instead of the shaft and the point drifts during delivery.
    pos=arrays["POSITION"]
    faces=g.array(g.document["meshes"][0]["primitives"][0]["indices"]).reshape(-1,3)
    right=j[np.arange(len(w)),w.argmax(1)]==names.index("Hand.R")
    candidates=[]
    for group in components(pos,faces):
        ids=np.unique(faces[group])
        if np.all(right[ids]) and np.ptp(pos[ids,1])>.55:
            candidates.append(pos[ids])
    shaft,=candidates
    axis=np.linalg.svd(shaft-shaft.mean(0),full_matrices=False)[2][0]
    return Vector(axis*np.sign(axis[1])).normalized(), Vector(shaft.mean(0))


def polearm(g, key, clip, shaft, nodes, bind, mounted):
    """Set line before extension. Horsemen couch on one side; footmen slide
    their lead hand along the shaft, then recover point first."""
    shaft,centerline=shaft
    heavy = "halberdier" in key
    camel = "camel" in key
    samplers=clip["samplers"]
    clock=max((s["input"] for s in samplers),key=lambda idx:len(g.array(idx)))
    times=g.array(clock).ravel()
    if len(times)<10:
        raise ValueError("Sparse polearm clock")
    tracks={}
    name=clip["name"]
    h=nodes["Hand.R"]
    level=Vector((.105,-.184 if camel else -.087 if mounted else .038 if heavy else .073,1.)).normalized()
    shaft_turn=shaft.rotation_difference(level)
    orientation=shaft_turn@bind[h].to_quaternion()
    socket=bind[h].translation
    rear=socket.lerp(bind[nodes["Fingers.R"]].translation,.68)
    rod=centerline+shaft*shaft.dot(rear-centerline)
    local_grip=shaft_turn@(rod-socket)
    for time in times:
        t=float(time/times[-1])
        if name=="attack":
            aim=ease(t,.02,.30)-ease(t,.765,.986)
            extension=ease(t,.35 if heavy else .385,.558)-ease(t,.594,.79 if heavy else .75)
        else:
            aim,extension=1.,.28 if name=="brace" else .64
        old=source_keys(g,name,time)
        world,parents=node_matrices(g.document,old)
        spine=world[nodes["Spine"]].translation
        if mounted:
            offset=Vector((-.153,.04 if camel else .067,.048+.111*extension))
        else:
            offset=Vector((-.059 if heavy else -.053,.065 if heavy else .056,-.098+.151*extension))
        wrist=spine+offset
        pose=reach(world,parents,nodes,"R",wrist,Vector((-.72,-.82,-.58)),orientation)
        if not mounted:
            # The forward fist guides the point and the rear hand drives it.
            slide=.179-.108*extension
            grip=wrist+local_grip
            target=grip+level*slide+Vector((.012,-.006,-.018))
            left=nodes["Hand.L"]
            hold=Vector((-.57,.01,.82)).normalized()
            palm=bind[nodes["Fingers.L"]].translation-bind[left].translation
            orient=palm.rotation_difference(hold)@bind[left].to_quaternion()
            # At full reach the turning chest draws back the guide-side
            # shoulder. Slide the grip towards the butt instead of detaching.
            shoulder=world[nodes["Arm.L"]].translation
            fore=world[nodes["Fore.L"]].translation
            length=(fore-shoulder).length+(world[left].translation-fore).length-.002
            distance=target-shoulder
            reach_z=distance.dot(level)
            extra=sqrt(max(0.,length**2-(distance-level*reach_z).length_squared))
            target-=level*min(max(0.,reach_z-extra),slide-.044)
            pose.update(reach(world,parents,nodes,"L",target,Vector((.45,-1.,-.12)),orient))
            # The off-hand's original open balancing pose belongs to a
            # single-handed weapon. Close it around the pole only while set.
            finger=nodes["Fingers.L"]
            rest=quaternion(g.document["nodes"][finger].get("rotation",(0.,0.,0.,1.)))
            pose[finger]=rest@Quaternion(Vector((-.93,-.24,-.26)).normalized(),radians(68.))
        for i,q in pose.items():
            start=quaternion(old[i]["rotation"])
            tracks.setdefault(i,[]).append(start.slerp(q,aim))
    for i,values in tracks.items():
        # For looping IK, evaluating the same pose twice can differ by
        # one float ULP and land either side of a VAT quantization step.
        if name in ("brace", "charge"):
            if abs(values[-1].dot(values[0])) < .999999:
                raise ValueError(f"{key}: discontinuous {name} pose")
            values[-1] = values[0].copy()
        track(g,clip,clock,i,"rotation",values)



def correct_wrist(rotation, origin, finger, pivot):
    """Limit the palm/forearm bend, not roll about the shaft. Rotate around
    the centre of the grip instead of pulling the fingers off the prop."""
    fore=origin.normalized()
    direction=(rotation@finger).normalized()
    angle=fore.angle(direction)
    start=radians(31.)
    if angle<=start:
        return rotation,origin,angle,angle
    # A cap with continuous slope at the transition. At 180 degrees the
    # shortest arc is ambiguous, so retain a small anatomical bend.
    limit=start+radians(16.)*tanh((angle-start)/radians(16.))
    center=origin+rotation@pivot
    fore=center.normalized()
    angle=fore.angle(direction)
    limit-=asin(min(.99,pivot.length*sin(limit)/center.length))
    axis=direction.cross(fore)
    if axis.length<1.e-5:
        axis=direction.orthogonal()
    q=Quaternion(axis.normalized(),angle-limit)@rotation
    p=origin+rotation@pivot-q@pivot
    return q,p,origin.angle(direction),p.angle(q@finger)


def articulate(g,key,arrays,grips):
    doc=g.document
    skin,=doc["skins"]
    nodes={n["name"]:i for i,n in enumerate(doc["nodes"]) if "name" in n}
    names=[doc["nodes"][i]["name"] for i in skin["joints"]]
    bind,_=node_matrices(doc)
    shaft=tip_axis(g,arrays,names)
    mounted="Withers" in nodes
    report={"shaft":shaft is not None}
    if shaft is not None:
        for action in doc["animations"]:
            if action["name"] in ("attack","charge","brace"):
                polearm(g,key,action,shaft,nodes,bind,mounted)
    # Read both newly keyed and imported streams. Make a snapshot so later
    # append operations cannot invalidate memoryviews of the original GLB.
    g.source_views=list(doc["bufferViews"])
    g.source_accessors=list(doc["accessors"])
    g.source_binary=memoryview(bytes(g.binary))
    inverse=skin["inverseBindMatrices"]
    view=g.source_accessors[inverse]["bufferView"]
    matrices=list(np.frombuffer(g.view(view),dtype="<f4").reshape(-1,16))
    for side in ("R","L"):
        h=nodes["Hand."+side]
        index=names.index("Hand."+side)
        f=nodes["Fingers."+side]
        thumb=nodes["Thumb."+side]
        hand=doc["nodes"][h]
        origin=Vector(hand["translation"])
        finger=Vector(doc["nodes"][f]["translation"])
        # The pioneer's haft rests deeper in the palm than the line
        # weapons. Clear the folded thumb at the end of the hammer arc.
        pivot=finger*(.51 if "field_pioneer" in key else .63 if mounted else .68)
        pending=[]
        maximum,limited=0.,0.
        for action in doc["animations"]:
            channels=[ch for ch in action["channels"] if ch["target"]["node"]==h]
            def read(attr):
                sampler=next((action["samplers"][c["sampler"]] for c in channels if c["target"]["path"]==attr),None)
                return (sampler["input"],g.array(sampler["output"])) if sampler else (None,None)
            clock,turns=read("rotation")
            if clock is None:
                continue
            loc_clock,locations=read("translation")
            if loc_clock is not None and np.max(np.linalg.norm(locations-np.array(origin),axis=1))>.0001:
                raise ValueError(f"{key}: animated wrist translation")
            samples=[correct_wrist(quaternion(q),origin,finger,pivot) for q in turns]
            maximum=max(maximum,max(s[2] for s in samples))
            limited=max(limited,max(s[3] for s in samples))
            pending.append((action,clock,samples))
        report[side]=[round(degrees(maximum),2),round(degrees(limited),2)]
        if maximum<=radians(31.):
            continue
        # An anatomical sibling duplicates the original inverse bind. The
        # independent socket retains bows, nocks, reins and tool tracks.
        palm=deepcopy(hand)
        palm["name"]="Palm."+side
        palm["children"]=[f,thumb]
        hand["children"]=[i for i in hand["children"] if i not in (f,thumb)]
        if not hand["children"]:
            del hand["children"]
        i=len(doc["nodes"])
        doc["nodes"].append(palm)
        doc["nodes"][nodes["Fore."+side]]["children"].append(i)
        ids=grips[side]
        joints=arrays["JOINTS_0"]
        joints[ids]=np.where(joints[ids]==index,len(skin["joints"]),joints[ids])
        skin["joints"].append(i)
        matrices.append(matrices[index])
        for action,clock,samples in pending:
            track(g,action,clock,i,"rotation",[s[0] for s in samples])
            track(g,action,clock,i,"translation",[s[1] for s in samples])
    if len(matrices)>len(names):
        skin["inverseBindMatrices"]=stream(g,matrices,"MAT4")
    return report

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
from army_gauntlet import fit_gloves, frame, rest_frame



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


def guide_hands(g, nodes, bind, old, level, extension):
    """Set shoulders first. Route the shaft outside the tunic, then place
    the elbows. A weapon socket may translate; a wrist stays on its cuff."""
    chest, neck = nodes["Chest"], nodes["Neck"]
    world, parents = node_matrices(g.document, old)
    turn = Quaternion((0, 1, 0), -.74 + .16*extension)
    lean = Quaternion((1, 0, 0), .08 + .14*extension)
    q = lean @ turn @ bind[chest].to_quaternion()
    posture = {
        chest: world[parents[chest]].to_quaternion().inverted() @ q,
        neck: q.inverted() @ world[neck].to_quaternion(),
    }
    adjusted = deepcopy(old)
    for i, rotation in posture.items():
        adjusted.setdefault(i, {})["rotation"] = xyzw(rotation)
    # Transport the relaxed sleeve to the new elbow, not the rotations
    # of the original overhead strike. This avoids rolling through a flip.
    for side in ("R", "L"):
        for part in ("Arm.", "Fore."):
            i = nodes[part+side]
            adjusted[i]["rotation"] = g.document["nodes"][i]["rotation"]
    world, parents = node_matrices(g.document, adjusted)
    hip = world[nodes["Spine"]].translation
    back = hip + Vector((-.134, .057, -.027)) + level*(.117*extension)
    for side in ("R", "L"):
        left = side == "L"
        pole = Vector((-.24, -.88, .4) if left else (-.18, .42, -.89))
        cross = Vector((-1., .02, 0.) if left else (.13, -.99, 0.))
        basis = frame(cross, level)
        across = basis.col[0]
        grip = back + (level*(.185-.060*extension) if left else Vector())
        wrist = grip - across*.025 - level*.018
        h = nodes["Hand."+side]
        finger = bind[nodes["Fingers."+side]].translation
        original = rest_frame(bind[h].translation, finger)
        orientation = (basis @ original.transposed()).to_quaternion() @ bind[h].to_quaternion()
        if left:
            shoulder = world[nodes["Arm.L"]].translation
            fore = world[nodes["Fore.L"]].translation
            length = (fore-shoulder).length + (world[h].translation-fore).length - .004
            distance = wrist - shoulder
            along = distance.dot(level)
            extra = sqrt(max(0., length**2 - (distance-level*along).length_squared))
            wrist -= level * max(0., along-extra)
        posture.update(reach(world, parents, nodes, side, wrist, pole, orientation))
        if not left:
            forearm = orientation @ posture[h].inverted()
    return posture, forearm



def polearm(g, key, clip, shaft, nodes, bind, mounted):
    """Set line before extension. Horsemen couch on one side; footmen slide
    their lead hand along the shaft, then recover point first."""
    shaft,_=shaft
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
    palms = {"R": [], "L": []}
    level=Vector((.105 if mounted else .224,-.184 if camel else -.087 if mounted else .038 if heavy else .073,1.)).normalized()
    shaft_turn=shaft.rotation_difference(level)
    orientation=shaft_turn@bind[h].to_quaternion()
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
            wrist=spine+Vector((-.153,.04 if camel else .067,.048+.111*extension))
            pose=reach(world,parents,nodes,"R",wrist,Vector((-.72,-.82,-.58)),orientation)
        else:
            pose, fore = guide_hands(g, nodes, bind, old, level, extension)
            for side in ("R", "L"):
                hand = nodes["Hand."+side]
                origin = Vector(g.document["nodes"][hand]["translation"])
                finger = Vector(g.document["nodes"][nodes["Fingers."+side]]["translation"])
                start = quaternion(old[hand]["rotation"])
                relaxed = correct_wrist(start, origin, finger, finger*.68)[0]
                palm = relaxed.slerp(pose[hand], aim)
                palms[side].append((palm, origin, origin.angle(start@finger), origin.angle(palm@finger)))
            # Keep the prop in the channel between the curled fingers and thumb.
            pose[h] = fore.inverted() @ orientation
        for i,q in pose.items():
            start=quaternion(old.get(i, {}).get("rotation", g.document["nodes"][i]["rotation"]))
            tracks.setdefault(i,[]).append(start.slerp(q,aim))
    for i,values in tracks.items():
        # For looping IK, evaluating the same pose twice can differ by
        # one float ULP and land either side of a VAT quantization step.
        if name in ("brace", "charge"):
            if abs(values[-1].dot(values[0])) < .999999:
                raise ValueError(f"{key}: discontinuous {name} pose")
            values[-1] = values[0].copy()
        track(g,clip,clock,i,"rotation",values)
    if not mounted:
        if name == "brace":
            for samples in palms.values():
                samples[-1] = samples[0]
        return palms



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
    closed = shaft is not None and not mounted
    overrides = {}
    if closed:
        arrays["indices"] = fit_gloves(g, arrays, grips, names, nodes, bind)
    if shaft is not None:
        for action in doc["animations"]:
            if action["name"] in ("attack","charge","brace"):
                overrides[action["name"]] = polearm(g,key,action,shaft,nodes,bind,mounted)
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
            custom = overrides.get(action["name"])
            if not custom and loc_clock is not None and np.max(np.linalg.norm(locations-np.array(origin),axis=1))>.0001:
                raise ValueError(f"{key}: animated wrist translation")
            samples = (custom[side] if custom else
                       [correct_wrist(quaternion(q),origin,finger,pivot) for q in turns])
            if closed:
                # Keep the cuff fixed even while changing grip. Account for
                # the difference at the weapon socket, never at the wrist.
                samples = [(q, origin, start, end) for q, _, start, end in samples]
                if side == "R":
                    axis, center = shaft
                    wrist = bind[h].translation
                    frame0 = rest_frame(wrist, bind[f].translation)
                    local = bind[h].to_quaternion().inverted()
                    grip = local @ (frame0 @ Vector((.025, 0., .018)))
                    on_rod = center-wrist
                    on_rod -= axis*axis.dot(on_rod)
                    shifts = []
                    for turn, (palm, _, _, _) in zip(turns, samples, strict=True):
                        socket = quaternion(turn) @ local
                        direction = socket @ axis
                        delta = palm @ grip - socket @ on_rod
                        shifts.append(origin + delta-direction*direction.dot(delta))
                    track(g, action, clock, h, "translation", shifts)
            maximum=max(maximum,max(s[2] for s in samples))
            limited=max(limited,max(s[3] for s in samples))
            pending.append((action,clock,samples))
        report[side]=[round(degrees(maximum),2),round(degrees(limited),2)]
        if not closed and maximum<=radians(31.):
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


def verify_pole_grip(g):
    """Sample the actual exported rig. Test the guide hand only while it
    should be closed around the shaft; it has to release during recovery."""
    doc = g.document
    nodes = {n["name"]: i for i, n in enumerate(doc["nodes"]) if "name" in n}
    bind, _ = node_matrices(doc)
    names = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    arrays = {k: g.array(attrs[k]) for k in ("JOINTS_0", "POSITION")}
    axis, point = tip_axis(g, arrays, names)
    socket = nodes["Hand.R"]
    centers = {}
    for side in ("R", "L"):
        palm = nodes["Palm."+side]
        wrist = bind[palm].translation
        finger = bind[nodes["Fingers."+side]].translation
        centers[side] = wrist + rest_frame(wrist, finger) @ Vector((.025, 0., .018))
    for clip in doc["animations"]:
        name = clip["name"]
        if name not in ("attack", "brace", "idle", "walk", "run"):
            continue
        duration = max(g.array(s["input"])[-1, 0] for s in clip["samplers"])
        for t in np.linspace(0., 1., round(30*float(duration))+1):
            pose, _ = node_matrices(doc, source_keys(g, name, t*duration))
            delta = pose[socket] @ bind[socket].inverted()
            direction = (delta.to_3x3() @ axis).normalized()
            both = name == "brace" or (name == "attack" and .30 <= t <= .765)
            for side in (("R", "L") if both else ("R",)):
                palm = nodes["Palm."+side]
                center = pose[palm] @ bind[palm].inverted() @ centers[side]
                error = (center - delta @ point).cross(direction).length
                wrist = pose[palm].translation
                arm = wrist - pose[nodes["Fore."+side]].translation
                if error > .001 or (both and arm.angle(center-wrist) > radians(40.)):
                    raise ValueError(f"{name} {t:.3f}: check {side} grip alignment")

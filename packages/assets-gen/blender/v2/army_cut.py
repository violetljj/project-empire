"""Recut the issued shells over the bind skeleton. All lengths in millitiles.

Use connected surfaces rather than vertex ranges. In particular, do not turn
a shield into a cuff, the saddle into trousers, or a visor into a face.
"""
from collections import defaultdict
import numpy as np

from task271_foot_mesh import components, joint_names
from regiment_rig import node_matrices
from army_loom import weave


def ramp(t):
    t = np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def bell(x, r):
    return np.exp(-(x/r)**2)


def unit(x):
    return x / np.maximum(1.e-10,np.linalg.norm(x,axis=-1,keepdims=True))


def sheet(v):
    return (v-v.min(0))/np.maximum(.01,np.ptp(v,axis=0))


def tailored(key, g, work, ease):
    doc = g.document
    prim, = doc["meshes"][0]["primitives"]
    a = prim["attributes"]
    faces = g.array(prim["indices"]).reshape(-1,3)
    pos = g.array(a["POSITION"]).astype(float)*1000.
    normals = g.array(a["NORMAL"]).astype(float)
    tangents = g.array(a["TANGENT"]).astype(float)
    uv = g.array(a["TEXCOORD_0"]).astype(float)
    joints = g.array(a["JOINTS_0"]).copy()
    weights = g.array(a["WEIGHTS_0"])
    names = joint_names(doc)
    bones = np.array(names)[joints[np.arange(len(pos)),weights.argmax(1)]]
    worlds,_ = node_matrices(doc)
    joint = {doc["nodes"][i]["name"]:np.asarray(m.translation,dtype=float)*1000 for i,m in worlds.items()
             if i in doc["skins"][0]["joints"]}
    mounted = "Withers" in joint
    fore = "CamelHead" in joint
    belt = joint["Spine"]
    head = joint["Head"]
    pieces = []
    for group in components(pos/1000.,faces):
        ids = np.unique(faces[group])
        q = pos[ids]
        pieces.append((len(group),set(bones[ids]),q.min(0),q.max(0),ids))
    panels = defaultdict(list)
    cuts = defaultdict(list)
    grips = {}
    for count,b,lo,hi,ids in pieces:
        span = hi-lo
        across = lo[0]<-30 and hi[0]>30
        side = "L" if hi[0]+lo[0]>0 else "R"
        if "Fingers.R" in b: side="R"
        if "Fingers.L" in b: side="L"
        if ("Fingers."+side in b or "Thumb."+side in b or
                (key=="v2_villager_west_europe" and b=={"Hand.R"} and count>=96)):
            cuts["hand"].append(ids)
            grips.setdefault(side,[]).append(ids)
        elif "Head" in b and hi[1]>head[1]+12 and (count>=590 and span[1]<190 or count in (206,295,301)):
            cuts["face"].append(ids)
        elif "Head" in b and count>=72 and lo[1]>head[1]-38 and span[1]<160:
            cuts["headgear"].append(ids)
        elif across and span[1]>145 and count>=300 and lo[1]<belt[1] and hi[1]>belt[1]+40 and (
                b & {"Chest","Neck","Spine"}) and not any(n.startswith("RoyalMantle") for n in b):
            cuts["coat"].append(ids)
        elif across and span[1]>135 and count==352 and key=="v2_shield_swordsman_steppe_nomad":
            cuts["coat"].append(ids)
        elif ("Arm."+side in b and "Fore."+side in b and count>85 and span[1]>80) or (
                key=="v2_knight_west_europe" and count==68 and "Fore."+side in b):
            cuts["sleeve"].append(ids)
        elif "Shin."+side in b and "Thigh."+side in b and span[1]>105 and count>=100:
            cuts["leg"].append(ids)
        elif across and "Spine" in b and abs(.5*(lo[1]+hi[1])-belt[1])<36 and 12<span[1]<56:
            cuts["leather"].append(ids)
        elif across and ("Neck" in b or "Chest" in b) and lo[1]>belt[1]+30 and (
                108<=count<=432 and 40<span[1]<172 and span[0]>178):
            cuts["mantle"].append(ids)
        elif mounted and "Withers" in b and 75<=count<=244 and span[2]>205 and span[1]>118:
            cuts["blanket"].append(ids)
        elif any(s.startswith("RoyalMantle") for s in b) and count>=400:
            cuts["mantle"].append(ids)
        elif mounted and count>450 and any(n.startswith(("Hind","Horse","Camel","Front","ForeL")) for n in b):
            cuts["mount"].append(ids)
        elif mounted and count==125 and across and "Thigh.L" in b:
            cuts["mantle"].append(ids)

    closed = not cuts["face"]
    if len(cuts["coat"])!=1 or len(grips)!=2:
        raise ValueError(f"{key}: review cut {len(cuts['coat'])} or hands {list(grips)}")
    waist = .32
    # Side openings keep a rider clear of the saddle. A quilted skirt can
    # cover the thigh, but a worker's smock must clear the kneecap.
    hem = (0 if mounted else 7 if "villager" in key else
           25 if any(s in key for s in ("east_asia","desert_oasis","byzantine_med")) else 15)
    for part,groups in cuts.items():
        for ids in groups:
            rest = pos[ids].copy()
            lo,hi = rest.min(0),rest.max(0)
            side = "L" if rest[:,0].mean()>0 else "R"
            if part=="hand":
                side=next(s for s,items in grips.items() if any(it is ids for it in items))
            wrist,elbow,shoulder = [joint[n+"."+side] for n in ("Hand","Fore","Arm")]
            knee,hip,ankle = [joint[n+"."+side] for n in ("Shin","Thigh","Foot")]
            centre = (hi+lo)*.5
            st = sheet(rest[:,[0,1]])
            if part=="coat":
                waist = np.clip((belt[1]-lo[1])/(hi[1]-lo[1]),.16,.68)
            if part=="face":
                centreline = rest[np.abs(rest[:,0]-head[0])<9.]
                nose = centreline[centreline[:,2].argmax()]
                dx,dy,dz = (rest-nose).T
                # Collapse the rear into unpainted skin, not a second portrait.
                back = ramp((-dz-17.)/18.)
                st = np.column_stack((.5+dx/102.,.50+dy/103.-1.42*back))
            if part in ("hand","sleeve","leg"):
                start,end = (wrist,shoulder) if part=="sleeve" else (
                    (ankle,hip) if part=="leg" else (joint["Fingers."+side], wrist))
                length = unit(end-start)
                width = unit(np.cross(length,[0.,0.,1.] if part!="sleeve" else [1.,0.,0.]))
                st = sheet(np.column_stack((rest@width,rest@length)))
            if part=="blanket":
                st = sheet(rest[:,[2,1]])
            if part not in ("mount","headgear"):
                panels[part].append((ids, np.column_stack((st[:,0],1.-st[:,1]))))

            def profile(points):
                x,y,z=points.T
                if part in ("coat","mantle","leather"):
                    # Recirculate the existing rings into an inset collar, eased
                    # upper chest, compressed waistband and turned lower edge.
                    h=(y-lo[1])/max(hi[1]-lo[1],1.)
                    a=np.arctan2(x-belt[0],z-belt[2])
                    flutes=np.sin(7*a+.49+1.5*h)+.52*np.cos(5*a-1.1*h)
                    if part=="coat":
                        k=y-belt[1]
                        flare=ramp(-k/84.)
                        cuff=ramp((.14-h)/.13)
                        pleat=.061*flare*flutes+.035*bell(k-37.,45.)*np.sin(6.*a+3.*h)
                        fullness=1.+pleat+.071*bell(k-98.,53.)-.043*bell(k,22.)+.034*cuff
                        rise=6.*np.cos(3.*a)+3.*flutes
                        if mounted:
                            rise+=22.*np.sin(a)**6
                        else:
                            rise+=12.*np.sin(a)**8-hem
                        y=y+rise*flare-5.*bell(h-.88,.09)*np.cos(a)**2
                        if key=="v2_militia_west_europe":
                            fullness-=.071*ramp((h-.72)/.24)
                    elif part=="mantle":
                        fullness=1.+.065*flutes*(1.-h)+.042*np.sin(a)**2
                        if key=="v2_militia_west_europe" and hi[1]>640.:
                            # Roll the leather lip around a recessed linen neck.
                            fullness+=.10*ramp((h-.54)/.46)
                            y=y+9.*h-8.*np.sin(a)**2*(1.-h)
                        y=y-(1.-h)*(10.+5.*flutes+3.*np.cos(a))
                    else:
                        fullness=1.017+.024*bell(h-.52,.28)
                        y=y+2.7*np.sin(a-.37)
                    return np.column_stack((belt[0]+(x-belt[0])*fullness,y,belt[2]+(z-belt[2])*fullness))
                if part in ("sleeve","leg"):
                    low,mid,high=(wrist,elbow,shoulder) if part=="sleeve" else (ankle,knee,hip)
                    direction=unit(high-low)
                    u=(points-mid)@direction
                    # Eased outside at the hinge, two compression folds on the inside.
                    axis=mid+u[:,None]*direction
                    radial=points-axis
                    radial-=np.outer(radial@direction,direction)
                    radius=np.linalg.norm(radial,axis=1)
                    cuff=bell(u+np.linalg.norm(mid-low)-16.,12.)
                    thick=.125*bell(u+44.,28.)+.089*bell(u-55.,31.)-.047*bell(u,13.)
                    thick+=.057*bell(u-19.,8.)+.09*cuff
                    crease=np.sin(.138*u+.041*radial[:,2])*bell(u,43.)
                    delta=radial*((thick+.04*crease)*(1.-ramp((radius-40.)/36.)))[:,None]
                    if part=="leg":
                        delta[:,2]+=3.1*bell(u,17.)-2.9*bell(u+46.,29.)
                    if part=="sleeve":
                        # Tight inner gussets in a full draw retain the base
                        # hinge clearance. Shape the biceps and cuff instead.
                        delta*=ramp((np.abs(u)-20.)/27.)[:,None]
                    return points+delta
                if part=="face":
                    dx,dy,dz=(points-nose).T
                    u=abs(dx)
                    front=ramp((dz+28.)/21.)
                    sculpt=2.4*bell(u-16.,8.)*bell(dy,6.)-1.8*bell(u-12.,6.)*bell(dy-8.,3.2)
                    sculpt+=2.*bell(dy-13.,4.)*bell(u-13.,10.)+2.35*bell(dx,12.)*bell(dy+16.,6.)
                    x=x+1.25*np.tanh(dx/9.)*bell(dy+6.,14.)*front
                    return np.column_stack((x,y,z+front*sculpt))
                if part=="headgear":
                    scale=.955 if closed else .986
                    return head+(points-head)*[scale,1.,scale]
                if part=="hand":
                    finger=joint["Fingers."+side]
                    d=unit(finger-wrist)
                    reach=(points-wrist)@d
                    mass=.095*bell(reach-19.,12.)-.058*bell(reach-2.,7.)
                    return points+mass[:,None]*(points-wrist-np.outer(reach,d))
                if part=="blanket":
                    fold=ramp((hi[1]-y)/max(12.,hi[1]-lo[1]))
                    wave=np.sin(z*.062+.01*y)
                    return np.column_stack((x+(5.2*wave+4.)*fold*np.tanh(x/60.),y+fold*(6.*wave-8.),z))
                # Girth under the rider, haunches and fore-chest. Keep the
                # hoof plane, nose and bridle immobile and work around each limb.
                back=joint["Withers"]
                foreleg=joint["ForeL" if fore else "Front.L"]
                rearleg=joint["HindL" if fore else "Hind.L"]
                strength=bell(y-foreleg[1]+49.,159.)*ramp((y-80.)/185.)
                muscle=bell(z-foreleg[2],84.)+.93*bell(z-rearleg[2],121.)
                return np.column_stack((x*(1.+.084*strength*muscle),
                                        y-6.*strength*bell(z-back[2]+165.,121.),z+4.*strength*muscle))

            # The powder carrier folds right onto the raised knee.
            # Leave clearance under its rigid charge and the knee binding.
            def fitted(points):
                change=profile(points)-points
                if key=="v2_petard_west_europe" and part in ("coat","leg"):
                    y=points[:,1]
                    if part=="coat":
                        change*=ramp((365.-y)/70.)[:,None]
                    else:
                        change*=ramp((abs(y-knee[1])-32.)/25.)[:,None]
                if key=="v2_spearman_west_europe":
                    # The short western gambeson has close-set fold rings.
                    # Separate the cuff pattern from its floating waist strap.
                    change*=dict(coat=.74,leather=.32,sleeve=.62).get(part,1.)
                    if part=="coat":
                        # Recess the underarm gusset behind the lead sleeve.
                        x,y,z=points.T
                        change[:,0]-=10.*bell(x-93.,18.)*bell(y-475.,25.)*bell(z,29.)
                return points+change
            pos[ids]=rest+ease*(fitted(rest)-rest)
            jac=np.stack([(fitted(rest+e)-fitted(rest-e))/.1 for e in .05*np.eye(3)],axis=2)
            jac=jac*ease+np.eye(3)*(1.-ease)
            if np.linalg.det(jac).min()<.12:
                raise ValueError(f"{part}: invalid fold")
            normals[ids]=unit(np.linalg.solve(jac.transpose(0,2,1),normals[ids,:,None])[:,:,0])
            tangents[ids,:3]=unit((jac@tangents[ids,:3,None])[:,:,0])
    changes=weave(g,key,panels,uv,work,waist)
    # Transport tangent frames onto the new patterns; use the original on
    # a collapsed back seam or a pole with no well-defined texture gradient.
    new_ids=np.concatenate([ids for tiles in panels.values() for ids,_ in tiles])
    p,q,r=faces.T
    a1,a2=pos[q]-pos[p],pos[r]-pos[p]
    t1,t2=uv[q]-uv[p],uv[r]-uv[p]
    det=t1[:,0]*t2[:,1]-t1[:,1]*t2[:,0]
    sign=np.where(abs(det)>1.e-10,np.sign(det),0.)[:,None]
    def total(v):
        out=np.zeros_like(pos)
        for k in (p,q,r):
            np.add.at(out,k,unit(v*sign))
        return out
    tangent=total(a1*t2[:,1,None]-a2*t1[:,1,None])
    bitangent=total(a2*t1[:,0,None]-a1*t2[:,0,None])
    tangent-=normals*np.sum(normals*tangent,axis=1,keepdims=True)
    good=new_ids[np.linalg.norm(tangent[new_ids],axis=1)>.02]
    tangents[good,:3]=unit(tangent[good])
    tangents[good,3]=np.where(np.sum(np.cross(normals,tangent)*bitangent,axis=1)[good]<0,-1,1)
    arrays={"POSITION":pos/1000.,"NORMAL":normals,"TANGENT":tangents,"TEXCOORD_0":uv,"JOINTS_0":joints}
    info={name:sum(map(len,groups)) for name,groups in cuts.items()}
    return changes,arrays,{side:np.concatenate(groups) for side,groups in grips.items()},info

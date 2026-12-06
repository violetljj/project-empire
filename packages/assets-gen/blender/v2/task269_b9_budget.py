"""Spend the pennant's draw budget on near-planar interior clothing edges, never hands or feet."""
from collections import defaultdict

import numpy as np


def unit_rows(values):
    return values / np.maximum(np.linalg.norm(values,axis=1,keepdims=True),1.e-12)


def candidates(glb, part, names):
    attrs=part["attributes"]
    p=glb.array(attrs["POSITION"])
    ids,rep,weld=np.unique(np.round(p,6),axis=0,return_index=True,return_inverse=True)
    weights=glb.array(attrs["WEIGHTS_0"]);joints=glb.array(attrs["JOINTS_0"])
    major=np.asarray(names)[joints[np.arange(len(joints)),weights.argmax(1)]][rep]
    allowed=np.array([n in ("Chest","Spine","Pelvis","Withers") or n.startswith(("Arm.","Fore.","Thigh.","Clavicle.")) for n in major])
    tri=glb.array(part["indices"]).reshape(-1,3)
    geo=weld[tri]
    norm=unit_rows(np.cross(ids[geo[:,1]]-ids[geo[:,0]],ids[geo[:,2]]-ids[geo[:,0]]))
    faces=defaultdict(set);near=defaultdict(set)
    for i,(a,b,c) in enumerate(geo):
        for k,l in ((a,b),(b,c),(c,a)):
            faces[k].add(i)
            near[k].add(l); near[l].add(k)
    choices=[]
    for a,neighbours in near.items():
        if not allowed[a]:continue
        for b in neighbours:
            if b<=a or major[a]!=major[b]: continue
            edge=faces[a]&faces[b]
            if len(edge)!=2 or len(near[a]&near[b])!=2:continue
            if any(len(faces[a]&faces[k])!=2 for k in neighbours):continue
            affected=np.array(sorted(faces[a]-edge))
            if not len(affected):continue
            # Do not move a visible crease onto another plane or invert a surviving triangle.
            old=norm[affected]
            if np.linalg.norm(old.mean(0))<.81:continue
            moved=ids[np.where(geo[affected]==a,b,geo[affected])]
            new=unit_rows(np.cross(moved[:,1]-moved[:,0],moved[:,2]-moved[:,0]))
            similarity=np.einsum("ij,ij->i",new,old)
            if similarity.min()<.84:continue
            d=ids[b]-ids[a]
            score=np.max(np.abs(old@d))+.11*np.linalg.norm(d)+.008*(1-similarity.min())
            choices.append((score,a,b))
    return choices,(rep,weld,near,tri)


def reserve(glb, parts, faces_needed, names):
    if faces_needed<=0:return parts
    bypart={}; ranked=[]
    for i,part in enumerate(parts):
        mat=glb.document["materials"][part["material"]]["name"]
        if "HERALDRY" in mat:continue
        opt,state=candidates(glb,part,names)
        bypart[i]=state
        ranked.extend((cost,i,a,b) for cost,a,b in opt)
    used=defaultdict(set);moves=defaultdict(dict)
    for _,i,a,b in sorted(ranked):
        if a in used[i] or b in used[i]:continue
        near=bypart[i][2]
        moves[i][a]=b
        used[i].update((a,b));used[i].update(near[a]);used[i].update(near[b])
        faces_needed-=2
        if faces_needed<=0:break
    if faces_needed>0:
        raise ValueError(f"Insufficient smooth interior cloth edges; still need {faces_needed} triangles")
    result=list(parts)
    for i,mapping in moves.items():
        part=parts[i]; attrs=dict(part["attributes"])
        rep,weld,_,tri=bypart[i]
        destinations=np.arange(len(rep))
        for a,b in mapping.items():destinations[a]=b
        geo=destinations[weld[tri]]
        keep=(geo[:,0]!=geo[:,1])&(geo[:,0]!=geo[:,2])&(geo[:,1]!=geo[:,2])
        changed=destinations[weld]!=weld
        kept,indices=np.unique(tri[keep],return_inverse=True)
        # VAT tracks every declared vertex ID. Discard loop vertices orphaned by a
        # collapsed face, rather than relying on Blender's importer to discard them.
        for key,old in list(attrs.items()):
            array=glb.array(old).copy()
            if key in ("POSITION","JOINTS_0","WEIGHTS_0"):
                array[changed]=array[rep[destinations[weld[changed]]]]
            acc=glb.source_accessors[old]
            attrs[key]=glb.accessor(array[kept],acc["componentType"],acc["type"],bounds=key=="POSITION")
        index=glb.accessor(indices.reshape(-1,1).astype("<u2"),5123,"SCALAR",bounds=True,index=True)
        result[i]={**part,"attributes":attrs,"indices":index}
    return result

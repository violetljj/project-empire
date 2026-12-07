"""Select issued tools, true anatomical skin and footwear by their connected bind surfaces."""
from copy import deepcopy
from collections import defaultdict
import numpy as np

from regiment_rig import retain_streams
from single_mesh import Glb


def joint_names(doc):
    return [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]


def components(pts, triangles):
    _, inverse = np.unique(pts.round(6), axis=0, return_inverse=True)
    inverse = inverse.ravel()
    roots = list(range(len(pts)))
    def find(a):
        while roots[a] != a:
            roots[a] = roots[roots[a]]
            a = roots[a]
        return a
    for a,b,c in inverse[triangles]:
        root=find(a)
        roots[find(b)] = root
        roots[find(c)] = root
    buckets=defaultdict(list)
    for i,a in enumerate(inverse[triangles[:,0]]):
        buckets[find(a)].append(i)
    return buckets.values()


def read_issued(glb, role, *, replace_shield=False, keep_shield_neutral=False,replace_weapon=False,neutral_banner=False):
    part=glb.document["meshes"][0]["primitives"][0]
    a=part["attributes"]
    triangles=glb.array(part["indices"]).reshape(-1,3)
    points=glb.array(a["POSITION"])
    weights,joints=glb.array(a["WEIGHTS_0"]),glb.array(a["JOINTS_0"])
    bones=np.array(joint_names(glb.document))[joints[np.arange(len(joints)),weights.argmax(1)]]
    # These first-face ranges identify accessories on the pinned c54bbdf0 mesh,
    # not an arbitrary incoming model. The connected-component search preserves
    # all UV-seam duplicates of each selected original piece.
    keep=[]; banner=[]; neutral=[]
    for group in components(points,triangles):
        v=np.unique(triangles[group])
        names=set(bones[v]); first=min(group); n=len(group)
        low_y=points[v,1].min()
        hands=any(j.startswith(("Fingers.","Thumb.")) for j in names)
        shoes=low_y<.005 and any(j.startswith(("Toes.","Foot.")) for j in names)
        wielded=all(j.startswith(("Hand.","WorkTool","Javelin","UpperLimb","LowerLimb","UpperString","LowerString","NockedArrow","Display","Prod.","Cord.")) for j in names)
        shield=names=={"Fore.L"} and (n>=250 or (role=="pavise_warden" and n in (32,36)))
        cargo=(names=={"Chest"} and ((role=="field_pioneer" and first>=4831)
                    or (role=="archer" and first>=5708) or (role=="petard" and first>=5436)
                    or (role=="skirmisher" and first>=5260)))
        pouch=(role=="hospitaller_standard" and names=={"Spine"} and first>=5101)
        if replace_weapon and names=={"Hand.R"}:
            continue
        if shield:
            if replace_shield:
                continue
            if keep_shield_neutral:
                neutral.extend(group)
        if hands or shoes or wielded or shield or cargo or pouch:
            keep.extend(group)
            if role=="hospitaller_standard" and names=={"WorkTool"} and first==4721:
                (neutral if neutral_banner else banner).extend(group)
    faces=np.array(sorted(keep))
    acc=glb.source_accessors[a["COLOR_0"]]
    color=np.frombuffer(glb.view(acc["bufferView"]),dtype="u1",count=4*len(points),offset=acc.get("byteOffset",0)).reshape(-1,4)
    dye=((color[triangles[faces,0],0]>0)|np.isin(faces,banner)) & ~np.isin(faces,neutral)
    return [(part,triangles[faces[~dye]],False),(part,triangles[faces[dye]],True)]


def transfer_materials(out, other):
    doc=out.document
    offset={k:len(doc.get(k,[])) for k in ("images","samplers","textures","materials")}
    for img in other.document["images"]:
        img=img.copy()
        img["bufferView"]=out.append(other.view(img["bufferView"]))
        doc["images"].append(img)
    doc.setdefault("samplers",[]).extend(other.document.get("samplers",[]))
    for tex in other.document["textures"]:
        tex=tex.copy()
        tex["source"]+=offset["images"]
        if "sampler" in tex: tex["sampler"]+=offset["samplers"]
        doc["textures"].append(tex)
    def retarget(tree):
        for k,v in tree.items():
            if isinstance(v,dict):
                if k.endswith("Texture"): v["index"]+=offset["textures"]
                else: retarget(v)
    for mat in deepcopy(other.document["materials"]):
        retarget(mat);doc["materials"].append(mat)
    return offset["materials"]


def primitive(out,src,part,tris,mat,remap=None):
    verts,indices=np.unique(tris,return_inverse=True)
    outattrs={}
    for sem,idx in part["attributes"].items():
        if sem=="COLOR_0": continue
        acc=src.source_accessors[idx]
        x=src.array(idx)[verts]
        if sem=="JOINTS_0" and remap is not None: x=remap[x].astype(x.dtype)
        outattrs[sem]=out.accessor(x,acc["componentType"],acc["type"],bounds=sem=="POSITION")
    return {"attributes":outattrs,"material":mat,"indices":out.accessor(indices.reshape(-1,1).astype("<u2"),5123,"SCALAR",index=True,bounds=True)}


def assemble(reference, outfit, identity, dst, issued):
    out, clothes=Glb(reference),Glb(outfit)
    retain_streams(out)
    offset=transfer_materials(out,clothes)
    mats=out.document["materials"]
    # Published PBR packs put specular strength in the ORM alpha. Preserve its
    # strength when re-atlasing through the regular scalar-only wardrobe input.
    source_mat=mats[0]
    spec=source_mat.get("extensions",{}).get("KHR_materials_specular",{})
    if "specularTexture" in spec:
        from material_atlas import source_map
        pixels,_=source_map(out,dst.parent,spec["specularTexture"],{})
        spec.clear()
        spec["specularFactor"]=float(pixels[:,:,3].mean()/255)
    dye=next(i for i,m in enumerate(mats) if m["name"]=="MAT_TEAM_COLOR")
    parts=[primitive(out,out,p,t,dye if colored else p["material"])
           for p,t,colored in issued if len(t)]
    oldnames=joint_names(out.document)
    names=joint_names(clothes.document)
    remap=np.array([oldnames.index(k) if k in oldnames else -1 for k in names])
    for part in clothes.document["meshes"][0]["primitives"]:
        original=clothes.array(part["attributes"]["JOINTS_0"])
        weights=clothes.array(part["attributes"]["WEIGHTS_0"])
        if np.any((remap[original]<0)&(weights>0)):
            raise ValueError("Unknown garment binding")
        faces=clothes.array(part["indices"]).reshape(-1,3)
        parts.append(primitive(out,clothes,part,faces,part["material"]+offset,np.maximum(0,remap)))
    out.document["meshes"][0].update(name=identity,primitives=parts)
    next(n for n in out.document["nodes"] if "mesh" in n)["name"]=identity
    out.write(dst)

"""Rebuild the land and water transport fleet using the reviewed skeletons.

Run from the repository root, e.g.:
    python -B packages/assets-gen/blender/v2/authoring/sources/convoy-workshop/issue.py \
        --out tmp/convoy-workshop-1226/_scratch/r01 --bake v2_transport_ship_east_asia

Dependencies: NumPy, SciPy and Pillow. Baking additionally uses the project's
Blender exporter (--blender PATH if Blender isn't on PATH). Omit IDs to build
all 17. A shallow checkout may pass --source pointing to the baseline revision's
extracted authoring folder. The ox-cart structure shares the steppe trade-cart
draught animal. The sixteen animated GLBs ship with three VAT files apiece.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import maximum_filter
from broadcloth import atlas, PALETTE
from joinery import Loom, shade_frames, unit, face_normal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
AUTH = HERE.parents[1]
BASE = "2964a91e5aefee39130d53dccf6077d6989f0c59"
OX = "v2_ox_cart_steppe_nomad"
LAND = ["v2_horse_ore_cart_ironforge_guild", *["v2_trade_cart_"+n for n in PALETTE if n != "nordic_viking"]]
SHIPS = ["v2_transport_ship_"+n for n in PALETTE]
# Four older ox rigs use a particularly quick step: doubling the sampling rate
# reduces the largest half-frame position error from 24.7 mm to about 7 mm.
FAST = {"v2_trade_cart_"+n for n in ("east_asia","meso_sun","byzantine_med","ironforge_guild")}


def source(path, root):
    if root:
        return (root/path).read_bytes()
    return subprocess.check_output(["git","show", BASE+":"+(AUTH/path).relative_to(ROOT).as_posix()], cwd=ROOT)


class File:
    def __init__(self, raw):
        size=struct.unpack_from("<I",raw,12)[0]
        self.doc=json.loads(raw[20:20+size])
        self.pr=self.doc['meshes'][0]['primitives'][0]
        data=raw[28+size:]
        self.views=[data[v.get("byteOffset",0):v.get("byteOffset",0)+v["byteLength"]] for v in self.doc["bufferViews"]]

    def acc(self,key):
        ac=self.doc['accessors'][key]
        dt={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[ac['componentType']]
        assert not ac.get('byteOffset')
        return np.frombuffer(self.views[ac['bufferView']],dtype=dt).reshape(ac['count'],-1)

    def put(self,k,values):
        ac=self.doc['accessors'][k]
        if ac['type']=='SCALAR' and values.max()>65535:
            ac['componentType']=5125
        values=values.reshape(-1,1) if ac['type']=='SCALAR' else values
        values=values.astype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[ac['componentType']])
        ac['count']=len(values)
        if 'min' in ac:
            ac.update(min=values.min(0).tolist(),max=values.max(0).tolist())
        self.views[ac['bufferView']]=values.tobytes()

    def image(self,i):
        return Image.open(io.BytesIO(self.views[self.doc['images'][i]['bufferView']])).convert("RGB")

    def store(self,arrays,images,path):
        for attr,i in self.pr['attributes'].items():
            self.put(i,arrays[attr])
        self.put(self.pr['indices'], arrays['tri'])
        count,ntri=len(arrays['POSITION']), len(arrays['tri'])
        self.pr['extras'].update(empireFrontVertices=count,empireFrontTriangles=ntri)
        if path.stem==OX:
            self.doc['asset']['extras']['empireBuildingAtlas'].update(
                frontTriangles=ntri, sourcePrimitives=1,
                sourceSha256=hashlib.sha256(b''.join(self.views[:8])).hexdigest())
        for info,im in zip(self.doc['images'],images,strict=True):
            buf=io.BytesIO()
            im.save(buf, format='PNG', compress_level=4)
            self.views[info['bufferView']]=buf.getvalue()
        blob=bytearray()
        for view,raw in zip(self.doc['bufferViews'], self.views, strict=True):
            view.update(byteOffset=len(blob),byteLength=len(raw))
            blob.extend(raw)
            blob.extend(bytes((-len(blob))%4))
        self.doc['buffers'][0]['byteLength']=len(blob)
        self.doc['asset']['generator']="Caravan Works / Empire"
        text=json.dumps(self.doc,separators=(',',':'),allow_nan=False).encode()
        text+=b' '*(-len(text)%4)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(struct.pack('<4sIIII',b'glTF',2,len(text)+len(blob)+28,len(text),0x4e4f534a)
                        +text+struct.pack('<II',len(blob),0x004e4942)+blob)
        print(path.name,count,'vertices,',ntri,'triangles',flush=True)


def draught(loom, glb, fast_step):
    """Keep the animal and its skeleton; shafts, tack and goods are replaced."""
    attr={k:glb.acc(v) for k,v in glb.pr['attributes'].items()}
    xyz=attr['POSITION']
    tri=glb.acc(glb.pr['indices']).reshape(-1,3)
    unique,inv=np.unique(np.round(xyz,5),axis=0,return_inverse=True)
    t=inv[tri]
    graph=csr_matrix((np.ones(t.size),(t.ravel(),np.roll(t,1,axis=1).ravel())),shape=(len(unique),)*2)
    _,partition=connected_components(graph,directed=False)
    group=partition[inv]
    keep=group==np.argmax(np.bincount(group))
    tri=np.cumsum(keep)[tri[keep[tri].all(axis=1)]]-1
    uv=attr['TEXCOORD_0'][keep].copy()
    size=np.array(glb.image(0).size)
    lo=np.maximum(0,np.floor(uv.min(0)*size).astype(int)-9)
    hi=np.minimum(size,np.ceil(uv.max(0)*size).astype(int)+9)
    skin=[glb.image(i).crop((*lo,*hi)).resize((1024,1024),Image.Resampling.LANCZOS) for i in range(3)]
    uv=(uv*size-lo)/(hi-lo)*.5
    # Curvature-aware edge positions respect hard seams, ground contact and the deformation field.
    xyz,nrm,jnt,wt,mask=[attr[k][keep] for k in ('POSITION','NORMAL','JOINTS_0','WEIGHTS_0','COLOR_0')]
    if fast_step:
        # A pinched transition here makes the old fetlocks fold inside out on
        # the backswing. Leave the weight-bearing sole fully on the hoof and
        # spread the bend over the pastern rather than just two edge loops.
        for side in ("ForeL", "ForeR", "HindL", "HindR"):
            hoof, shin = (loom.joints[side+part] for part in ("Hoof","Shin"))
            rows = np.isin(jnt[:,0], (hoof,shin)) & (xyz[:,1] <= .105)
            alpha = np.clip((xyz[rows,1]-.020)/.085, 0., 1.)
            jnt[rows] = [hoof,shin,0,0]
            wt[rows] = 0
            wt[rows,:2] = np.column_stack((1.-alpha,alpha))
            # Cap the pull on the ribs at long extension. The femur is higher
            # than the humerus on this rig; the contact phase stays untouched.
            leg, torso = loom.joints[side], loom.joints["Torso"]
            start = .203 if side.startswith("Hind") else .179
            rows, slots = np.where((jnt == leg) & (xyz[:,1,None] > start))
            core = jnt[rows] == torso
            target = np.where(core.any(1), core.argmax(1), 3)
            use = (slots != target) & (core.any(1) | (wt[rows,target] == 0))
            rows, slots, target = rows[use], slots[use], target[use]
            transfer = wt[rows,slots] * (.9 * np.clip((xyz[rows,1]-start)/.104, 0., 1.))
            wt[rows,slots] -= transfer
            wt[rows,target] += transfer
            jnt[rows,target] = torso
    edges=np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1)
    edge,idx=np.unique(edges,axis=0,return_inverse=True)
    i,j=edge.T
    # Blending a new vertex across a folding fetlock can flip a triangle during
    # kneeling. Mark shared geometric edges before splitting so seams stay shut.
    refine=(np.minimum(xyz[i,1],xyz[j,1])>.321)
    marks=np.full(len(edge),-1)
    marks[refine]=np.arange(refine.sum())+len(xyz)
    split=marks[idx].reshape(3,-1).T
    count=(split>=0).sum(1)
    blocks=[tri[count==0]]
    for k in range(3):
        one=(count==1)&(split[:,k]>=0)
        a,b,c=np.roll(tri[one],-k,axis=1).T
        d=split[one,k]
        blocks.extend((np.column_stack((a,d,c)),np.column_stack((d,b,c))))
        two=(count==2)&(split[:,(k+2)%3]<0)
        a,b,c=np.roll(tri[two],-k,axis=1).T
        d,e,_=np.roll(split[two],-k,axis=1).T
        blocks.extend(np.column_stack(t) for t in ((a,d,c),(d,e,c),(d,b,e)))
    a,b,c=tri[count==3].T
    d,e,f=split[count==3].T
    blocks.extend(np.column_stack(t) for t in ((a,d,f),(b,e,d),(c,f,e),(d,e,f)))
    tri=np.vstack(blocks)
    edge=edge[refine]
    i,j=edge.T
    span=xyz[j]-xyz[i]
    step=((span*nrm[j]).sum(1)[:,None]*nrm[j]-(span*nrm[i]).sum(1)[:,None]*nrm[i])*.125
    flat=(xyz[i]+xyz[j])*.5
    # A position with several different normals gets a linear midpoint on every copy.
    _,pos,inv=np.unique(xyz,axis=0,return_index=True,return_inverse=True)
    split=np.zeros(len(pos),bool)
    np.logical_or.at(split,inv,np.sum(nrm*nrm[pos[inv]],axis=1)<.999)
    step[split[inv[i]]|split[inv[j]]|(flat[:,1]<.034)]=0
    xyz=np.vstack([xyz,flat+step])
    nrm=unit(np.vstack([nrm,nrm[i]+nrm[j]]))
    uv=np.vstack([uv,(uv[i]+uv[j])*.5])
    mask=np.vstack([mask,mask[i]])
    weights=np.zeros((len(edge),len(loom.joints)))
    for pair in (i,j):
        np.add.at(weights,(np.arange(len(edge))[:,None],jnt[pair]),wt[pair])
    selected=np.argsort(-weights,axis=1)[:,:4]
    values=np.take_along_axis(weights,selected,axis=1)
    wt=np.vstack([wt,values/values.sum(axis=1,keepdims=True)])
    jnt=np.vstack([jnt,selected])
    loom.blocks.append((xyz,nrm,uv,jnt,wt,mask,tri))
    return skin


def occlusion(xyz, nrm, tri):
    """Hemispheric visibility in the rest pose from 48 projected depth fields."""
    probes=np.vstack((xyz,(xyz[tri[:,0]]+xyz[tri[:,1]]+xyz[tri[:,2]])/3))
    cover=np.zeros(len(xyz))
    occluded=np.zeros_like(cover)
    for k in range(48):
        t=(k+.5)/24-1
        ray=np.array([np.cos(2.4*k)*np.sqrt(1-t*t),t,np.sin(2.4*k)*np.sqrt(1-t*t)])
        x=unit(np.cross(ray,[0,1,0]))
        view=probes@np.stack((x,np.cross(ray,x),ray),axis=1)
        pixel=np.rint((view[:,:2]-view[:,:2].min(0))*92).astype(int)
        buf=np.full(pixel.max(0)+1,-1e4)
        np.maximum.at(buf,tuple(pixel.T),view[:,2])
        diff=maximum_filter(buf,size=5)[tuple(pixel[:len(xyz)].T)]-view[:len(xyz),2]
        cosine=np.maximum(nrm@ray,0.)
        cover+=cosine
        occluded+=cosine*np.clip((diff-.022)/.05,0.,1.)
    return 1.-.75*occluded/np.maximum(cover,.001)


def build(key,out,src=None):
    import caravans

    style=next(c for c in PALETTE if key.endswith(c))
    static=key==OX
    rig=File(source("desktop/"+("v2_trade_cart_steppe_nomad" if static else key)+".glb",src))
    skin=rig.doc['skins'][0]
    names=[rig.doc['nodes'][i]['name'] for i in skin['joints']]
    points=np.linalg.inv(rig.acc(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1))[:,:3,3]
    loom=Loom({n:i for i,n in enumerate(names)},dict(zip(names,points)),style)
    old=rig.acc(rig.pr['attributes']['POSITION'])
    if key in SHIPS:
        animal=None
        import ferry
        ferry.make(loom)
    else:
        animal=draught(loom,rig,key in FAST)
        caravans.make(loom,key in (OX,'v2_trade_cart_steppe_nomad'),key==LAND[0])
    xyz,nrm,uv,jnt,wt,mask,tri=loom.assemble()
    if static:
        rig=File(source("building-atlases/"+key+".glb",src))
        ref=rig.acc(rig.pr['attributes']['POSITION'])
        scale=np.ptp(ref,axis=0)/np.ptp(xyz,axis=0)
        scale[1]=scale[2]
        xyz=(xyz-xyz.min(0))*scale+ref.min(0)
        nrm=unit(nrm/scale)
    elif key in SHIPS:
        # Fit in Z around the animated landing bridge pin, never scale the bone transforms.
        anchor=loom.pivot['Ramp'][2]
        z=xyz[:,2]
        for test,limit in ((z<anchor,np.min),(z>=anchor,np.max)):
            z[test]=anchor+(z[test]-anchor)*(limit(old[:,2])-anchor)/(limit(z)-anchor)
    if not (np.isfinite(xyz).all() and np.min(np.linalg.norm(nrm,axis=1))>.99 and
            np.max(np.abs(wt.sum(1)-1))<.0001 and uv.min()>=0. and uv.max()<=1.):
        raise ValueError('Malformed surface, UV, normal or weight')
    idx=mask[tri,0]
    if np.any(idx!=idx[:,:1]) or not np.any(idx):
        raise ValueError("Mixed or missing team regions")
    if np.min(np.linalg.norm(face_normal(xyz,tri),axis=1))<1e-12:
        raise ValueError('Collapsed triangle')
    ao=occlusion(xyz,nrm,tri)
    tex=atlas(style,animal)
    if static:
        # Dedicated horizontal occlusion ramp in the otherwise unused top gutter.
        orm=np.array(tex[2])
        orm[:12,1024:,0]=np.linspace(0,255,1024,dtype=np.uint8)
        tex[2]=Image.fromarray(orm)
        ao_uv=np.column_stack((.5+(.5+ao*1023)/2048,np.full(len(ao),6/2048)))
    else:
        tex.append(Image.fromarray(np.repeat(np.arange(256,dtype=np.uint8)[None,:],16,axis=0)).convert('RGB'))
        ao_uv=np.column_stack(((.5+ao*255)/256,np.full(len(ao),.5)))
    arrays=dict(POSITION=xyz,NORMAL=nrm,TEXCOORD_0=uv,TEXCOORD_1=ao_uv,JOINTS_0=jnt,
                WEIGHTS_0=wt,COLOR_0=mask,TANGENT=shade_frames(xyz,tri,uv,nrm),tri=tri,
                COLOR_1=np.column_stack((ao,ao,ao,np.ones(len(xyz)))))
    path=out/('building-atlases' if static else 'desktop')/(key+'.glb')
    rig.store(arrays,tex,path)
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--bake',action='store_true')
    parser.add_argument('--blender',default='blender')
    parser.add_argument('models',nargs='*')
    args=parser.parse_args()
    for key in args.models or LAND+[OX]+SHIPS:
        if key not in LAND+[OX]+SHIPS:
            parser.error('Unknown caravan model '+key)
        path=build(key,args.out,args.source)
        if args.bake and key!=OX:
            subprocess.run([args.blender,'-b','--factory-startup','-t','2','--python-exit-code','1',
                '-P',str(HERE.parents[3]/'vat_bake.py'),'--',str(path),'--output',str(path.parent/'vat'/key),
                '--fps', '60' if key in FAST else '30', '--skip-preview'],
                check=True,env={**os.environ,'OMP_NUM_THREADS':'1'})


if __name__=='__main__':
    main()

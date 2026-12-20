"""Refit original desktop atlases. Only mill/granary feed the current kit;
the other seven are rebuilt by aegis_keel.py, not from this older study.
Blender: -P aegis_arch.py -- --source <donor-directory> mill granary
"""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import imbuf
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import aegis_arch_joinery as joinery
from aegis_arch_surfaces import CUTS, STAGE, check_donor, stage_refit, dress, bolts_and_canopies
from artisan_civic import Glb, Kit, read_image, stock


def encode(pixels,scratch):
    h,w=pixels.shape[:2]
    target=scratch/'cut.png'
    buf=imbuf.new((w,h),planes=32 if np.any(pixels[:,:,3]!=255) else 24)
    try:
        with buf.with_buffer(write=True) as view:
            np.asarray(view)[:]=pixels[::-1]
        imbuf.write(buf,filepath=str(target))
    finally:
        buf.free()
    return target.read_bytes()


def weather(p,f):
    # Static contact bake on timber overlaps and wall feet. The rotor has
    # separate animation and must not cast a permanent shadow onto the tower.
    bvh=BVHTree.FromPolygons(p[:,:3].tolist(),f.tolist(),all_triangles=True)
    origin=p[:,:3]+p[:,3:6]*.008
    dark=np.zeros(len(p),np.float32)
    horizon=np.arange(23)
    y=(horizon+.5)/len(horizon)*2-1
    radius=np.sqrt(1-y*y)
    rays=np.array([radius*np.cos(horizon*2.39996),y,radius*np.sin(horizon*2.39996)]).T
    for ray in rays:
        indices=np.flatnonzero((p[:,3:6]@ray>.19)&(p[:,14]==0))
        for i in indices:
            distance=bvh.ray_cast(origin[i],ray,.236)[-1]
            if distance is not None:
                dark[i]+=1-distance/.236
    soil=np.exp(-np.maximum(p[:,1]-.085,0)*6.6)
    patina=np.clip(1-.058*dark-.142*soil,.48,1)
    p[:,15]*=np.where(p[:,14]<.5,patina,1)


def add_parts(glb,mesh,role,scratch,images):
    prim,=mesh['primitives']
    a=prim['attributes']
    assert list(a)==['POSITION','NORMAL','TEXCOORD_0','TEXCOORD_1','TANGENT','COLOR_0']
    attrs=list(a.values())
    info=prim['extras']
    n,t=info['empireFrontVertices'],info['empireFrontTriangles']
    p=np.column_stack([glb.array(k) for k in attrs]).copy()
    f=glb.array(prim['indices']).reshape(-1,3).astype(np.int32)
    extra=0
    if role=='market':
        bolts_and_canopies(p,f,*images)
    if role not in ('granary','house_v2'):
        kit=Kit()
        if role.startswith('house'):
            joinery.home(kit,role)
        else:
            getattr(joinery,role)(kit)
        streams,faces=kit.streams(stock(glb,scratch))
        wear=streams.pop('COLOR_1')
        streams['COLOR_0']=streams['COLOR_0'].astype(float)/255
        streams['COLOR_0'][:,1]=np.clip(wear[:,1],.13,1.)
        cut=np.column_stack([streams[k] for k in a])
        assert (f[t:]>=n).all() and (f[:t]<n).all()
        assert np.all(cut[:,:3].min(0)>=p[:,:3].min(0)-.0001)
        assert np.all(cut[:,:3].max(0)<=p[:,:3].max(0)+.0001)
        p=np.concatenate([p[:n],cut,p[n:]]).astype('<f4')
        f=np.concatenate([f[:t],faces+n,f[t:]+len(cut)])
        extra=len(faces)
        info.update(empireFrontVertices=n+len(cut),empireFrontTriangles=t+extra)
    weather(p,f)
    # Restore the converter's 72-byte stream exactly. Original accessor
    # indices stay stable even for the independent WindmillRotor mesh.
    vertex_view=glb.source_accessors[attrs[0]]['bufferView']
    index_view=glb.source_accessors[prim['indices']]['bufferView']
    assert glb.source_views[vertex_view]['byteStride']==72
    for index in attrs:
        glb.source_accessors[index]['count']=len(p)
    index=glb.source_accessors[prim['indices']]
    assert index['componentType']==5123 and f.max()<65536
    prefix=index['count']*2
    for other in glb.source_accessors:
        if other['bufferView']==index_view and other is not index:
            assert other['byteOffset']>=prefix
            other['byteOffset']+=f.size*2-prefix
    index['count']=int(f.size)
    if 'max' in index:
        index['max']=[int(f.max())]
    cap=25000 if role=='town_center' else 8000 if role.startswith('house') else 6000
    total=sum(glb.source_accessors[p['indices']]['count']//3
              for m in glb.document['meshes'] for p in m['primitives'])
    if total>cap or not np.isfinite(p).all() or f.max()>=len(p):
        raise ValueError(f'{role}: invalid buffers or {total} drawn triangles > {cap}')
    print(f'[square] {role}: {total-extra} + {extra} = {total} / {cap}',flush=True)
    glb.document['asset']['extras']['empireBuildingAtlas']['frontTriangles']+=extra
    return {vertex_view:p.astype('<f4').tobytes(),index_view:f.astype('<u2').tobytes()+glb.view(index_view)[prefix:].tobytes()}


def build(path,dest,role,scratch):
    g=Glb(path)
    check_donor(path, g.raw)
    doc=g.document
    assert doc['materials'][0]['name']=='MAT_BUILDING_ATLAS'

    base,normal,orm=[read_image(g,scratch,i) for i in range(3)]
    edits=add_parts(g,doc['meshes'][0],role,scratch,(base,normal,orm))
    dress(role,base,normal,orm)
    for im,pixels in zip(doc['images'][:3],(base,normal,orm)):
        edits[im['bufferView']]=encode(pixels,scratch)
    for i,view in enumerate(g.source_views):
        g.append(edits.get(i,g.view(i)),**{k:v for k,v in view.items() if k in ('target','byteStride')})
    doc['accessors']=g.source_accessors
    doc['asset']['extras']['aegisSquare']={'inputSha256':sha256(g.raw).hexdigest()}
    g.write(dest/path.name)
    if role in ('mill', 'granary'):
        stage_refit(dest/path.name)


def filename(role):
    return 'v2_house_west_europe'+role[5:]+'.glb' if role.startswith('house') else (
        'v2_'+role+'_west_europe'+('_castle' if role=='town_center' else '')+'.glb')


def main(args):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roles',nargs='+',choices=['all',*CUTS])
    parser.add_argument('--source', type=Path, required=True, help='original desktop models/v2 directory')
    opts=parser.parse_args(args)
    if 'all' in opts.roles and len(opts.roles) != 1:
        parser.error('Use all alone, or list roles.')
    dest=STAGE/'arch/assets/models/v2'
    dest.mkdir(parents=True,exist_ok=True)
    for role in CUTS if opts.roles==['all'] else opts.roles:
        with TemporaryDirectory(dir=dest) as folder:
            build(opts.source/filename(role),dest,role,Path(folder))


if __name__=='__main__':
    main(sys.argv[sys.argv.index('--')+1:])

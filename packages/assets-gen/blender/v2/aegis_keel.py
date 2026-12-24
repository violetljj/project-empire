"""Bridgewrights of Hearthford. Blender 5.3 -b --factory-startup -t 4
--python-exit-code 1 -P packages/assets-gen/blender/v2/aegis_keel.py -- all
Build only the listed new designs, never modify the source game assets.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import struct
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from artisan_civic import Kit
from aegis_arch import weather, filename
from aegis_keel_dyes import INDEX, atlas

from aegis_arch_surfaces import STAGE as WORK

HOUSES = {'house':0, 'house_v2':1, 'house_v3':2, 'house_tier1':1, 'house_tier3':0}


def geometry(role):
    k = Kit()
    if role == 'town_center':
        from aegis_bellcourt import build
        build(k)
    elif role == 'market':
        from aegis_exchange import build
        build(k)
    else:
        from aegis_dyers import build
        build(k, HOUSES[role])
    return k


def streams(k, side, columns=4):
    # Coordinates are in Blender tiles. Keep the working volume grounded and
    # centred even where the hoist and stair project beyond opposite corners.
    p = np.array(k.verts, dtype=np.float64)
    lo,hi = p.min(0),p.max(0)
    if side:
        assert lo[2] >= -.06 and np.max(np.abs(p[:,:2])) < side*.55, (lo,hi)
        p[:,:2] = (p[:,:2] - (lo[:2]+hi[:2])*.5)*side/(hi[:2]-lo[:2])
    else:
        p[:,:2] -= (lo[:2]+hi[:2])*.5
    p[:,2] -= lo[2]
    mesh = bpy.data.meshes.new('Keel')
    mesh.from_pydata(p.tolist(),[],k.faces)
    mesh.update()
    mesh.calc_loop_triangles()
    n = len(mesh.loops)
    assert n == len(p)
    ids = np.array([INDEX[key] for key in k.mats])
    face = np.repeat(np.arange(len(k.faces)), [len(f) for f in k.faces])
    normals = np.array([poly.normal[:] for poly in mesh.polygons],dtype=float)
    if not np.allclose(np.linalg.norm(normals,axis=1),1,atol=.001):
        raise ValueError('degenerate face')
    origin = np.array([poly.center[:] for poly in mesh.polygons])
    ix = np.array([f[:2] for f in k.faces])
    axis = p[ix[:,1]] - p[ix[:,0]]
    # Follow the board on timber, the courses on masonry and the eaves
    # on a sloping roof. Orthogonalise tangents on gently twisted cloth.
    timber = np.isin(ids, [0,1,2,3,INDEX['oxblood']])
    board = p[[f[-1] for f in k.faces]] - p[ix[:,0]]
    long = timber & (np.linalg.norm(board,axis=1)>np.linalg.norm(axis,axis=1))
    axis[long] = board[long]
    horizontal = np.cross(np.array([0.,0.,1.]),normals)
    masonry = np.isin(ids,[5,6,7,8,9,11]) & (np.linalg.norm(horizontal,axis=1)>.12)
    if columns==6:
        # Courses follow the eaves, also on a curved haunch or dormer.
        masonry |= np.isin(ids,[8,9,INDEX['moss_tile'],INDEX['umber_tile'],INDEX['copper'],
                               INDEX['lime'],INDEX['honey'],INDEX['quarry'],INDEX['sill'],
                               INDEX['fossil']]) & (np.linalg.norm(horizontal,axis=1)>.09)
    axis[masonry] = horizontal[masonry]
    axis -= normals*np.sum(axis*normals,axis=1)[:,None]
    axis /= np.linalg.norm(axis,axis=1)[:,None]
    down = np.cross(axis,normals)
    relative = p - origin[face]
    projected = np.column_stack(((axis[face]*relative).sum(1),(down[face]*relative).sum(1)))
    radii = np.zeros(len(ids))
    np.maximum.at(radii,face,np.abs(projected).max(1))
    rng = np.random.default_rng(83)
    size = np.where(timber, .56, .43)
    zoom = np.minimum(.452/np.maximum(.001,radii),size)
    offset = rng.uniform(-.82,.82,(len(ids),2))*(.452-radii*zoom)[:,None]
    # A single shared atlas, with a guard band against bilinear bleed.
    centers = np.column_stack((ids%columns,ids//columns))+.5+offset
    uv = (centers[face]+projected*zoom[face,None])/columns
    def gltf(x):
        return x[:,[0,2,1]] * (1,1,-1)
    v = np.ones((n,18))
    v[:,:3], v[:,3:6] = gltf(p),gltf(normals[face])
    v[:,6:8] = v[:,8:10] = uv
    v[:,10:13] = gltf(axis[face])
    v[:,13] = -1
    v[:,14] = ids[face]==INDEX['team']
    # Vary adjacent planks/blocks; preserve dark joints under roof overhangs.
    v[:,15] = rng.uniform(.84,1.,len(ids))[face]
    triangles = np.array([t.loops[:] for t in mesh.loop_triangles],dtype='<u4')
    bpy.data.meshes.remove(mesh)
    weather(v,triangles)
    assert np.isfinite(v).all() and (not side or np.any(v[:,14]))
    return v,triangles


def pack(role, maps):
    side = 4 if role=='town_center' else 3 if role=='market' else 2
    v,f = streams(geometry(role),side)
    limit = 14000 if side==4 else 6000
    if len(f)>limit:
        print(f'[art-review] {role}: {len(f)} triangles vs {limit} reference')
    views,acc,blob = [],[],bytearray()
    def write(data):
        i = len(views)
        views.append(dict(buffer=0,byteOffset=len(blob),byteLength=len(data)))
        blob.extend(data)
        blob.extend(bytes(-len(blob)%4))
        return i
    def add(values,fmt='<f4',**more):
        a = values.astype(fmt)
        i = len(acc)
        width = a.shape[1] if a.ndim==2 else 1
        acc.append(dict(bufferView=write(a.tobytes()),count=len(a),
                        componentType={'<u2':5123,'<u4':5125,'<f4':5126,'u1':5121}[fmt],
                        type='SCALAR' if width==1 else 'VEC'+str(width),**more))
        return i
    mask = v[:,14:18].copy()
    mask[:,1:] = 1
    wear = np.ones_like(mask)
    wear[:,:3] = v[:,15:16]
    attrs = dict(POSITION=add(v[:,:3],min=v[:,:3].min(0).tolist(),max=v[:,:3].max(0).tolist()),
                 NORMAL=add(v[:,3:6]), TEXCOORD_0=add(v[:,6:8]), TEXCOORD_1=add(v[:,8:10]),
                 TANGENT=add(v[:,10:14]), COLOR_1=add(wear), COLOR_0=add(mask*255,'u1',normalized=True))
    primitive = dict(attributes=attrs,material=0,indices=add(f.reshape(-1),'<u2' if f.max() < 65535 else '<u4'),
        extras=dict(empireFrontVertices=len(v), empireFrontTriangles=len(f), empireTeamColorAttribute='COLOR_0.r'))
    images = [dict(bufferView=write(b),mimeType='image/png',name=name)
              for name,b in zip(('Bridgewright mineral pigments','Relief','Occlusion roughness metal'),maps)]
    name = Path(filename(role)).stem
    material = dict(name='MAT_BUILDING_ATLAS',doubleSided=False,normalTexture=dict(index=1),
        pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicRoughnessTexture=dict(index=2)),
        occlusionTexture=dict(index=2,texCoord=1))
    audit = dict(sourceSha256=sha256(blob).hexdigest(),frontTriangles=len(f),sourcePrimitives=1,independentNodes=[])
    doc = dict(asset=dict(generator='Hearthford Kit / Blender '+bpy.app.version_string,version='2.0',
                          extras=dict(empireBuildingAtlas=audit)),scene=0,scenes=[dict(nodes=[0])],
        nodes=[dict(name=name+'__fitted',mesh=0)],meshes=[dict(name=name,primitives=[primitive])],
        images=images,textures=[dict(sampler=0,source=i) for i in range(3)],
        samplers=[dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071)],materials=[material],
        buffers=[dict(byteLength=len(blob))],bufferViews=views,accessors=acc)
    data = json.dumps(doc,separators=(',',':')).encode()
    data += b' '*(-len(data)%4)
    target = WORK/'building-atlases'/filename(role)
    target.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(data)+len(blob),len(data),0x4E4F534A)
                       +data+struct.pack('<I4s',len(blob),b'BIN\x00')+blob)
    print(f'{role} {len(f)} tris {len(v)} vertices {v[:,1].max():.2f} high',flush=True)


if __name__ == '__main__':
    (WORK/'building-atlases').mkdir(exist_ok=True, parents=True)
    names = sys.argv[sys.argv.index('--')+1:]
    if names==['all']:
        names = ['town_center','market',*HOUSES]
    with TemporaryDirectory(dir=WORK) as folder:
        maps = atlas(Path(folder))
        for role in names:
            pack(role,maps)

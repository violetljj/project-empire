"""Surface study for the packed Aegis atlases (a55d8304). Keep their
exact texel count, metallic channel, secondary occlusion and team mask.
Atlas coordinates are in pixels; pitch depends on the original texel density.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np


# All offline bakes share a scratch tree, never the running client's assets
# or the old playable preview. Set this to a per-run root for parallel work.
STAGE = Path(os.environ.get('EMPIRE_HEARTHFORD_STAGE') or
             Path(__file__).resolve().parents[4] / 'tmp/saint/candidate').resolve()


# x, y, width, height. The page dimensions pin the artisan layout.
CUTS = {
    'town_center': ((768,1776), ('slate',181,1481,236,171,13),('ashlar',279,532,278,277,12),
                    ('oak',0,532,279,278,18),('plaster',290,0,469,504,31)),
    'market': ((784,3024), ('slate',0,2842,312,157,14),('oak',0,801,293,299,19),
               ('plaster',329,0,378,401,28),('ashlar',0,2391,242,232,17)),
    'mill': ((608,1744), ('white',0,581,380,341,30),('shingle',0,922,285,318,24),
             ('oak',0,1240,282,281,19),('sail',0,0,556,581,135)),
    'granary': ((1104,1792), ('slate',800,1543,212,135,13),('oak',313,437,301,302,18),
                ('plaster',339,0,369,336,31),('ashlar',258,1543,233,212,17)),
    'house': ((368,2368), ('reed',183,1019,161,182,23),('oak',156,1202,179,179,16),
              ('plaster',0,635,198,200,24)),
    'house_tier1': ((368,2128), ('reed',0,855,171,208,20),('oak',0,1247,171,174,16),
                    ('plaster',109,635,166,189,21)),
    'house_tier3': ((560,1696), ('shingle',0,1376,399,120,18),
                    ('oak',144,635,179,189,16), ('plaster',362,0,192,238,22),
                    ('ashlar',162,1184,169,168,13)),
    'house_v2': ((400,2240), ('shingle',0,1890,383,118,16),
                 ('oak',167,1206,176,176,16), ('plaster',0,635,182,207,22),
                 ('ashlar',180,1383,168,170,14)),
    'house_v3': ((368,2368), ('oak',175,1094,174,179,16), ('plaster',113,635,194,215,22),
                 ('slate',156,2209,112,93,12),('ashlar',175,1274,173,168,14)),
}

# Pigments relative to the old baked material rather than a building-wide
# colour wash. Tile courses, lime and frames each weather independently.
PIGMENTS = {
    'town_center': {'slate': (.88,1.06,1.16), 'plaster': (1.05,1.10,1.13),
                    'ashlar': (1.04,1.05,1.10), 'oak': (.88,.85,.83)},
    'market': {'slate': (1.28,1.19,.97), 'plaster': (1.03,.96,.86)},
    'mill': {'shingle': (1.09,.81,.78), 'white': (1.06,1.09,1.17)},
    'granary': {'slate': (1.48,1.35,.99), 'plaster': (.83,.93,.94)},
    'house': {'reed': (.93,.99,1.21), 'plaster': (.79,.92,1.01)},
    'house_tier1': {'reed': (.89,.95,1.29), 'plaster': (1.05,1.10,1.19)},
    'house_v2': {'shingle': (1.03,.72,.76), 'oak': (.84,.82,.84)},
    'house_v3': {'slate': (.96,1.16,.89), 'plaster': (1.01,.88,.81)},
    'house_tier3': {'shingle': (.68,.86,1.14), 'plaster': (.96,1.04,1.09)},
}

def random_field(x,y):
    return np.mod(np.sin(x*76.91 + y*174.83)*16345.976,1)-.5


def noise(x,y):
    a,b=np.floor(x),np.floor(y)
    i,j=x-a,y-b
    def lerp(t,l,r):
        return l+(r-l)*t*t*(3-2*t)
    return lerp(j,lerp(i,random_field(a,b),random_field(a+1,b)),
                lerp(i,random_field(a,b+1),random_field(a+1,b+1)))


def surface(kind,w,h,s):
    y,x=np.mgrid[:h,:w].astype(np.float64)
    fine=noise(x/3,y/3)
    grain=random_field(x,y)
    blot=noise(x/35,y/34)
    weather=noise(x/9,y/11)
    pitting=weather*.22+fine*.15+grain*.11
    tone=1+weather*.068+grain*.07+blot*.123
    if kind=='oak':
        growth=y+noise(x/38,y/12)*3.8+1.3*np.sin(y*.19+x*.033)
        fibre=noise(x/27,growth*1.02)
        board=y/s+noise(x/45,y/19)*.029
        crack=np.exp(-np.square((board-np.rint(board))/.049))
        age=random_field(3,np.floor(board))
        return (1.07,.97,.85),tone+.37*fibre+.36*age-.38*crack,.52*fibre-.88*crack+pitting,180
    if kind=='reed':
        fibre=noise((x+noise(x/18,y/30)*2)*.68,y/34)
        bundle=noise(x/12,y/52)
        cut=(y+weather*3+bundle*4+grain*2)%s/s
        return (1.28,1.24,1.11),tone+.37*fibre+.26*bundle+.24*cut-.3*(cut<.09),fibre+.62*cut,218
    if kind=='sail':
        seam=np.abs((x+fine)%s/s-.5)
        return (1.23,1.21,1.16),1+.07*weather-.29*(seam<.016)-.14*(seam<.035),.42*(seam<.019)+pitting,220
    if kind=='plaster':
        return (1.14,1.08,.98),tone,pitting*1.8,229
    roof=kind in ('slate','shingle')
    pitch=s*(1.23 if roof else 1.96)
    course=(y+fine*.84+weather*1.12+blot*1.83)/s
    row=np.floor(course)
    block=(x+weather+grain*.75)/pitch+row*.5+random_field(row,0)*.14
    tile=np.floor(block)
    skew=random_field(tile,row)
    u=block-tile
    v=course-row
    edge=np.minimum(np.minimum(u,1-u)*pitch,np.minimum(v,1-v)*s)
    lip=np.clip(edge/1.94,0,1)
    color=tone+.47*skew+.045*fine
    if roof:
        # Small breaks in the butt line and mottled lichen in rain paths.
        chip=np.clip((fine+weather*1.16-.22)*3,0,1)*np.clip(1-edge/3,0,1)
        damp=np.clip((blot+weather*.57-.25)*4.,0,1)
        color+=.18*damp-.27*chip
        color+=.18*v-.39*np.exp(-v*6)-.32*(1-lip)
        color-=.081*(row%4==1)
        relief=lip*.83+v*1.05+pitting-.57*chip
        tint=(.735,.872,1.015) if kind=='slate' else (1.1,.96,.84)
        tint=np.array(tint)+damp[:,:,None]*np.array([.128,.066,-.142])
        return tint,color,relief,183+24*damp
    if kind=='white':
        color=1+(color-1)*.63-.23*(1-lip)
        return (1.12,1.08,.96),color,.91*lip+pitting*2,226
    return (1.16,1.11,1.03),color-.36*(1-lip),1.26*lip+pitting*1.4,209


def dress(role,base,normal,orm):
    (width,height),*cuts=CUTS[role]
    assert base.shape[:2]==normal.shape[:2]==orm.shape[:2]==(height,width)
    for kind,x,y,w,h,pitch in cuts:
        area=np.s_[y:y+h,x:x+w]
        tint,color,relief,roughness=surface(kind,w,h,pitch)
        tint=np.asarray(tint)*PIGMENTS[role].get(kind,1.)
        if kind in ('slate','shingle','reed','plaster'):
            yy,xx=np.mgrid[:h,:w]
            # Warm sun bleaching vs. cool damp patches, grouped above mip scale.
            patch=noise((xx+3*yy*.14)/(pitch*2.1),yy/(pitch*1.45))
            tint=tint+patch[:,:,None]*np.array([.14,.045,-.13])
        albedo=base[area][:,:,:3].astype(float)
        # Keep old flecks, reduce contrast of old slate lines beneath fresh courses.
        if kind in ('slate','shingle'):
            albedo=.41*albedo+.59*np.mean(albedo,axis=(0,1))
        base[area][:,:,:3]=np.clip(albedo*tint*color[:,:,None],0,255).astype(np.uint8)
        dy,dx=np.gradient(relief)
        n=normal[area][:,:,:3].astype(float)/127.5-1
        n[:,:,:2]=n[:,:,:2]*.65+np.stack((-dx,dy),axis=2)*.91
        n[:,:,2]=np.maximum(n[:,:,2],.76)
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        normal[area][:,:,:3]=np.rint((n+1)*127.5).astype(np.uint8)
        orm[area][:,:,1]=np.clip(roughness+64*(1-color),97,252).astype(np.uint8)

def bolts_and_canopies(p,f,base,normal,orm):
    """Reclaim blank albedo area above the AO-only islands. The original
    occlusion channel stays on UV1; loomed patterns follow the canvas UV0."""
    width,height=784,3024
    x,y,z=p[:,:3].T
    uvx,v=np.floor(p[:,6:8]*[width,height]).astype(int).T
    colour=base[v,uvx,:3].astype(int)
    tint=colour[:,0]
    red=(tint==166)&(colour[:,1]==75)
    blue=(tint==69)&(colour[:,1]==95)
    linen=(v>=407)&(v<801)&(uvx<396)
    arm=(y>.745)&(y<1.228)&(z<.744)&(z>-.3)&(abs(x)>.229)&(abs(x)<1.43)
    fabric=(blue|red|linen)&arm
    # Don't touch inventory with a matching colour on the back of the stall.
    faces=f[np.all(fabric[f],axis=1)]
    cloth=np.unique(faces)
    assert len(cloth)>570
    l,r=32,368
    for side,a in ((-1,l),(1,r)):
        sel=cloth[x[cloth]*side>0]
        xx=.5+(x[sel]-side*.829)/1.186
        zz=(z[sel]+.28)/(.876 if side<0 else .967)
        p[sel,6]=(a+14+xx*280)/width
        p[sel,7]=(1140+14+zz*252)/height
        # A slack edge between each pair of seams.
        p[sel,1]-=.024*np.sin(xx*5*np.pi)**2*np.clip(zz*1.62,0,1)
        iy,ix=np.mgrid[:300,:308]
        s=(ix-14)/56
        t=(iy-14)/252
        stripe=(np.clip(np.floor(s),0,4)%2)==0
        u=s%1
        dark=(151,84,64) if side<0 else (68,100,112)
        rgb=np.where(stripe[:,:,None],dark,(201,181,139)).astype(float)
        # Pale piping, narrow contrasting thread and a border near the pole.
        rgb[np.minimum(u,1-u)<.039]=(226,178,104)
        border=((t>.906)&(t<.946)) | ((t>.866)&(t<.884))
        rgb[border]=np.where(stripe[border,None],(247,198,123),dark)
        shade=.83+.17*np.sin(u*np.pi)+.086*noise(ix/6,iy/44)+.095*random_field(ix,iy)
        area=np.s_[1140:1440,a:a+308]
        scuff=noise(ix/11,iy/18)*.18+noise(ix/3,iy/3)*.21
        shade+=(scuff-.104)*np.clip((t-.74)*4,0,1)+.055*noise(ix/40,iy/86)
        assert base[area][:,:,:3].max()==0
        base[area][:,:,:3]=(rgb*shade[:,:,None]).clip(0,255)
        orm[area][:,:,1]=218
        normal[area][:,:,0]=(128+17*np.sin(u*2*np.pi)).astype(np.uint8)
    # Woven bindings for the individual bolts on the oak counter.
    sel=(x>.394)&(x<1.251)&(z>.86)&(z<1.22)&(y>.495)&(y<.817)
    sel &= (v==3007)|((v==2849)&np.isin(uvx,[721,738,772]))
    for n,swatch in enumerate(((58,88,118),(180,99,55),(216,178,99),
                               (200,200,166),(56,137,123),(116,63,94),(229,208,173))):
        cx=.499+.166*n
        ix=np.flatnonzero(sel&(abs(x-cx)<.081))
        origin=18+n*98
        p[ix,6]=(origin+45+(x[ix]-cx)*384)/width
        p[ix,7]=(1509+(z[ix]-.87)*372)/height
        yy,xx=np.mgrid[:176,:90]
        a=np.s_[1490:1666,origin:origin+90]
        assert base[a][:,:,:3].max()==0
        rgb=np.broadcast_to(swatch,(*xx.shape,3)).copy()
        rgb[(abs(yy-44)<4)|(abs(yy-120)<4)]=(226,174,94)
        rgb[(abs(yy-36)<2)|(abs(yy-128)<2)]=(89,55,30)
        base[a][:,:,:3]=(rgb*(1+.15*random_field(xx,yy))[:,:,None]).clip(0,255)
        orm[a][:,:,1]=215

# Desktop *output* of a8416de9, not the packed authoring files in Git.
# This pass cuts fixed vertex/UV ranges; never refit a published refit.
DONORS = {
    'v2_farm_west_europe': '648edaec1ff47ed9aba6fa5952c94b4423a5236da4c97de4b043cefa449f32a0',
    'v2_granary_west_europe': '7fdf7b4b8cc9fc86c29edfe995388091f9142c01e09aba6f9e0a0af5363f01bf',
    'v2_house_west_europe': 'c43622e3fb924e568ea525fde1299e77df0d2f4fbf57b02f690f7bdd07d36b65',
    'v2_house_west_europe_tier1': 'c403c5e5f269fb04a3e2abd53a7d1994ba87e2c1b6b55b395f281f1ac881ed41',
    'v2_house_west_europe_tier3': 'bbac1ac3a69831424808ca23a6eafab2d88268eb44a50f9bfbf699369425919d',
    'v2_house_west_europe_v2': '5e345e6bb6bb93d95891baf03949cf03d5f7170ab7783995f0b57b53ce74435d',
    'v2_house_west_europe_v3': 'f6d66c04360817b9038eec372d44d3b65b6f5da3dfd7e5b33d34606f2e6e4903',
    'v2_market_west_europe': 'e1bc3c38d4c76c54cdb49c34fd09890d5a3c4463ef33968b5f865a8d28bc6b28',
    'v2_mill_west_europe': '692f4ef634044b7d9a0b303e655882522e6c36bc7027264dd97ba913384c309a',
    'v2_town_center_west_europe_castle': 'b8de067c7dc39a4928298245f147e44161ec1d5358cbafbb50aed8363dca3e07',
}


def check_donor(path, data):
    if sha256(data).hexdigest() != DONORS.get(path.stem):
        raise ValueError(f'{path}: expected original desktop GLB from a8416de9')


def atlas_bytes(b):
    """Split the edited single-draw streams back into authoring mask + wear.
    Preserve mesh boundaries (the mill sails have their own articulated node).
    """
    end = 20 + int.from_bytes(b[12:16], 'little')
    g = json.loads(b[20:end])
    data = memoryview(b)[end+8:]
    views, streams = g['bufferViews'], g['accessors']
    g['bufferViews'], g['accessors'] = [], []
    out = bytearray()

    def add(chunk):
        i = len(g['bufferViews'])
        g['bufferViews'].append(dict(buffer=0, byteOffset=len(out), byteLength=len(chunk)))
        out.extend(chunk)
        out.extend(bytes(-len(out) % 4))
        return i

    def stream(i):
        a = streams[i]
        v = views[a['bufferView']]
        size = dict(VEC2=2, VEC3=3, VEC4=4, SCALAR=1)[a['type']]
        dtype = np.dtype({5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']])
        return np.ndarray((a['count'], size), dtype, data, v.get('byteOffset', 0)+a.get('byteOffset', 0),
                          (v.get('byteStride', size*dtype.itemsize), dtype.itemsize)).copy()

    def write(a, array):
        idx = len(g['accessors'])
        meta = {k:v for k,v in a.items() if k not in ('byteOffset', 'bufferView')}
        meta['bufferView'] = add(array.tobytes())
        g['accessors'].append(meta)
        return idx

    for mesh in g['meshes']:
        part, = mesh['primitives']
        attr = part['attributes']
        mask = stream(attr.pop('COLOR_0'))
        for name, i in list(attr.items()):
            attr[name] = write(streams[i], stream(i))
        wear = np.ones_like(mask)
        wear[:, :3] = mask[:, 1:2]
        assert np.isin(mask[:, 0], [0, 1]).all()
        mask[:, 1:] = 1
        a = dict(type='VEC4', componentType=5126, count=len(wear))
        attr['COLOR_1'] = write(a, wear)
        attr['COLOR_0'] = write(dict(a, componentType=5121, normalized=True), (mask*255).astype('uint8'))
        idx = part['indices']
        indices = stream(idx)
        assert int(indices.max()) < len(mask)
        part['indices'] = write(streams[idx], indices)
    for img in g['images']:
        v = views[img['bufferView']]
        offset = v.get('byteOffset', 0)
        img['bufferView'] = add(data[offset:offset+v['byteLength']])
    g['buffers'][0]['byteLength'] = len(out)
    # The desktop packer orders textures by first use (including emissive).
    # Restore the author's base / normal / ORM / emissive texture indices.
    mat = g['materials'][0]
    textures = g['textures']
    for block in (mat, mat['pbrMetallicRoughness']):
        for key, value in block.items():
            if key.endswith('Texture'):
                value['index'] = textures[value['index']]['source']
    g['textures'] = sorted(textures, key=lambda t: t['source'])
    mat['doubleSided'] = False
    g['asset']['extras']['empireBuildingAtlas']['sourceSha256'] = sha256(b).hexdigest()
    doc = json.dumps(g, separators=(',', ':')).encode()
    doc += b' ' * (-len(doc) % 4)
    header = struct.pack('<4sIIII', b'glTF', 2, 28+len(doc)+len(out), len(doc), 0x4e4f534a)
    return header + doc + struct.pack('<I4s', len(out), b'BIN\0') + out


def stage_refit(model):
    """Return the edited desktop mesh to the two-colour authoring format."""
    dest = STAGE / 'building-atlases' / model.name
    data = atlas_bytes(model.read_bytes())
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / model.name
        tmp.write_bytes(data)
        tmp.replace(dest)
    print(dest, sha256(data).hexdigest(), flush=True)

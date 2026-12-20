"""Hearthford: seeded painterly harvest cards using free space in the farm atlas.
Run: python -B packages/assets-gen/blender/v2/aegis_grain.py --source <donor-directory>
"""
import argparse
import io
import json
import math
from pathlib import Path
from random import Random
import struct

import numpy as np
from PIL import Image, ImageDraw

from aegis_arch_surfaces import STAGE, check_donor, stage_refit

OUT = STAGE / 'grain/assets/models/v2/v2_farm_west_europe.glb'
SIZE = (1056,1120)
CELLS = [(12+i*260,373,242) for i in range(4)]+[(14+i*250,636,227) for i in range(3)]


def spray(seed,side):
    """Paint individual culms, sword leaves, and hanging alternating grains."""
    rng=Random(123+seed)
    r=rng.uniform
    scale=3
    canvas=Image.new('RGBA',(256*scale,256*scale))
    draw=ImageDraw.Draw(canvas)
    def color(rgb,t):
        return tuple(min(255,round(a*t)) for a in rgb)
    def line(path,col,width=1):
        draw.line([(round(x*scale), round(y*scale)) for x,y in path],fill=col,
                  width=max(1,round(width*scale)),joint='curve')
    def curve(p,m,q):
        return [tuple((1-t)**2*a+2*t*(1-t)*b+t*t*c for a,b,c in zip(p,m,q))
                for t in np.linspace(0.,1.,21)]
    def grain(x,y,angle,shade,lit):
        length=r(4.2,6.2)
        u,v=math.cos(angle),math.sin(angle)
        tip=x+u*length,y+v*length
        line([(x,y),tip],color((167,97,25),shade),4.2)
        line([(x-v,y+u),(tip[0]-v,tip[1]+u)],color((240,179,60),shade),3.1)
        if lit:
            line([(x-.6*v,y+.6*u),tip],color((255,227,141),shade),1.45)
        line([tip,(x+u*13,y+v*13)],color((245,211,112),shade),.92)
    def leaf(base,ratio,shade):
        x,y=base
        d=rng.choice([-1,1])*min(r(21,66),x*.9,(256-x)*.9)
        h=r(44,87)*ratio
        spine=curve(base,(x+.37*d,y-h),(x+d,y-h*r(.4,1.2)))
        w=r(2.2,5.2)
        tint=rng.choice([(154,155,55),(185,155,60),(120,134,46),(201,168,55)])
        for i in range(20):
            t=i/20
            breadth=max(.7,w*(1-t)**.62*(.44+math.sin(t*math.pi)))
            line(spine[i:i+2],color(tint,shade*(.64+.58*t)),breadth*2)
        line(spine,color((216,197,87),shade),.96)
    # Stems are deliberately wider near the root to keep coverage after mipmapping.
    for k in range(19):
        base=r(44,210)
        top=r(92,150) if k<6 else r(44,90)
        tip=min(223,max(29,base+r(-43,43)+r(0,13)))
        lean=1 if tip<116 else -1
        if 55<tip<192 and rng.random()<.6: lean=rng.choice([-1,1])
        path=curve((base,259),(base+r(-13,13),top+48),(tip,top))
        shade=r(.78,1.08)*(1-.04*(seed%3))
        line(path,color((102,100,26),shade),4.)
        line(path,color((208,170,67) if seed!=5 else (179,166,49),shade),2.7)
        leaf(path[2],1,shade)
        leaf(path[6],1,shade)
        leaf(path[12],.82,shade)
        if k<6:continue
        # Bending rachis; the grains sit on two sides of the axis.
        run=lean*r(26,46)
        ear=curve((tip,top),(tip+run*.23,top-r(38,56)),(tip+run,top+r(-13,10)))
        line(ear,color((201,146,46),shade),3.8)
        for i in range(1,19):
            x,y=ear[i]
            a=math.atan2(ear[i+1][1]-y,ear[i+1][0]-x)
            grain(x,y,a+(-1 if i%2 else 1)*r(.44,1.1),shade*r(.92,1.12),i%3!=1)
    pixel=np.array(canvas.resize((side,side),Image.Resampling.LANCZOS))
    # The clear parts still carry straw colours for non-premultiplied samplers.
    void=pixel[:,:,3]<45
    pixel[void,:3]=(181,147,63)
    return pixel


def paint(pages):
    albedo,normal,orm=pages
    rgba=np.dstack((albedo,np.full(albedo.shape[:2],255,dtype=np.uint8)))
    for i,(x,y,w) in enumerate(CELLS):
        block=np.s_[y:y+w,x:x+w]
        assert not albedo[block].any()
        blades=spray(i,w)
        rgba[y-6:y+w+6,x-6:x+w+6,3]=0
        rgba[block]=blades
        # Only UV0 is free here. UV1 of the retained parts still needs the old AO.
        dy,dx=np.gradient(blades[:,:,1].astype(float))
        for channel,a in enumerate((dx,dy)):
            normal[block][:,:,channel]=np.clip(128-a*.34,76,179)
        normal[block][:,:,2]=251
        orm[block][:,:,1:]=(211,0)
    rgba[627:872,765:1013,:3]=np.uint8(albedo[627:872,765:1013]*[.91,.78,.61])
    soil=rgba[:357,:302,:3]
    dirt=Image.fromarray(np.uint8(soil*[.84,.79,.68]))
    pen=ImageDraw.Draw(dirt)
    rng=np.random.default_rng(318)
    for x,y in rng.integers((0,0),(302,357),(860,2)):
        shade=rng.uniform(.58,1.22)
        pen.line((int(x),int(y),int(x+rng.normal(1,3)),int(y+rng.normal(3,5))),
                 fill=tuple(int(i*shade) for i in (159,120,65)),width=1)
    soil[:]=np.asarray(dirt)
    pages[0]=rgba


def unit(v):
    return v/np.linalg.norm(v)


def reap():
    """Crossed clumps, curved twice in the prevailing wind, bent normals."""
    rng=Random(1203)
    rand=rng.uniform
    verts,faces=[],[]

    def card(x,z,width,height,angle,kind,lean,light):
        u,v,w=CELLS[kind]
        k=len(verts)
        right=np.array([math.cos(angle),0,math.sin(angle)])
        normal=np.array([-right[2],0,right[0]])
        flip=rng.choice((-1,1))
        for j,h in enumerate((0.,.54,1.)):
            for s in (-1,1):
                pos=np.array((x+lean*h*h,.043+height*h,z-.03*h*h))
                pos+=right*s*width*(.39+.11*h)
                n=unit(normal*(.51-.33*h)+right*s*.28+np.array([0.,.8,0.]))
                tangent=unit(right-n*np.dot(n,right))*flip
                uv=((u+w*(.5+.498*flip*s))/SIZE[0],(v+w*(.997-.994*h))/SIZE[1])
                verts.append((*pos,*n,*uv,.481,.803,*tangent,-flip,0.,light*(.66+.34*h),1.,1.))
            if j:
                i=k+j*2
                faces.extend(((i-2,i-1,i+1),(i-2,i+1,i)))
    for row in range(7):
        n=10 if row<5 else 8
        for i in range(n):
            x=(row-3)*.352+rand(-.037,.037)
            z=-1.237+(i+.5)*.226+rand(-.037,.037)
            wind=math.sin(3*x+6*z)+.6*math.sin(5*x-2*z)
            lean=.056+.036*wind
            size=.494+.027*wind+rand(-.03,.03)
            a=rand(0.,math.pi)
            for j in range(3):
                kind=rng.randrange(len(CELLS))
                if wind<-.65 and j==0: kind=5
                card(x+rand(-.022,.022),z+rand(-.03,.03),rand(.372,.464),
                     size*rand(.89,1.13),a+j*math.pi/3+rand(-.19,.19),
                     kind,lean,rand(.82,1.))
    for x,z,y,r in ((.782,.924,.535,.151),(1.128,.95,.43,.137),(.948,1.185,.4,.133)):
        start=len(verts)
        for j in range(3):
            card(x,z,r*1.88,y*.41,j*math.pi/3,j,.016,.97)
        for vert in range(start,len(verts)):
            p=list(verts[vert])
            p[1]+=y*.67-.043
            verts[vert]=p
    return np.asarray(verts,dtype='<f4'),np.asarray(faces,dtype='<u2')


def rebuild(source):
    donor = source / OUT.name
    data = donor.read_bytes()
    check_donor(donor, data)
    end=20+struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:end])
    blob=data[end+8:]
    views=doc['bufferViews']
    def view(i):
        d=views[i]
        return blob[d['byteOffset']:d['byteOffset']+d['byteLength']]
    assert views[3]['byteStride']==72
    v=np.frombuffer(view(3),'<f4').reshape(-1,18).copy()
    faces=np.frombuffer(view(4),'<u2').reshape(-1,3)
    assert v.shape==(13710,18) and len(faces)==4972, 'Unexpected farm revision'
    pages=[np.array(Image.open(io.BytesIO(view(i)))) for i in range(3)]
    assert all(page.shape==(1120,1056,3) for page in pages)
    paint(pages)
    doc['materials'][0].update(alphaMode='MASK',alphaCutoff=.5)
    # Ease the rim down rather than letting a vertical bevel read as a plinth.
    soil=v[540:666]
    soil[:,1]*=.39
    soil[:,15]*=.87
    for a in soil:
        if a[4]>0:
            a[3:6]=unit(a[3:6]+np.array([0,1.5,0]))
            a[10:13]=unit(a[10:13]-a[3:6]*np.dot(a[3:6],a[10:13]))
    v[1336:2302,1]-=.037
    v[1336:2302,15]*=.74
    # Keep the three tied wheat shocks in the delivery bay; replace only live stems.
    keep=(np.arange(len(v))>=540)&(np.arange(len(v))<2712)
    keep[13620:]=False
    retained=faces[keep[faces].all(axis=1)]
    ids,ind=np.unique(retained.reshape(-1),return_inverse=True)
    stalks,tris=reap()
    count=len(ids)+len(stalks)
    front=np.vstack((ind.reshape(-1,3),tris+len(ids)))
    part=doc['meshes'][0]['primitives'][0]
    part['extras'].update(empireFrontVertices=count,empireFrontTriangles=len(front))
    doc['asset']['extras']['empireBuildingAtlas']['frontTriangles']=len(front)
    back=stalks.copy()
    # Reflect the tangent in Y with the reversed horizontal normals on the back face.
    back[:,[3,5,11,13]]*=-1
    out_v=np.vstack((v[ids],stalks,v[13620:],back))
    out_i=np.vstack((front,faces[4928:]-13620+count,tris[:,::-1]+count+90)).astype('<u2')
    assert out_i.max()<len(out_v) and len(out_i)<=len(faces)
    for a in doc['accessors']:
        a['count']=len(out_v) if a['bufferView']==3 else out_i.size
    assert np.allclose(out_v[:,:3].min(axis=0),doc['accessors'][0]['min'])
    assert np.allclose(out_v[:,:3].max(axis=0),doc['accessors'][0]['max'])
    binary=bytearray()
    def append(i,chunk):
        views[i].update(byteOffset=len(binary),byteLength=len(chunk))
        binary.extend(chunk)
        binary.extend(bytes(-len(binary)%4))
    append(3,out_v.tobytes())
    append(4,out_i.tobytes())
    for i,page in enumerate(pages):
        stream=io.BytesIO()
        Image.fromarray(page).save(stream,'PNG')
        append(i,stream.getvalue())
    doc['buffers'][0]['byteLength']=len(binary)
    meta=json.dumps(doc,separators=(',',':')).encode()
    meta+=b' '*(-len(meta)%4)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    with OUT.open('wb') as output:
        output.write(struct.pack('<4sIIII',b'glTF',2,28+len(meta)+len(binary),len(meta),0x4e4f534a))
        output.write(meta)
        output.write(struct.pack('<I4s',len(binary),b'BIN\0'))
        output.write(binary)
    print(OUT, len(out_v),'vertices',len(out_i),'triangles')
    stage_refit(OUT)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='original desktop models/v2 directory')
    rebuild(parser.parse_args().source)

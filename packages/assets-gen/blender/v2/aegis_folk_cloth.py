"""Re-cut cloth in bind space and paint the issued atlas's unused corner.
Shares the original material, sampler count and atlas dimensions.
"""


import imbuf
import numpy as np

from artisan_people import bell, ramp


def normal(v):
    return v / np.maximum(1.e-8,np.linalg.norm(v,axis=-1,keepdims=True))


def repaint(glb,scratch,linen):
    # Unwrap the plaited straw along the back. Irregular heel scuffs, stains and worn
    # pleats are fixed in the cloth's UV space, not screen-space noise.
    y,x=np.mgrid[0:288,0:448]
    rng=np.random.default_rng(971)
    def nap(width,height):
        taps=rng.normal(size=(288//height+2,448//width+2))
        i,j=x//width,y//height
        u,v=x/width-i,y/height-j
        u=u*u*(3-2*u)
        v=v*v*(3-2*v)
        return ((1-v)*((1-u)*taps[j,i]+u*taps[j,i+1])+
                v*((1-u)*taps[j+1,i]+u*taps[j+1,i+1]))
    grime=nap(27,39)+.64*nap(11,18)+.33*nap(5,6)
    rub=nap(3,4)
    dust=np.maximum(0,grime+rub*.48-.42)
    weave=5*np.cos(2.46*x+np.sin(.1*y))+3*np.sin(1.52*y+.96*x)
    # Plaited rye straw. The coil changes direction at the underside of
    # the brim. Keep the broad sun-faded stripes legible through mipmaps.
    turn=(y+1.4*grime+.35*rub)/7.5
    stitch=np.cos(x*1.25+2.8*np.sin(turn*np.pi))
    ridge=np.cos(turn*2*np.pi)
    braid=bell(y,171,5)+.6*bell(y,151,2.4)
    under=ramp(y,179,196)
    straw=139+18*ridge+13*stitch+6*rub+14*grime-20*dust-53*braid-50*under
    straw-=39*bell(y,111,12)+19*bell(y,82,9)
    straw+=12*bell(y,35,30)+14*bell(y,144,15)
    relief=.69*ridge+.37*stitch+.13*rub+.16*grime+braid
    ao=218+18*ridge-48*under-50*bell(y,110,9)
    # Breeches: deeply dyed wool, worn light at the knees.
    trouser=x>254
    front=(x-351)/26
    knee=bell(y,127+7*np.sin(front*2),34)*bell(front,0,1.4)
    folds=nap(6,28)+.7*nap(17,5)+.81*np.cos(.24*y+2*front+grime*.7)
    wool=78+6*folds+.62*weave+5*rub+19*knee-7*dust-22*bell(y,50,30)
    relief[trouser]=(.44*folds+.023*weave+.16*rub)[trouser]
    ao[trouser]=(183+25*folds-43*bell(y,48,38))[trouser]
    dv,du=np.gradient(relief)
    # Hand painted grain is kept at the source texture size, not tiled at runtime.
    for image in glb.document['images']:
        name=image["name"].split()[-1]
        path=scratch/(name+"_cloth.png")
        path.write_bytes(glb.view(image["bufferView"]))
        buf=imbuf.load(str(path))
        try:
            with buf.with_buffer(write=True) as view:
                tex=np.asarray(view)[::-1]
                if tex.shape[:2]!=(1728,800):
                    raise ValueError("Cloth UV packing changed")
                field=tex[1440:,352:,:3]
                if name=='base':
                    field[:]=np.clip(straw[:,:,None]*[1.09,.87,.55],0,255)
                    field[trouser]=np.clip(wool[trouser,None]*[1.02,.90,.74],0,255)
                    # A warmer sunburn on exposed skin, slightly grizzled jaw.
                    skin=tex[:800,:,:3].astype(float)
                    yy,xx=np.mgrid[:800,:800]
                    jaw=bell(xx,682,51)*bell(yy,32,19)
                    sun=(skin[:,:,0]>skin[:,:,2]+14)
                    shift=1-.29*jaw[:,:,None]
                    skin[sun]*=(shift*[.95,.86,.78])[sun]
                    tex[:800,:,:3]=np.clip(skin,0,255)
                    # Undyed flax with a dirty edge; shadows follow the belt,
                    # underarms and diagonal satchel strap. The baked value
                    # also feeds the existing six homespun colours in Bevy.
                    u,v=x[:153,:153],y[:153,:153]
                    crease=nap(4,28)[:153,:153]+.52*np.sin(.48*u+.06*v)
                    edge=bell(v,128+1.4*np.sin(.5*u),2)
                    flax=162+14*crease+weave[:153,:153]+9*rub[:153,:153]-12*dust[:153,:153]
                    flax-=46*bell(v,100,10)+34*edge+27*bell(v,9,16)+50*ramp(v,98,145)
                    tex[804:957,166:319,:3]=np.clip(flax[:,:,None]*[1.04,.93,.76],0,255)
                    tex[1263:1416,:153,:3]=np.clip((flax+16)[:,:,None]*[1.01,.96,.82],0,255)
                    # Irregular lightening on boot leather and an old belt.
                    tex[962:1109,:315,:3]=np.clip(tex[962:1109,:315,:3].astype(float)*1.24+6,0,255)
                    # A faded, grimy patina on linen, sleeves and oxhide.
                    fiber=weave+12*rub-24*dust-8*grime
                    for top,x0 in [(804,0),(804,166),(804,319),(804,472),(1263,0),(1263,166)]:
                        piece=tex[top:top+153,x0:x0+153,:3]
                        piece[:]=np.clip(piece+fiber[:153,:153,None],0,255)
                    tex[1351:1360,12:151,:3]=tex[1351:1360,12:151,:3]*.62
                    tex[1382:1392,12:151,:3]=tex[1382:1392,12:151,:3]*.64
                elif name=='orm':
                    field[:]=np.clip(np.stack((ao,205+4*relief,.0*x),axis=-1),0,255)
                else:
                    field[:]=np.clip(np.stack((128-43*du,128+49*dv,249-8*np.hypot(du,dv)),axis=-1),0,255)
                if linen:
                    from aegis_linen import cloth_tiles
                    cloth_tiles(tex,name,weave,grime,rub)
                # Match hand pigment at a dedicated sixteen-pixel skin swatch.
                tex[1520:1536,575:591,:3]={"base":[154,103,76],"orm":[227,210,0],
                                          "normal":[128,128,255]}[name]
                tex[1460:1620,594:610,:3]={"base":[72,42,26],"orm":[92,172,0],
                                          "normal":[128,128,255]}[name]
            imbuf.write(buf,filepath=str(path))
        finally:
            buf.free()
        # Replace rather than retaining stale copies of the packed images.
        view=glb.document["bufferViews"][image["bufferView"]]
        offset=view['byteOffset']
        old=(view['byteLength']+3)&~3
        data=path.read_bytes()
        view['byteLength']=len(data)
        data+=b'\0'*(-len(data)%4)
        glb.binary[offset:offset+old]=data
        for item in glb.document["bufferViews"]:
            if item.get("byteOffset",0)>offset:
                item["byteOffset"]+=len(data)-old


def tailor(glb,scratch,*,linen=False):
    part,=glb.document['meshes'][0]['primitives']
    attr=part['attributes']
    def array(key):
        return glb.array(attr[key]).copy()
    def put(key,data):
        acc=glb.source_accessors[attr[key]]
        start=glb.source_views[acc['bufferView']]['byteOffset']+acc.get('byteOffset',0)
        glb.binary[start:start+data.nbytes]=data.tobytes()
    p=array("POSITION").astype(float)*1000
    uv=array("TEXCOORD_0")
    norm=array("NORMAL")
    tangent=array("TANGENT")
    joints=array("JOINTS_0")
    weights=array("WEIGHTS_0")
    names=[glb.document['nodes'][i]['name'] for i in glb.document['skins'][0]['joints']]
    ids=np.arange(len(p))
    head=(ids>=4631)&(ids<5665)&(p[:,1]>585)

    def cut(points):
        x,y,z=points.T
        q=points.copy()
        # Bring the face out from under the cap.
        q[:,2]+=.035*(z+3)*head
        q[:,0]+=(.055+.064*(1-ramp(y,608,643)))*x*head
        q[:,1]+=head*(y-595)*.03
        nape=head*(1-ramp(y,598,625))*(1-ramp(z,-11,3))
        q[:,0]-=.34*nape*x
        q[:,2]-=.34*nape*(z+6)
        # Short, balanced town tool; keep its original grip socket fixed.
        q[:86]=[-173.9,345.1,14.9]+(points[:86]-[-173.9,345.1,14.9])*.79
        return q
    q=cut(p)
    eps=.05
    gradient=np.stack([(cut(p+e)-cut(p-e))/(2*eps) for e in np.eye(3)*eps],axis=2)
    assert np.linalg.det(gradient).min()>.05
    norm[:]=normal(np.linalg.solve(gradient.transpose(0,2,1),norm[:,:,None])[:,:,0])
    tangent[:,:3]=normal((gradient@tangent[:,:3,None])[:,:,0])
    # Keep the entire leather tread rigid during heel and toe strikes.
    for side,sign in (('L',1),('R',-1)):
        sole=(p[:,1]<29)&(p[:,0]*sign>0)
        joints[sole]=[names.index('Foot.'+side),0,0,0]
        weights[sole]=[1,0,0,0]
    xyz=(q*.001).astype('<f4')
    acc=glb.source_accessors[attr["POSITION"]]
    acc.update(min=xyz.min(0).tolist(),max=xyz.max(0).tolist())
    for key,data in (("POSITION",xyz),("TEXCOORD_0",uv),("NORMAL",norm),("TANGENT",tangent),
                     ("JOINTS_0",joints),("WEIGHTS_0",weights)):
        put(key,data)
    repaint(glb,scratch,linen)

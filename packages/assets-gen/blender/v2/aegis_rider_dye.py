"""Dyeable worsted panel. Reuse the empty pockets in the issued rider atlas."""


import imbuf
import numpy as np

from artisan_people import Glb, retain_streams


def check_windows(arrays,faces):
    """Reject a changed source if a new swatch would overwrite old UVs."""
    for channel,size,boxes in [
            ("TEXCOORD_0",(1101,2048),[(16,708,416,852),(504,590,960,812),
                                      (776,852,858,1032),(516,856,756,1024)]),
            ("TEXCOORD_1",(183,2048),[(8,1304,120,1416)])]:
        uv=arrays[channel][faces]*size
        lo,hi=uv.min(axis=1),uv.max(axis=1)
        for x,y,r,b in boxes:
            if np.any(((lo<[r,b])&(hi>[x,y])).all(axis=1)):
                raise ValueError(f"Occupied dye window on {channel} at {(x,y)}")


def worsted(size):
    """Fold fields, buckled warp and inset seam shadows at mip-safe scales."""
    x,y = np.meshgrid(*[np.linspace(-.06,1.06,n) for n in size])
    rng = np.random.default_rng(767)
    felt = rng.normal(0.,1.,x.shape)
    u = x+.061*np.cos(y*3.8+5.*x)+.011*np.sin(y*8.+15.*x)+.063*np.sin(4*y-4*x)
    # Uneven hand-fullering, darker by the inside of the stirrup.
    tuck = np.exp(-((y-.65+.31*u+.1*np.cos(7*x))/.064)**2)
    roll = np.exp(-((y-.72+.31*u+.1*np.cos(7*x))/.05)**2)
    def flecks(scale):
        grid = np.random.default_rng(scale).normal(size=(scale+2,scale+2))
        a,b = np.modf((x+.06)*scale/1.13)
        c,d = np.modf((y+.06)*scale/1.13)
        b,d = b.astype(int),d.astype(int)
        return ((1.-c)*((1.-a)*grid[b,d]+a*grid[b+1,d])
                +c*((1.-a)*grid[b,d+1]+a*grid[b+1,d+1]))
    grain=flecks(9)+.71*flecks(26)+.43*flecks(65)
    mud=np.clip(grain+.4*felt+(y-.83)*6.,0.,1.)
    wear=grain*.14+np.clip(flecks(34)-1.,0.,1.)*.8
    ridges = .44*np.sin(31.*u)+.32*np.sin(48.*u+.7)+.17*np.cos(72.*u+y)
    fine = .09*np.sin(112.*u-y*6.)
    # The nap changes direction at the bias; strongest crease runs from
    # the girth towards the upper fastening.
    fold = ridges+fine-.60*np.exp(-((x-.52+.12*y)/.035)**2)
    gather=np.exp(-((x-.83+.22*y-.053*np.cos(5.1*y))/.026)**2)
    fold += -.83*tuck+.56*roll+.19*grain-.71*gather-.61*np.exp(-((x-.29-.2*y)/.05)**2)
    seam = sum(np.exp(-((x-l)/.006)**2) for l in (.048,.952))
    band = np.exp(-((y-.935)/.011)**2)
    stitches = np.maximum(0.,np.cos(188.*x))*band
    nap = (.45*np.cos(x*670.+y*250.)+.36*np.sin(y*409.-95.*x)+.6*felt)
    base = np.clip(100.+114.*fold+18.*nap-71.*seam-66.*band+88.*stitches-85.*mud+71.*wear,18,225)
    h = fold-.31*seam-.29*band+.28*stitches+.043*nap
    dy,dx = np.gradient(h)
    normal = np.stack((-3.2*dx,1.5*dy,np.ones_like(x)),-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    ao = np.clip(155.+92.*fold-90.*(1.-np.clip(y*4.,0.,1.))-42.*seam-84.*mud,30,241)
    return {"base":np.stack((base*1.035,base,base*.94),-1),
            "normal":127.5+127.5*normal,
            "orm":np.stack((ao,230.+nap*6.,np.zeros_like(x)),-1),
            "ao":np.stack((ao,ao,ao),-1)}


def inlay(source,destination,work):
    # Both windows are inside the original material pages; no extra GPU texture.
    model=Glb(source)
    retain_streams(model)
    pigment=worsted((456,222))
    folds=worsted((112,112))
    # Tarnished braiding and faded linen for the non-dyeable heraldry.
    y,x=np.mgrid[0:168,0:240]
    soil=np.random.default_rng(832).normal(size=x.shape)
    scale=.90+.1*np.sin(.27*x+.52*np.cos(.31*y))+.07*np.cos(.113*x+.38*y)
    flecks=np.sin(x*.46)+.7*np.cos(x*.89+y*.27)+.44*np.sin(y*.72)+.8*soil
    muck=np.clip((y%84-41.)*.03+flecks-.87,0.,1.)
    tone=scale-.45*muck+.081*soil
    rgb=np.where((y<84)[...,None],[176.,123.,74.],[226.,211.,185.])*tone[...,None]
    edge={"base":rgb,
          "orm":np.stack((194.*scale,214.+21.*muck,np.maximum(0.,(84.-y)*.25)),-1),
          "normal":np.stack((128.+12.*soil,128.+13.*flecks,251.+0.*y),-1)}
    # Matched rows of small dark metal links in the old atlas gutter.
    y,x=np.mgrid[0:180,0:82]
    u=(x+4*((y//5)%2))%8.-3.5
    v=y%5.-2.
    link=np.exp(-((np.hypot(u*.67,v)-1.63)/.67)**2)
    scuff=np.random.default_rng(103).normal(0,.14,u.shape)
    grey=56.+90.*link+19.*np.sin(.27*x)+46.*scuff
    dy,dx=np.gradient(link)
    links={"base":np.stack((grey*.91,grey*.95,grey),-1),
           "normal":np.stack((128.-69.*dx,128.+69.*dy,245.+0.*x),-1),
           "orm":np.stack((160.+77.*link,145.+19.*scuff,173.+60.*link),-1)}
    # Blueprint of the same tablet-woven braid on the cloak and bard.
    # Interlocked broken diamonds sit *between* two slender wheat cords.
    y,x=np.mgrid[0:144,0:400]
    v=(y-16.)/111.+.008*np.cos(x*.09)
    diamonds=np.abs((x/37.+.5)%1.-.5)*2.+np.abs(v-.51)*4.
    outline=np.clip(1.-np.abs(diamonds-.95)*6.,0.,1.)
    cords=np.clip(1.-np.minimum(abs(v-.17)/.062,abs(v-.84)/.105),0.,1.)
    wool=np.random.default_rng(423).normal(size=x.shape)
    yarn=.95+.05*np.sin(x*1.6+y*.6)+.104*wool+.2*np.sin(x*.064-v*2.)
    gold=np.clip(1.10*cords+.53*outline,0.,1.)[...,None]
    yarn*=1.-.14*np.cos(x*.317-v)+.09*np.sin(.12*x)
    indigo=([39.,47.,66.]*(1.-gold)+[217.,176.,105.]*gold)*yarn[...,None]
    braid={"base":indigo,
           "normal":np.stack((128.+8.*wool,128.+12.*wool+6.*outline,252.+0.*x),-1),
           "orm":np.stack((194.*yarn,225.+7.*wool,4.+6.*cords),-1)}
    patches={}
    for image in model.document["images"]:
        kind=image["name"].split()[-1]
        idx=image["bufferView"]
        target=work/(kind+".png")
        target.write_bytes(model.view(idx))
        buf=imbuf.load(str(target))
        try:
            with buf.with_buffer(write=True) as view:
                pix=np.asarray(view)[::-1]
                if kind!="ao":
                    pix[708:852,16:416,:3]=np.clip(braid[kind],0,255).astype(np.uint8)
                    pix[852:1032,776:858,:3]=np.clip(links[kind],0,255).astype(np.uint8)
                    pix[856:1024,516:756,:3]=np.clip(edge[kind],0,255).astype(np.uint8)
                field=(folds if kind=="ao" else pigment)[kind]
                h,w=field.shape[:2]
                x,y=(8,1304) if kind=="ao" else (504,590)
                pix[y:y+h,x:x+w,:3]=np.clip(field,0,255).astype(np.uint8)
            imbuf.write(buf,filepath=str(target))
        finally:
            buf.free()
        patches[idx]=target.read_bytes()
    model.binary.clear()
    model.document["bufferViews"]=[]
    for i,view in enumerate(model.source_views):
        props={k:v for k,v in view.items() if k not in ("buffer","byteOffset","byteLength")}
        model.append(patches.get(i,model.view(i)),**props)
    model.write(destination)


def coords(u,v):
    return (np.array([(531.+u*401.)/1101.,(603.+v*196.)/2048.]),
            np.array([(15.+u*98.)/183.,(1311.+v*98.)/2048.]))


def thread(u,v,linen=False):
    return np.array([(532.+u*208.)/1101.,(872.+v*51.+84.*linen)/2048.])


def braid_uv(u,v):
    return np.array([(32.+u*367.)/1101.,(724.+v*111.)/2048.])

"""Two rows of cutouts, one sampler. Bake outside Blender with the farm tools."""
import math
from pathlib import Path
from random import Random
import sys


def card(k,p,w,h,angle,variant,lean=0.,tone=.94):
    # Shared bent normals: shade the volume, not the plane.
    if not hasattr(k,'botany'):
        k.botany=[]
    k.botany.append((len(k.verts),variant,tone))
    x,y,z=p
    u,v=math.cos(angle)*w*.5,math.sin(angle)*w*.5
    k.panel([(x-u,y-v,z),(x+u,y+v,z),(x+u+lean,y+v+.16*h,z+h),
             (x-u+lean,y-v+.16*h,z+h)],'leaf')


def crown(k,rng,p,r,h,variant):
    angle=rng.uniform(-1.32,1.31)
    for a in (angle,angle-1.56 if angle>0 else angle+1.56):
        card(k,(p[0],p[1],p[2]-h*.88),2.83*r,2.33*h,a,variant,
             r*rng.uniform(-.23,.23),rng.uniform(.78,1.))


def apply(k,verts):
    import numpy as np
    for i,variant,tone in getattr(k,'botany',[]):
        quad=verts[i:i+4]
        quad[:,14]=2
        quad[:,15]=np.array([.55,.56,1.,.98])*tone
        quad[:,6:8]=(np.array([[.009,.991],[.991,.991],[.991,.009],[.009,.009]])+
                      [variant%4,variant//4])/[4,2]
        n=np.array([[-.37,.78,.34],[.38,.78,.34],[.25,1,.08],[-.26,1,.08]])
        n/=np.linalg.norm(n,axis=1,keepdims=True)
        t=quad[:,10:13]
        t-=n*(t*n).sum(axis=1,keepdims=True)
        t/=np.linalg.norm(t,axis=1,keepdims=True)
        quad[:,3:6]=n


def pen(tile):
    from PIL import Image, ImageDraw
    rng=Random(721+tile)
    r=rng.uniform
    c=Image.new('RGBA',(512,512),[(92,121,43,0),(187,185,133,0),(121,97,134,0),(136,139,76,0)][tile-4])
    art=ImageDraw.Draw(c)
    def leaf(x,y,a,h,b,tint):
        u,v=math.cos(a),math.sin(a)
        art.polygon([(x-u*h,y-v*h),(x+v*b,y-u*b),(x+u*h,y+v*h),(x-v*b,y+u*b)],tint)
    # Leaf clumps overlap in arching fans. Individual flecks survive only
    # at close range, the larger grey-green shadows survive minification.
    for i in range(165):
        t=rng.random()*math.tau
        d=math.sqrt(rng.random())
        x,y=256+187*d*math.cos(t),261+170*d*math.sin(t)
        for j in range(10):
            u,v=x+r(-33,33),y+r(-32,32)
            shade=r(.71,1.19)*(.91+.25*(1-v/512))
            base=[(103,125,46),(211,210,151),(93,119,53),(141,161,86)][tile-4]
            if tile==5 and i%7==0:base=(238,222,182)
            if tile==4 and i%8==1:base=(158,150,55)
            if tile==5 and i%5==0:base=(137,161,92)
            leaf(u,v,t+r(-1.32,1.36),r(9,24),r(5,15),tuple(round(q*shade) for q in base))
    if tile>=6:
        for i in range(45):
            x,y=r(61,453),r(128,352)
            dx,h=r(-31,35),r(37,117)
            art.line((x,y,x+dx,y-h),(92,111,43),4)
            for j in range(8):
                col=rng.choice([(172,121,190),(117,83,153),(212,174,219)] if tile==6 else
                               [(214,183,87),(243,220,148),(193,171,66)])
                leaf(x+dx+r(-9,9),y-h+j*5,r(-1.6,1.6),10,6,col)
    return c.resize((256,256),Image.Resampling.LANCZOS)


def paint():
    from PIL import Image
    from aegis_grain import spray
    image=Image.new('RGBA',(1024,512))
    for j in range(4):
        image.paste(Image.fromarray(spray(j,256)),(j*256,0))
        image.paste(pen(4+j),(j*256,256))
    from tempfile import TemporaryDirectory
    from aegis_arch_surfaces import STAGE
    dest = STAGE / 'ward/assets/models'
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest) as folder:
        page = Path(folder) / 'botany.png'
        image.save(page)
        page.replace(dest / page.name)


if __name__=='__main__':
    sys.dont_write_bytecode=True
    paint()

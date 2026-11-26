"""Stone mouldings, fenestration, roof courses and instrument making at RTS scale."""

from math import cos, pi, sin, tau
from mathutils import Vector
import numpy as np

from gen_guilds import panel
from landmark6_illumination import mural


def set_local(g, first, x, y, angle):
    """Bake a facade drawn at its own origin into its final orientation."""
    c, s = cos(angle), sin(angle)
    for v in g.verts[first:]:
        xx, yy = v.x, v.y
        v.x, v.y = x+xx*c-yy*s, y+xx*s+yy*c
    # Keep the hull tests used to discard buried faces in the same frame as
    # the dressed ashlar, also when a pane sits inside a rotated gallery.
    rot=np.array(((c,-s,0),(s,c,0),(0,0,1)))
    shift=np.array((x,y,0))
    for i, (begin,end,low,high,normals,offsets) in enumerate(g.blocks):
        if min(g.faces[begin])<first:
            continue
        corners=np.array([[xx,yy,zz] for xx in (low[0],high[0]) for yy in (low[1],high[1])
                          for zz in (low[2],high[2])]) @ rot.T + shift
        normals=normals @ rot.T
        g.blocks[i]=(begin,end,corners.min(axis=0),corners.max(axis=0),normals,offsets+normals @ shift)


def skins(g, loops, mat, close_top=False, close_bottom=False):
    """A stack of anticlockwise rings; omit caps hidden in neighbouring stone."""
    n = len(loops[0])
    start = len(g.verts)
    g.verts.extend(Vector(p) for ring in loops for p in ring)
    for level in range(len(loops)-1):
        for j in range(n):
            a = start+n*level+j
            b = start+n*level+(j+1)%n
            g.faces.append((a,b,b+n,a+n))
            g.materials.append(mat[j % len(mat)] if isinstance(mat, tuple) else mat)
    for offset, flip in ((0,close_bottom), (len(loops)-1,close_top)):
        if flip:
            face = tuple(start+offset*n+j for j in range(n))
            g.faces.append(face[::-1] if offset == 0 else face)
            g.materials.append(mat[0] if isinstance(mat, tuple) else mat)


def turn(g,x,y,profile,mat,n=8,phase=pi/8,cap=True):
    loops=[[(x+r*cos(phase+j*tau/n),y+r*sin(phase+j*tau/n),z) for j in range(n)] for z,r in profile]
    skins(g,loops,mat,close_top=cap)


def hoop(g,center,u,v,radius,wire,mat,n=18):
    center,u,v=Vector(center),Vector(u).normalized(),Vector(v).normalized()
    axis=u.cross(v).normalized()
    first=len(g.verts)
    for j in range(n):
        radial=u*cos(tau*j/n)+v*sin(tau*j/n)
        for a in (0, tau/3, 2*tau/3):
            g.verts.append(center+radial*(radius+wire*cos(a))+axis*wire*sin(a))
    for j in range(n):
        for k in range(3):
            a,b=first+3*j,first+3*((j+1)%n)
            g.faces.append((a+k,b+k,b+(k+1)%3,a+(k+1)%3))
            g.materials.append(mat)


def lancet(radius, spring, apex):
    # Two arc segments meeting at a pointed apex, with a nearly vertical spring.
    return [(-radius,spring),(-radius*.91,spring+apex*.34),
            (-radius*.63,spring+apex*.69),(0,spring+apex),
            (radius*.63,spring+apex*.69),(radius*.91,spring+apex*.34),(radius,spring)]


def arch_rib(g, x,y,z,w,h, facing=0, thick=.042, depth=.046, mat="limestone"):
    """A continuous splayed archivolt with a genuine hollow underneath."""
    start=len(g.verts)
    spring=z+h*.60
    out=[(-w/2-thick,z)]+lancet(w/2+thick,spring,h*.40+thick)+[(w/2+thick,z)]
    inside=[(-w/2,z)]+lancet(w/2,spring,h*.40)+[(w/2,z)]
    for i in range(len(out)-1):
        for poly,normal in [
            ([(out[i][0],-depth,out[i][1]),(out[i+1][0],-depth,out[i+1][1]),
              (inside[i+1][0],-depth,inside[i+1][1]),(inside[i][0],-depth,inside[i][1])],(0,-1,0)),
            ([(inside[i][0],-depth,inside[i][1]),(inside[i+1][0],-depth,inside[i+1][1]),
              (inside[i+1][0],0,inside[i+1][1]),(inside[i][0],0,inside[i][1])],
             (-inside[i][0],0,-.25*h)),
        ]:
            panel(g,poly,normal,mat)
    set_local(g,start,x,y,facing)


def window(g,x,y,z,w,h,motif="lancet",facing=0,trim=True):
    start=len(g.verts)
    r=w/2
    spring=z+h*.62
    p=[(-r,z),(r,z)]+list(reversed(lancet(r,spring,.38*h)))
    px=[(u,-.007,v) for u,v in p]
    mural(g,px,(0,-1,0),motif,[(.5+u/w,(v-z)/h) for u,v in p])
    if trim:
        arch_rib(g,0,0,z,w,h,thick=min(.044,w*.10),depth=.032)
        g.box(0,-.024,z-.022,w+.072,.080,.032,"lightstone")
    set_local(g,start,x,y,facing)


def roof(g,x,y,eave,w,d,rise,angle=0,red=False):
    start=len(g.verts)
    fy=-d/2
    g.front([(-w/2,eave-.035),(w/2,eave-.035),(0,eave+rise)],fy,d,"ashlar")
    for sign in (-1,1):
        rows=max(3,round(rise/.16))
        cols=max(2,round(d/.58))
        for i in range(rows):
            lo,hi=i/rows,(i+1)/rows
            def p(t,along,lift):
                return (sign*(w/2+.025)*t,along,eave+rise*(1-t)+lift)
            for j in range(cols):
                y0,y1=fy+d*j/cols-.018,fy+d*(j+1)/cols-.018
                quad=[p(hi,y0,.025),p(hi,y1,.025),p(lo,y1,.009),p(lo,y0,.009)]
                mural(g,quad,(sign,0,1),"terracotta" if red else "tile")
            panel(g,[p(hi,fy-.018,.025),p(hi,fy+d-.018,.025),
                     p(hi,fy+d-.018,.006),p(hi,fy-.018,.006)],(sign,0,0),"tile" if red else "roof_blue")
        for yy in (fy-.035,fy+d+.005):
            g.stick((sign*w/2,yy,eave+.02),(0,yy,eave+rise+.02),.038,"lightstone")
    g.stick((0,fy-.038,eave+rise+.031),(0,fy+d+.018,eave+rise+.031),.052,
            "red" if red else "lead",n=5)
    set_local(g,start,x,y,angle)


def finial(g,x,y,bottom,h,r):
    # A square neck steps out under a tapered spire. At miniature scale the
    # smallest pinnacles retain just the projecting neck and the four bevels.
    profile=[(bottom,r*.66),(bottom+h*.23,r),(bottom+h*.31,r*.83),(bottom+h,r*.05)]
    turn(g,x,y,profile,"limestone",4,pi/4,cap=False)


def stairs(g,x,y,z,w,steps,tread=.08,riser=.045):
    for i in range(steps):
        g.box(x,y+tread*i,z,w-.024*i,tread+.012,(i+1)*riser,"lightstone" if i%2==0 else "ashlar")


def cloth(g,x,y,z,w,h,emblem=True):
    """Split-point brocade banners in two folds. Golden devices sit on the wool."""
    for sign in (-1,1):
        p=[(x,y-.05,z+h),(x+sign*w*.5,y,z+h*.97),(x+sign*w*.5,y,z+h*.18),
           (x+sign*w*.26,y-.020,z),(x,y-.05,z+h*.15)]
        panel(g,p,(0,-1,0),"team")
        panel(g,[(x,y-.054,z+h*.20),(x+sign*w*.49,y-.002,z+h*.23),
                 (x+sign*w*.49,y-.002,z+h*.19),(x,y-.054,z+h*.16)],(0,-1,0),"brass")
    if emblem:
        panel(g,[(x-w*.16,y-.058,z+h*.53),(x,y-.059,z+h*.73),
                 (x+w*.16,y-.058,z+h*.53),(x,y-.059,z+h*.37)],(0,-1,0),"brass")
    g.stick((x-w*.59,y-.004,z+h),(x+w*.59,y-.004,z+h),.034,"brass",n=5)

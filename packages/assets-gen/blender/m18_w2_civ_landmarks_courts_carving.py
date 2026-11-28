"""Shared carving for the three vaulted landmarks, in local facade coordinates."""
from math import cos, pi, sin, sqrt, tau
from mathutils import Vector

from building_craft import Joinery
from royal_masonry import place, spun


PAINT = {
    'ca_joint': ('968971', 'masonry'), 'ca_ash': ('c7b394', 'masonry'),
    'ca_pale': ('e0cdb0', 'stone'), 'ca_cream': ('e8d5b5', 'marble'),
    'ca_sand': ('cca071', 'plaster'), 'ca_honey': ('dda96c', 'stone'),
    'ca_clay': ('ad614b', 'porphyry'), 'ca_brick': ('ae5847', 'masonry'),
    'ca_rose': ('bb8877', 'porphyry'), 'ca_slate': ('465769', 'shingle'),
    'ca_lip': ('647489', 'shingle'), 'ca_oak': ('8a6244', 'wood'),
    'ca_shadow': ('352c2c', 'wood'), 'ca_glass': ('3d5265', 'obsidian'),
    'ca_glint': ('8aabb8', 'glazed_tile'), 'ca_gilt': ('c79954', 'gilt_bronze'),
    'ca_turq': ('328f8f', 'glazed_tile'), 'ca_lapis': ('2d607a', 'glazed_tile'),
    'ca_aqua': ('57aaa0', 'glazed_tile'), 'ca_water': ('287b78', 'obsidian'),
    'ca_spray': ('80b9af', 'glazed_tile'), 'ca_canvas': ('dea746', 'cloth'),
    'ca_silk': ('a75541', 'silk'), 'ca_iron': ('49555c', 'cast_iron'),
}


def panel(g, rim, inner, mat):
    """Exposed polygon and its chamfer; the mortar bed closes its back."""
    n = len(rim)
    first = len(g.verts)
    g.verts.extend(Vector(v) for v in (*rim, *inner))
    g.faces.append(tuple(first+n+i for i in range(n)))
    g.materials.append(mat)
    for i in range(n):
        j = (i+1) % n
        g.faces.append((first+i, first+j, first+n+j, first+n+i))
        g.materials.append(mat)


def courses(g, x, y, z, w, h, rows, cols, shades, skip=None):
    """Coursed masonry with straight bed joints and alternating quarter headers."""
    for row in range(rows):
        shift = .48 if row%2 else 0
        for i in range(-1,cols):
            left, right = max(0,i+shift), min(cols,i+shift+1)
            if right-left < .05: continue
            x0=x+w*(left/cols-.5)+.002
            x1=x+w*(right/cols-.5)-.002
            z0=z+h*row/rows+.002
            z1=z+h*(row+1)/rows-.002
            if skip and skip((x0+x1)/2,(z0+z1)/2): continue
            b=min(.009,(x1-x0)*.1,(z1-z0)*.11)
            # Larger stones retain their chipped corner and show a slim shadow line below.
            contour=[(x0+b,z0),(x1-b,z0),(x1,z0+b),(x1,z1-b),(x1-b,z1),
                     (x0+b,z1),(x0,z1-b),(x0,z0+b)]
            xc,zc=(x0+x1)/2,(z0+z1)/2
            m=shades[(row*17+i*7)%len(shades)]
            lip=.004+.002*(1+sin((i+row*2)*5.89))
            panel(g,[(px,y,pz) for px,pz in contour],
                  [(xc+(px-xc)*.98,y-lip,zc+(pz-zc)*.94) for px,pz in contour],m)


def tiles(g, cx,cy,z,w,d,nx,ny,mats):
    for j in range(ny):
        for i in range(nx):
            dx,dy=w/nx,d/ny
            x,y=cx-w/2+i*dx,cy-d/2+j*dy
            rim=[(x+.002,y+.002),(x+dx-.002,y+.002),(x+dx-.002,y+dy-.002),(x+.002,y+dy-.002)]
            panel(g,[(a,b,z) for a,b in rim],
                  [(x+dx/2+(a-x-dx/2)*.968,y+dy/2+(b-y-dy/2)*.968,z+.008) for a,b in rim],
                  mats[(i*5+j*11)%len(mats)])


def curve(g, points, r, tag, sides=6, closed=False):
    """Sweep one continuous circular profile so short decorative curves have clean joins."""
    points=[Vector(p) for p in points]
    loops=[]
    for i,p in enumerate(points):
        a=points[i-1] if i or closed else p
        b=points[(i+1)%len(points)] if i+1<len(points) or closed else p
        axis=(b-a).normalized()
        ref=Vector((0,1,0)) if abs(axis.y)<.94 else Vector((0,0,1))
        u=axis.cross(ref).normalized()*r
        v=axis.cross(u)
        loops.append([p+u*cos(k*tau/sides)+v*sin(k*tau/sides) for k in range(sides)])
    if closed: loops.append(loops[0])
    g.rings(loops,tag)


def arc_point(t,r,h,gothic):
    a=pi*t
    u=cos(a)
    v=sqrt(max(0,2.25-(abs(u)+.5)**2)/2) if gothic else sin(a)
    return r*u,h*v


def arch(g,x,y,z,r,jamb,rise,band,depth,mats,gothic=False,n=16,spandrel=None):
    """Wedge stones span a real opening, with returns through its entire depth."""
    for sign in (-1,1):
        px=x+sign*(r+band/2)
        moulding=[(0,1.28),(.10,1.28),(.14,1.03),(.84,1.03),(.89,1.14),(.93,1.14),(.96,1.28),(1,1.28)]
        g.rings([[(px+dx*band*width,y+depth*(.5+dy)+dy*(width-1)*.055,z+jamb*level)
                  for dx,dy in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
                 for level,width in moulding],mats[0])
    for i in range(n):
        a,b=(i+.010)/n,(i+.990)/n
        def point(t,radius,height):
            dx,dz=arc_point(t,radius,height,gothic)
            return x+dx,z+jamb+dz
        ai,bi=point(a,r,rise),point(b,r,rise)
        ao,bo=point(a,r+band,rise+band),point(b,r+band,rise+band)
        g.front([ai,ao,bo,bi],y-.007,depth+.014,mats[i%len(mats)])
        if spandrel:
            top,mat=spandrel
            g.front([ao,(ao[0],top),(bo[0],top),bo],y+.004,depth-.008,mat)


def flag(g,x,y,top,w,h):
    outline=[(-.5,0),(.5,0),(.5,-.84),(.29,-.78),(0,-1),(-.29,-.78),(-.5,-.84)]
    g.front([(x+u*w,top+v*h) for u,v in outline],y,.009,'team')
    for a,b in zip(outline[2:],outline[3:]):
        g.stick((x+a[0]*w,y-.005,top+a[1]*h),(x+b[0]*w,y-.005,top+b[1]*h),.012,'ca_gilt',n=5)
    g.stick((x-.61*w,y,top+.006),(x+.61*w,y,top+.006),.024,'ca_gilt',n=8)


def star(g,x,y,z,r,mat,points=8):
    for i in range(points):
        a=tau*i/points
        f=lambda rad,t:(x+rad*cos(t),z+rad*sin(t))
        g.front([(x,z),f(r*.48,a-pi/points),f(r,a),f(r*.48,a+pi/points)],y,.005,mat)


def pitched(g,x,y,z,w,d,rise,rows,cols,shades):
    half=w/2
    for side in (-1,1):
        foot=x+side*half
        def point(t,along,off):
            return foot-side*t*half+side*.54*off,y+along*d,z+t*rise+off
        g.rings([[point(t,u,off) for t,u in ((0,-.5),(0,.5),(1,.5),(1,-.5))] for off in (-.040,0)],shades[0])
        for row in range(rows):
            shift=.5 if row%2 else 0
            for i in range(-1,cols):
                lo,hi=max(0,i+shift),min(cols,i+1+shift)
                if hi-lo<.06: continue
                l,r=(lo+.012)/cols-.5,(hi-.012)/cols-.5
                f,h=row/rows,(row+1)/rows
                q=[point(f,l,.009),point(f-.012,(l+r)/2,.015),point(f,r,.010),point(h,r,.006),point(h,l,.006)]
                if side<0: q=q[::-1]
                panel(g,[(a,b,c-.009) for a,b,c in q],q,shades[(row*23+i*11)%len(shades)])
    g.stick((x,y-d/2-.005,z+rise+.01),(x,y+d/2+.005,z+rise+.01),.040,'ca_gilt',n=8)

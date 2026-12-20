"""Small-scale joinery for the houses on the east bank. Blender XYZ, front -Y."""
from math import pi,cos,sin


def crown(k,xc,y0,y1,height,left,right,drop,material,*,cross=False,bow=.085):
    """Sag along the ridge, kick out at the gutter. In local coordinates the
    ridge follows Y; every roof panel starts on its lower, eaves-facing edge."""
    def point(s,a,t,dz=0.):
        x=xc+s*a*(right if s>0 else left)
        lift=bow*(abs(t)**2.4)*(.55+.45*(1.-a))
        y=(y0+y1)*.5+(y1-y0)*.5*t
        z=height-drop*(1.56*a-.56*a*a)+lift+dz
        return (y,-x,z) if cross else (x,y,z)
    small=y1-y0<1.1
    cuts=[-1.,0.,1.] if small else [-1.,-.64,.02,.61,1.]
    ribs=[0.,.45,.77,1.] if small else [0.,.28,.56,.81,1.]
    for s in (-1,1):
        for t0,t1 in zip(cuts,cuts[1:]):
            if s<0:
                t0,t1=t1,t0
            for a,b in zip(ribs,ribs[1:]):
                pg=[(b,t0),(b,t1),(a,t1),(a,t0)]
                k.panel([point(s,r,t) for r,t in pg],material)
                k.panel([point(s,r,t,-.041) for r,t in pg[::-1]],"tar")
            k.beam(point(s,1.,t0,-.031),point(s,1.,t1,-.031),.037,.053,"oak")
            if material=="reed":
                k.beam(point(s,.96,t0,-.081),point(s,.96,t1,-.081),.079,.071,"reed")
        for end in (-1.,1.):
            for a,b in zip(ribs,ribs[1:]):
                k.beam(point(s,a,end,-.023),point(s,b,end,-.023),
                       .035,.075 if material!="reed" else .131,"oak" if material!="reed" else "reed")
        # Tails are cut across the great plate; don't silhouette identical
        # evenly spaced teeth along the roof.
        for t in (() if small else (-.89,-.32,.31,.89)):
            k.beam(point(s,.77,t,-.064),point(s,.999,t,-.058),.044,.042,"oak")
    for end in (-1.,1.):
        k.box(point(1,0.,end,-.012),(.071,.042,.077),"oak")
    for a,b in zip(cuts,cuts[1:]):
        k.beam(point(1,0.,a),point(1,0.,b),.082,.058,
               "cut" if material=="reed" else "clay",not small)


def gable(k,x,y0,y1,w,h,top,cross=False,cover=None):
    def pt(a,b,z):
        return (b,-a,z) if cross else (a,b,z)
    p=[pt(x-w*.5,y1,h),pt(x+w*.5,y1,h),pt(x,y1,top)]
    if cover is not None:
        ridge,left,right,drop=cover
        # Cut the plaster along the bowed rafters. A straight triangular
        # infill breaks through the shallower half of a steep curved roof.
        p=p[:2]
        for t in (1.,.72,.39,0.,-.39,-.72,-1.):
            dx=t*w*.5
            a=abs(dx)/(left if t<0 else right)
            ceiling=ridge-.036-drop*(1.56*a-.56*a*a)
            assert ceiling>h
            p.append(pt(x+dx,y1,ceiling))
    k.extrude(p,(y0-y1,0,0) if cross else (0,y0-y1,0),"plaster")
    for y in ((y1+.012,) if y1-y0<1.1 else (y0-.012,y1+.012)):
        k.beam(pt(x,y,h),pt(x,y,top),.055,.05,"tar")
        for side in (-1,1):
            k.beam(pt(x,y,top),pt(x+side*w*.50,y,h),.051,.052,"oak")
            k.beam(pt(x+side*w*.325,y,h),pt(x,y,h+.59*(top-h)),.033,.038,"oak")


def arc_door(k,x,y,z,width,h):
    r=width*.5
    spring=z+h-r
    def pt(rad,a):
        return (x+rad*cos(a),y,spring+rad*sin(a))
    outline=[(x-r,y,z),(x+r,y,z)]+[pt(r,i*pi/10) for i in range(11)]
    k.extrude(outline,(0,-.028,0),"tar")
    for i in range(6):
        dx=((i+.5)/6-.5)*width
        height=spring-z+(r*r-dx*dx)**.5-.024
        k.box((x+dx,y-.033,z+height*.5),(width/6-.004,.016,height),"oak")
    for i in range(9):
        a,b=(i+.017)*pi/9,(i+.983)*pi/9
        edge=r+(.105 if i==4 else .075)
        k.extrude([pt(r,a),pt(edge,a),pt(edge,b),pt(r,b)],(0,-.069,0),
                  "chalk" if i%3==1 else "stone")
    for s in (-1.,1.):
        k.box((x+s*(r+.036),y-.03,(spring+z)*.5),(.072,.071,spring-z),"stone")
        k.box((x+s*(r+.036),y-.03,spring),(.094,.086,.036),"chalk")
    for f in (.21,.68):
        k.box((x,y-.049,z+f*(spring-z)),(width*.94,.014,.024),"tar")
    k.box((x+.078,y-.067,z+.26),(.029,.024,.034),"gold")


def window(k,x,y,z,w,h,side=False,shutters=False):
    def strip(dx,dz,s,t,depth,d,paint):
        if side=="back" or side=="left":
            depth=-depth
        pos=(x+depth,y+dx,z+dz) if side and side!="back" else (x+dx,y-depth,z+dz)
        k.box(pos,(d,s,t) if side and side!="back" else (s,d,t),paint)
    strip(0,0,w,h,.008,.032,"tar")
    strip(0,0,w-.041,h-.043,.027,.014,"shade")
    strip(0,0,.015,h,.037,.023,"cut")
    strip(0,.021,w,.014,.039,.019,"oak")
    strip(0,-h*.5,w+.046,.038,.036,.087,"oak")
    if shutters:
        for s in (-1,1):
            strip(s*(w*.69),0,w*.32,h,.027,.036,"oak")
            strip(s*(w*.69),h*.24,w*.34,.018,.047,.018,"tar")


def flue(k,x,y,start,top):
    k.box((x,y,(start+top-.112)*.5),(.173,.16,top-start-.112),"stone")
    k.box((x,y,top-.132),(.202,.196,.052),"chalk")
    k.box((x,y,top-.076),(.15,.139,.080),"shade")
    for s in (-1,1):
        k.box((x+s*.067,y,top-.08),(.032,.145,.1),"stone")
    k.box((x,y,top-.022),(.223,.213,.044),"stone")
    k.box((x,y,top+.003),(.192,.185,.012),"tar")


def turned(k,origin,profile,keys,count=10):
    x,y,z=origin
    def pt(pair,i):
        r,h=pair
        a=i*2*pi/count
        return (x+r*cos(a),y+r*sin(a),z+h)
    for a,b,key in zip(profile[:-1],profile[1:],keys,strict=True):
        for i in range(count):
            k.panel([pt(a,i),pt(a,i+1),pt(b,i+1),pt(b,i)],key)
    k.panel([pt(profile[-1],i) for i in range(count)],keys[-1])


def vat(k,x,y,r,h,dye):
    profile=[(.93,0),(1.,.31),(1.,.78),(.965,.99),(.828,.99),(.828,.84)]
    turned(k,(x,y,0),[(r*a,h*b) for a,b in profile],["oak","oak","oak","cut",dye],12)
    for t in (.19,.76):
        turned_band(k,(x,y,t*h),1.009*r,.019,"tar")


def turned_band(k,origin,r,h,key):
    x,y,z=origin
    ring=[(x+r*cos(i*pi/6),y+r*sin(i*pi/6),z) for i in range(12)]
    for i in range(12):
        a,b=ring[i-1],ring[i]
        k.panel([a,b,(*b[:2],z+h),(*a[:2],z+h)],key)


def pennon(k,x,y,z,w,h,mat,side=False,folds=5):
    """Top pinned to the rail; bias wavering near the shorter selvage."""
    def pt(i,j):
        t=i/folds
        u=w*(t-.5)-.008*j
        depth=.018*sin(12*t+.4*j)+.014*j
        p=z-j*h*.5+.012*cos(9*t+.6*j)*j
        return (x+depth,y+u,p) if side else (x+u,y-depth,p)
    for i in range(folds):
        for j in range(2):
            quad=[pt(i,j),pt(i,j+1),pt(i+1,j+1),pt(i+1,j)]
            k.panel(quad,mat)
            k.panel(quad[::-1],mat)

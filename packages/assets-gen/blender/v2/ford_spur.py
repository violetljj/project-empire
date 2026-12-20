"""The mounted branch of Hearthford. All coordinates in local Blender tiles.

The roof road uses the top of the granary as its datum. The separate horse
yard is authored at ground level, with a .045 lift under its worn surface.
"""
from math import sin, cos, pi
from random import Random
from mathutils import Vector as V

from ford_spur_wood import banner, bell, bow, loft, pier, roof, Z



def advanced(stage):
    if stage not in ("III-Spur","IV-Spur"):
        raise ValueError(stage)
    return stage=="IV-Spur"


def meadow(k,rng,x,y):
    """A few seed plumes breaking the turf silhouette below the rails."""
    for i in range(4):
        a=rng.uniform(.0,2*pi)
        h=rng.uniform(.066,.175)
        c=V((x+.14*sin(a),y+.08*cos(a),.001))
        d=V((cos(a),sin(a),0))*.046
        t=c+d*1.48+Z*h
        p=[c-d*.66,c+d*.66,t]
        key="turf" if i else "reed"
        k.panel(p,key)
        k.panel(p[::-1],key)
        if i==1:
            k.panel([t+V((.025,0,0)),t+V((0,.026,.006)),t-V((.026,0,0)),t-V((0,.024,.008))],"linen")


def fence(k,x1,x2,side,royal):
    rng=Random((round((10+x1)*17)+side)*97)
    n=max(1,round((x2-x1)/(.99 if royal else .89)))
    posts=[]
    for i in range(n+1):
        x=x1+(x2-x1)*i/n
        y=side*(1.169+rng.uniform(-.024,.024))
        seat=royal and i%2==0
        h=(.415 if seat else rng.uniform(.314,.39)) if side>0 else (.342 if seat else rng.uniform(.247,.316))
        if seat:
            pier(k,x,y,0.,h,.173,.13)
            k.box((x,y,h),(.16,.163,.046),"chalk")
        else:
            k.beam((x,y,.005),(x+rng.uniform(-.024,.024),y,h),.068,.075,"oak")
        posts.append((x,y,h))
        if i and not seat and side>0 and not i%3:
            k.box((x,y,h-.04),(.086,.086,.04),"cut")
    for i,(a,b) in enumerate(zip(posts,posts[1:])):
        for f in (.41,.803):
            k.beam((a[0],a[1]+side*.032,a[2]*f),(b[0],b[1]+side*.032,b[2]*f),
                   .045,.039,"oak" if f<.5 else "cut")
        if side<0 or i%2:
            meadow(k,rng,.46*a[0]+.54*b[0],side*1.458)


def wayside(k):
    """III: a roadside toll bell. It does not yet span the riding lane."""
    x,y=5.387,-.998
    for a in (-1,1):
        px=x+.788*a
        for b in (-1,1):
            py=y+.327*b
            pier(k,px,py,0.,.289,.257,.175)
            k.box((px,py,.295),(.211,.214,.055),"chalk")
            loft(k,[(px,py,.29),(px-.049*a,py,.83),(px,py,1.48)],(0,1,0),
                 [.136,.123,.171],.137,"oak")
            k.box((px-.039*a,py,.675),(.156,.161,.054),"tar")
            k.beam((px,py,1.044),(px-a*.396,py,1.441),.089,.073,"cut")
        k.beam((px,y-.542,1.444),(px,y+.542,1.444),.12,.15,"oak")
        for b in (-1,1):
            k.beam((px,y+.474*b,1.436),(px,y,1.763),.078,.077,"cut")
    for b in (-1,1):
        by=y+.36*b
        bow(k,(x-.78,by,.968),(x+.78,by,.968),.469,.093,.114,trim="cut")
    k.beam((x-.947,y,1.487),(x+.947,y,1.487),.143,.166,"tar")
    bell(k,x,y,.586,1.)
    k.beam((x-.272,y,1.442),(x-.353,y,.683),.018,.019,"reed")
    banner(k,x+.781,y-.464,1.355,.232,.652)
    def tile(u,v):
        return (x+1.101*u,y+.627*v,1.793+.208*abs(u)**2.31-.408*(1.28*abs(v)-.28*v*v))
    roof(k,tile,[-1.,-.74,-.38,0.,.36,.72,1.],[-1.,-.58,0.,.58,1.],.069)


def saddle(k):
    """IV: double-purpose crossing gate. The high through arch and the smaller
    bell bay share one continuously bent roof; corners rise like saddle bows."""
    mid,length=4.217,3.484
    xs=[1.435,5.212,7.012]
    def tile(u,v):
        edge=abs(v)
        sweep=abs(u)**2.69
        z=2.867+.834*sweep-.47*edge*(1.49-.49*edge)
        return (mid+length*u+.172*u*edge**2,1.497*v+.069*v*sweep,
                z+.234*sweep*edge**2+.058*edge**6)
    us=[-1.,-.889,-.783,-.63,-.444,-.241,0.,.31,.54,.732,.865,1.]
    vs=[-1.,-.847,-.58,-.29,0.,.29,.58,.847,1.]
    roof(k,tile,us,vs,.131,trim="gold")
    for s in (-1,1):
        y=s*1.192
        for j,x in enumerate(xs):
            outward=(-1.,.08,1.)[j]
            center=x-.131*outward
            # Battered feet and laminated, inward-bent oak piers. The stone
            # profile flares only outside the centre riding clearance.
            pier(k,x,y,0.,.135,.584,.54,"stone")
            pier(k,x,y,.134,.481,.542,.383,"chalk",shift=(-.055*outward,0.))
            pier(k,x-.055*outward,y,.61,.116,.426,.423)
            pier(k,x-.055*outward,y,.724,.054,.449,.433,"chalk")
            u=(x-mid)/length
            cap=tile(u,.796)[2]-.183
            path=[(x-.059*outward,y,.758),(center-.035*outward,y,1.225),
                  (center-.011*outward,y,1.628),(x,y,cap-.278),
                  (x+.115*outward,y,cap)]
            loft(k,path,(0,1,0),[.248,.177,.204,.293,.36],.254,"oak")
            loft(k,[(a,b+.13*s,c) for a,b,c in path],(0,1,0),
                 [.092,.064,.068,.099,.122],.034,"cut")
            for z,w in ((.834,.285),(1.238,.235)):
                k.box((center if z<1 else center-.038*outward,y,z),(w,.305,.061),"gold")
            if j in (0,2):
                # Wing braces follow the upturned eave out to its tip.
                tip=V(tile(-.955 if j==0 else .955,s*.822))-Z*.117
                loft(k,[path[2],path[3],V(path[-1])*.55+tip*.45-Z*.083,tip],
                     (0,1,0),[.163,.179,.119,.081],.17,"oak")
        # The broad arch is deliberately lower than the springing line at
        # the roof ends. Smaller radial braces fill its spandrels.
        for j in (0,1):
            left=xs[j]+(.10 if j==0 else 0.)
            right=xs[j+1]-(.10 if j==1 else 0.)
            base=1.114 if j==0 else 1.342
            rise=1.126 if j==0 else .947
            a=(left,y,base)
            b=(right,y,base)
            bow(k,*( (a,b) if s<0 else (b,a) ),rise,.172 if not j else .147,.217,
                trim="cut",steps=12 if not j else 8)
            for t in (.148,.295,.699,.843):
                x=left+(right-left)*t
                h=base+rise*(1.-(2.*t-1.)**2)**.5
                target=tile((x-mid)/length,s*.78)[2]-.091
                if target>h+.151:
                    k.beam((x,y,h),(x+(t-.5)*.192,y,target),.077,.089,"oak")
        beam=[V(tile(u,.806*s))-Z*.162 for u in us]
        loft(k,beam,(0,1,0),.154,.182,"tar")
        loft(k,[q+V((0,.094*s,-.033)) for q in beam],(0,1,0),.052,.047,"cut")
        # A slim lining beneath the broad structural arch and the
        # smaller bell reveal the opening even under the wide eave.
        left=xs[0]+.105
        right=xs[1]
        for j,(l,r,z0,rise) in enumerate(((left,right,1.122,.971),(right,xs[2]-.094,1.336,.804))):
            p=[(l+(r-l)*(.5-.493*cos(i*pi/14.)),y+.097*s,z0+rise*sin(i*pi/14.))
               for i in range(15)]
            loft(k,p,(0,1,0),.046,.055,"cut")
            for t in (1,3,6,8,11,13):
                x,yy,z=p[t]
                k.beam((x,yy,z),(x,yy,z+.174),.039,.043,"oak")
        # Separated from the arch: one deep-blue tab on each bell jamb.
        for x in (xs[1]+.032,xs[2]-.066):
            banner(k,x,y+s*.207,2.184,.294,.924)
    for j,x in enumerate(xs):
        u=(x-mid)/length
        span=[V(tile(u,v))-Z*.21 for v in vs]
        loft(k,span,(1,0,0),.151,.151,"oak")
        bow(k,(x,-1.19,1.394),(x,1.19,1.394),.957 if j==1 else 1.135,
            .163,.176,steps=10,trim="cut")
        for sign in (-1,1):
            k.beam((x,sign*.858,2.172),span[2 if sign<0 else -3],.081,.085,"oak")
    # Fanned cheek struts at each upturn prevent an empty end truss.
    for x,sign in ((xs[0],-1),(xs[-1],1)):
        for s in (-1,1):
            start=(x,s*1.19,1.923)
            for v in (.282,.605):
                end=V(tile(sign*.875,s*v))-Z*.191
                k.beam(start,end,.074,.076,"cut")
    # The bell hangs on the front, not in the riders' path.
    k.beam((5.37,-1.18,2.268),(6.957,-1.18,2.343),.149,.104,"oak")
    bell(k,6.099,-1.18,1.507,.885)
    k.beam((5.91,-1.18,2.231),(5.789,-1.159,1.169),.021,.019,"reed")


def deck(k,stage):
    high=advanced(stage)
    if high:
        saddle(k)
        for side in (-1,1):
            fence(k,-7.902,1.167,side,True)
            fence(k,7.267,7.921,side,True)
    else:
        wayside(k)
        fence(k,-7.917,7.921,1,False)
        fence(k,-7.917,4.412,-1,False)
        fence(k,6.315,7.93,-1,False)


def court(k,stage):
    from ford_spur_yard import yard
    yard(k,advanced(stage))

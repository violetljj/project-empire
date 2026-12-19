"""Fine work for the three largest keeps.

The splay and embroidered field use narrow inlaid faces. Save real openings,
thickness and silhouette for the portals, galleries and parapet walks.
"""
from math import hypot

from bastion_standards import badge


def loopholes(k,ring,r,base,crown,count,width,height,material,bevel='quarry'):
    """Back the small arrow apertures with a continuous unbroken wall."""
    low,high=ring(r,base),ring(r,crown)
    k.join(low,high,material)
    for i,n in enumerate(count):
        if not n:
            continue
        x,y,_=low[i]
        u,v,_=low[(i+1)%len(low)]
        span=hypot(u-x,v-y)
        a,b=(u-x)/span,(v-y)/span
        for j in range(n):
            mid=(j+.5)*span/n
            for d,w,h,m in [(.004,width,height,bevel),(.009,width*.625,height*.853,'shade')]:
                k.panel([(x+a*(mid+s*w)+b*d,y+b*(mid+s*w)-a*d,(base+crown)/2+t*h)
                         for s,t in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]],m)


def standard(k,style,at,w,h,axis=(1.,0.)):
    """Same armorial bearings as the sentry forts, but one broad pleat per edge."""
    x,y,z=at
    a,b=axis
    def point(u,d,t):
        return x+a*u+b*d,y+b*u-a*d,z+t
    reach=w*.5+.059
    k.beam(point(-reach,0.,0.),point(reach,0.,0.),.045,.04,'tar')
    for s in (-1,1):
        # A single folded metal hanger serves as the rod's supporting bracket.
        u=.346*s*w
        for side in (-1,1):
            d=u+side*.035*w
            k.sheet([point(d,-.129,-.067),point(d,.01,-.011),point(d,-.126,.007)],'gold')
        k.sheet([point(u+j*w,.026,t) for j,t in
                 [(-.037,.028),(-.037,-.089),(.037,-.089),(.037,.028)]],'linen')

    def cloth(u,v):
        outside=abs(u)>.32
        hem=(.127*abs(u)*2 if style=='desert_oasis' else .154 if not u else 0.)
        lift=max(.0,(v-.689)/.311)*hem
        return point(w*(u+v*v*.018),.014+.043*v+(.035*u if outside else 0.),-h*(v-lift))
    cols=(-.50,-.31,.0,.31,.50)
    rows=(.015,.682,.888,.932,.984)
    for u,v in zip(cols,cols[1:]):
        for i,(s,t) in enumerate(zip(rows,rows[1:])):
            k.sheet([cloth(u,s),cloth(u,t),cloth(v,t),cloth(v,s)],'honey' if i==2 else 'team')

    def motif(pts):
        size=min(.263*w,.229*h)
        k.panel([point(a*size,.021+.043*(.43-b*size/h),b*size-.43*h) for a,b in pts],'linen')
    badge(style,motif)


def horn(k,x,y,z,r,rise):
    """A sloped merlon, cut short and washed with lime at the tip."""
    def ring(size,level):
        return [(x+s*r*size,y+t*r*size,z+rise*level)
                for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))]
    low,mid,high=ring(1.,0.),ring(.883,.637),ring(.528,1.)
    k.join(low,mid,'sand')
    k.join(mid,high,'lime')
    k.panel(high,'plaster')

"""The two courts of water: four beacons in the sand, a red canopy on the straits.

Mass comes first. The large shells have actual ribs, springers and soffits.
The smaller, distant lights are inlays on their own wall planes.
"""
from math import cos, pi, sin, tau

from keep_stone import courses


def light(k,x,y,z,w,h,face=(0.,-1.),stone='plaster',glass='shade',*,pointed=False,inset=0.):
    """One narrow, recessed light on a faceted or planar wall."""
    a,b=face
    def p(u,t,d):
        d-=t*inset
        return x-u*w*b+a*d,y+u*w*a+b*d,z+t*h
    for r,d,m in [(.50,.014,stone),(.376,.026,glass)]:
        if pointed:
            arch=[(1.,.644),(.74,.813),(.0,.993),(-.74,.813),(-1.,.644)]
        else:
            arch=[(1.,.719),(.707,.902),(0.,.976),(-.707,.902),(-1.,.719)]
        k.panel([p(-r,.0,d),p(r,.0,d)]+
                [p(t*r,v-(.5-r)*.614,d) for t,v in arch],m)


def arcade(k,x,y,z,r,rise,trim,depth,top,*,pointed=False,n=8):
    """Pierced voussoirs with a recessed tympanum and a shaded return."""
    def pt(j,t,d):
        a=j*pi/n
        f=(1.-.399*abs(cos(a))) if pointed else 1.
        return x+(r+t)*cos(a),y+d,z+(rise+t)*sin(a)*f
    dark='sand' if pointed else 'brick'
    edge='plaster' if pointed else 'chalk'
    half=depth*.5
    for i in range(n):
        for side in (-1,1):
            a,b=pt(i,trim,side*half),pt(i+1,trim,side*half)
            k.panel([pt(i,0.,side*half),a,b,pt(i+1,0.,side*half)][::-side],
                    edge if i%2 else 'lime')
            a,b=pt(i,trim-.012,side*(half-.057)),pt(i+1,trim-.012,side*(half-.057))
            k.panel([b,a,(*a[:2],top),(*b[:2],top)][::-side],dark)
        k.panel([pt(i,.0,-half),pt(i+1,.0,-half),
                 pt(i+1,.0,half),pt(i,.0,half)],'quarry')
        k.panel([pt(i,trim,-half),pt(i,trim,half),
                 pt(i+1,trim,half),pt(i+1,trim,-half)],edge)


def doors(k,x,y,z,w,h,*,pointed=False):
    """Recessed pair of oak leaves behind the ceremonial portal."""
    r=w*.5
    def point(t):
        arc=(max(.0,1.-t*t))**.5
        if pointed:
            arc*=1.-.442*abs(t)
        return x+t*r,y-.043,z+h*(.597+.394*arc)
    k.panel([(x-r,y-.021,z),(x+r,y-.021,z)]+
            [(u,v+.021,q) for u,v,q in (point(j/6) for j in range(6,-7,-1))],'shade')
    for i in range(-6,6):
        a,b=point((i+.044)/6),point((i+.961)/6)
        k.panel([(a[0],a[1],z),(b[0],b[1],z),b,a],'oak' if i%3 else 'tar')
    for s in (-1,1):
        for t in (.142,.508):
            k.box((x+s*.254*w,y-.062,z+t*h),(.469*w,.049,.053*h),'iron')
        k.box((x+s*.106*w,y-.079,z+.327*h),(.084*w,.096,.129*h),'gold')


def shell(k,x,y,profile,n,body,trim,*,ribs=0,lip=.027):
    """Shape a dome through a progression of (height, radius) spring rings.

    A tapered strip rides one radial seam, narrower as it reaches the crown.
    The meeting of the ribs is covered by the finial.
    """
    def ring(r,z):
        return [(x+cos(i*tau/n)*r,y+sin(i*tau/n)*r,z) for i in range(n)]
    courses(k,ring,[(z,r,body) for z,r in profile],top=True)
    for i in range(ribs):
        a=tau*i/ribs
        def edge(p,s):
            z,r=p
            width=min(lip,r*.22)*s
            return (x+(r+.009)*cos(a)-width*sin(a),
                    y+(r+.009)*sin(a)+width*cos(a),z+.013)
        for u,v in zip(profile,profile[1:]):
            k.panel([edge(u,-1),edge(u,1),edge(v,1),edge(v,-1)],trim)


def build(k,style):
    if style=='desert_oasis':
        from summit_reservoir import four_lamps
        four_lamps(k)
    elif style=='byzantine_med':
        from summit_mosaics import straits
        straits(k)
    else:
        raise ValueError(style)

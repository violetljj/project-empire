"""Stone, wheelwright and iron work shared between the two guild yards."""
from math import cos, pi, sin, tau


def course(k,x,y,z,w,d,h,mat='stone',batter=.026,chip=.04):
    """One battered block with a rubbed, asymmetric top edge."""
    def outline(inset,t):
        a,b = w*.5-inset,d*.5-inset
        c = min(.55*a,.55*b,chip)
        return [(x+u,y+v,z+t*h) for u,v in
                ((-a+c,-b),(a-c,-b),(a,-b+.67*c),(a,b-1.21*c),
                 (a-.81*c,b),(-a+1.21*c,b),(-a,b-.73*c),(-a,-b+c))]
    low = outline(0.,0.)
    rim = outline(.87*batter,.862)
    high = outline(batter+.13*chip,1.)
    k.join(low,rim,mat)
    k.join(rim,high,mat)
    k.panel(high,mat)


def billet(k,x,y,z,rx,ry,h,mat='soot',phase=0):
    """A broken casting or a clinker with one high shoulder."""
    def lump(r,t):
        out = []
        for i in range(6):
            a = i*tau/6+phase+.22*t
            size = r*(.907+.184*sin(a*3.7))
            out.append((x+size*rx*cos(a),y+size*ry*sin(a),
                        z+h*t*(.867+.26*cos(a+.34))))
        return out
    bottom,top = lump(1.,0.),lump(.81,1.)
    k.join(bottom,top,mat)
    peak = (x+.13*rx,y-.07*ry,z+h*1.14)
    for i in range(6):
        k.panel([top[i-1],top[i],peak],mat)


def barrel_x(k,x,y,z,r,depth,mat='iron',n=10):
    """A horizontal pin, boss or axle, normal to the wheel."""
    rim = [(x-depth*.5,y+r*cos(i*tau/n),z+r*sin(i*tau/n)) for i in range(n)]
    k.extrude(rim,(depth,0,0),mat)


def felloe(k,x,y,z,r,w,d,outer='iron',inner='cut',n=16):
    """A timber wheel or pulley rim with a narrow iron tyre and an open hub."""
    def rim(a,t):
        return [(x+t*d,y+a*cos(i*tau/n),z+a*sin(i*tau/n)) for i in range(n)]
    row = rim(r,-.5)
    for a,t,m in ((r,.5,outer),(r-.23*w,.51,outer),(r-w,.46,inner),
                  (r-w,-.47,inner),(r,-.5,'oak')):
        nxt = rim(a,t)
        k.join(row,nxt,m)
        row = nxt


def jambs(k,x,y,spring,rx,rz,w,depth,n=11):
    """An arch of dressed, slightly protruding wedge stones."""
    for i in range(n):
        a,b = (i+.016)*pi/n,(i+.984)*pi/n
        key = i==n//2
        size = w*(1.17 if key else 1.+.07*cos(i*7))
        face = y-.014*key+.005*cos(i*9)
        # Trace the face with a chipped arris beside the spring.
        pts = [(x+(rx+s)*cos(t),face,spring+(rz+s)*sin(t)) for s,t in
               ((0.,a),(.73*size,a),(size,a+.011),(size,b),(0.,b))]
        k.extrude(pts,(0,-depth,0),'chalk' if key else
                  ('quarry','stone','sill','quarry','stone')[i%5])

"""Construction planes, turned work, inlays and continuous raised mouldings."""
from math import sin,cos,tau
from book import unit, cross, plus, factor


def lathe(k, x, y, profile, n=12):
    ring = None
    for z,r,mat in profile:
        points = [(x+r*cos(tau*j/n), y+r*sin(tau*j/n), z) for j in range(n)]
        if ring is None:
            k.panel(points[::-1],mat)
        else:
            k.join(ring,points,mat)
        ring = points
    k.panel(ring,profile[-1][2])


def polar(x,y,r,z,t):
    return x+r*sin(t), y-r*cos(t), z


def point(at, facing):
    x,y,z = at
    a,b = facing
    return lambda u,v,d=0.: (x-b*u+a*d, y+a*u+b*d, z+v)


def jewel(k, frame, u,v, d, width,height, mat, n=8):
    rim = [frame(u+width*cos(tau*i/n),v+height*sin(tau*i/n),d) for i in range(n)]
    head = frame(u,v,d+min(width,height)*.60)
    for i in range(n):
        k.panel((rim[i-1],rim[i],head),mat)


def fillet(k, path, radius, mat, steps=6):
    """A mitered raised tube, suitable for wire work and eave caps."""
    first = prior = None
    for i,p in enumerate(path):
        t = unit(tuple(b-a for a,b in zip(path[max(0,i-1)],path[min(i+1,len(path)-1)])))
        if first is None:
            first = (0,0,1) if abs(t[2]) < .93 else (0,1,0)
        v = unit(cross(t,first))
        first = unit(cross(v,t))
        rim = [plus(p,plus(factor(first,radius*cos(j*tau/steps)),factor(v,radius*sin(j*tau/steps)))) for j in range(steps)]
        if prior:
            k.join(prior,rim,mat)
        else:
            k.panel(rim[::-1],mat)
        prior = rim
    k.panel(rim,mat)


def board(k,f,u,v,d,w,h,t,mat):
    p = [f(u+i*w*.5,v+j*h*.5,d-t*.5) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    k.extrude(p,tuple(b-a for a,b in zip(f(0,0,0),f(0,0,t))),mat)


def spoke(k, f, angle, radius, width, depth, offset, mat):
    def vertex(r,w):
        return f(r*cos(angle)-w*sin(angle),r*sin(angle)+w*cos(angle),offset)
    path = [vertex(r,w) for r,w in ((radius[0],-width),(radius[1],-width),(radius[1],width),(radius[0],width))]
    k.extrude(path,tuple(b-a for a,b in zip(f(0,0,0),f(0,0,depth))),mat)

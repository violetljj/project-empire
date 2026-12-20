"""Curved timber rims, turned metal, woven awnings. Coordinates in plot space."""
from math import cos, sin, pi, tau

from book import cross, unit


def plane(center, across, up):
    """Orthonormal frame for a spoke, an astrolabe or a wheel hub."""
    side = unit(across)
    facing = unit(cross(side, up))
    vertical = cross(facing, side)

    def point(x,y,z=0.):
        return tuple(c+x*u+y*v+z*w for c,u,v,w in zip(center,side,vertical,facing))
    return point


def rim(k, point, r, inner, thickness, n, paint, inset=0.):
    """Turn a ring about the plane normal, or a solid boss for inner=0."""
    def contour(size,t):
        return [point(size*cos(i*tau/n),size*sin(i*tau/n),inset+t*thickness*.5) for i in range(n)]

    back,front = contour(r,-1),contour(r,1)
    k.join(back,front,paint)
    if inner:
        lip,rear = contour(inner,1),contour(inner,-1)
        k.join(front,lip,paint)
        k.join(lip,rear,paint)
        k.join(rear,back,paint)
    else:
        k.panel(front,paint)
        k.panel(back[::-1],paint)


def wheel(k, center, sign, r, count, spokes):
    """Timber wheel mounted on a transverse axle, with a thin iron tyre."""
    p = plane(center,(0,sign,0),(0,0,1))
    rim(k,p,r,r*.926,r*.187,count,'iron')
    rim(k,p,r*.934,r*.797,r*.205,count,'oak')
    rim(k,p,r*.218,0.,r*.343,8,'cut')
    rim(k,p,r*.131,0.,r*.139,8,'iron',r*.165)
    for i in range(spokes):
        a = i*tau/spokes
        u,v = r*cos(a),r*sin(a)
        k.beam(p(.154*u,.154*v),p(.847*u,.847*v),.101*r,.107*r,'cut')


def awning(k,lf,rf,lb,rb,sag,peak,body,band):
    """A soft woven roof on four tie points. A dark scallop hangs off the seam."""
    def sample(u,v):
        x,y,z = [(a*(1-u)+b*u)*(1-v)+(c*(1-u)+d*u)*v for a,b,c,d in zip(lf,rf,lb,rb)]
        drop = sag*(3.4*u*(1-u)+1.09*v*(1-v))
        fold = (.016+.013*(1.-v))*sin(6*pi*u+v)*sin(pi*u)
        return x,y+.028*sin(pi*u)*(1.-v),z+peak*sin(pi*v)-drop+fold

    cuts = (0,.047,.125,.208,.314,.419,.497,.611,.712,.811,.884,.949,1.)
    for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
        for u,v in ((0.,.072),(.072,.28),(.28,.496),(.496,.739),(.739,1.)):
            paint = band if i in (0,11) or u == 0 else body
            k.sheet([sample(a,u),sample(b,u),sample(b,v),sample(a,v)],paint)

        def hem(t):
            x,y,z = sample(t,0)
            return x,y-.019,z-.053-.041*sin(3*pi*t)**2
        k.sheet([sample(a,0),hem(a),hem(b),sample(b,0)],body)
    # The tension follows the sag, not a rigid plank along the bottom.
    for u in (0.,1.):
        for v in (0.,1.):
            x,y,z = sample(u,v)
            k.drum((x,y,z-.028),.035,.029,.052,7,'honey')

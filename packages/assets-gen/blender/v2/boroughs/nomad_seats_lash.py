"""Common joinery: bent bows, turned fittings and sewn triangular hems."""
from math import cos, sin, tau
from book import unit, cross
from nomad_rites import pole


def lathe(k, centre, axis, profile, finish, n=12, loop=False):
    """Follow a meridian from back to front, or close a complete tyre."""
    if len(finish) != len(profile)-(0 if loop else 1):
        raise ValueError('Missing meridian face')
    w = unit(axis)
    u = unit(cross((0, 0, 1) if abs(w[2]) < .998 else (0, 1, 0), w))
    v = cross(w, u)

    def point(i, d, r):
        a = i*tau/n
        return tuple(o+d*z+r*(cos(a)*x+sin(a)*y) for o, x, y, z in zip(centre,u,v,w))

    rings = [[point(i,d,r) for i in range(n)] for d,r in profile]
    if loop:
        rings.append(rings[0])
    else:
        k.panel(rings[0][::-1],finish[0])
        k.panel(rings[-1],finish[-1])
    for j, mat in enumerate(finish):
        k.join(rings[j],rings[j+1],mat)


def wheel(k, x, y, z, radius):
    frame = [(d*radius,r*radius) for d,r in
             [(-.115,.841),(-.107,.977),(-.077,1.),(.077,1.),(.113,.961),(.108,.841)]]
    lathe(k,(x,y,z),(1,0,0),frame,['oak','iron','iron','iron','cut','tar'],14,True)
    for i in range(8):
        a = i*tau/8
        k.beam((x,y,z), (x,y+radius*.89*cos(a),z+radius*.89*sin(a)),
               radius*.109,radius*.097,'oak')
    lathe(k,(x,y,z),(1,0,0),
          [(-.107,.057),(-.063,.079),(.063,.079),(.107,.057)],['iron','cut','iron'],8)


def chain(k, points, width, mat):
    for p, q in zip(points, points[1:]):
        k.beam(p, q, width, width, mat)


def hem(k, edge, n, h, cloth, braid='honey'):
    """A narrow binding, dropped over the actual outer edge of the fly."""
    def at(i, depth):
        x, y, z = edge(i)
        amount = depth*h*(.93-.208*cos(i*tau/4))
        return x, y, z-amount

    for i in range(n):
        for u,v,mat in [(0.,.741,cloth),(.741,1.,braid)]:
            k.sheet([at(i,u),at(i,v),at(i+1,v),at(i+1,u)],mat)


def silk(k, x, y, z, w, h, field='team'):
    """A tied ceremonial facing in the steppe double-chevron pattern."""
    dx = w*.64
    k.beam((x-dx,y,z), (x+dx,y,z), .043,.047,'cut')

    def point(i,j):
        u = (i-3)/3
        m = .144*abs(u)
        v = (0.,.162+m,.25+m,.38+m,.47+m,.703,.757,.841+.15*abs(u))[j]
        return x+w*(.50*u+.066*v*v), y-.008-v*(.049+.034*cos(7.4*u+v)), z-h*v

    for i in range(6):
        for j, mat in enumerate([field,'linen',field,'linen',field,'honey',field]):
            k.sheet([point(i,j),point(i,j+1),point(i+1,j+1),point(i+1,j)],mat)


def stake(k, foot, top, r, trim='honey', mat='tar'):
    x,y,z = foot
    u,v,w = top
    pole(k,[(x,y,z,r),(u,v,w,r*.724)],mat,7)
    k.drum((u,v,w-r*1.94),r*.88,r*.891,r*.896,7,trim)


def scales(k, x, y, z, span):
    """Open weighing pans, both carried by the same beam."""
    k.drum((x,y,z), .089,.053,.086,7,'cut')
    k.drum((x,y,z+.059),.039,.023,span*.787,7,'tar')
    x1,z1 = x+span*.5,z+span*.779
    k.beam((x1-span,y,z1-.026), (x1,y,z1+.026), .035,.037,'honey')
    k.drum((x,y,z1-.027),.062,0.,.177,7,'gold')
    for s in (-1,1):
        cx = x+s*span*.479
        pivot = (cx,y,z1+s*.025)
        lower = pivot[2]-.433*span
        r = span*.189
        for i in range(3):
            a = i*tau/3
            k.beam((cx+r*.974*cos(a), y+r*.974*sin(a),lower),pivot,.011,.012,'cut')
        lathe(k,(cx,y,lower),(0,0,1),[(-r*.43,r*.529),(.0,r),(.016,r),(-r*.296,r*.53)],
              ['bronze','gold','bronze'],9)


def lamp(k,x,y,z,r):
    """Ribbed bronze lamps with broad lips and a warm core."""
    lathe(k,(x,y,z),(0,0,1),
          [(h*r,d*r) for h,d in ((0.,.496),(.19,.39),(.39,.728),(.601,.971),
                                  (.703,1.),(.763,.846),(.652,.727))],
          ['gold','iron','gold','gold','honey','spice'],9)
    k.drum((x,y,z+.623*r),r*.355,0.,r*.818,6,'amber')

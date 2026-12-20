"""Apothecaries' walk and the cloister of the white elm, in local Blender tiles."""
from math import asin, cos, pi, sin, tau
from random import Random

from ford_elm_grove import bouquet, elm, radial, spray


def band(k, point, profile):
    """Sweep a moulding, in outside-to-inside section, along one bay."""
    for (u,z,_),(v,w,mat) in zip(profile,profile[1:]):
        k.panel([point(0,u,z), point(1,u,z), point(1,v,w), point(0,v,w)],mat)


def arcade(k, station, n, grand, garden=False):
    # A station measures distance *inwards* from the outer row of columns.
    depth = .82
    foot = .0 if garden else .115
    cap = foot + (.79 if garden else .94)
    eave = cap + (.52 if garden else .59)
    post, rib = ('chalk','plaster') if grand else ('oak','cut')
    roof = 'copper' if grand else 'slate'
    profile = [(-.144,eave-.074,None),(-.144,eave,'cut'),
               (.112,eave+.093,roof),(.38,eave+.27,roof),
               (.41,eave+.313,'gold'),(.44,eave+.27,'gold'),
               (.708,eave+.093,roof),(.964,eave,roof),
               (.964,eave-.074,'cut'),(-.144,eave-.074,'tar')]
    for i in range(n):
        def p(t,d,z):
            a,b = station(i,d), station(i+1,d)
            return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,z)
        band(k,p,profile)
        if garden and i in (0,n-1):
            end = [p(int(i>0),d,z) for d,z,_ in profile[:-1]]
            k.panel(end[::-1] if i else end,'cut')
        # Flashing at a roof hip; small seams on the long straight roof.
        if i%3==0 or (not garden and i%(n//3)==0):
            for a,b in ((-.138,.112),(.96,.708)):
                k.beam(p(0,a,eave),p(0,b,eave+.095),.032,.031,'gold')
                k.beam(p(0,b,eave+.095),p(0,.41,eave+.292),.032,.034,'gold')
        for d in (0.,depth):
            for j in range(2 if garden and i==n-1 else 1):
                k.box(p(j,d,foot+.091),(.218,.218,.182),'stone')
                k.box(p(j,d,(foot+cap+.161)*.5),(.137,.137,cap-foot-.16),post)
                k.box(p(j,d,cap-.04),(.209,.201,.095),'gold' if grand else 'cut')
            # The spandrel fills everything up to the wall plate, with a
            # recessed soffit and a broad opening clear beneath.
            prev = None
            for j in range(7):
                u = j*pi/6
                t,h = .5-.458*cos(u),cap+(eave-cap-.14)*sin(u)
                pts = [p(t,d+dy,z) for dy,z in [(-.065,h),(.065,h),
                                                (.065,eave-.067),(-.065,eave-.067)]]
                if prev is not None:
                    for a,b,mat in ((1,0,'stone' if grand else 'tar'),(0,3,rib),(2,1,rib)):
                        k.panel([prev[a],pts[a],pts[b],prev[b]],mat)
                prev = pts
            k.beam(p(0,d,eave-.085),p(1,d,eave-.085),.154,.058,'cut')
        if garden:
            # A shadowed row of cupboards and drying linens behind the walk.
            k.box(p(.5,.812,foot+.247),(16/n-.115,.12,.487),'tar')
            k.box(p(.5,.56,foot+.317),(.78,.425,.089),'cut')
            if i%3!=0:
                k.beam(p(0,.57,1.085),p(1,.57,1.085),.04,.038,'oak')
                for j in range(3):
                    k.box(p(.29+.2*j,.57,.899+j*.019),(.2,.031,.4-j*.036),
                          'team' if j==1 and i%4==1 else 'linen')
        elif grand and i%3 and i!=22:
            k.beam(p(0,0,foot+.264),p(1,0,foot+.264),.114,.061,'chalk')
            for j in range(1,5):
                k.box(p(j*.2,0,foot+.131),(.047,.047,.26),'cut')


def cascade(k,rng,p):
    for i in range(3):
        for j in range(rng.randrange(2,5)):
            q = p[0]+.103*i-.155+.024*sin(j),p[1]-.02*j,p[2]-.079*j
            spray(k,rng,q,.134-.013*j,.154,'leaf','herb' if (i+j)%3==1 else 'turf')


def deck(k,stage):
    grand = stage=='IV-Elm'
    rng = Random(481)
    arcade(k,lambda i,d:(-7.83+15.66*i/13,.648+d),13,grand,True)
    # Leave the full axial walk and both ends free. A continuous kerb ties
    # together the herb plots, not a row of freestanding flower pots.
    for i in range(12):
        x = (i-5.5)*1.30
        k.box((x,-1.087,.091),(1.298,1.047,.182),'stone')
        k.box((x,-1.077,.186),(1.286,.892,.048),'tar')
        for y in (-1.565,-.594):
            k.box((x,y,.202),(1.293,.11,.104),'chalk' if grand else 'cut')
        pigment = ('sage','herb','turf','herb','sage','gold','herb')[i%7]
        for j in range(9):
            q = x+(j%3-1)*.413+rng.uniform(-.066,.066),-1.366+(j//3)*.283,.266
            bouquet(k,rng,q,rng.uniform(.18,.262),pigment if j<8 else 'turf')
        if i in (1,3,6,8,10):
            cascade(k,rng,(x,-1.603,.364))
    positions = (-7.,-4.61,-2.38,0.,2.38,4.61,7.) if grand else (-7.,-4.36,-1.51,1.51,4.36,7.)
    for x in positions:
        h = 2.12 - abs(x)*.067 + rng.uniform(-.083,.083) + .111*grand
        elm(k,rng,(x,-.828,.205),h)


def square(i,d):
    """A single oblique bay at each corner links four cloister wings."""
    x,y = 3.15-d,2.664-d
    a,b = 2.075-.414*d,1.589-.414*d
    j = i%9
    if j < 5:
        center = (a*(.5*j-1),-y)
    else:
        center = (x,b*(2*(j-5)/3-1))
    return center if i%18<9 else (-center[0],-center[1])


def trefoil(i,d):
    # Intersect three offset circles; the subtended angles must change as
    # the radius shrinks so the inner and outer cloisters meet at the hips.
    angle = -pi/2 + i//8*tau/3
    r = 2.634-d
    span = pi/3 + asin(1.37*sin(pi/3)/r)
    u = angle + (i%8/4-1)*span
    return (1.065*(1.37*cos(angle)+r*cos(u)),.954*(.262+1.37*sin(angle)+r*sin(u)))


def surround(k, station, n):
    for i in range(n):
        def p(t,d,z):
            return *station(i+t,d),z
        band(k,p,[(-.184,0,None),(-.184,.115,'stone'),(.07,.115,'chalk'),
                  (.88,.115,'stone'),(.935,.115,'cut')])
        a,b = p(0,.935,.115),p(1,.935,.115)
        k.panel([a,b,(0.,0.,.115)],'chalk')


def basin(k, grand):
    # A pale double lip encloses the still water. The tree grows out of a
    # separate mossy island, not through the surface of the pool.
    if grand:
        section = [(1.686,.115,None),(1.686,.197,'stone'),(1.58,.197,'chalk'),
                   (1.58,.32,'cut'),(1.402,.32,'plaster'),(1.402,.238,'gold'),
                   (.799,.238,'jade'),(.799,.356,'stone'),(.711,.356,'chalk'),
                   (.711,.307,'oak')]
    else:
        section = [(1.19,.115,None),(1.19,.179,'stone'),(1.017,.179,'chalk'),
                   (1.017,.273,'stone'),(.837,.273,'cut'),(.837,.183,'oak')]
    n = 28 if grand else 16
    for i in range(n):
        def p(t,r,z):
            return radial((0.,0.,z),tau*(i+t)/n,r)
        band(k,p,section)
        r,z,_ = section[-1]
        k.panel([p(0,r,z),p(1,r,z),(0.,0.,z)],'turf')
    return z


def court(k,stage):
    grand = stage=='IV-Elm'
    rng = Random(31)
    station,n = (trefoil,24) if grand else (square,18)
    surround(k,station,n)
    arcade(k,station,n,grand)
    z = basin(k,grand)
    elm(k,rng,(.0,.0,z),4.315 if grand else 3.522,True)
    for i in range(12):
        p = radial((0,0,z+.051),i*tau/12,.535 if grand else .628)
        spray(k,rng,p,.181,.157,'leaf','turf',2)
    for i in range(n):
        x,y = station(i,.0)
        if abs(y)<.62 or abs(x)<.51 or x<0 and abs(y)<.81:
            continue
        flower = 'herb' if i%3 else 'sage'
        k.box((x,y,.225),(.387,.379,.22),'chalk')
        for j in range(2):
            bouquet(k,rng,(x+j*.18-.09,y,.369),.185,flower)
        if i%3==0:
            for j in range(6):
                spray(k,rng,(x+.089*sin(j),y-.101,.517+.152*j),.167,.181,'leaf',
                      'blossom' if j%3 else 'turf',2)

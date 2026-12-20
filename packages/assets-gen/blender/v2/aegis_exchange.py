"""The dyers' exchange. Two vaulted sailcloth roofs over an open weigh-house.

The sandstone feet, three transverse frames and two rows of sales tables all
use the same bay spacing. Nothing is built across the weigh-house threshold.
"""
from math import cos, sin, tau


BAY = 1.25


def cloth(k, points, dye):
    k.panel(points, dye)
    k.panel(points[::-1], dye)


def frame(k, x, y, spring):
    # Square plinths with stepped shoulders; the timber is tenoned into a shoe.
    k.box((x, y, .105), (.236, .236, .21), 'stone')
    k.box((x, y, .228), (.20, .20, .046), 'chalk')
    k.box((x, y, .264), (.172, .172, .036), 'tar')
    k.box((x, y, (.28+spring)*.5), (.122, .122, spring-.28), 'oak')
    k.box((x, y, .52), (.14, .14, .048), 'tar')
    k.box((x, y, spring-.072), (.169, .169, .076), 'cut')


def rib(k, x, y, along_y, height, width):
    """Two curved timbers growing out of the next pair of uprights."""
    base = .445
    # Follow the spring and thicken it where it meets the post. No
    # overlapping beam end caps at the bends along the grain.
    for side in (-1, 1):
        def point(u, v, w):
            a = side*u
            return (x+w,y+a,v) if along_y else (x+a,y+w,v)
        prev = None
        for t, g in ((0.,.106),(.34,.092),(.68,.088),(1.,.094),(1.36,.105)):
            u = .582*cos(t)
            v = base+(height-base)*sin(t)
            du, dv = g*cos(t)*.5, g*sin(t)*.5
            quad = [point(u+i*du, v+i*dv, j*width*.5)
                    for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            if (side == 1) == along_y:
                quad.reverse()
            if prev is None:
                k.panel(quad[::-1], 'tar')
            else:
                for j in range(4):
                    k.panel([prev[j-1],prev[j],quad[j],quad[j-1]], 'cut' if j%2==0 else 'oak')
            prev = quad
        k.panel(prev, 'tar')
    p = (x, y, height-.048)
    k.box(p, (.153, .278, .134) if along_y else (.278, .14, .134), 'oak')


def sails(k, back):
    # The front cloth hangs below the clerestory. Its eaves and ridge sag
    # independently, so the raised tips silhouette against the second roof.
    y = BAY*.5 if back else -BAY*.5
    eave = 1.565 if back else 1.215
    rise = .717 if back else .615
    dye = 'madder' if back else 'linen'
    for x in (-BAY, 0., BAY):
        rib(k, x, y, True, eave-.096, .103)
        ridge = eave + rise - (.018 if x else .093)
        k.beam((x,y,eave-.16), (x,y,ridge), .092,.088,'tar')
        k.box((x,y,ridge+.022), (.106,.102,.071), 'gold')
    for side in (-1,1):
        # From the rail to the ridge: curved rather than flat roof panels.
        def at(t, v):
            x = 1.43*t
            lift = .103*t*t + .013*cos(t*6.283)
            slope = .68*(1-v)
            z = eave + lift + rise*(.42*v+.58*v*v) - .106
            return x, y+side*slope, z
        for i in range(8):
            t, u = i/4-1, (i+1)/4-1
            for j in range(4):
                a,b = j*.25, (j+1)*.25
                cloth(k,[at(t,a), at(u,a), at(u,b), at(t,b)], dye)
            # Contrasting bias tape on the hem.
            a,b = at(t,0.),at(u,0.)
            def down(p,d):
                return p[0],p[1],p[2]-d
            cloth(k,[a,b,down(b,.043),down(a,.043)],'gold' if back else 'cut')
        for x in (-BAY,0.,BAY):
            prev = None
            for j in range(5):
                a = at(x/1.43,j*.25)
                end = (a[0],a[1],a[2]-.034)
                if prev:
                    k.beam(prev,end,.06,.059,'oak')
                prev=end
    for i in range(8):
        a,b=at(i/4-1,1),at((i+1)/4-1,1)
        k.beam(a,b,.057,.048,'cut')


def balance(k):
    """An overscale brass balance reads in silhouette against the open hall."""
    x,y = BAY*.5,-BAY-.008
    k.beam((x,y,1.075),(x,y,.87),.028,.026,'tar')
    k.beam((x-.394,y,.886),(x+.394,y,.849),.031,.032,'gold')
    k.box((x,y,.865),(.084,.065,.091),'gold')
    for side in (-1,1):
        u=x+.297*side
        z=.46-side*.021
        mid=(u,y,z-.053)
        def rim(i):
            a=tau*i/8
            return (u+.145*cos(a),y+.145*sin(a),z)
        for i in range(8):
            cloth(k,[mid,rim(i),rim(i+1)],'gold')
        for i in [0,3,5]:
            k.beam((u,y,.864-.014*side),rim(i),.012,.012,'tar')


def table(k, x, y, dyes):
    # Kept behind the arch; an unobstructed yard runs through the centre.
    k.box((x,y,.348),(.885,.432,.061),'cut')
    k.box((x,y,.29),(.854,.386,.074),'oak')
    for i in (-1,1):
        for j in (-1,1):
            k.box((x+.35*i,y+.135*j,.14),(.05,.05,.28),'oak')
    for j,dye in enumerate(dyes):
        u=x+(j-1)*.258
        n=2 if j==2 else 3
        for i in range(n):
            k.box((u+.011*sin(j+i),y,.412+.068*i),(.233,.38,.066),dye if i!=1 else 'linen')
        k.box((u+.056,y,.383+.068*n),(.021,.392,.012),'gold')
    # One bolt unfolds over the edge. A pale woven border marks its cut end.
    x-=.25
    y-=.24
    def p(u,v):
        return (x+u,y+.022*sin(u*35+v*5),v+.021*cos(u*19))
    for i in range(4):
        a,b=i*.059-.118,(i+1)*.059-.118
        for lo,hi,dye in [(.132,.168,'indigo'),(.168,.195,'linen'),(.195,.577,'indigo')]:
            cloth(k,[p(a,lo),p(b,lo),p(b,hi),p(a,hi)],dye)
        cloth(k,[p(a,.577),p(b,.577),(x+b,y+.132,.594),(x+a,y+.132,.594)],'indigo')


def build(k):
    # Nine feet; no solid platform. The alley remains at the surrounding grade.
    for j,y in enumerate((-BAY,0.,BAY)):
        eave=1.085 if j==0 else 1.44
        for x in (-BAY,0.,BAY):
            frame(k,x,y,eave)
        for x in (-BAY*.5,BAY*.5):
            rib(k,x,y,False,eave-.072,.091)
        k.box((0.,y,eave-.037),(2.79,.111,.089),'tar')
    sails(k, False)
    sails(k, True)
    balance(k)
    table(k,-.63,-.95,('madder','linen','indigo'))
    table(k,.626,.855,('indigo','madder','reed'))
    # Deep-dyed strips hanging at the rear: keep both side arches open.
    for j,dye in enumerate(('indigo','linen','madder')):
        x=-.96+j*.284
        for i in range(4):
            def p(u,h):
                return (x+.066*u,1.162+.03*cos(u*2.4)+(.08 if h<.61 else 0),h+.027*cos(u+.44*j))
            hem=.415+.061*j
            cloth(k,[p(i,hem),p(i+1,hem),p(i+1,1.397),p(i,1.397)],dye)
    # Dyerguild seal, the only player-coloured cloth.
    y=-1.332
    k.box((0,y,.824),(.244,.067,.045),'gold')
    cloth(k,[(-.107,y,.812),(-.099,y,.577),(.004,y,.504),(.099,y,.577),(.107,y,.812)],'team')
    k.box((0,y-.014,.672),(.028,.015,.156),'linen')
    k.box((0,y-.014,.7),(.135,.015,.031),'linen')

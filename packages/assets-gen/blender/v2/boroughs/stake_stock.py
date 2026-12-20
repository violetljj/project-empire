"""Split ash points, turnings and bindings for the passable field obstacle."""
from math import cos, sin, tau

from book import cross, factor, plus, unit
from picket_joinery import pin


def section(a, b, corners, phase=0., waney=False):
    """A radial frame along a member, not a stack of horizontal rings."""
    span = tuple(q-p for p,q in zip(a,b))
    axis = unit(span)
    x = unit(cross(axis,(0,0,1)))
    y = cross(axis,x)

    def ring(t, r, *, cut=False, edge=False, thickness=1.):
        pts=[]
        for j in range(corners):
            angle=tau*j/corners+phase
            u,v=cos(angle),sin(angle)
            # A few longer axe strokes run farther down one side of the pole.
            level = t + (.038*v+.02*sin(2*angle+phase) if cut else 0.)
            if edge:
                level -= .014*(1.-u)
            p=plus(a,factor(span,level))
            cheek = .117 if edge else thickness
            # A split follows the same uneven grain along its full length.
            width = r*(1.+.068*sin(3.*angle+phase)) if waney else r
            pts.append(plus(p,plus(factor(x,width*u),factor(y,width*cheek*v))))
        return pts
    return ring


def spike(k, heel, end, radius, seed, stock, band):
    """One tapered butt through the spine. A ferrule closes the split;
    the short flattened point leans into the direction of the shaft."""
    n = 6 if stock.head in ('iron','obsidian') else 7
    ring=section(heel,end,n,seed*.57,waney=True)
    grain=stock.wood[seed%len(stock.wood)]
    # Adze the angled heel almost flat. The spoil should close over all
    # of the end grain; leaving the butt square exposes a high floating lip.
    base=[(x,y,.019+.17*(z-heel[2])) for x,y,z in ring(0.,radius*.97)]
    core=ring(.39,radius*1.053)
    neck=ring(.656,radius*.925)
    shoulder=ring(.762 if stock.blade else .79+.019*sin(seed*2.39),radius*.896,cut=not stock.blade)
    point=ring(1.,radius*(.39 if seed%3==1 and n==7 else .175),edge=True)
    k.panel(base[::-1],'tar')
    k.join(base,core,grain)
    k.join(core,neck,grain)
    k.join(neck,shoulder,grain)
    if stock.blade:
        # The end of a forging flares and flattens. A pressure-flaked
        # obsidian leaf is wider, with a second arris near the cutting edge.
        edge=ring(.813,stock.blade*radius,thickness=.53)
        k.join(shoulder,edge,stock.head)
        shoulder=edge
        if stock.head=='obsidian':
            edge=ring(.884,stock.blade*radius*.91,thickness=.36,cut=True)
            k.join(shoulder,edge,stock.head)
            shoulder=edge
    for i in range(n):
        # Two long cheeks in fresh sapwood, the return left in shadow.
        material=stock.head
        if material=='cut' and (i+seed)%n in (1,2):
            material='oak'
        k.panel([shoulder[i-1],shoulder[i],point[i],point[i-1]],material)
    k.panel(point,stock.head)
    # Both lips turn into the trunk. No floating paint or triangular flag
    # in the reach of either set of points.
    rings=[ring(t,radius*s) for t,s in ((.62,.87),(.636,1.078),(.699,1.052),(.71,.86))]
    for j,(p,q) in enumerate(zip(rings,rings[1:])):
        k.join(p,q,band if j==1 else stock.trim)


def pole(k, a, b, radius, wood, shoe, sides=8):
    """A through spindle with exposed end grain and two short end collars."""
    ring=section(a,b,sides,.39)
    v=ring(0.,radius*.83)
    k.panel(v[::-1],'cut')
    for t,r,mat in ((.016,1.067,shoe),(.057,1.062,shoe),(.068,1.,wood),
                    (.932,.99,wood),(.944,1.054,shoe),(.986,1.064,shoe),(1.,.87,shoe)):
        p=ring(t,r*radius)
        k.join(v,p,mat)
        v=p
    k.panel(v,'cut')


def turns(k, x, z, mat):
    """One overhand and one backhand loop. Continuous mitred returns wrap
    the front and rear of the crossing, pinched by short frapping turns."""
    for t in (-1,1):
        across=(.079,0.,t*.061)
        depth=(0.,.078+t*.008,0.)
        side=unit(cross(across,depth))
        loops=[]
        for i,j in ((-1,-1),(1,-1),(1,1),(-1,1)):
            radial=plus(factor(across,i),factor(depth,j))
            at=plus((x,0.,z),radial)
            loops.append([plus(at,plus(factor(radial,.159*u),factor(side,.016*v)))
                          for u,v in ((-1,0),(0,1),(1,0),(0,-1))])
        for i,p in enumerate(loops):
            k.join(loops[i-1],p,mat)
    for s in (-1,1):
        k.beam((x-.027,.085*s,z+.009),(x+.031,.085*s,z-.009),.023,.029,'tar')


def fastening(k, x, z, stock):
    """A forged saddle or frapped wet hide around the loaded crossing."""
    if stock.lash:
        turns(k,x,z,stock.trim)
        return
    for s in (-1,1):
        # The saddle wraps over both shoulders; two pins drive through the
        # splitting plane rather than ornamental disks on the sharpened wood.
        points=[(-.091,-.019),(-.061,-.053),(.057,-.053),(.089,-.019),
                (.086,.024),(.051,.055),(-.054,.055),(-.091,.023)]
        back=[(x-s*a,.04*s,z+b) for a,b in points]
        k.extrude(back,(0.,s*.041,0.),stock.trim)
        for t in (-1,1):
            pin(k,(x+.047*t,s*.079,z+.006*t),s,.014,.013,stock.pin)

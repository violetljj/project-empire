"""Village palms, open lime-plaster bays and the drying line on the sunward wall."""
from math import cos, pi, sin, tau

from meso_sun_stone import taper


def casa(k, x, y, z, w, d, h, opening, width, paint='oxblood', face='plaster', window=False):
    """A C-shaped wall around a deep opening. The rounded returns taper as they rise."""
    foot = z+.236 if window else z
    head = z+h-.126
    front = y-d*.5

    def ring(height, inset):
        a, b = w*.5-inset, d*.5-inset
        points = []
        for i, (sx, sy) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1))):
            # A door close to a corner leaves a shorter curve on that side.
            span = w*.5-sx*(opening-x)-width*.5
            cut = min(w*.167, d*.215, span-.078 if sy < 0 else w*.5)
            for j in range(4):
                angle = (i-1+j/3)*pi/2
                points.append((x+sx*(a-cut)+cut*cos(angle),
                               y+sy*(b-cut)+cut*sin(angle), height))
        return points

    def wall(height, inset):
        full = ring(height, inset)
        if height < foot:
            return full

        def cheek(s):
            u = opening+s*(width*.5+.013*(head-height))
            return [(u, front+.23, height), (u, front+inset+.032, height),
                    (u+s*.021, front+inset, height)]
        return cheek(1)+full+cheek(-1)[::-1]

    low = wall(z, 0.)
    for level, inset, tone in [(z+.112,.022,'sill'), (z+.146,.016,'quarry'),
                                (z+.181,.023,paint), (head-.052,.042,face),
                                (head,.041,paint)]:
        if low[0][2] < foot <= level:
            rim = ring(foot,.027)
            k.join(low,rim,tone)
            k.panel(rim,face)
            low = wall(foot,.027)
        high = wall(level,inset)
        if tone == face:
            # Three cheek vertices precede each four-vertex corner run;
            # only the long straight stretches carry ventilation slots.
            for i, point in enumerate(low):
                panel = [low[i-1],point,high[i],high[i-1]]
                if i in (7,11,15):
                    _vent(k, panel, tone, i == 11)
                else:
                    k.panel(panel,tone)
        else:
            k.join(low,high,tone)
        low = high

    taper(k, x,y,head,w-.045,d-.045,.076,face,.021,.113)
    taper(k, x,y,head+.076,w+.008,d+.008,.052,'cut',.021,.135)
    k.box((opening,front+.051,head+.019), (width+.176,.182,.071), 'oak')
    if window:
        k.window(opening,front+.197,foot,width+.021,head-foot)
        k.box((opening,front+.047,foot),(width+.108,.225,.047),'chalk')
    else:
        k.door(opening,front+.194,z,width+.018,head-z)
        for s in (-1,1):
            k.beam((opening+s*(width*.5+.031),front+.023,z+.117),
                   (opening+s*(width*.5+.024),front+.051,head), .046,.056,'lime')


def _vent(k, panel, face, rear):
    """Recess slats into the battered wall. A longer clerestory faces the rear."""
    a,b,c,e = panel
    normal = ((0,1) if rear else (1 if b[1] > a[1] else -1,0))

    def point(u,v,depth=0.):
        def at(i):
            bottom = a[i]+(b[i]-a[i])*u
            top = e[i]+(c[i]-e[i])*u
            return bottom+(top-bottom)*v + normal[i]*depth
        return at(0),at(1),a[2]+(e[2]-a[2])*v

    foot = .527 if rear else .29
    gap = [(.236,foot),(.764,foot),(.764,.846),(.236,.846)]
    lip = [point(u,v) for u,v in gap]
    inside = [point(u,v,-.076) for u,v in gap]
    k.join(panel, lip, face)
    k.join(lip, inside, 'sill')
    k.panel(inside, 'shade')
    for u in ((.373,.5,.627) if rear else (.426,.599)):
        k.beam(point(u,foot-.017,-.042),point(u,.869,-.029),.026,.041,'cut')
    for v, tone in ((foot-.019,'quarry'),(.88,'oak')):
        k.beam(point(.183,v),point(.817,v),.11,.042,tone)


def palm(k, x, y, z, w, d, rise, ridge, *, along=False, rows=3):
    """Rounded palm-leaf roof. Weighted eaves and overlapping courses
    fan out from a bound ridge. Narrow strips of cane lash down the ends."""
    n = 24

    def point(i, t, lip=0., lift=0.):
        a = i*tau/n
        u, v = cos(a), sin(a)
        # Round-ended eaves close into a long, almost straight comb.
        r = (1-t)*(1+.23*t)
        a = (w*.5+lip)*r+ridge*.5*(1-r)
        b = (d*.5+lip)*r+.037*(1-r)
        u, v = u*(1+.33*v*v)*a, v*(1+.33*u*u)*b
        if along:
            u, v = -v, u
        return (x+u+.023*t, y+v-.024*t, z+rise*t+lift+.019*cos(i*tau*11/n)*(1-t))

    for j in range(rows):
        t, top = j/rows, (j+1)/rows
        lip = .048 if j else 0.
        for i in range(n):
            bow = .017*sin(i*19+j*8)
            a = point(i,t,lip)
            b = point(i+1,t,lip)
            c = point(i+.52,t,lip+.028,.039+bow)
            p,q = point(i,top),point(i+1,top)
            mid = point(i+.52,top,.005,.019)
            bottom = point(i+.4,t,lip+.021,-.066+bow)
            tone = ('reed','cut','reed','straw','reed')[(i*11+j*7)%5]
            k.panel([a,c,mid,p],tone)
            k.panel([c,b,q,mid],'reed')
            k.panel([bottom,b,c,a],'cut' if i%4 else 'oak')
            if j:
                k.panel([point(i,t),point(i+1,t),b,a],'oak')
            else:
                k.panel([point(i+.5,t,-.14),b,bottom,a],'oak')
            if i%6 == 2:
                k.beam(point(i,t,lip+.015,.034),point(i,top,.017,.034),.031,.031,'cut')
    k.panel([point(i,0.,0.,-.012) for i in reversed(range(n))],'tar')
    k.panel([point(i,1.) for i in range(n)],'reed')
    for i in range(n):
        k.beam(point(i,.063,.033,.023),point(i+1,.063,.033,.023),.021,.021,'oak')
    a,b = point(0,1.,0.,.029),point(n/2,1.,0.,.029)
    k.beam(a,b,.116,.086,'cut',bevel=True)
    for t in (.14,.82):
        where = tuple(u*(1-t)+v*t for u,v in zip(a,b))
        k.box(where,(.133,.029,.102) if along else (.029,.133,.102),'oak')


def hanging(k, x, y, z, width, length, mat, edge, *, folds=6):
    """Bolts folded over a pole. A deeper dyed border still trails in the breeze."""
    def point(i,t):
        a = i/folds
        phase = 13*a+t*2.1
        return (x+width*(a-.5)-.061*t*t,
                y-.022*sin(phase)-.092*t*t-.048*sin(pi*t),
                z-length*t-.034*sin(a*pi)+.026*t*cos(phase))

    for j in range(folds):
        start = 0.
        for end,m in ((.24,mat),(.63,mat),(.72,edge),(.82,mat),(.87,edge),(1.,mat)):
            k.sheet([point(j,start),point(j,end),point(j+1,end),point(j+1,start)],m)
            start = end
        a,b = point(j,0.),point(j+1,0.)
        k.sheet([a,b,(b[0],b[1]+.084,b[2]),(a[0],a[1]+.084,a[2])],mat)

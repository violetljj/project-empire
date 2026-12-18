"""Bent ribs and shipwright's carvings. Local u runs from prow to stern."""
from math import cos, sin, tau


def timber(k,a,b,d,mat='oak'):
    k.beam(a,b,d,d,mat)


def _interlace(k,pt,length,width,z,rise,sweep,plain):
    """Weathered king post with a carved double knot and diagonal hawser ties."""
    def cheek(u,v,extra=0):
        return pt(-length*(.446+.061*abs(u))-(.031 if plain else .054)-extra,
                  u*width*.46,z+.021+v*(rise+sweep*.79))

    timber(k,cheek(0,.023),cheek(0,.955),.075 if plain else .101,'tar')
    for s in [-1,1]:
        # Outer straight braces, stepped clear of the low end of the verge.
        timber(k,cheek(s*.675,.042),cheek(s*.142,.552),
               .045 if plain else .068,'oak')
        timber(k,cheek(s*.523,.241,.017),cheek(s*.066,.051,.017),
               .026 if plain else .034,'cut')
        points = [(0,.955),(s*.105,.746),(0,.621),(s*.098,.468),(0,.351)]
        for i,((u,v),(x,y)) in enumerate(zip(points,points[1:])):
            front=.056 if (i+s)%3 else .045
            timber(k,cheek(u,v,front),cheek(x,y,front),.024 if plain else .033,'cut')
        for u,v in [(.156,.516),(.494,.191)]:
            timber(k,cheek(u*s-.026,v-.028,.044),cheek(u*s+.026,v+.028,.044),
                   .027 if plain else .038,'reed')


def _beast(k,pt,x,z,side,s,prow):
    """A split jaw, raised ears and bronze eye; the stern curls back into itself."""
    def p(u,v,w):
        return pt(x+side*u*s,v*s,z+w*s)

    def piece(points,depth,mat):
        # XZ positive orientation faces local south; turn for the other stem.
        points = [(side*u,w) for u,w in points]
        if sum(a*d-b*c for (a,b),(c,d) in zip(points,points[1:]+points[:1]))<0:
            points.reverse()
        delta=tuple(a-b for a,b in zip(pt(0,-depth*s,0),pt(0,0,0)))
        k.extrude([pt(x+u*s,.5*depth*s,z+w*s) for u,w in points],delta,mat)

    if not prow:
        path = [(-.069,-.016),(.044,.083),(.144,.241),(.137,.35),(.066,.407),
                (-.015,.381),(-.04,.306),(.018,.263),(.06,.30)]
        for i,((a,b),(c,d)) in enumerate(zip(path,path[1:])):
            timber(k,p(a,0,b),p(c,0,d),s*(.132-i*.01),'cut' if i==7 else 'oak')
        return
    piece([(-.166,-.053),(.066,-.047),(.137,.295),(.021,.344)],.151,'oak')
    piece([(.006,.226),(.172,.251),(.18,.421),(.038,.365)],.137,'oak')
    piece([(.034,.327),(-.075,.548),(.133,.394)],.073,'cut')
    piece([(.06,.366),(.054,.562),(.174,.415)],.083,'oak')
    piece([(.043,.319),(.28,.231),(.326,.323),(.161,.433)],.151,'cut')
    piece([(.275,.22),(.356,.248),(.345,.339),(.285,.339)],.157,'oak')
    piece([(.102,.237),(.232,.163),(.294,.178),(.162,.274)],.109,'oak')
    piece([(.241,.267),(.248,.203),(.276,.247)],.083,'fossil')
    for v in [-.081,.081]:
        for u,w,r,m in [(.161,.357,.048,'shade'),(.172,.36,.023,'gold'),
                        (.307,.29,.02,'shade')]:
            k.sheet([p(u+r*cos(a*tau/6),v*(1.04 if m=='gold' else 1),w+r*sin(a*tau/6))
                     for a in range(6)],m)
        timber(k,p(-.066,v,.022),p(.05,v,.287),s*.027,'cut')


def keel(k,at,length,width,rise,sweep,*,north=False,beast=0.,tail=True,
         courses=4,boards=9,grass=0,plain=False):
    """A boat roof with a rising sheer and lapped, staggered timber shingles."""
    x,y,z=at

    def pt(u,v,w):
        return (x-v,y+u,w) if north else (x+u,y+v,w)

    def surface(u,t,lift=0.):
        r=abs(t)
        span=length*.5*(.876+.124*r)
        fall=rise*(1.-r)*(1.-.345*r)
        return pt(u*span,t*width*.5*(1.-.044*u*u),
                  z+fall+sweep*u*u*(1.-.594*r)+lift)

    n=4 if plain else 6
    for j in range(n):
        l,r=2*j/n-1,2*(j+1)/n-1
        for t in [-1,1]:
            for i in range(4):
                a,b=t*i/4,t*(i+1)/4
                k.sheet([surface(l,a),surface(l,b),surface(r,b),surface(r,a)],'coal')
            timber(k,surface(l,t),surface(r,t),.074 if plain else .103)
        timber(k,surface(l,0,.045),surface(r,0,.045),.085 if plain else .119)

    for end in [-1,1]:
        root=pt(length*.445*end,0,z-.02)
        for sign in [-1,1]:
            for i in range(4):
                a,b=sign*i/4,sign*(i+1)/4
                k.sheet([root,surface(end,a),surface(end,b)],'oak' if i%2 else 'tar')
                timber(k,surface(end,a,.034),surface(end,b,.034),.068 if plain else .095,'cut')
            timber(k,root,surface(end,sign),.065 if plain else .095,'oak')
        if not plain:
            timber(k,root,surface(end,0),.109,'cut')
            for side in [-1,1]:
                timber(k,pt(end*.449*length,0,z+.041),
                       surface(end,side*.5),.063,'oak')
        if beast and (end==-1 or tail):
            _beast(k,pt,end*length*.438,z+rise+sweep+.026,end,beast,end==-1)

    _interlace(k,pt,length,width,z,rise,sweep,plain)
    # Wind scours the exposed shoulder; damp gathers in patches near the eaves.
    # Never alternate light and dark by course. Keep one identifiable repair.
    boards += 1 if plain else 3
    courses += 1
    for sign in [-1,1]:
        for row in range(courses):
            offset = (row%2)*.45
            for j in range(boards+int(offset>0)):
                l=max(-.978,2*(j-offset)/boards-1)+.001
                r=min(.978,2*(j+1-offset)/boards-1)-.001
                key = j*47+row*59+sign*17
                t = sign*(row/courses)
                v = sign*((row+1)/courses+.008+.009*(key%3))
                m='slate' if (row==0 and j%5) or key%11 in (1,4) else 'coal'
                u=(l+r)*.5
                if grass and ((row>=courses-2 and -.585<u<-.174)
                              or (row in (1,2) and .32<u<.58)):
                    m='moss_tile'
                if sign<0 and row==courses-2 and j==boards-3:
                    m='tar'
                lo,hi = .026,.057+.004*(key%4)
                p = [surface(l,t,lo),surface(r,t,lo),surface(r-.009,v,hi),surface(l+.008,v,hi)]
                k.panel(p if sign>0 else p[::-1],m)
                lip = [p[3],p[2],surface(r-.009,v,hi-.043),surface(l+.008,v,hi-.043)]
                k.panel(lip if sign>0 else lip[::-1],'iron')
    # Small tufts are rooted in seam pockets, not scattered on top of the sky.
    for u,t,m in [(-.34,-.79,.122),(-.22,-.76,.087),(.41,-.28,.121),
                  (.22,-.97,.109),(-.49,.52,.125),(.54,.91,.133),
                  (-.09,-.09,.094),(-.63,-.88,.097)][:grass]:
        k.shrub(*surface(u,t,.043),m*min(1.,width*.58),'straw' if u<0 else None)
    return surface


def shield(k,x,y,z,r,mat,west=False):
    """Dish with boss and rim. The first loop is at the outer face of the hall."""
    def point(a,t,v):
        u=r*t*cos(a)
        return (x-v,y+u,z+r*t*sin(a)) if west else (x+u,y-v,z+r*t*sin(a))

    def ring(t,v):
        q=[point(tau*i/10,t,v) for i in range(10)]
        return q[::-1] if west else q

    k.join(ring(1,0),ring(1,.044),'tar')
    k.join(ring(1,.044),ring(.82,.049),'cut')
    k.join(ring(.82,.049),ring(.34,.06),mat)
    k.join(ring(.34,.06),ring(.21,.095),'iron')
    k.panel(ring(.21,.095),'gold')


def fish(k,x,y,z,s,west=False):
    """Salt cod by the gills; light belly facets counter the dark hanging rack."""
    def p(u,v,w):
        return (x-v*s,y+u*s,z+w*s) if west else (x+u*s,y-v*s,z+w*s)
    for a in [.078,-.078]:
        k.sheet([p(0,0,0),p(a,.01,-.156),p(.002,.061,-.211)], 'smoke')
        k.sheet([p(0,0,0),p(a,.01,-.156),p(-.003,-.048,-.211)],'slate')
        k.sheet([p(a,.01,-.156),p(.002,.061,-.211),p(.012,0,-.466)],'linen' if a>0 else 'smoke')
        k.sheet([p(a,.01,-.156),p(-.003,-.048,-.211),p(.012,0,-.466)],'smoke')
    k.sheet([p(.012,0,-.426),p(.1,0,-.562),p(.004,.004,-.531)],'slate')
    k.sheet([p(.012,0,-.426),p(-.087,0,-.555),p(.004,.004,-.531)],'smoke')


def net(k,x,y,z,w,h):
    """Sagging diamond mesh, with a bunched foot and cork floats."""
    def pt(u,v):
        sag=4*u*(1-u)
        return (x+w*((u-.5)*(1-.115*v)+.034*v),
                y-.155*sag*v+.051*sin(3*tau*u)*v,
                z-.134*sag-h*v*(.87+.075*sin(7*u)))
    for q in range(6):
        a,b=q/6,(q+1)/6
        timber(k,pt(a,0),pt(b,0),.027,'cut')
        timber(k,pt(a,1),pt(b,1),.017,'linen')
        k.drum(pt(a,0),.036,.032,.057,5,'reed')
        for j in range(5):
            m,n=j/5,(j+1)/5
            for u,v in [(a,b),(b,a)]:
                left,right=pt(u,m),pt(v,n)
                k.sheet([left,(left[0]+.014,left[1],left[2]),
                         (right[0]+.014,right[1],right[2]),right],'linen')

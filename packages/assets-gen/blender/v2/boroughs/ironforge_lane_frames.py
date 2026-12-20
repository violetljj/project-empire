"""Structure of the smiths' lane. Dimensions are metres; -Y is the street."""
from guild_bench import pin
from siege_fittings import turn


def room(k, x, y, w, d, top, face="plaster", *, floor=.032, sill=.27, cut=.127):
    """A battered stone foot, flush infill, raised knees and a clipped corner post."""
    def ring(z, e=0.):
        a, b = w/2+e, d/2+e
        return [(x+u, y+v, z) for u, v in (
            (-a+cut*.67, -b), (a-cut, -b), (a, -b+cut*1.14), (a, b-.82*cut),
            (a-.93*cut, b), (-a+1.19*cut, b), (-a, b-cut), (-a, -b+.64*cut))]

    if floor < .1:
        k.join(ring(floor,.042), ring(sill,.005), "stone")
    else:
        k.panel(ring(floor)[::-1], "tar")
    k.join(ring(sill), ring(top,.025), face)
    for z, t, mat in ((sill,.06,"sill" if floor < .1 else "tar"), (top-.048,.092,"tar")):
        a, b = ring(z-t/2,.047), ring(z+t/2,.047)
        k.join(a, b, mat)
        k.panel(a[::-1], mat)
        k.panel(b, mat)
    posts = ring(top-.032,.024)
    for i, p in enumerate(ring(sill)):
        k.beam(p, posts[i], .057, .061, "oak")
        if i not in (2,3,6,7):
            continue
        # Longitudinal thrust goes into the corner instead of a painted cross.
        a,b,c = posts[i]
        k.beam((a,b,sill+.061), (a,b+(1 if i in (2,7) else -1)*d*.255,c),
               .05,.061,"oak")


def fold(k, x, y, z, w, d, rise, tile="coal", *, cross=False, peak=.08, shoulder=.61):
    """A broken hip. Gutter → shallow skirt → steep folded plates → capped ridge.

    The wide ironwork is visible above the street. The short ends are pitched
    too, rather than two vertical triangles stuck on a rectangular roof.
    """
    if cross:
        w,d = d,w

    def course(t, u, v, h):
        # Windward and leeward pitches have different runs.
        a,b = w*u*.5,d*v*.5
        c = min(.17*u+.016, a*.38, b*.59)
        pts = []
        for i,(p,q) in enumerate(((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),
                                  (a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))):
            q += t*peak*d
            height = z+h*rise+.018*(1-t)*(1 if i in (0,4) else -.46)
            pts.append((x-q,y+p,height) if cross else (x+p,y+q,height))
        return pts

    lip = course(0,1.,1.,0.)
    knee = course(.39, .946, .61, .249)
    ridge = course(1., shoulder, .065, 1.)
    bottom = [(a,b,c-.059) for a,b,c in lip]
    k.join(bottom, lip, "tar")
    k.panel(bottom[::-1], "oak")
    k.join(lip, knee, tile)
    k.join(knee, ridge, tile)
    k.panel(ridge, "iron")

    def splice(row, i, t):
        return tuple(a+(b-a)*t for a,b in zip(row[i-1],row[i]))

    for i in range(8):
        for a,b in ((lip, knee),(knee,ridge)):
            k.beam(a[i],b[i],.031,.041,"iron")
        k.beam(lip[i-1],lip[i],.028,.046,"iron")
        if i not in (1,3,5,7):
            continue
        for step in ((.24,.5,.76) if i in (1,5) else (.5,)):
            a,b,c = [splice(row,i,step) for row in (lip,knee,ridge)]
            k.beam(a,b,.019,.037,"iron")
            k.beam(b,c,.019,.037,"iron")
            # Copper straps curl over the hem; the rafter ends bear beneath.
            p = tuple(m+.246*(n-m) for m,n in zip(a,b))
            k.beam(a,p,.031,.047,"bronze")
            k.beam((*a[:2],a[2]-.067),(*b[:2],b[2]-.069),.053,.066,"oak")
    a,b = [splice(ridge,i,.5) for i in (7,3)]
    k.beam(a,b,.114,.078,"iron",True)
    for p in (a,b):
        k.box(p,(.126,.057,.092) if cross else (.057,.126,.092),"bronze")


def bay(k, x, y, z, w, h, *, angle=0., depth=.166, trim="cut"):
    """A three-light oriel. Recess the lead between the main bearing posts."""
    start = len(k.verts)
    def loop(a, inset=0.):
        b = w*.5+inset
        return [(-b,.042,a),(-b,-depth*.41,a),(-b*.64,-depth-inset,a),
                (b*.64,-depth-inset,a),(b,-depth*.41,a),(b,.042,a)]

    low,high = loop(z),loop(z+h)
    k.join(low,high,"shade")
    # The centre light is open; warm reflected panes on either side.
    for i in (2,4):
        k.panel([(u,v-.004,l) for u,v,l in (low[i-1],low[i],high[i],high[i-1])],"amber")
    for mat,a,t in (("oak",z-.036,.057),("tar",z+h-.025,.051)):
        k.extrude(loop(a,.026),(0.,0.,t),mat)
    for i in range(1,5):
        k.beam(low[i],high[i],.03,.035,trim)
    for u in (-.123,.123):
        k.box((u*w,-depth-.009,z+h*.5),(.023,.032,h),trim)
    k.box((0.,-depth-.01,z+h*.68),(w*.686,.026,.03),"iron")
    for u in (-1,1):
        pin(k,u*.123*w,-depth-.025,z+h*.68,.017,.009)
        k.beam((u*w*.32,0.,z-.172),(u*w*.32,-depth,z-.028),.044,.05,"oak")
    # Lead flashing follows the angled returns.
    k.extrude([(a,b,c+b*.38) for a,b,c in loop(z+h+depth*.39,.047)],
              (0,0,.036),"slate")
    turn(k,start,x,y,angle)


def lean(k, x, front, back, w, z, high, *, mat="slate", floor=.026):
    """An open lean-to: pegged braces, independent rafters and a turned-down lip."""
    for s in (-1,1):
        u=x+s*(w*.5-.074)
        k.box((u,front+.075,floor+.069),(.119,.134,.147),"stone")
        k.beam((u,front+.075,floor+.122),(u,front+.075,z),.071,.073,"tar")
        k.beam((u,front+.075,z-.247),(u,front+.278,z+.059),.048,.062,"cut")
        k.beam((u,front+.075,z-.167),(x+s*w*.173,front+.075,z-.025),.043,.061,"oak")
        k.beam((u,front+.075,z),(u,back,high),.066,.089,"oak")
    k.box((x,front+.075,z-.032),(w-.047,.077,.073),"oak")
    k.box((x,back-.034,high-.042),(w-.09,.083,.113),"tar")
    def p(u,t):
        return (x+w*u, front+(back-front)*t, z+.01+(high-z)*t*t*.37+(high-z)*t*.63)
    for a,b in ((0.,.42),(.42,1.)):
        k.extrude([p(-.5,a),p(.5,a),p(.5,b),p(-.5,b)],(0,0,.036),mat)
        for u in (-.49,-.16,.16,.49):
            k.beam(p(u,a),p(u,b),.024,.094,"iron")
    k.beam(p(-.5,0.),p(.5,0.),.047,.084,"tar")


def shutters(k,x,y,z,w,h,angle):
    """A pair of ledged oak shutters; one leaf pushed open into the alley."""
    start = len(k.verts)
    k.box((0.,0.,z+h/2),(w,.047,h),"shade")
    for a in (z,z+h):
        k.box((0.,-.018,a),(w+.093,.081,.037),"oak")
    for s in (-1,1):
        k.box((s*w*.49,-.024,z+h/2),(.036,.038,h),"cut")
        begin = len(k.verts)
        for i in range(3):
            k.box((s*w*(i+.5)*.15,0.,z+h/2),
                  (w*.144,.027,h*.939),"cut" if i==1 else "oak")
        for v in (.23,.74):
            k.box((s*w*.225,-.023,z+h*v),(w*.432,.023,.022),"iron")
        turn(k,begin,-s*w*.464,-.05,-.341 if s==1 else .008)
    turn(k,start,x,y,angle)

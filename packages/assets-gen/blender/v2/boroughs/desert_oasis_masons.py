"""Sand-cast walls and real shadowed openings for the residential quarter.

Widths are the *outer* dimensions at the paving. Crowns are narrower, with
short chamfered corners where well-used plaster catches a warm grazing light.
"""
from math import cos, sin, tau


def corners(x, y, w, d, h, bruise):
    a, b = w*.5, d*.5
    c = min(.24*w, .24*d, bruise)
    return [(x+u, y+v, h) for u, v in (
        (-a+c*.91,-b), (a-c*1.23,-b), (a,-b+c), (a,b-c*.79),
        (a-c,b), (-a+c*1.19,b), (-a,b-c*.89), (-a,-b+c*1.34))]


def wall(k, x, y, w, d, top, facing='lime', bottom=.031, parapet=False):
    """A battered earthen wall, with a worn, irregular coping on open terraces."""
    fall = min(.056, (top-bottom)*.066, w*.083, d*.083)
    foot = min(.203, (top-bottom)*.24)

    def at(h, grow, r):
        return corners(x, y, w+grow, d+grow, h, r)

    ring = at(bottom, .021, .065)
    for h, grow, r, mat in (
            (bottom+foot*.36, .015, .08, 'sill'),
            (bottom+foot, -.015, .075, 'stone'),
            (top-.089, -fall, .065, facing),
            (top-.041, .02, .037, 'fossil'),
            (top, .012, .055, 'plaster')):
        nxt = at(h, grow, r)
        k.join(ring, nxt, mat)
        ring = nxt
    if parapet:
        # The lip undulates *above* the level terrace; pots and reed racks
        # can still sit on the roof without floating.
        rise = [.116+.029*sin(i*2.24+x*3.) for i in range(8)]
        for grow, high, mat in ((-.008, True, facing), (-.145, True, 'plaster'),
                                (-.161, False, 'fossil')):
            nxt = at(top, grow, .067)
            if high:
                nxt = [(u,v,h+rise[i]) for i,(u,v,h) in enumerate(nxt)]
            k.join(ring, nxt, mat)
            ring = nxt
    k.panel(ring, 'chalk')


def archivolt(k, x, y, z, radius, rise, thickness, depth, frame):
    """A slightly pointed opening. The soffit reaches the reveal at y + depth."""
    count = 10

    def course(i, w, h, back):
        # Two catenary-like halves meet at a cusp at the keystone.
        a = i*2/count-1
        u = w*a*(1.34-.34*a*a)
        v = h*((1.-a*a)**.58-.223*abs(a)*(1.-a*a))
        return x+u, y+back, z+v

    for i in range(count):
        def edge(extra, inset=0):
            return [course(j, radius+extra, rise+extra*.883, inset) for j in (i,i+1)]
        a, b = edge(0)
        c, d = edge(thickness)
        e, f = edge(0, depth)
        g, h = edge(thickness, depth)
        k.panel([a, b, d, c], frame)
        k.panel([f, e, g, h], 'lime')
        k.panel([b, a, e, f], 'lime')
        k.panel([c, d, h, g], frame)
        if i == 0:
            k.panel([c, g, e, a], 'lime')
        if i == count-1:
            k.panel([b, f, h, d], 'lime')


def wind_scoop(k, x, y, z, w, top, crossbars=False):
    """An open throat split by four angled wind vanes below a worn lime lip."""
    frame = top-.148*w
    neck = max(z+.157*w, frame-w*1.36)
    ring = corners(x, y, w*1.11, w*1.11, z-.035, w*.096)

    def course(size, h, m):
        nonlocal ring
        nxt = corners(x, y, w*size, w*size, h, w*.076)
        k.join(ring, nxt, m)
        ring = nxt

    for args in ((.955, neck-.108*w, 'sand'), (1.111, neck-.046*w, 'lime'),
                 (1.088, neck+.035*w, 'turquoise')):
        course(*args)
    k.panel(ring, 'tar')
    # Two diagonal ties brace the vanes above the throat. Dark baffles sit
    # well behind the tips of the blades to give the recess real depth.
    for sign in (-1,1):
        k.beam((x-w*.37,y-w*.37*sign,neck),(x+w*.37,y+w*.37*sign,neck),w*.051,w*.091,'oak')
        for s in (-1,1):
            u, v = x+sign*.411*w, y+s*.411*w
            low = corners(u, v, w*.188, w*.188, neck, w*.04)
            high = corners(u, v, w*.154, w*.154, frame+.003, w*.032)
            k.join(low, high, 'lime')
    for ax, ay in ((1,0), (0,1), (-1,0), (0,-1)):
        def pt(t, d, h):
            return x+w*(t*ax+d*ay), y+w*(t*ay-d*ax), h
        k.panel([pt(-.38,.39,neck),pt(.38,.39,neck),pt(.38,.39,frame),pt(-.38,.39,frame)], 'shade')
        for u in ((-.126,.126) if w>.41 else (0.,)):
            def blade(h, r):
                return [pt(u+s*.043, d, h) for s,d in ((-1,r),(1,r),(1,.215),(-1,.215))]
            k.join(blade(neck, .502), blade(frame+.005, .481), 'plaster')
        if crossbars:
            k.beam(pt(-.556,.426,frame-.13*w),pt(.556,.426,frame-.13*w),w*.071,w*.066,'oak')
        if w>.7:
            # On the larger public towers the lip is carried on scalloped
            # lintels. Cut the vault all the way back to the shadow plane.
            for u in (-.251,0.,.251):
                def at(i,d,top=False):
                    h = frame-.145*w+.104*w*sin(i*tau/8)
                    return pt(u-.127*cos(i*tau/8),d,frame if top else h)
                for i in range(4):
                    a,b = at(i,.482),at(i+1,.482)
                    k.panel([a,b,at(i+1,.482,True),at(i,.482,True)],'fossil')
                    k.panel([b,a,at(i,.386),at(i+1,.386)],'lime')
    ring = corners(x, y, w, w, frame-.01, w*.058)
    for args in ((1.105, top-.054*w, 'fossil'), (1.044, top, 'plaster'),
                 (.716, top, 'fossil'), (.697, frame-.154*w, 'sand')):
        course(*args)
    k.panel(ring, 'shade')


def hood(k, x, y, z, r, h, *, thin=False):
    """Pointed, ribbed dome. Retain an unbroken silhouette to the bronze tip."""
    n = 16 if not thin else 12
    base, band, surface = 'lime', 'fossil', 'plaster'

    def ring(t, level):
        return [(x+cos(i*tau/n)*r*t, y+sin(i*tau/n)*r*t, z+h*level) for i in range(n)]

    old = ring(.927, -.071)
    for a, b, paint in ((1.,.046, base), (1.017,.108,band), (.969,.17,base),
                         (.948,.342,surface), (.838,.562,surface), (.614,.754,surface),
                         (.313,.895,surface), (.104,1.,surface)):
        new = ring(a,b)
        for j in range(n):
            mat = paint
            if paint == surface and j%4 == 1:
                mat = 'fossil'
            k.panel([old[j-1],old[j],new[j],new[j-1]],mat)
        old = new
    k.panel(old,'fossil')

"""Frontier signals: a light timber stand and a stone arrow tower on a single tile.

The flag is hung in front of the gallery floor, never across its sightline.
All dimensions in tiles, +Z up. Side 0 faces south and side 3 faces west.
"""
from math import cos, pi, sin


def side(i, x, d, z):
    return ((x, -d, z), (d, x, z), (-x, d, z), (-d, -x, z))[i % 4]


def beam(k, i, a, b, w, h, mat):
    k.beam(side(i, *a), side(i, *b), w, h, mat)


def block(k, i, x, d, z, w, t, h, mat):
    k.box(side(i, x, d, z), (t, w, h) if i % 2 else (w, t, h), mat)


def cloth(k, i, z, d, w, h, cut, edge='gold', x=0., crest=None):
    """Cut the hem and the woven border from the same hanging surface."""
    beam(k, i, (x-w*.62, d, z), (x+w*.62, d, z), .029, .031, 'cut')
    for sign in (-1, 1):
        u = x+w*.52*sign
        beam(k, i, (u, d-.116, z+.016), (u, d+.014, z+.016), .023, .023, 'iron')

    def point(u, v):
        end = {'fork': abs(u)*.242, 'shield': .29*(1-abs(u)**1.8),
               'step': .19 if abs(u) <= .5 else 0., 'taper': .34*(1-abs(u)),
               'scallop': .17*abs(sin(1.5*pi*u))}[cut]
        # Back the embroidered area with linen so the insignia follows a
        # plane. The two selvages are loose and curl away from the ironwork.
        fold = max(0., 2*abs(u)-1.) if crest else 1.
        depth = d+.013+v*.012+.018*sin(6.1*u+v*2)*min(1, v*4)*fold
        sag = (.033*(1-u*u)+.012*cos(u*6))*sin(pi*v)
        return side(i, x+.5*w*(u+.07*v*v), depth, z-h*(v*(.76+end)+sag))

    for j in range(8):
        a, b = -1+j/4, -1+(j+1)/4
        for p, q, mat in [(0, .34, 'team'), (.34, .71, 'team'), (.71, .79, edge),
                          (.79, .932, 'team'), (.932, 1., edge)]:
            k.sheet([point(a, p), point(a, q), point(b, q), point(b, p)], mat)
    if crest:
        from bastion_standards import badge
        r = min(w*.217, h*.19)

        def stitch(points):
            k.panel([side(i, x+u*r, d+.024-.012*v*r/h, z-h*.326+v*r)
                     for u, v in points], 'linen')
        badge(crest, stitch)


def pennon(k, x, y, z, w=.32, h=.18):
    """Folded fork-tail pointing obliquely to leave air around the finial."""
    k.drum((x, y, z-.155), .018, .012, h+.217, 7, 'cut')
    k.drum((x, y, z+h+.046), .029, .006, .064, 7, 'gold')

    def at(t, s):
        length = t*(1.-.412*(1.-abs(s))*t)
        return (x+length*w, y-length*w*.54+.034*sin(7*length),
                z+h*(.5+.5*s-.26*length+.144*sin(length*6)))

    for j in range(5):
        a, b = j/5, (j+1)/5
        for p, q in [(-1, 0), (0, 1)]:
            tone = 'gold' if not j else 'team'
            # Fix the diagonal on both faces of this twisted strip.
            k.sheet([at(a, p), at(b, p), at(b, q)], tone)
            k.sheet([at(a, p), at(b, q), at(a, q)], tone)


def octant(r, cut, z):
    return [side(i, s*r*(1-cut), r, z) for i in range(4) for s in (-1, 1)]


def course(k, r, end, z, height, mat, cut):
    lo, hi = octant(r, cut, z), octant(end, cut, z+height)
    k.panel(lo[::-1], mat)
    k.join(lo, hi, mat)
    k.panel(hi, mat)


def archway(k, d, stone):
    # Faceted stone reveal; the two leaves are set behind the keystone.
    k.door(0., -d-.012, .061, .218, .397)
    k.arch((0., -d-.031, .446), .115, .041, .065, stone, n=7, rise=.116)
    k.panel([(0., -d-.014, .445)]+[
        (.117*cos(a*pi/8), -d-.014, .445+.12*sin(a*pi/8)) for a in range(9)], 'oak')
    for s in (-1, 1):
        k.box((s*.136, -d-.034, .243), (.057, .089, .412), stone)
        for z in (.121, .428):
            k.box((s*.136, -d-.034, z), (.074, .102, .057), 'sill')
    k.box((0., -d-.048, .541), (.059, .083, .082), 'quarry')
    k.box((0., -d-.063, .067), (.34, .125, .043), 'sill')


def shaft(k, r, cut, top, stone, frame, belt, style):
    """Splayed openings: inset plane, sill, lintel and two bevelled jambs.
    The stone between adjacent slits turns the corner; no decals on a box.
    """
    course(k, r+.071, r+.066, .026, .153, 'stone', cut)
    course(k, r+.067, r+.008, .179, .213, stone, cut)
    course(k, r+.022, r+.02, .392, .069, frame, cut)
    course(k, r, r, .461, .242, stone, cut)
    course(k, r+.024, r+.016, .703, .051, belt, cut)
    from watch_masonry import entrance
    entrance(k, style, r, cut, top, frame)
    for i in range(4):
        a, b = r*(1-cut), r
        for s in (-1, 1):
            # Vertical quoin course, alternate short and long headers.
            if cut < .27:
                for j in range(6):
                    z = .755+(top-.755)*(j+.5)/6
                    w = .057+.034*((j+i+s) % 2)
                    block(k, i, s*(a-w*.43), b+.003, z, w, .026, (top-.765)/6,
                          frame if j % 2 else 'quarry')
        for j, (bottom, high) in enumerate(((.754, 1.21), (1.21, top))):
            mid = (bottom+high)*.5
            x = (-1 if (j+i) % 2 else 1)*a*.19
            y, h = .053, .112
            def p(u, z, dr=0.):
                return side(i, u, b+dr, z)

            outer = [p(x-y, mid-h), p(x+y, mid-h), p(x+y, mid+h), p(x-y, mid+h)]
            inner = [p(x+u*.029, mid+v*.094, -.042) for u, v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            wall = [p(-a, bottom), p(a, bottom), p(a, high), p(-a, high)]
            for n in range(4):
                k.panel([wall[n-1], wall[n], outer[n], outer[n-1]], stone)
                k.panel([outer[n-1], outer[n], inner[n], inner[n-1]], frame if n == 1 else 'sill')
            k.panel(inner, 'shade')
            k.panel([p(a, bottom), side(i+1, -a, b, bottom),
                     side(i+1, -a, b, high), p(a, high)], stone)
            block(k, i, x, b+.01, mid+.13, .161, .045, .039, frame)
            block(k, i, x, b+.013, mid-.119, .132, .065, .034, 'sill')
    course(k, r+.014, r+.014, 1.187, .046, belt, cut)
    course(k, r+.011, r+.054, top, .083, frame, cut)
    course(k, r+.054, r+.092, top+.083, .05, belt, cut)


def gallery(k, z, wood, trim, r=.396, posts=.298):
    """Recessed parapet and overhanging fighting floor; four real sightlines."""
    k.box((0, 0, z-.038), (2*r, 2*r, .081), wood)
    k.box((0, 0, z+.123), (2*r-.034, 2*r-.034, .236), wood)
    for i in range(4):
        block(k, i, posts, posts, z+.344, .078, .078, .656, wood)
        block(k, i, posts, posts, z+.574, .111, .11, .049, trim)
        for s in (-1,1):
            x = .192*s
            beam(k, i, (x, .236, z-.342), (x, r+.021, z-.066), .065, .07, 'tar')
            block(k, i, x, r-.06, z-.071, .083, .207, .093, trim)
            beam(k, i, (s*posts, posts, z+.427), (s*.133, posts, z+.618), .047, .043, trim)
        for n in (-2,-1,0,1,2):
            block(k, i, n*r*.367, r-.008, z+.134, .047, .038, .207, trim if n%2 else wood)
        for h in (.02, .235, .613):
            # The end beams sit proud of the side rails at the lap joints.
            block(k, i, 0, r-.011 if h < .6 else posts, z+h,
                  2*r+.041, .067, .053 if i % 2 else .063, trim)


def corbel(k, i, x, d, z, mat):
    block(k, i, x, d-.05, z-.112, .072, .106, .146, mat)
    block(k, i, x, d-.015, z-.041, .095, .14, .071, mat)


def watch_tower(k, style):
    from watch_crowns import crown
    # Main material, dressed courses, coping, half-width, corner bevel, spring.
    if style in ('meso_sun', 'ironforge_guild'):
        from watch_crowns import terrace, foundry
        return (terrace if style == 'meso_sun' else foundry)(k)
    stone, frame, belt, r, cut, top = {
        'west_europe': ('stone', 'quarry', 'chalk', .295, .338, 1.733),
        'steppe_nomad': ('stone', 'sill', 'tar', .282, .565, 1.59),
        'east_asia': ('stone', 'quarry', 'oxblood', .311, .158, 1.628),
        'desert_oasis': ('sand', 'lime', 'fossil', .317, .128, 1.787),
        'nordic_viking': ('stone', 'sill', 'tar', .287, .204, 1.625),
        'byzantine_med': ('snow', 'chalk', 'brick', .298, .555, 1.702),
    }[style]
    shaft(k, r, cut, top, stone, frame, belt, style)
    crown(k, style, top+.165)


def build(k, style, role):
    if role == 'outpost':
        from watch_scout import outpost
        outpost(k, style)
    else:
        watch_tower(k, style)

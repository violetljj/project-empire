"""Sun court craft: the bearing faces, recesses and eroded edges of stone.

Keep the large shadow planes. Irregularities belong to a tread, a change
in course, the corner of a cap or the interface between rock and plaster.
"""
from math import cos, sin, tau

from meso_sun_stone import taper


def _ring(x, y, z, w, d, trim):
    a, b = w*.5, d*.5
    p = min(trim, a*.54, b*.54)
    ends = [(-a+p, -b), (a-.86*p, -b), (a, -b+.7*p), (a, b-1.1*p),
            (a-.96*p, b), (-a+1.2*p, b), (-a, b-.87*p), (-a, -b+1.18*p)]
    return [(x+i, y+j, z) for i, j in ends]


def cornice(k, x, y, z, w, d, h, cap='chalk', bed='stone', waist='sill'):
    """The wide cap projects over a dark throat, then breaks back at the sky."""
    a = min(.073, .17*w, .17*d, h*.39)
    b = .066*min(w, d)
    ring = _ring(x, y, z, w-2*a, d-2*a, b)
    k.panel(ring[::-1], bed)
    for t, shoulder, m in [(.25, a*1.18, waist), (.58, 0., bed),
                            (.87, 0., cap), (1., a*.43, cap)]:
        rim = _ring(x, y, z+t*h, w-2*shoulder, d-2*shoulder, b)
        k.join(ring, rim, m)
        ring = rim
    k.panel(ring, cap)


def talud(k, x, y, z, w, d, h, setback, bands=2, pitch=.41):
    """Running-bond skirts of volcanic tuff, as a skin over a continuous core.

    Return joints to the batter, not through the entire wall. Footing
    stones differ in depth and are a little heavier than the upper bed.
    """
    taper(k, x, y, z, w, d, h, 'sill', setback, .09)
    for j in range(bands):
        low = j/bands
        high = (j+1)/bands
        wear = .015+min(.027, h*.05)
        for face, (a, b) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
            half = (d if a else w)*.5
            width = (w if a else d)*.5
            n = max(2, int((width-setback*.5)*2/pitch)+j%2)

            def point(u, t, lip):
                r = half - t*setback + lip
                s = u*(width-t*setback-.071)
                return (x+s*a+r*b, y+s*b-r*a, z+h*t)

            def end(i):
                return i*2/n-1+(0 if i in (0,n) else .31*sin(i*17+j*11+face)/n)

            for i in range(n):
                a0, a1 = end(i)+.007, end(i+1)-.007
                u = i*69+face*7+j*41
                lift = wear*(.51+.25*cos(u))
                seam = min(.07/bands, .005/h)
                t0, t1 = low+seam, high-seam
                corner = (a1-a0)*(.064+.035*cos(u))
                cut = (t1-t0)*(.13+.079*sin(u))
                rim = [(a0, t0+cut), (a0+corner, t0), (a1, t0),
                       (a1, t1-cut), (a1-corner*1.71, t1), (a0, t1)]
                mat = ('stone', 'sill', 'stone', 'quarry', 'stone', 'sill', 'stone')[u % 7]
                front = [point(p, t, lift) for p, t in rim]
                back = [point(p, t, -.005) for p, t in rim]
                k.join(back, front, 'sill')
                k.panel(front, mat)


def staircase(k, x, y, z, w, run, rise, count, rail=.11):
    """A stone flight with rubbed nosings and a pair of sloping strings."""
    going = run/count
    step = rise/count
    for i in range(count):
        dy = y+i*going
        front = dy+.003*cos(i*3)
        # The final worn lip meets an overlapping landing without a flush
        # coplanar patch that would flicker when the camera scrolls.
        top = z+step*(i+1) + (.002 if i==count-1 else 0.)
        nick = min(.023, going*.14, step*.22)
        lip = min(.057, step*.34)
        side = x-w*.5
        # The tread and the bevel are one shell; the riser is recessed.
        rear = dy+going + (nick+.005 if i<count-1 else 0.)
        profile = [(front+nick, z), (rear, z), (rear, top),
                   (front+nick, top), (front, top-.56*lip),
                   (front, top-lip), (front+nick, top-lip)]
        chin = [(side, v, h) for v,h in profile]
        edge = [(side+w, v, h) for v,h in profile]
        if not rail:
            k.panel(chin[::-1], 'stone')
            k.panel(edge, 'stone')
        tones = ('stone', 'quarry', 'chalk', 'stone', 'lime', 'chalk')
        for j,m in enumerate(('stone','sill',tones[i%6],'chalk','quarry','sill','stone')):
            # Reverse riser and underside are enclosed by the next tread.
            if j == 0 or (j == 1 and i < count-1):
                continue
            b = (j+1)%7
            k.panel([chin[j], chin[b], edge[b], edge[j]], m)
    if not rail:
        return
    for sign in (-1, 1):
        u = x+sign*(w+rail)*.5
        p = u-.5*rail
        # The web reaches above the high corner of each nosing. On steep
        # flights a fixed-height web would leave little triangular holes.
        web = max(.057, step+.004)
        k.extrude([(p, y, z), (p, y+run, z), (p, y+run, z+rise+web),
                   (p, y, z+web)], (rail, 0, 0), 'stone')
        pieces = max(1, (count+1)//3) if step>.071 else 1
        for j in range(pieces):
            a,b = j/pieces, (j+1)/pieces
            mat = 'quarry' if j%3 != 1 else 'chalk'
            k.beam((u, y+run*a+.005, z+web+.014+rise*a),
                   (u, y+run*b-.005, z+web+.014+rise*b),
                   rail+.014+.003*sin(13*j), .058, mat, bevel=True)
        taper(k, u, y+.061, z, rail+.041, .142, .136, 'sill', .018, .017)
        k.box((u, y+.061, z+.148), (rail+.043, .127, .033), 'chalk')


def medallion(k, x, y, z, r, gem='gold'):
    """Four short stepped rays around a hollowed bronze sun. Front faces -Y."""
    def circle(radius, depth):
        return [(x+radius*r*cos(tau*j/16), y-r*depth, z+radius*r*sin(tau*j/16))
                for j in range(16)]

    ring = circle(1., -.06)
    for size, depth, mat in [(.97, .13, 'sill'), (.86, .23, 'gold'),
                             (.7, .22, 'honey'), (.64, .11, 'clay'),
                             (.51, .16, 'oxblood'), (.36, .31, gem)]:
        loop = circle(size, depth)
        k.join(ring, loop, mat)
        ring = loop
    k.panel(ring, gem)
    for a,b in [(1,0),(0,1),(-1,0),(0,-1)]:
        outline = [(1.36,-.165), (1.36,.165), (1.18,.165), (1.18,.247),
                   (.90,.247), (.90,-.247), (1.18,-.247), (1.18,-.165)]
        k.extrude([(x+r*(a*i-b*j),y+.006,z+r*(b*i+a*j)) for i,j in outline],
                  (0., -.13*r-.006, 0.), 'gold')


def braziers(k, x, y, z, radius):
    """Scalloped earthen brazier: flared rim, inner lip and ash bowl."""
    def loop(r, h):
        return [(x+r*radius*cos(i*tau/10), y+r*radius*sin(i*tau/10), z+h*radius)
                for i in range(10)]
    rim = loop(.61, 0.)
    for a,h,m in [(.49,.43,'sill'), (.71,.51,'gold'), (1.,.92,'brick'),
                  (1.,1.04,'cut'),(.82,1.04,'gold'),(.68,.74,'shade')]:
        nxt = loop(a,h)
        k.join(rim,nxt,m)
        rim = nxt
    k.panel(rim, 'iron')
    for i in range(4):
        a = i*2.4
        k.drum((x+radius*.36*cos(a),y+radius*.36*sin(a),z+radius*.74),
               radius*.295, radius*.18, radius*(.17+.038*i), 5, 'clay' if i == 2 else 'tar')

"""Cut limestone, reed bundles and garden crafts of the solar terraces."""
from math import cos, sin, tau


def taper(k, x, y, z, w, d, h, stone='lime', inset=.035, cut=.028):
    """Battered masonry. Clip the corners without softening the broad sunlit faces."""
    def ring(a, b, t):
        c = min(cut, .6*a, .6*b)
        pts = [(-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
               (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c)]
        return [(x+i, y+j, t) for i, j in pts]

    low, high = ring(w/2, d/2, z), ring(w/2-inset, d/2-inset, z+h)
    k.panel(low[::-1], stone)
    k.join(low, high, stone)
    k.panel(high, stone)


def coping(k, x, y, z, w, d, h, count, stone='fossil'):
    """An irregular run of capstones. Slight steps catch the light along the edge."""
    pitch = w/count
    for i in range(count):
        a = x-w/2+pitch*(i+.5)
        m = (stone, 'chalk', stone, 'lime', stone)[i % 5]
        k.box((a, y+.004*sin(9*i), z+h*.48), (pitch-.006, d, h*(1+.06*sin(i*2))), m)


def stairs(k, x, y, z, w, run, rise, steps, rail=.11):
    """Rise away from the street. Solid rake blocks let the balustrade meet the paving."""
    for i in range(steps):
        a, h = (i+.5)*run/steps, (i+1)*rise/steps
        k.box((x, y+a, z+h/2), (w, run/steps-.003, h),
              ('chalk', 'lime', 'fossil', 'chalk')[i % 4])
    if not rail:
        return
    for u in [-1, 1]:
        xc = x+u*(w+rail)*.5
        p = xc-rail*.5
        k.extrude([(p, y, z), (p, y+run, z), (p, y+run, z+rise+.055),
                   (p, y, z+.055)], (rail, 0, 0), 'lime')
        k.beam((xc, y+.012, z+.066), (xc, y+run-.012, z+rise+.066),
               rail+.012, .048, 'fossil')
        k.box((xc, y+.047, z+.07), (rail+.034, .12, .14), 'chalk')


def pier(k, x, y, z, height, w=.18, inlay='jade'):
    """Splayed plinth, shadow undercut and beam-bearing capital, no classical mouldings."""
    k.box((x, y, z+height*.075), (w*1.35, w*1.35, height*.15), 'chalk')
    taper(k, x, y, z+height*.15, w*1.09, w*1.09, height*.63, 'lime', w*.08, w*.13)
    k.box((x, y, z+height*.818), (w, w, height*.08), inlay)
    taper(k, x, y, z+height*.856, w*1.11, w*1.11, height*.144, 'fossil', -w*.21, .018)


def banner(k, x, y, z, w=.24, h=.38, mat='team'):
    """A short hanging textile, including a bar and a split woven fringe."""
    k.box((x, y, z), (w+.076, .043, .043), 'cut')
    for i in range(4):
        def p(j, t):
            return (x+w*(j/4-.5), y-.013-.034*t-.023*(j % 2),
                    z-t*h*(.89+.07*(j % 2)+.025*sin(j)))
        for a, b, m in [(0., .74, mat), (.74, .81, 'honey'), (.81, 1., mat)]:
            k.sheet([p(i, a), p(i, b), p(i+1, b), p(i+1, a)], m)


def agave(k, x, y, z, r=.18):
    """Bent lance leaves, their ridges light and dark from opposite sides."""
    for i in range(9):
        a = i*2.4
        u, v = r*cos(a), r*sin(a)
        f, h = 1-.06*i, .43+.124*i
        base = x, y, z
        mid = x+u*.47*f, y+v*.47*f, z+.7*r*h
        tip = x+u*f, y+v*f, z+r*h
        for s in (-1, 1):
            edge = (mid[0]+s*v*.14, mid[1]-s*u*.14, mid[2]-.16*r)
            m = ('leaf', 'sage', 'turf', 'leaf')[(i+s+1) % 4]
            k.sheet([base, mid, edge], m)
            k.sheet([mid, tip, edge], m)


def basket(k, x, y, z, r=.16, crop='straw'):
    """A wide cane bowl of upright ears, squash, or limes."""
    k.drum((x, y, z), r*.62, r, r*.56, 8, 'cut')
    k.drum((x, y, z+.54*r), r*1.04, r*1.04, r*.105, 8, 'reed')
    k.drum((x, y, z+.645*r), r*.92, r*.8, r*.05, 8, 'loam')
    for i in range(7):
        a = i*tau/6
        u, v = cos(a), sin(a)
        f = .6 if i < 6 else 0.
        b = x+f*r*u, y+f*r*v, z+r*(.74 if i < 6 else .96)
        ear = crop == 'straw'
        h, w = ((1.12+.34*sin(i*7), .205) if ear else (.42+.07*cos(5*i), .31))
        m = crop if i % 3 else ('spice' if ear else 'sage')
        ring = [(b[0]+r*w*cos(j*tau/5), b[1]+r*w*sin(j*tau/5), b[2]+.08*r) for j in range(5)]
        tip = b[0]+.34*f*r*u, b[1]+.34*f*r*v, b[2]+h*r
        for j in range(5):
            k.panel((ring[j-1], ring[j], tip), m)
            k.panel((ring[j], ring[j-1], (b[0], b[1], b[2]-.28*r)), m)


def palapa(k, x, y, z, w, d, rise, ridge=.35):
    """Several overlapping hipped mats. Alternating tongues in the reed overhang."""
    def corners(t, lip=0.):
        a = (w*(1-t)+ridge*t)/2+lip
        b = (d*(1-t)+.064*t)/2+lip
        return [(x+i*a, y+j*b, z+t*rise) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]

    def blend(a, b, t, dz):
        return tuple(u+(v-u)*t for u, v in zip(a[:2], b[:2])) + (a[2]+dz,)

    for row in range(3):
        t = row/3
        low, high = corners(t, .044 if row else 0), corners(t+1/3)
        bottom = [(u, v, a-.038) for u, v, a in low]
        k.panel(bottom[::-1], 'oak')
        k.join(bottom, low, 'cut')
        k.join(low, high, 'reed')
        # Set each little roll above the roof; stagger the joins between courses.
        for i in range(4):
            a, b, c, e = low[i-1], low[i], high[i-1], high[i]
            n = max(3, int((d if i % 2 == 0 else w)*7)+1-2*row)
            for j in range(n):
                r, s = j/n, (j+.976)/n
                bend = .012*sin(j*5+i+row)
                m = 'straw' if (j+i+row) % 7 == 1 else 'reed'
                mid = blend(a, b, (r+s)*.5, .031+bend)
                left, right = blend(a, b, r, .002), blend(a, b, s, .003)
                l, u = blend(c, e, r, .003), blend(c, e, s, .003)
                k.panel([left, mid, u, l], m)
                k.panel([mid, right, u], m)
                k.panel([left, right, mid], 'cut')
    k.box((x, y, z+rise), (ridge+.084, .088, .095), 'reed')
    for i in range(4):
        k.beam(corners(0)[i], corners(1)[i], .034, .034, 'oak')
    for u in [-1, 1]:
        k.box((x+u*ridge*.32, y, z+rise), (.029, .103, .104), 'oak')

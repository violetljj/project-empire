"""Plantings and grain merchants at St. Erle's. No extra draw or cutout.

Everything is opaque and registered in the same atlas as the cloth. At
normal distance what matters is a broken line of growth under the eaves,
a dark hollow in the bell and the fan of straw beyond the lower awning.
"""
from math import cos, sin, tau


def ear(k, root, tip, width, mat):
    """One creased blade; both slopes meet at the centre vein."""
    x, y, z = root
    u, v, h = (b-a for a, b in zip(root, tip))
    length = (u*u+v*v)**.5
    a, b = -v*width/length, u*width/length
    mid = (x+.51*u, y+.51*v, z+.51*h+width*.46)
    for side, fall in ((-1, .46), (1, .35)):
        blade = (x+fall*u+a*side, y+fall*v+b*side, z+fall*h)
        k.sheet([root, blade, tip, mid], mat)


def drain(k):
    # The stems turn over the coping rather than starting in mid-air.
    # Separate the wet end into two trailers with differently lit tips.
    for run, (u, count, drop) in enumerate(((-.865, 9, .092), (-.688, 6, .085))):
        prev = (-1.313, u, 1.588)
        for i in range(count):
            theta = run*3.57+i*1.26
            z = 1.593-i*drop
            y = u+.014*i+.048*sin(theta)
            x = -1.398-.018*cos(theta+.34)
            k.beam(prev, (x, y, z), .019, .016, 'leaf')
            prev = x, y, z
            for side in (-1, 1):
                a = theta+side*2.26
                r = .142-.0063*i
                tip = (x-.032-.028*sin(a), y+side*r*(.63+.36*cos(a)),
                       z-r*(.92+.39*sin(a)))
                ear(k, prev, tip, r*.284, 'sage' if (i+side+run)%4 == 0 else 'leaf')


def tuft(k, x, y, z, size, count, bloom=None):
    for i in range(count):
        a = i*2.4 + 19.3*x
        length = size*(.816+.231*sin(2.46*i))
        tip = (x+length*cos(a), y+length*sin(a), z+size*(.47+.43*sin(5*a)))
        ear(k, (x, y, z), tip, length*.236, ('leaf', 'turf', 'sage')[i%3])
    if bloom:
        for i in range(3):
            a = 2.4*i+x
            u = x+cos(a)*.446*size
            v = y+sin(a)*.446*size
            h = z+size*(.63+.15*sin(6*a))
            k.drum((u, v, h-.038), .009, .017, .026, 4, 'leaf')
            k.dome((u, v, h-.016), .022, .019, 5, bloom, rings=2)


def belfry(k, x, y):
    # One continuous spun shell. The rim turns inwards under the sound bow.
    rings = ((.034, 1.831), (.149, 1.793), (.161, 1.759), (.203, 1.754),
             (.203, 1.779), (.147, 1.827), (.119, 1.902), (.103, 1.986),
             (.087, 2.024), (.042, 2.049))
    previous = None
    for (r, z), mat in zip(rings, (None, 'tar', 'tar', 'iron', 'gold', 'gold',
                                   'gold', 'gold', 'gold', 'gold'), strict=True):
        edge = [(x+r*cos(i*tau/14), y+r*sin(i*tau/14), z) for i in range(14)]
        if previous:
            k.join(previous, edge, mat)
        previous = edge
    k.drum((x, y, 2.038), .046, .026, .338, 7, 'iron')
    k.box((x, y, 2.12), (.318, .081, .08), 'oak')
    k.drum((x, y, 1.693), .029, .019, .147, 6, 'iron')


def silk(k, x, y, z, w, h, side=False):
    """Gold selvedge below a turned hem, split tails just off the masonry."""
    def pleat(t, f):
        along = (t-.5)*w
        billow = .016+.026*f+.021*sin(t*8.)*f
        height = z-h*f+.051*(1-abs(2*t-1))*f
        if side:
            return (x+billow, y+along, height)
        return (x+along, y-billow, height)

    for i in range(6):
        a, b = i/6, (i+1)/6
        for top, bottom, cloth in ((0, .091, 'gold'), (.091, .90, 'team'),
                                   (.90, 1., 'gold')):
            k.sheet([pleat(a, top), pleat(a, bottom), pleat(b, bottom), pleat(b, top)], cloth)


def measure(k, x, y, height, salt):
    # Boards, iron hoop and the lip share rings. The grain is contained
    # by the lip rather than a golden hemisphere on a closed cylinder.
    depth = .02
    levels = ((.102, 0.), (.119, .032), (.121, .051), (.129, .149),
              (.133, .166), (.128, .197), (.111, .198), (.107, .165))
    woods = ('oak', 'iron', 'cut', 'iron', 'oak', 'cut', 'tar')
    def loop(r, h):
        return [(x+r*cos(i*tau/10+salt), y+r*sin(i*tau/10+salt),
                 height+h+sin(i*2.39+salt)*h*depth) for i in range(10)]
    rings = [loop(*s) for s in levels]
    for a, b, mat in zip(rings[:-1], rings[1:], woods, strict=True):
        k.join(a, b, mat)
    k.panel(rings[0][::-1], 'oak')
    k.panel(rings[-1], 'shade')


def sheaf(k, x, y, z, spin):
    # Stems converge at a cut binding, then separate into uneven ripe ears.
    k.drum((x, y, z), .081, .041, .114, 8, 'straw')
    for i in range(8):
        a = i*2.4+spin
        reach = .129-.013*i
        end = (x+reach*cos(a), y+reach*sin(a), z+.202+.045*sin(a*2)+i*.007)
        k.beam((x+.009*cos(a), y+.009*sin(a), z+.079), end, .012, .011, 'straw')
        u, v, h = end
        ear(k, (u-.049*cos(a), v-.049*sin(a), h-.047),
            (u+.027*cos(a), v+.027*sin(a), h+.033), .017,
            'straw' if i%2 == 0 else 'honey')
    k.drum((x, y, z+.074), .054, .047, .027, 8, 'madder')


def market_day(k):
    for i, x in enumerate((-.858, -.544, .781, .482)):
        y = -1.208+.036*sin(i*2.19)
        measure(k, x, y, .043, i*.43)
        if x > 0.:
            sheaf(k, x, y, .205, i*1.67)
        else:
            # One measure of pale grain and one of dark seed, with a scoop.
            hue = 'straw' if not i else 'honey'
            k.dome((x, y, .206), .113, .062+.013*i, 10, hue, rings=2)
            k.beam((x, y, .238), (x-.062, y+.057, .365), .024, .02, 'cut')
            for j in range(6):
                a = j*2.48
                k.dome((x+.061*cos(a), y+.074*sin(a), .248),
                       .02, .019, 4, hue if j%3 else 'cut', rings=1)

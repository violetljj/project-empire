"""A ring of red brick bows and an earth fort with a shaded wind chamber."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, port, rake, roundel


def _arcade(k, x, y, z):
    """A real arcade backed by a recessed drum. Each springing shares a column."""
    n, r = 12, .728
    span = r*sin(pi/n)
    spring = z+.336
    for i in range(n):
        u = (i-.5)*tau/n
        cx, cy = x+r*sin(u), y-r*cos(u)
        k.drum((cx, cy, z), .093, .078, .065, 8, 'quarry')
        k.drum((cx, cy, z+.064), .062, .054, .234, 8, 'plaster')
        k.drum((cx, cy, z+.296), .057, .088, .041, 8, 'chalk')
        a, b = cos(i*tau/n), sin(i*tau/n)

        def arch(j, outside):
            t = pi*j/6
            radius = span-(.008 if outside else .064)
            rise = .214 if outside else .145
            depth = r*cos(pi/n)-.046
            return (x+radius*cos(t)*a+depth*b, y+radius*cos(t)*b-depth*a,
                    spring+rise*sin(t))
        for j in range(6):
            pts = [arch(j, False), arch(j, True), arch(j+1, True), arch(j+1, False)]
            over = .148 if j in (2, 3) else .129
            k.extrude(pts, (b*over, -a*over, 0.), 'brick' if j not in (0, 5) else 'chalk')


def _helmet(k, x, y):
    # A shallow shelter for the upper stair, with solid stone merlons all
    # around. Avoid the tall drum and half-domes of the sacred buildings.
    shape = roundel(x, y, 24)
    courses(k, shape, [(2.81, .514, None), (2.877, .514, 'sill'),
                        (2.925, .549, 'chalk')], top=True)
    loopholes(k, roundel(x, y, 12), .493, 2.924, 3.256,
              (1, 0)*6, .122, .203, 'plaster', 'brick')
    courses(k, shape, [(3.256, .487, None), (3.295, .585, 'brick'),
                        (3.363, .591, 'terra'), (3.61, .276, 'terra'),
                        (3.694, .071, 'terra')], top=True)
    for j in range(12):
        a, b = cos(j*tau/12), sin(j*tau/12)
        k.beam((x+.071*a, y+.071*b, 3.699), (x+.278*a, y+.278*b, 3.615),
               .029, .028, 'clay')
        k.beam((x+.278*a, y+.278*b, 3.615), (x+.59*a, y+.59*b, 3.37),
               .029, .028, 'clay')
    k.drum((x, y, 3.69), .086, .011, .168, 8, 'gold')


def straits(k):
    """Byzantine: staggered red ceramic courses define a heavy round fort."""
    x, y = .021, .042
    body = roundel(x, y, 16)
    courses(k, body, [
        (.02, .925, None), (.144, .925, 'sill'), (.209, .899, 'quarry'),
        (.483, .798, 'stone'), (.524, .806, 'chalk'), (.582, .797, 'brick'),
        (.617, .726, 'chalk')])
    loopholes(k, body, .726, .617, 1.209,
              [int(i % 2 == 0 and i != 0) for i in range(16)], .133, .307, 'snow')
    courses(k, body, [(1.209, .726, None), (1.246, .757, 'brick'), (1.317, .757, 'chalk'),
                      (1.352, .726, 'brick')])
    loopholes(k, body, .726, 1.352, 2.056, (0, 1)*8, .13, .393, 'snow')
    courses(k, body, [(2.056, .726, None), (2.089, .799, 'brick'), (2.152, .828, 'quarry'),
                      (2.194, .828, 'chalk'), (2.211, .545, 'sill'), (2.714, .545, 'shade'),
                      (2.714, .796, 'brick'), (2.779, .838, 'brick'), (2.841, .857, 'chalk'),
                      (2.935, .841, 'snow'), (2.935, .722, 'quarry'), (2.826, .722, 'sill')], top=True)
    _arcade(k, x, y, 2.192)
    for i in range(12):
        a, b = cos(i*tau/12), sin(i*tau/12)

        def segment(half, inner, outer, z):
            return [(x+s*a+w*b, y+s*b-w*a, z) for s, w in (
                (-half, outer), (half, outer), (half*.88, inner), (-half*.88, inner))]
        k.extrude(segment(.123, .686, .84, 2.923), (0, 0, .243), 'snow')
        k.extrude(segment(.141, .673, .862, 3.165), (0, 0, .052), 'chalk')
    _helmet(k, x, y)
    # The gate projects as a blind barrel vault through the round curtain.
    front = -.81
    k.box((x, -.625, .563), (.851, .366, .749), 'stone')
    k.box((x, -.648, .935), (.925, .38, .069), 'brick')
    for i in range(8):
        def point(j, radius):
            return (x+radius*cos(pi*j/8), -.499, .96+.81*radius*sin(pi*j/8))
        p = [point(i, .373), point(i, .456), point(i+1, .456), point(i+1, .373)]
        k.extrude(p, (0., -.349, 0.), 'brick' if i % 2 else 'terra')
    k.panel([(x+.391*cos(i*pi/8), front, .96+.31*sin(i*pi/8)) for i in range(9)], 'chalk')
    port(k, x, front-.003, .209, .544, .513, .272, 'chalk', 'brick')
    rake(k, x, -.975, .62, .178, .165, 3)
    standard(k, 'byzantine_med', (x, -.848, 2.157), .54, .88)
    standard(k, 'byzantine_med', (-.898, y, 2.157), .523, .889, (0., -1.))


def _horns(k, x, y, z, r, rise):
    """Sun-baked merlons: raked shoulders, clipped tips; no applied gold cap."""
    # Even the narrowest crown needs a positive straight run between bevels.
    small = oblong(x, y, r, r, min(.028, (r-.064)*.51))
    courses(k, small, [(z, .0, None), (z+rise*.53, -.013, 'sand'),
                       (z+rise*.73, -.033, 'lime'), (z+rise, -.064, 'plaster')], top=True)


def _wind_tower(k):
    """A split cooling chamber guards the top of the external stair."""
    x, y = .535, -.185
    tall = oblong(x, y, .265, .313, .037)
    courses(k, tall, [
        (.026, .144, None), (.149, .144, 'sill'), (.237, .122, 'stone'),
        (1.13, .056, 'sand'), (1.225, .056, 'plaster'), (1.291, .0, 'fossil')])
    for z in (1.291, 2.19):
        loopholes(k, tall, .0, z, z+.828, (1, 0, 1, 0, 1, 0, 0, 0),
                  .109, .402, 'sand', 'fossil')
        courses(k, tall, [(z+.828, .0, None), (z+.852, .023, 'clay'),
                          (z+.876, .023, 'chalk'), (z+.899, .0, 'lime')])
    courses(k, tall, [(3.089, .0, None), (3.263, .077, 'lime'), (3.306, .077, 'turquoise'),
                      (3.365, .071, 'plaster')], top=True)
    k.box((x, y, 3.576), (.349, .415, .464), 'shade')
    for a in (-1, 1):
        for b in (-1, 1):
            k.box((x+a*.235, y+b*.292, 3.593), (.113, .109, .468), 'chalk')
        for b in (-1, 0, 1):
            k.box((x+a*.232, y+b*.132, 3.586), (.131, .035, .452), 'lime')
        k.box((x, y+a*.28, 3.59), (.052, .114, .461), 'lime')
    courses(k, tall, [(3.8, .0, None), (3.841, .063, 'cut'), (3.916, .063, 'plaster'),
                      (3.941, .018, 'lime')], bottom=True, top=True)
    for a in (-1, 1):
        for b in (-1, 1):
            _horns(k, x+a*.21, y+b*.272, 3.938, .091, .207)


def _mashrabiya(k):
    """Cedar observation balcony. Open gaps between spindles, no alpha cards."""
    for j in range(-2, 3):
        y = .153+j*.181
        k.beam((-.691, y, 1.617), (-.902, y, 1.866), .061, .076, 'tar')
        k.box((-.788, y, 1.864), (.386, .068, .08), 'oak')
    k.box((-.819, .159, 1.943), (.315, .929, .114), 'tar')
    k.box((-.798, .159, 2.191), (.167, .813, .394), 'shade')
    for i in range(-4, 5):
        y = .158+i*.104
        w = .059 if i % 2 == 0 else .024
        k.box((-.93, y, 2.257), (.075, w, .554), 'cut' if i % 4 else 'oak')
    for h in (2.022, 2.158, 2.462):
        k.box((-.939, .159, h), (.069, .877, .032), 'oak')
    for b in (-1, 1):
        k.beam((-.952, .16+.45*b, 2.477), (-.684, .16+.45*b, 2.613), .051, .051, 'tar')
    k.sheet([(-.978, -.319, 2.49), (-.664, -.319, 2.645),
             (-.664, .628, 2.645), (-.978, .628, 2.49)], 'clay')
    k.box((-.944, .15, 2.475), (.088, .934, .066), 'cut')


def oasis(k):
    """Crescent: one high, narrow vent and a single broad field of warm adobe."""
    x, y = -.13, .128
    tower = oblong(x, y, .564, .565, .077)
    courses(k, tower, [(.018, .221, None), (.181, .221, 'sill'), (.247, .184, 'stone'),
                       (.912, .098, 'sand'), (1.024, .088, 'lime'), (1.083, .054, 'chalk')])
    loopholes(k, tower, .054, 1.083, 1.813, (0, 0, 2, 0, 3, 0, 3, 0),
              .152, .381, 'sand', 'plaster')
    courses(k, tower, [(1.813, .054, None), (1.925, 0., 'lime')])
    loopholes(k, tower, 0., 1.925, 2.641, (3, 0, 2, 0, 2, 0, 2, 0), .122, .401, 'sand')
    courses(k, tower, [(2.641, 0., None), (2.761, .096, 'lime'),
                       (2.83, .096, 'plaster'), (2.899, .096, 'turquoise'),
                       (3.09, .096, 'lime'), (3.133, .107, 'plaster'),
                       (3.134, -.056, 'chalk'), (2.978, -.056, 'sand')], top=True)
    for i in (-1, 0, 1):
        _horns(k, x+.557*i, y+.56, 3.13, .104, .312)
        if i < 1:
            _horns(k, x+.557*i, y-.56, 3.13, .104, .312)
    _horns(k, x-.557, y, 3.13, .104, .312)
    for i in range(-2, 3):
        k.box((x+i*.239, y, 2.661), (.096, 1.433, .088), 'tar')
        k.box((x, y+i*.235, 2.705), (1.428, .085, .077), 'oak')
    _wind_tower(k)
    _mashrabiya(k)
    k.box((-.209, -.546, .74), (.914, .32, 1.144), 'lime')
    port(k, -.209, -.708, .262, .521, .523, .373, 'chalk', 'clay', wood='tar')
    k.box((-.209, -.54, 1.337), (.99, .394, .086), 'chalk')
    k.box((-.209, -.54, 1.409), (1.018, .414, .066), 'cut')
    rake(k, -.209, -.948, .59, .251, .218)
    standard(k, 'desert_oasis', (-.187, -.627, 2.959), .546, .999)
    standard(k, 'desert_oasis', (-.835, .14, 1.747), .403, .684, (0., -1.))

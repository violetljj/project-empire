"""Solar wards. The arcades below the pierced sun are a market, never a temple."""
from math import cos, sin, tau

from meso_sun_court import court
from meso_sun_homes import house
from meso_sun_masons import staircase as stairs
from meso_sun_reeds import canopy
from meso_sun_stone import agave, banner, basket, coping, pier, taper


def _solar_eye(k, y, z):
    """A stone voussoir ring with thin hammered collars and two lengths of copper ray."""
    def point(r, a, t):
        return (r*cos(a), y+t, z+r*sin(a))

    step = tau/20
    for i in range(20):
        a = step*i
        b, c = a-step*.489, a+step*.489
        m = ('sand', 'lime', 'sand', 'chalk', 'lime')[i % 5]
        depth = .078+.005*cos(3*i)
        k.extrude([point(.296, b, depth), point(.448, b, depth),
                   point(.448, c, depth), point(.296, c, depth)], (0, -2*depth, 0), m)
        # The continuous hammered rings need no internal joint faces.
        for r, s, metal in [(.275, .303, 'gold'), (.429, .46, 'copper')]:
            t, u = a-step*.5, a+step*.5
            rim = [point(r, t, -.086), point(s, t, -.086), point(s, u, -.086), point(r, u, -.086)]
            rear = [(x, v+.172, h) for x, v, h in rim]
            k.panel(rim, metal)
            k.panel(rear[::-1], metal)
            j = 1 if r > .4 else 3
            k.panel((rim[j], rear[j], rear[(j+1) % 4], rim[(j+1) % 4]), metal)
        # A folded fluted spear head on the quarter hours; blunt shorter rays elsewhere.
        peak = .669 if i % 5 == 0 else (.604 if i % 2 == 0 else .532)
        root = [point(.448, a-.085, 0), point(.46, a, -.055),
                point(.448, a+.085, 0), point(.46, a, .055)]
        tip = point(peak, a, 0)
        for j in range(4):
            k.panel([root[j], root[j-1], tip], 'gold' if j % 2 else 'spice')


def _pier_glyph(k, x):
    """Step-diamond stone inlay follows the batter of the actual masonry."""
    for nx, ny in [(0, -1), (-1, 0), (1, 0)]:
        for start, end, radius, inset, scale in [
            (1.655, 1.929, .282, .053, .153), (1.929, 2.17, .236, .057, .128)
        ]:
            for size, offset, color in [(1, .003, 'sill'), (.69, .005, 'copper'), (.23, .006, 'sand')]:
                corners = []
                for i, j in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
                    t = .5+j*.461*size
                    d = radius-inset*t+offset
                    corners.append((x+nx*d-ny*i*scale*size, .584+ny*d+nx*i*scale*size,
                                    start+(end-start)*t))
                k.panel(corners, color)
    k.box((x, .584, 1.934), (.489, .49, .042), 'sill')
    k.box((x, .584, 2.17), (.388, .389, .031), 'sill')


def _side_dial(k):
    # A portable shadow clock for weighing grain by daylight at the side of the altar.
    x, y, z = -1.083, .964, 1.66
    k.drum((x, y, z), .157, .108, .17, 8, 'sand')
    k.drum((x, y, z+.17), .163, .164, .063, 12, 'copper')
    k.drum((x, y, z+.234), .129, .129, .019, 12, 'gold')
    k.extrude([(x-.018, y-.073, z+.251), (x-.018, y+.059, z+.251),
               (x-.018, y+.067, z+.477)], (.036, 0, 0), 'sill')


def _sun_terrace(k):
    taper(k, 0, .254, 1.215, 2.79, 1.955, .058, 'sill', -.026)
    taper(k, 0, .254, 1.273, 2.85, 1.99, .126, 'quarry', .009, .09)
    coping(k, 0, -.746, 1.286, 2.764, .12, .118, 11)
    taper(k, 0, .675, 1.4, 2.57, .91, .194, 'lime', .051)
    taper(k, 0, .71, 1.594, 2.53, .855, .065, 'stone', .002)
    stairs(k, 0, -.736, 1.399, .687, .983, .26, 6, .121)
    for i in range(6):
        y0, z0 = -.736+i*.983/6, 1.399+(i+1)*.26/6
        # A mineral key cut into each tread; no repeated projecting green slabs.
        k.panel([(-.113,y0+.013,z0+.002),(.113,y0+.013,z0+.002),
                 (.113,y0+.154,z0+.002),(-.113,y0+.154,z0+.002)],'sill')
        for s in [-1, 1]:
            a, b = s*.122-.01, s*.122+.01
            k.panel([(a, y0, z0+.003), (b, y0, z0+.003), (b, y0+.16, z0+.003),
                     (a, y0+.16, z0+.003)], 'gold')
        k.panel([(0, y0+.009, z0+.008), (.068, y0+.081, z0+.008),
                 (0, y0+.154, z0+.008), (-.068, y0+.081, z0+.008)], 'sand')
    _side_dial(k)
    for s in [-1, 1]:
        x = s*.805
        taper(k, x, .584, 1.655, .56, .565, .274, 'lime', .053)
        taper(k, x, .584, 1.929, .473, .469, .241, 'sand', .057)
        taper(k, x, .584, 2.17, .366, .375, .152, 'quarry', .038)
        k.box((x, .584, 2.36), (.264, .268, .09), 'sill')
        taper(k, x, .584, 2.404, .318, .325, .084, 'stone', .029)
        k.box((x, .584, 2.5), (.168, .17, .028), 'gold')
        _pier_glyph(k, x)
        k.box((s*.567, .583, 2.151), (.249, .111, .079), 'gold')
        # Hanging gardens sit behind the cornice, not on the path to the altar.
        taper(k, s*.913, -.131, 1.4, .81, .934, .134, 'stone', .033)
        k.box((s*.913, -.131, 1.54), (.708, .807, .017), 'loam')
        coping(k, s*.91, -.514, 1.533, .858, .195, .109, 4)
        k.box((s*1.269, -.013, 1.577), (.172, .85, .114), 'chalk')
        k.shrub(s*1.083, -.266, 1.593, .257, 'straw')
        agave(k, s*.764, -.188, 1.536, .189)
        k.shrub(s*1.319, -.406, 1.513, .151, 'straw')
        k.shrub(s*1.362, -.423, 1.37, .123, '')
    k.shrub(-1.376, -.438, 1.209, .109, '')
    k.shrub(-1.369, -.441, 1.102, .085, 'straw')
    taper(k, 0, .588, 1.658, .343, .33, .14, 'sand', .023)
    _solar_eye(k, .584, 2.204)
    for x in [-.891, -.719]:
        k.box((x, .424, 2.424), (.028, .12, .029), 'gold')
    banner(k, -.805, .367, 2.424, .232, .385)


def _stalls(k):
    for x in [-1.276, -.426, .426, 1.276]:
        pier(k, x, -.519, .276, .94, .184)
        pier(k, x, .87, .276, .94, .164, 'sill')
        # A pegged fork reaches out from the actual column, below the upper beam.
        k.beam((x, -.584, .76), (x, -1.182, 1.046), .041, .04, 'oak')
        k.beam((x, -.659, 1.26), (x, -1.187, 1.048), .034, .035, 'cut')
    for i, x in enumerate([-.85, 0, .85]):
        canopy(k,x,-.905,1.299,.832,.609,.217,
               'madder' if i != 1 else 'wine','honey',widths=2)
        k.box((x, -1.188, 1.049), (.849, .036, .036), 'cut')
        if i == 1:
            continue
        k.box((x, -.486, .388), (.625, .64, .224), 'oak')
        k.box((x, -.509, .515), (.67, .675, .054), 'cut')
        for j in [-1, 1]:
            k.box((x+j*.249, -.811, .402), (.05, .041, .225), 'reed')
        k.pot(x, -.674, .542, .128, .19, 'clay' if i == 0 else 'jade')
        k.crate(x, .317, .276)
    basket(k, -1.078, -1.044, .276, .206)
    basket(k, -.689, -1.038, .276, .154, 'turf')
    basket(k, .963, -1.029, .276, .213, 'spice')
    k.pot(.641, -1.04, .276, .098, .228, 'jade')
    for i in range(3):
        k.box((.852, -.777, .565+i*.054), (.431-.035*i, .17, .055),
              ('linen', 'madder', 'smoke')[i])
    k.pot(-1.236, -.12, .406, .161, .248)
    k.pot(-1.248, .56, .406, .117, .259, 'sand')
    k.shrub(.693, -1.254, .048, .137, 'straw')


def market(k):
    taper(k, 0, .11, .032, 2.811, 2.321, .158, 'lime', .006, .057)
    taper(k, 0, .11, .19, 2.772, 2.33, .086, 'chalk', .008, .044)
    stairs(k, 0, -1.471, .04, .682, .424, .236, 4, .099)
    for s in [-1, 1]:
        k.box((s*.905, -1.14, .116), (.939, .217, .168), 'lime')
        coping(k, s*.909, -1.155, .187, .944, .218, .089, 4)
        pier(k, s*1.266, .228, .276, .94, .211)
        taper(k, s*1.265, .189, .276, .218, 1.278, .13, 'lime', .014)
        k.box((s*1.264, .218, 1.144), (.218, 1.341, .137), 'chalk')
        taper(k, s*1.31, -.912, .269, .205, .729, .131, 'lime', .016)
        for j in range(4):
            k.box((s*1.316, -1.197+j*.153, .411+j*.025), (.224, .149, .11+j*.048), 'chalk')
    taper(k, 0, 1.084, .276, 2.686, .28, .939, 'lime', .032)
    for s in [-1, 1]:
        k.window(.781*s, .956, .544, .488, .39)
    _stalls(k)
    _sun_terrace(k)


def build(k, role, variant):
    if role == 'sun_pyramid':
        from meso_sun_pyramid import precinct
        precinct(k, variant)
    elif role == 'market':
        market(k)
    elif role == 'house':
        house(k, variant)
    else:
        court(k, variant)

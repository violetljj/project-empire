"""Cistern ward of the purple city: a gravity-fed arcade and the levy court."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from byzantine_med import _arch, _cupola
from camp_kit import lance, shield
from meso_sun_stone import taper
from siege_fittings import turn


STYLE = 'byzantine_med'


def basin(k):
    """An oval limestone rim with a wet inner bevel and a broken ring of ripples."""
    def contour(x, y, a, b, h, start=0, stop=32):
        return [(x+a*cos(i*tau/32), y+b*sin(i*tau/32), h) for i in range(start, stop)]

    def oval(scale, h):
        return contour(0., -.319, .794*scale, .557*scale, h)

    row = oval(1., .027)
    for r, h, mat in [(1.038, .084, 'quarry'), (.987, .129, 'sill'), (.988, .254, 'lime'),
                      (1.057, .283, 'chalk'), (1.056, .317, 'chalk'), (1.025, .339, 'fossil'),
                      (.847, .336, 'fossil'), (.819, .318, 'quarry'), (.814, .244, 'celadon')]:
        rim = oval(r, h)
        k.join(row, rim, mat)
        row = rim
    k.panel(row, 'pool')
    for i in range(14):
        a = i*tau/14
        u, v = .789*cos(a), .556*sin(a)
        if v > .48:
            continue
        start = len(k.verts)
        k.box((0., 0., .188), (.058, .044, .123), 'sill')
        k.drum((0., 0., .195), .037, .021, .053, 5, 'copper')
        turn(k, start, u, -.319+v, a)

    for i in range(4):
        w, d = .135+.105*i, .077+.081*i
        for j, n in [(0, 10), (12, 18), (21, 31)]:
            phase = i*5
            low = contour(0., -.353, w, d, .246, j+phase, n+phase+1)
            high = contour(0., -.353, w-.017, d-.017, .249, j+phase, n+phase+1)
            for a, b, c, e in zip(low, low[1:], high, high[1:]):
                k.panel([a, b, e, c], 'mist' if i < 2 else 'celadon')


def watercourse(k):
    """An open-topped flume. The projecting spout discharges into the basin."""
    k.box((0., .513, 1.238), (1.92, .387, .069), 'fossil')
    k.box((0., .515, 1.3), (1.816, .293, .132), 'pool')
    k.box((0., .68, 1.337), (1.896, .083, .164), 'quarry')
    k.box((0., .683, 1.422), (1.949, .119, .041), 'chalk')
    for s in (-1, 1):
        k.box((s*.518, .353, 1.337), (.863, .084, .164), 'brick')
        k.box((s*.535, .35, 1.422), (.874, .124, .043), 'fossil')
        k.box((s*.931, .522, 1.342), (.061, .39, .159), 'sill')
        # Clamps over the wall heads, little dark slits at the copper joints.
        for i in (1, 2, 3):
            x = s*(.045+i*.247)
            k.box((x, .311, 1.345), (.052, .041, .169), 'copper')
            k.box((x, .287, 1.361), (.034, .022, .038), 'gold')
        k.beam((s*.056, .414, .983), (s*.083, .003, 1.234),
               .072, .082, 'sill', bevel=True)
        k.beam((s*.091, .404, 1.329), (s*.091, -.086, 1.299),
               .048, .156, 'copper', bevel=True)
        k.box((s*.09, -.069, 1.281), (.069, .039, .19), 'gold')
    k.beam((0., .424, 1.252), (0., -.083, 1.226), .191, .043, 'tar')
    k.beam((0., .402, 1.329), (0., -.086, 1.296), .151, .081, 'pool')
    # Smooth parabolic fall. A narrowing tongue and a pair of bright edges;
    # no translucent planes across the two bays of the bridge.
    def flow(u, i):
        t = i/11
        x = u*(.068-.021*t+.009*sin(11.*t+2.*u))
        return x, -.077-.279*t+.013*u*u, 1.335-1.109*t*t-.041*t-.007*u*u

    for i in range(11):
        for j in range(4):
            a, b = j*.5-1., j*.5-.5
            k.sheet([flow(a, i), flow(a, i+1), flow(b, i+1), flow(b, i)],
                    ('mist', 'pool', 'pool', 'mist')[j])
    for i in range(9):
        a = i*tau/9
        k.drum((.089*cos(a), -.353+.057*sin(a), .237), .053, .017, .052+.024*sin(4*a), 6,
               'mist' if i % 3 else 'porcelain')


def cistern(k):
    basin(k)
    y = .512
    for x in (-.778, 0., .778):
        taper(k, x, y, .022, .387, .485, .161, 'quarry', .047, .055)
        taper(k, x, y, .161, .31, .399, .445, 'snow', .038, .041)
        for h in (.179, .491, .54):
            k.box((x, y, h), (.293, .391, .043), 'brick')
        taper(k, x, y, .594, .247, .342, .119, 'sill', -.046, .052)
        taper(k, x, y, .702, .362, .422, .068, 'fossil', .012, .045)
    for x in (-.389, .389):
        _arch(k, x, y, .766, .271, .107, .293, .34, 1.213, 13)
        # Alternating red voussoirs project slightly beyond the intrados.
        for j in range(1, 13, 2):
            def face(a, r):
                return x+r*cos(a), y+.183, .766+(r+.022)*sin(a)
            u, v = pi*(j+.045)/13, pi*(j+.955)/13
            k.extrude([face(u, .278), face(u, .373), face(v, .373), face(v, .278)],
                      (0., -.366, 0.), 'brick')
        k.box((x, y, 1.178), (.115, .379, .116), 'sill')
        k.box((x, y, 1.163), (.052, .394, .061), 'copper')
    for s in (-1, 1):
        k.box((s*.827, y, .991), (.196, .283, .461), 'brick')
        standard(k, STYLE, (s*.773, .267, 1.108), .232, .464)
        k.pot(s*.727, -.021, .035, .135, .245, 'clay' if s > 0 else 'slip')
    watercourse(k)
    for i, x in enumerate((-.34, -.17, .0, .17, .34)):
        y = -.943+.058*abs(i-2)
        k.box((x, y, .044), (.167, .108, .064), 'quarry' if i % 2 else 'sill')
    k.pot(-.527, .814, .035, .128, .274, 'jade')
    k.pot(-.312, .821, .033, .091, .175, 'clay')
    k.shrub(.395, .805, .034, .175, 'herb')


def armoury(k):
    """Open levy court. Weapons and the muster drum face the road."""
    taper(k, 0., .016, .029, 1.81, 1.738, .15, 'quarry', .029, .13)
    taper(k, 0., .011, .157, 1.742, 1.666, .064, 'chalk', .013, .104)
    for i in range(2):
        k.box((-.097, -.904+.106*i, .046+.041*i), (.766, .135, .091+.083*i), 'sill')
    # A semicircular guard apse turns the corner into a raised sentry stand.
    x, y = -.439, .391
    for r, b, h, m in [(.398, .206, .229, 'sill'), (.368, .422, .643, 'snow'),
                        (.379, .51, .056, 'brick'), (.392, 1.034, .102, 'brick'),
                        (.406, 1.121, .064, 'fossil'), (.323, 1.169, .48, 'tar')]:
        k.drum((x, y, b), r, r, h, 14, m)
    for i in range(10):
        a = tau*i/10
        u, v = .33*cos(a), .33*sin(a)
        k.drum((x+u, y+v, 1.174), .069, .054, .478, 7, 'plaster')
        k.drum((x+u, y+v, 1.521), .069, .079, .099, 7, 'chalk')
    k.drum((x, y, 1.614), .388, .459, .098, 16, 'brick')
    _cupola(k, x, y, 1.709, .448, .406, 'terra', 8, 'cut')
    standard(k, STYLE, (x, -.079, 1.136), .383, .65)
    # The long shed is open down one side; a deep reveal behind the rack.
    k.box((.369, .691, .744), (.872, .146, 1.061), 'lime')
    k.box((.369, .641, 1.086), (.892, .097, .069), 'brick')
    for u in (-.08, .733):
        for v in (-.016, .625):
            taper(k, u, v, .211, .209, .224, .159, 'sill', .037)
            k.drum((u, v, .357), .068, .052, .711, 8, 'chalk')
            k.box((u, v, 1.069), (.173, .181, .121), 'brick')
        k.beam((u, -.103, 1.152), (u, .738, 1.152), .112, .12, 'tar')
    _arch(k, .326, -.01, 1.048, .347, .076, .212, .15, 1.374, 10)
    for i in range(4):
        v = .135+.112*i
        k.beam((.712, v, 1.336), (.712, v, .497), .039, .051, 'cut')
    k.box((.344, .309, 1.371), (1.042, .937, .098), 'tar')
    k.roof((.344, .311, 1.418), 1.103, 1.043, .352, 'terra', hip=.253)
    for s in (-1, 1):
        k.beam((.344+s*.321, .311, 1.794), (.344+s*.561, -.217, 1.412), .044, .041, 'clay')
        k.beam((.344+s*.321, .311, 1.791), (.344+s*.561, .841, 1.417), .045, .044, 'clay')
    # The paired shields lean out in front of a fan of javelins.
    for u in (.073, .675):
        k.box((u, -.491, .436), (.057, .056, .437), 'oak')
        k.beam((u, -.688, .226), (u, -.487, .566), .044, .052, 'cut')
    k.box((.374, -.495, .592), (.775, .075, .084), 'tar')
    k.box((.374, -.354, .238), (.732, .318, .076), 'oak')
    for i in range(5):
        u = i-2
        lance(k, (.367+.113*u, -.337, .252),
              (.351+.153*u, -.388, 1.113+.084*(i % 2)), tip='iron', blade=.169)
    for i, u in enumerate((.154, .526)):
        shield(k, STYLE, u, -.594, .452, .202, .073 if i else -.088, 'team' if i else 'wine')
    shield(k, STYLE, .827, .324, .726, .227, pi*.5)
    # Muster drum on a short tripod. The head catches light against the wine binding.
    for i in range(3):
        a = i*tau/3
        k.beam((-.495+.235*cos(a), -.454+.205*sin(a), .204),
               (-.495+.092*cos(a), -.454+.092*sin(a), .531), .052, .053, 'oak')
    k.drum((-.495, -.454, .468), .171, .23, .296, 12, 'wine')
    for h, r in ((.468, .186), (.742, .237)):
        k.drum((-.495, -.454, h), r, r+.008, .05, 12, 'cut')
    k.drum((-.495, -.454, .784), .228, .215, .016, 12, 'linen')
    for i in range(10):
        a, b = i*tau/10, (i+1)*tau/10
        k.beam((-.495+.187*cos(a), -.454+.187*sin(a), .511),
               (-.495+.226*cos(b), -.454+.226*sin(b), .743), .015, .015, 'linen')
    k.beam((-.717, -.573, .827), (-.288, -.393, .806), .027, .026, 'oak')


def build(k, style, role):
    assert style == STYLE
    {'theme_barracks': armoury, 'aqueduct_cistern': cistern}[role](k)

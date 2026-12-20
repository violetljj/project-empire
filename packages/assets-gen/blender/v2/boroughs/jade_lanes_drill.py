"""An open, trampled field for spearmen, bowmen and repeating crossbowmen."""
from math import cos, sin, tau

from fortress_relief import standard
from jade_lanes_joinery import turned, upright
from range_gear import quiver
from siege_fittings import turn


def _sand(k):
    # Continuously joined strata across a slightly irregular patch of sand.
    # The scuffed perimeter, not a perfect disc, is the boundary of the court.
    n = 24

    def line(radius, height):
        def point(a):
            r = radius*(1.+.038*cos(a*3.)+.04*sin(5.*a+.16))
            return -.047+r*.831*cos(a), -.143+r*.694*sin(a), height
        return [point(i*tau/n) for i in range(n)]
    first = line(1.011, .024)
    k.panel(first[::-1], 'loam')
    for r, z, m in ((.987, .058, 'loam'), (.863, .067, 'sand'), (.828, .068, 'lime'),
                    (.707, .072, 'sand'), (.486, .076, 'sand')):
        ring = line(r, z)
        k.join(first, ring, m)
        first = ring
    k.panel(first, 'sand')
    # Low lashed hurdles turn the corner; no enclosure across the entrance.
    fence = [(-.883, .14), (-.881, .723), (-.218, .785)]
    for x, y in fence:
        upright(k, x, y, [(.027, .058, 'oak'), (.503, .049, 'oak'),
                           (.575, .052, 'reed'), (.611, .028, 'cut')], 7)
    for z in (.199, .429):
        for (x, y), (p, q) in zip(fence, fence[1:]):
            k.beam((x, y, z), (p, q, z+.018), .061, .076, 'oak', True)


def _target(k):
    """The target leans back into its brace. A shaft and fletching break the rings."""
    start = len(k.verts)
    for s in (-1, 1):
        k.beam((s*.223, -.09, .034), (s*.084, .086, .809), .067, .07, 'cut', True)
    k.beam((.0, .287, .034), (.0, .077, .879), .068, .069, 'oak')
    k.beam((-.222, .038, .357), (.222, .038, .357), .061, .096, 'oak')

    def at(u, v, t):
        return (u, .174*v-.985*t, .714+.985*v+.174*t)

    turned(k, at, [(-.093, .254, 'oak'), (-.077, .311, 'reed'), (.008, .333, 'straw'),
                   (.067, .327, 'reed'), (.083, .299, 'straw'), (.087, .27, 'wine'),
                   (.096, .216, 'linen'), (.104, .167, 'madder'), (.11, .081, 'linen'),
                   (.116, .063, 'madder')], 18)
    for i in range(8):
        a = tau*(i+.5)/8
        k.beam(at(.299*cos(a), .299*sin(a), -.069),
               at(.313*cos(a), .313*sin(a), .075), .026, .03, 'tar')
    for j, (a, b) in enumerate(((.008, .047), (-.149, -.049))):
        k.beam(at(a, b, .074), at(a-.018, b+.093, .554-.069*j), .019, .018, 'oak')
        for s in (-1, 1):
            k.sheet([at(a-.015, b+.068, .425-.069*j), at(a-.018+s*.036, b+.088, .498-.069*j),
                     at(a-.018+s*.036, b+.098, .562-.069*j), at(a-.018, b+.09, .537-.069*j)],
                    'madder' if j else 'linen')
    turn(k, start, -.431, .145, -.494)


def _dummy(k):
    start = len(k.verts)
    # A bound sheaf on a pivot, with one projecting spar and a padded sweep.
    for s in (-1, 1):
        k.beam((s*.177, -.142, .088), (-s*.177, .152, .092), .057, .088, 'tar')
    k.drum((.0, .0, .078), .068, .043, .829, 8, 'oak')
    upright(k, .0, .0, [
        (.268, .093, 'reed'), (.314, .132, 'straw'), (.364, .116, 'oak'),
        (.418, .104, 'reed'), (.592, .143, 'straw'), (.621, .15, 'madder'),
        (.703, .135, 'straw'), (.763, .096, 'reed')], 12)
    for j in range(11):
        a = (j+.44)*tau/11
        k.beam((.091*cos(a), .091*sin(a), .296),
               (.168*cos(a), .168*sin(a), .209+.029*sin(a*3)), .023, .022, 'straw')
    upright(k, .0, .0, [(.785, .076, 'tar'), (.828, .117, 'reed'), (.954, .114, 'straw'),
                         (.973, .098, 'oak'), (1.013, .072, 'straw'), (1.033, .052, 'reed')])
    # Thin split canes and the splayed ends above the upper binding.
    for i in range(13):
        a = i*tau/13
        u, v = cos(a), sin(a)
        k.beam((.104*u, .104*v, .406), (.143*u, .143*v, .592), .012, .011, 'reed')
        k.beam((.112*u, .112*v, .822), (.115*u, .115*v, .952), .013, .014, 'reed')
        k.beam((.047*u, .047*v, 1.004),
               (.082*u, .082*v, 1.061+.038*sin(a*3)), .019, .02, 'straw')
    k.beam((-.274, -.005, .661), (.302, .0, .66), .069, .073, 'oak', True)
    for s in (-1, 1):
        k.beam((s*.194, .0, .659), (s*.267, -.207, .623+.073*s), .065, .063, 'cut', True)
    turned(k, lambda a, b, t: (-.242-a-.211*t, -.145-.762*t+.647*b, .603-.647*t-.762*b),
           [(.012, .034, 'tar'), (.043, .069, 'reed'), (.111, .077, 'wine'),
            (.153, .064, 'madder'), (.18, .041, 'reed')], 8)
    k.beam((.031, .0, .447), (.061, -.238, .359), .051, .069, 'tar')
    turn(k, start, .262, -.267, -.213)


def _muster(k):
    # Two forked trestles and a bent lintel, deliberately not another roof.
    x, y = .279, .602
    k.box((x, y, .112), (1.124, .552, .162), 'quarry')
    k.box((x, y, .207), (1.153, .578, .079), 'stone')
    for s in (-1, 1):
        u = x+s*.428
        upright(k, u, y, [(.229, .101, 'stone'), (.341, .087, 'chalk'),
                           (.382, .065, 'tar'), (1.277, .055, 'oxblood'),
                           (1.38, .081, 'cut'), (1.491, .05, 'tar')], 8)
        for t in (-1, 1):
            k.beam((u, y+t*.23, .231), (u, y, .733), .065, .073, 'oak', True)
        k.beam((u, y, 1.102), (x+s*.207, y, 1.336), .076, .083, 'cut', True)
        k.beam((u, y-.063, .801), (x+s*.252, y-.061, .835), .067, .088, 'iron')
        k.beam((x+s*.103, y-.044, 1.098), (x+s*.137, y, 1.35), .041, .042, 'tar')
    k.beam((x-.503, y, 1.34), (x+.506, y, 1.34), .132, .107, 'oxblood', True)
    for j in (-2, -1, 0, 1):
        def p(i):
            return (x+.303*i, y, 1.403+.019*i*i)
        k.beam(p(j), p(j+1), .229, .057, 'tar', True)

    def face(u, v, t):
        return x+u, y-.073-t, .834+v
    turned(k, face, [(-.189, .278, 'linen'), (-.173, .314, 'cut'), (-.134, .317, 'oxblood'),
                     (.0, .335, 'madder'), (.136, .316, 'madder'), (.179, .317, 'oxblood'),
                     (.202, .304, 'gold'), (.214, .269, 'reed'), (.219, .155, 'linen')], 16)
    for j in range(12):
        angle = j*tau/12
        a, b = .30*cos(angle), .30*sin(angle)
        k.beam(face(a, b, .173), face(a, b, .217), .029, .031, 'iron')
        for s in (-1, 1):
            u = angle+s*.219
            k.beam(face(.317*cos(angle+.026*s), .317*sin(angle+.026*s), -.161),
                   face(.325*cos(u), .325*sin(u), .163), .014, .014, 'reed')
    for s in (-1, 1):
        k.beam((x+s*.21, .533, .486), (x+s*.049, .352, .244), .028, .028, 'cut')
        k.drum((x+s*.21, .533, .481), .054, .038, .063, 7, 'wine')
    k.beam((x-.449, .839, 1.283), (x+.444, .839, 1.283), .057, .063, 'tar')
    for s in (-1, 1):
        k.beam((x+s*.424, y, 1.337), (x+s*.424, .862, 1.281), .061, .067, 'oak')
    standard(k, 'east_asia', (x, .869, 1.241), .463, .652, (-1., .0))


def yard(k):
    _sand(k)
    _muster(k)
    _target(k)
    _dummy(k)
    quiver(k, (-.721, -.434, .047), .117, 5)
    # The tally flag is lashed to a narrow stand beyond the striking arc.
    upright(k, .825, .043, [(.026, .097, 'stone'), (.219, .073, 'quarry'),
                             (.244, .051, 'tar'), (1.497, .039, 'oxblood'),
                             (1.593, .061, 'gold'), (1.706, .018, 'gold')], 8)
    k.beam((.34, .032, 1.453), (.923, .032, 1.453), .067, .057, 'tar')
    k.beam((.818, .046, 1.161), (.688, .036, 1.452), .045, .051, 'oak')
    standard(k, 'east_asia', (.582, -.023, 1.416), .404, .624)

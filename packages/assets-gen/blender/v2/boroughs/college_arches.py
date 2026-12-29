"""A meridian court in sandstone and a theatre beneath a globe of fixed stars."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from byzantine_med_water import high_drum
from college_instruments import Dial, bay, lectern, orb
from desert_oasis import _fronds, _room, _screen, _vault


def _stars(k, x, y, z):
    """A dark star globe cupped by the skyline, with brass seams on every gore."""
    r = .793
    at = x, y, z
    orb(k, at, r, 'indigo', 24, 12)

    def point(a, b, t):
        return x+t*r*cos(a)*cos(b), y+t*r*sin(a)*cos(b), z+t*r*sin(b)

    # Two graduations, raised on the equator and on a tilted ecliptic.
    e = Dial(at, -.781, .0)
    e.hoop(k, .789, .051, .084, 'gold', n=24)
    Dial(at, -.303, 1.19).hoop(k, .797, .042, .062, 'copper', n=24)
    d = Dial(at, .804, .514)
    d.hoop(k, .844, .068, .089, 'gold', n=32)
    d.marks(k, .868, .052, .049, 'tar', 48)
    for j in range(8):
        a = j*pi/4
        for i in range(-2, 6):
            b, c = pi*i/12, pi*(i+1)/12
            k.panel([point(a-.022, b, 1.012), point(a+.022, b, 1.012),
                     point(a+.022, c, 1.012), point(a-.022, c, 1.012)] if i < 5
                    else [point(a-.022, b, 1.012), point(a+.022, b, 1.012), point(a, c, 1.012)],
                    'gold')
    # Hammered heads linked by shallow chords describe constellations on the sphere.
    for points in [[(-3.19, .49), (-2.971, .637), (-2.752, .545), (-2.521, .841),
                    (-2.271, .669), (-2.139, .811), (-1.876, .921)],
                   [(-1.801, .218), (-1.626, .366), (-1.466, .211), (-1.246, .36), (-1.093, .49)],
                   [(-2.754, -.312), (-2.531, -.215), (-2.411, -.31), (-2.112, -.148)],
                   [(.284, .25), (.476, .467), (.61, .273), (.834, .229), (1.066, .421)]]:
        for i, (a, b) in enumerate(points):
            p = point(a, b, 1.021)
            if i:
                k.beam(prev, p, .013, .017, 'linen')
            orb(k, p, .047 if i % 3 == 1 else .029, 'gold', 5, 3)
            prev = p
    k.drum((x, y, z+.756), .109, .077, .114, 10, 'copper')
    k.drum((x, y, z+.85), .067, .022, .18, 8, 'gold')


def _bowl(k):
    """A fan of rising desks, separated by an actual stepped central aisle."""
    x = y = -.824
    k.drum((x, y, .024), .641, .627, .138, 20, 'chalk')
    k.drum((x, y, .153), .577, .561, .036, 20, 'plaster')
    Dial((x, y, .19), 0., 0.).hoop(k, .546, .049, .027, 'copper', n=20)
    for j, (a, b) in enumerate(((.429, .576), (.573, .713), (.71, .844), (.841, .966))):
        for i in range(-6, 7):
            t = pi/4+i*.214
            z = .226+j*.131 if i else .178+j*.131

            def points(d):
                return [(x+radius*cos(t+offset), y+radius*sin(t+offset), d)
                        for offset, radius in ((-.105, a), (-.105, b), (.105, b), (.105, a))]
            k.extrude(points(.026), (0., 0., z-.026), 'brick' if i else 'lime')
            k.extrude(points(z-.004), (0., 0., .074), 'chalk' if (i+j)%4 else 'snow')
    lectern(k, (-.946, -.945, .164), .773, cover='wine', illumination='tide')


def harbour(k):
    x, y = .457, .457
    k.drum((x, y, .026), .858, .797, 1.273, 12, 'brick')
    k.drum((x, y, .091), .879, .872, .166, 12, 'chalk')
    k.drum((x, y, .61), .844, .844, .074, 12, 'snow')
    k.drum((x, y, 1.202), .818, .887, .149, 12, 'snow')
    high_drum(k, x, y, 1.319, .744, .69)
    k.drum((x, y, 1.957), .824, .866, .135, 16, 'plaster')
    k.drum((x, y, 2.076), .821, .861, .096, 16, 'copper')
    _stars(k, x, y, 2.615)
    _bowl(k)
    # Two low half apses at the ends of the seating, in the line of the aisles.
    f = bay(0., 0., -pi/4)
    for sign in (-1, 1):
        u = 1.224*sign
        for z, r, s, h, mat in [(.026, .513, .496, .209, 'lime'),
                                (.229, .446, .446, 1.193, 'brick'),
                                (.413, .457, .457, .067, 'snow'),
                                (.987, .457, .457, .067, 'snow'),
                                (1.356, .469, .512, .132, 'chalk')]:
            k.drum(f(u, -.017, z), r, s, h, 8, mat)
        k.drum(f(u, -.017, 1.48), .527, .152, .311, 12, 'terra')
        k.drum(f(u, -.017, 1.78), .149, .144, .064, 8, 'gold')
        f.bar(k, u, .434, 1.359, .483, .134, .093, 'quarry')
        f.hang(k, 'byzantine_med', 1.346, .459, .714, u=u, out=.561)
        f.bar(k, u*.754, -.493, .773, .642, .676, 1.489, 'brick')
        f.bar(k, u*.754, -.493, 1.483, .681, .702, .091, 'chalk')


def _quadrant(k):
    """A suspended rule changes altitude within an ivory-lined quadrant."""
    c = -.626, .604, 3.263
    angle = -.734
    q = Dial(c, angle, pi/2)
    f = bay(c[0], c[1], angle)
    for radius, width, depth, z, mat in [
            (1.641, .172, .217, 0., 'oak'), (1.697, .088, .25, .0, 'copper'),
            (1.596, .164, .065, .093, 'plaster'), (1.531, .059, .063, .122, 'gold'),
            (1.323, .071, .082, .0, 'gold')]:
        q.hoop(k, radius, width, depth, mat, start=-pi/2, end=.0, n=24, z=z)
    q.marks(k, 1.674, .104, .13, 'tar', 65, start=-pi/2, end=.0)
    for i in range(1, 12):
        a = -pi*i/24
        k.beam(q.p(a, 1.289), q.p(a, 1.641), .042, .053, 'gold')
    # Brass rule, open sight and a weighted cord: not a second gable.
    for a in (-pi/2, .0):
        k.beam(q.p(a, -.186), q.p(a, 1.822), .131, .124, 'tar')
        k.beam(q.p(a, .039, .071), q.p(a, 1.759, .071), .057, .037, 'gold')
    k.beam(q(.277, 0.), q(0., -.33), .077, .071, 'oak')
    sight = -.66
    k.beam(q.p(sight, -.32, .207), q.p(sight, 1.989, .207), .087, .087, 'copper')
    for r in (.366, 1.788):
        k.beam(q.p(sight, r-.035, .207), q.p(sight, r+.033, .207), .139, .126, 'gold')
    k.beam(q.p(sight, 1.935, .207), q.p(sight+.099, 1.941, .207), .044, .056, 'gold')
    q.disc(k, .139, .395, 'gold', -.091, 12)
    q.disc(k, .079, .069, 'copper', .285, 10)
    k.beam(q(.216, .022, .001), q(.216, -1.126, .001), .022, .024, 'gold')
    k.drum(q(.216, -1.331, .001), .014, .094, .239, 8, 'gold')
    # Tripod brackets and projecting posts, borne by the north and east roofs.
    for u in (0., 1.62):
        for s in (-1, 1):
            k.beam(f(u, s*.377, 1.572), f(u, .0, 3.282), .113, .11, 'oak')
        for h in (1.947, 2.911, 3.288):
            f.bar(k, u, .0, h, .189, .861-.401*(h-1.611), .093, 'gold')
        k.drum(f(u, .0, 3.3), .082, .059, .139, 8, 'copper')
        orb(k, f(u, .0, 3.456), .098, 'gold', 8, 5)


def meridian(k):
    _room(k, -.619, .673, 1.511, 1.457, 1.598, 'sand', terrace=False)
    _room(k, .791, .337, 1.257, 2.091, 1.618, 'lime', terrace=False)
    _quadrant(k)
    # Broken windbreaks and slots above the eaves keep the meridian unobstructed.
    k.box((-.61, 1.351, 1.666), (1.532, .098, .152), 'lime')
    k.box((-1.334, .627, 1.648), (.095, 1.339, .119), 'lime')
    k.box((1.352, .879, 1.691), (.122, .91, .15), 'sand')
    for x in (-1.283, -.645, -.103, .486, 1.002, 1.313):
        k.box((x, 1.335, 1.727), (.16, .112, .278), 'sand')
        k.box((x, 1.335, 1.862), (.181, .144, .052), 'plaster')
    for y in (-.314, .342, .988):
        k.box((1.411, y, .932), (.061, .343, .625), 'shade')
        k.box((1.433, y, 1.233), (.113, .478, .096), 'plaster')
        for i in (-1, 0, 1):
            k.box((1.446, y+i*.112, .92), (.049, .047, .637), 'oak')
    k.box((-1.371, .666, .402), (.067, 1.437, .097), 'turquoise')
    k.box((-.619, -.092, .402), (1.51, .079, .111), 'turquoise')
    k.box((-.789, -.147, .734), (.662, .133, 1.248), 'plaster')
    for x in (-.0, -.784):
        _screen(k, x, 1.368, .927, .44, .586)
    # A vaulted loggia along the southern edge. The meridian is not an
    # unsupported prop above it: the scale lands on the two carrying roofs.
    k.door(-.793, -.218, .139, .527, 1.108)
    for i in range(2):
        k.box((-.793, -.117-.117*i, .103-.028*i), (.738, .183, .146-.057*i), 'lime')
    for y in (.184, 1.073):
        k.box((-1.395, y, .896), (.072, .337, .597), 'shade')
        k.box((-1.42, y, 1.221), (.126, .363, .101), 'plaster')
        for i in (-1, 0, 1):
            k.box((-1.433, y+i*.109, .895), (.049, .044, .56), 'oak')
    _vault(k, .829, -1.278, .781, 1.421, 1.074, stall=True, arcade=True)
    for i in range(3):
        k.box((.186+.39*i, -.701, 1.536), (.211, .198, .247), 'sand')
    k.box((.836, -1.292, 1.409), (1.126, .154, .152), 'oak')
    standard(k, 'desert_oasis', (1.074, -1.408, 1.413), .417, .757)
    k.box((-1.312, .591, 1.482), (.161, .696, .148), 'plaster')
    standard(k, 'desert_oasis', (-1.427, .591, 1.489), .414, .777, (0., -1.))
    k.box((-.439, -.804, .116), (1.173, .851, .149), 'sand')
    k.box((-.439, -.804, .207), (1.209, .893, .071), 'plaster')
    lectern(k, (-.448, -.781, .231), .973, yaw=-.287, cover='indigo', illumination='rose')
    k.pot(-1.203, -.816, .026, .167, .323, 'turquoise')
    _fronds(k, -1.211, -.827, .317, .253)

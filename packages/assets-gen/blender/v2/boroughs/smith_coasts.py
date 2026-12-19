"""An axe forge under a boat roof, an obsidian terrace and a bronze shield hall."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from smith_tools import anvil, bath, billets, chest, fuel, rack, turn


def shipwright(k):
    """The forge stays out of the wooden hall. A long rocker drives the hide bellows."""
    from nordic_viking_keel import keel, shield

    x, y = -.634, .512
    k.box((x, y, .113), (1.298, 1.488, .179), 'stone')
    k.box((x, y, .218), (1.283, 1.49, .081), 'tar')
    for i in range(7):
        k.box((x, .894, .281+.125*i), (1.098, .68, .123), 'oak' if i % 3 else 'tar')
        for s in (-1, 1):
            k.box((x+.574*s, .568, .308+.126*i),
                  (.103, 1.386 if i % 2 else 1.438, .124), 'tar' if i % 3 == 1 else 'oak')
    for u in (-1.211, -.057):
        for v in (-.159, .586, 1.198):
            k.box((u, v, .704), (.119, .111, .984), 'tar')
            k.box((u, v, 1.072), (.168, .165, .094), 'cut')
        k.box((u, y, 1.14), (.133, 1.662, .087), 'cut')
    k.box((x, -.239, 1.138), (1.449, .158, .126), 'oak')
    k.box((x, 1.257, 1.105), (1.328, .123, .146), 'oak')
    keel(k, (x, y, 1.185), 1.779, 1.492, .74, .135, north=True, beast=.486,
         tail=True, courses=3, boards=7, plain=True)
    # Through pegs clamp the split knot to the fascia. The gable widens
    # towards the street at the foot of each verge.
    for s in (-1, 1):
        for dx, v, h in ((.107, -.374, 1.643), (.339, -.41, 1.368)):
            k.beam((x+dx*s, v+.158, h), (x+dx*s, v-.022, h), .032, .033, 'tar')
    k.door(x+.202, .549, .255, .496, .781)
    for s in (-1, 1):
        k.beam((x+s*.5, 1.231, .366), (x+s*.206, 1.231, 1.103), .062, .068, 'cut')
    for i, v in enumerate((.137, .643, 1.029)):
        shield(k, -1.257, v, .697, .214 if not i else .169,
               ('madder', 'iron', 'bluecloth')[i], west=True)
    standard(k, 'nordic_viking', (x-.174, -.368, 1.131), .557, .678)
    k.beam((-1.229, -.153, .357), (-.624, -.168, .342), .126, .109, 'tar')
    k.box((x+.236, -.373, .079), (.602, .36, .118), 'sill')
    # Fulcrum is offset behind the fire; a clear column above the bowl.
    for y0 in (1.044, 1.213):
        k.box((.648, y0, .625), (.131, .075, 1.189), 'oak')
        k.beam((.648, y0, .966), (.389, y0, .027), .085, .081, 'tar')
        k.box((.648, y0, .107), (.221, .142, .168), 'sill')
    k.beam((.205, 1.127, 1.396), (1.389, 1.127, .938), .086, .091, 'cut', True)
    k.beam((.648, .954, 1.215), (.648, 1.298, 1.215), .096, .089, 'iron')
    k.beam((1.292, 1.12, .978), (1.292, 1.125, .781), .033, .048, 'tar')
    k.beam((.227, 1.129, 1.387), (.279, .532, .713), .048, .037, 'iron')
    k.beam((.161, .532, .713), (.392, .532, .713), .045, .045, 'cut')
    rack(k, -.807, -.814, 'nordic_viking', .871)
    anvil(k, .477, -.633)
    bath(k, 1.036, -.914, .239)
    fuel(k, 1.203, -.263)
    billets(k, -.056, -1.021, .518)


def coppersmith(k):
    """Sun terrace. A stepped stone screen, woven ridge and a court of copper and obsidian."""
    from meso_sun_stone import coping, palapa, pier, stairs, taper

    x = -.624
    taper(k, x, .516, .024, 1.546, 1.54, .161, 'sill')
    taper(k, x, .571, .169, 1.453, 1.385, .112, 'fossil', .016)
    taper(k, x, 1.029, .268, 1.309, .412, .875, 'lime', .072)
    # A deep clay shelf for dies, with two heavy corner piers.
    for u in (-1.166, -.079):
        pier(k, u, .026, .272, .923, .174, 'turquoise')
        k.box((u, .545, 1.146), (.226, 1.276, .104), 'chalk')
        k.box((u, .984, .972), (.181, .432, .577), 'sand')
    k.box((x, .023, 1.132), (1.389, .211, .182), 'madder')
    k.box((x, -.002, 1.218), (1.437, .249, .074), 'turquoise')
    palapa(k, x-.031, .602, 1.283, 1.586, 1.494, .639, .59)
    # A toothed brass facing over a red lintel; five sunken axe dies on
    # the back wall make it read as a foundry from the back of the lot too.
    for j in range(-2, 3):
        u = x+j*.218
        k.box((u, -.091, 1.139), (.127, .084, .106), 'gold')
        k.box((u, 1.209, .723), (.147, .063, .284), 'turquoise')
        k.box((u, 1.238, .708), (.077, .039, .152), 'fossil')
    for z in (.433, .961):
        k.box((x, 1.191, z), (1.228, .112, .117), 'quarry')
    for j in (-1, 0, 1):
        u = x+.281*j
        k.box((u, .639, .396), (.264, .417, .252), 'quarry')
        k.drum((u, .628, .517), .113, .098, .061, 7, 'clay')
        k.drum((u, .628, .574), .074, .082, .035, 6, 'gold')
    # The stepped return supports a genuine hanging, not a painted crest.
    taper(k, -1.247, .514, .213, .221, .973, .641, 'lime', .024)
    k.box((-1.266, .513, .916), (.229, .923, .17), 'turquoise')
    k.box((-1.241, .517, 1.051), (.234, .76, .122), 'sand')
    standard(k, 'meso_sun', (-1.413, .538, 1.034), .551, .602, (0., -1.))
    stairs(k, -.274, -.47, .03, .446, .401, .244, 3, rail=0)
    coping(k, x, -.127, .272, .371, .166, .073, 3)
    rack(k, -.875, -.637, 'meso_sun', .763)
    bath(k, -.137, -.986, .221, stone=True)
    anvil(k, .517, -.711, block=True)
    fuel(k, 1.051, -.408)
    billets(k, .584, 1.136, .624, iron='gold')
    # A stack of flared copper pans: dark core, bright worked edge.
    turn(k, 1.111, -.994, [(.03, .174, 'tar'), (.124, .179, 'tar'), (.137, .212, 'gold'),
                            (.154, .134, 'clay'), (.213, .228, 'gold'), (.229, .136, 'clay'),
                            (.309, .232, 'gold'), (.31, .193, 'amber'), (.24, .099, 'spice')], 9)


def shield(k, x, y, z, pigment):
    """Ribbed metal boss and gilt rim. The shields hang clear of the moulding."""
    def loop(r, v):
        return [(x+r*cos(i*tau/12), y-v, z+r*sin(i*tau/12)) for i in range(12)]
    last = loop(.198, 0.)
    k.panel(last[::-1], 'oak')
    for r, v, m in ((.207, .041, 'iron'), (.183, .065, 'gold'), (.076, .098, pigment),
                    (.066, .12, 'gold'), (.027, .141, 'iron')):
        following = loop(r, v)
        k.join(last, following, m)
        last = following
    k.panel(last, 'gold')


def shieldsmith(k):
    """The barrel gallery binds the dome to a low open annealing furnace."""
    from byzantine_med import _block, _cupola, _turn, _walk

    x = -.594
    _block(k, x, .892, .024, 1.264, .819, 1.297, 'brick', 'chalk')
    k.box((x, .045, .089), (1.346, .942, .139), 'quarry')
    _walk(k, (x-.567, x+.567), -.306, .134, .824, 1.337, .092, .177)
    first = len(k.verts)
    _walk(k, (-.282, .447), -.562, .141, .82, 1.332, .081, .16, columns=())
    _turn(k, first, -1, x, 0.)
    for a in (-1, 1):
        k.box((x+a*.568, .455, .743), (.174, .157, 1.207), 'brick')
        k.box((x+a*.562, .083, 1.319), (.228, .933, .118), 'chalk')
    k.box((x, .687, 1.291), (1.351, 1.032, .128), 'chalk')
    k.drum((x, .782, 1.338), .526, .532, .174, 16, 'brick')
    _cupola(k, x, .782, 1.525, .534, .453, flutes=8)
    k.door(x+.228, .472, .153, .465, .848)
    # Tall round-headed lights and a course of alternating pale and red brick.
    for v in (.771, 1.074):
        k.box((-1.228, v, .643), (.041, .165, .441), 'shade')
        k.box((-1.257, v, .434), (.112, .248, .069), 'chalk')
        first = len(k.verts)
        k.arch((0, -.012, .851), .075, .048, .073, 'chalk', 7)
        _turn(k, first, -1, -1.226, v)
    for j in range(-1, 2):
        u = x+.323*j
        k.box((u, 1.311, .652), (.199, .046, .453), 'shade')
        k.box((u, 1.328, .657), (.043, .041, .476), 'gold')
        k.arch((u, 1.303, .861), .095, .046, .066, 'chalk', 7)
    k.box((x, 1.31, .433), (1.092, .109, .059), 'chalk')
    # Stand the roof on the arches. Gilded ties split the red tiles into bays.
    def tile(i, y):
        return x+.728*cos(i*pi/10), y, 1.341+.341*sin(i*pi/10)
    for j in range(3):
        v = -.476+j*.298
        for i in range(10):
            k.sheet([tile(i, v), tile(i, v+.298), tile(i+1, v+.298), tile(i+1, v)], 'terra')
        k.arch((x, v, 1.341), .697, .054, .053, 'chalk', 10, rise=.335)
    first = [tile(i, -.463) for i in range(11)]
    k.panel(first, 'brick')
    k.panel([tile(i, .418) for i in reversed(range(11))], 'brick')
    k.box((x, -.009, 1.338), (1.377, .893, .048), 'plaster')
    k.box((x, -.365, 1.291), (1.364, .182, .101), 'chalk')
    # A real shield rack beneath the vault, with a clear stair to its east.
    k.box((x-.174, -.224, .469), (.719, .091, .071), 'oak')
    k.box((x+.169, -.047, .481), (.069, .062, .669), 'tar')
    k.box((x+.169, -.19, .476), (.073, .305, .094), 'tar')
    shield(k, x-.243, -.253, .522, 'wine')
    shield(k, x+.168, -.283, .522, 'bluecloth')
    k.box((x-.579, .135, 1.147), (.163, .616, .1), 'oak')
    standard(k, 'byzantine_med', (-1.306, .14, 1.14), .547, .712, (0, -1))
    k.box((x+.319, -.489, .082), (.411, .216, .116), 'sill')
    k.box((x+.319, -.634, .061), (.475, .145, .071), 'chalk')
    anvil(k, .564, -.597)
    bath(k, -.765, -.978, .255, stone=True)
    fuel(k, 1.123, -.391)
    billets(k, .529, 1.172, .699)
    chest(k, 1.088, -.948, .359, .344, .328)

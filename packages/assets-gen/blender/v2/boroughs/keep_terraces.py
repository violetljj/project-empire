"""Two quite different batteries on a terrace: swept eaves and a pierced comb."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from east_asia_roofs import post, tiles
from keep_stone import courses, loopholes, oblong, port, rake
from meso_sun_stone import stairs, taper


def _gallery(k, floor, lintel, r, n):
    """A ring of deep loopholes between red bracket clusters."""
    shape = oblong(0., 0., r-.064, r-.064, .035)
    loopholes(k, shape, 0., floor, lintel, (n, 0)*4, .174, .34, 'plaster', 'tar')
    k.box((0., 0., floor+.012), (2*r+.135, 2*r+.135, .082), 'oxblood')
    k.box((0., 0., lintel-.042), (2*r+.24, 2*r+.24, .133), 'tar')
    for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        post(k, r*a, r*b, floor+.021, lintel, .096, ornate=True)
    for i in range(4):
        a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[i]

        def point(u, d, v):
            return (u*a+d*b, u*b-d*a, v)

        for j in range(1, n):
            u = (r-.093)*(2*j/n-1)
            post(k, *point(u, r-.009, floor+.021), lintel, .069, foot='tar')
        for d, z, mat in [(r+.049, floor+.115, 'oxblood'),
                          (r+.046, lintel-.127, 'oxblood'), (r+.11, lintel-.026, 'cut')]:
            k.beam(point(-r-.08, d, z), point(r+.08, d, z), .067, .053, mat)


def xuanyao(k):
    """Xuanyao: the skirt roof protects the lower bow chamber from fire above."""
    shell = oblong(0., 0., .695, .646, .063)
    courses(k, shell, [
        (.018, .183, None), (.129, .183, 'sill'), (.169, .165, 'chalk'),
        (.234, .163, 'quarry'), (.779, .0, 'stone')])
    loopholes(k, shell, .0, .779, 1.402, (0, 0, 3, 0, 4, 0, 3, 0),
              .137, .326, 'stone', 'chalk')
    courses(k, shell, [(1.402, .0, None), (1.477, .083, 'sill'), (1.537, .083, 'chalk'),
                       (1.571, .059, 'quarry')], top=True)
    k.box((0., -.675, .762), (.863, .266, .912), 'stone')
    port(k, 0., -.812, .326, .526, .544, .212, 'quarry', 'chalk', wood='oxblood', trim='cut')
    for side in (-1, 1):
        for j in range(2):
            for row in range(3):
                k.box((side*(.063+.112*j), -.847, .532+row*.112), (.031, .051, .031), 'gold')
    k.box((0., -.739, 1.26), (.995, .287, .116), 'tar')
    k.box((0., -.733, 1.338), (1.057, .315, .049), 'chalk')
    rake(k, 0., -.982, .604, .223, .289, 3)
    _gallery(k, 1.584, 2.411, .658, 3)
    tiles(k, (0., 0., 2.474), 1.902, 1.81, .53, .163, 'coal', hip=.29, gilt=True)
    _gallery(k, 2.676, 3.333, .486, 2)
    tiles(k, (0., 0., 3.391), 1.695, 1.39, .522, .131, 'moss_tile',
          hip=.276, detail=2, gilt=True)
    standard(k, 'east_asia', (0., -.821, 2.379), .512, .916)
    standard(k, 'east_asia', (-.821, 0., 2.379), .472, .871, (0., -1.))


def _face_of_day(k, y, z, radius):
    """A bronze sun and four fired-clay rays keyed into the comb's central stone."""
    def plate(d, r):
        return [(r*cos(i*tau/16), y-d, z+r*sin(i*tau/16)) for i in range(16)]
    k.extrude(plate(0., radius), (0., -.055, 0.), 'oxblood')
    k.extrude(plate(.054, radius*.84), (0., -.036, 0.), 'gold')
    k.extrude(plate(.088, radius*.54), (0., -.019, 0.), 'honey')
    for i in range(4):
        angle = i*pi/2
        for m, h, t, d in [('gold', 1.203, .523, .028), ('oxblood', 1.466, .318, .017)]:
            w = radius*t
            k.box((h*radius*cos(angle), y-d, z+h*radius*sin(angle)),
                  (w, .092, w), m)


def _comb(k):
    # The two side openings pass through the mass of the roof. A much
    # narrower coping line than the door and its recesses below.
    y = .249
    taper(k, 0., y, 2.94, 1.514, .502, .111, 'fossil')
    taper(k, 0., y, 3.048, .665, .411, .617, 'lime', .017, .033)
    for s in (-1, 1):
        taper(k, s*.574, y, 3.04, .169, .33, .254, 'quarry', .013)
        taper(k, s*.443, y, 3.29, .489, .392, .099, 'chalk', .007)
        taper(k, s*.358, y, 3.386, .301, .364, .147, 'terra', .003)
        taper(k, s*.618, y, 3.377, .171, .37, .104, 'fossil', .016)
    taper(k, 0., y, 3.647, .691, .419, .117, 'chalk', .017, .023)
    taper(k, 0., y, 3.764, .441, .344, .077, 'oxblood', .028, .023)
    taper(k, 0., y, 3.839, .281, .251, .056, 'honey', .014, .023)
    _face_of_day(k, .045, 3.351, .194)


def _stepped_piers(k):
    """Stones climb the four corners in retreating pairs, leaving the windows clear."""
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = a*.704, .165+b*.575
            taper(k, x, y, .972, .314, .284, .271, 'quarry', .031)
            taper(k, x, y, 1.239, .267, .251, .074, 'chalk', .006)
            taper(k, x, y, 1.306, .217, .212, .471, 'lime', .014)
            taper(k, x, y, 1.761, .241, .236, .087, 'oxblood', .008)
            taper(k, x, y, 1.836, .284, .264, .079, 'fossil', .004)
    # Tessellated shield band over the west and east bow chambers.
    for side in (-1, 1):
        for j in range(-2, 3):
            u = .169+j*.203
            k.box((side*.769, u, 2.082), (.033, .122, .071), 'honey')
            k.box((side*.789, u, 2.083), (.014, .048, .044), 'oxblood')


def sun(k):
    """Sun Realm: the merlons ascend with the staircase, not on a sheer curtain."""
    lower = oblong(.0, .171, .77, .627, .051)
    courses(k, lower, [
        (.021, .156, None), (.128, .156, 'iron'), (.185, .114, 'sill'),
        (.539, .068, 'stone'), (.567, .093, 'quarry'), (.631, .093, 'chalk'),
        (.658, .069, 'sill'), (.953, 0., 'stone'), (1.001, .032, 'chalk')], top=True)
    stairs(k, 0., -.977, .015, .567, .551, .894, 10, .091)
    for s in (-1, 1):
        # A pair of spread wing walls with diagonal checked sides.
        for j in range(3):
            x, y, h = s*(.617+.025*j), -.689+.129*j, .415+j*.254
            taper(k, x, y, .019, .401, .227, h, 'stone', .056, .036)
            taper(k, x, y, h+.019, .35, .175, .061, 'fossil', .008)
        taper(k, s*.621, -.542, .875, .341, .346, .542, 'lime', .028)
        taper(k, s*.621, -.542, 1.413, .387, .372, .106, 'chalk')
        k.box((s*.621, -.697, 1.219), (.192, .048, .222), 'oxblood')
        k.box((s*.621, -.731, 1.219), (.131, .033, .159), 'honey')
    core = oblong(0., .177, .694, .581, .052)
    loopholes(k, core, .0, .993, 1.848, (0, 0, 3, 0, 3, 0, 3, 0),
              .141, .406, 'lime', 'sill')
    k.box((0., -.439, 1.25), (.494, .091, .663), 'shade')
    k.box((0., -.49, 1.52), (.459, .039, .064), 'oak')
    for side in (-1, 1):
        for i in range(3):
            taper(k, side*(.334-.048*i), -.476, .919+.237*i, .18, .192, .236,
                  'chalk' if i != 1 else 'quarry', .005, .014)
    taper(k, 0., -.469, 1.624, .712, .245, .138, 'oxblood', .012)
    taper(k, 0., -.464, 1.761, .838, .259, .081, 'chalk', .013)
    courses(k, core, [(1.848, 0., None), (1.926, .131, 'sill'),
                      (2.018, .131, 'fossil'), (2.046, .07, 'terra'),
                      (2.121, .07, 'oxblood'), (2.176, .101, 'chalk')], top=True)
    # Recess the bowmen between the engaged piers of the upper guard room.
    chamber = oblong(0., .169, .612, .495, .033)
    loopholes(k, chamber, 0., 2.165, 2.818, (3, 0, 2, 0, 3, 0, 2, 0),
              .205, .33, 'lime', 'sill')
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = a*.647, .167+b*.54
            taper(k, x, y, 2.174, .228, .194, .579, 'quarry', .03, .015)
            k.box((x, y, 2.763), (.235, .209, .113), 'turquoise')
            taper(k, x, y, 2.811, .26, .224, .123, 'chalk', -.027, .018)
            taper(k, x, y, 2.928, .286, .273, .201, 'lime', .033, .021)
            taper(k, x, y, 3.125, .217, .205, .081, 'fossil', .014, .021)
    courses(k, chamber, [(2.818, 0., None), (2.901, .13, 'sill'),
                         (2.98, .131, 'fossil')], top=True)
    _stepped_piers(k)
    _comb(k)
    standard(k, 'meso_sun', (0., -.638, 2.004), .494, .534)
    standard(k, 'meso_sun', (-.873, .186, 2.117), .54, .952, (0., -1.))

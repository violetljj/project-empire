"""Xuanyao | The flower court and the paper carp lane, from cottage to loft."""
from math import cos, sin, tau

from beacon_jade_ceramic import hall_tiles
from east_asia import _bench
from east_asia_lane import balcony, bay, fire_wall, rail
from east_asia_roofs import badge, lamp, post, screen, tiles
from jade_lanes_joinery import turned, upright


def _scroll(k, x, y, z, w, d, h, dye):
    """Ridge-less barrel tiles rolling over a plaster end, facing the street.
    The same section cuts the cap, its soffit and the infill below it.
    """
    profile = [(-1., 0.), (-.68, .185), (-.39, .602), (-.21, .91), (0., 1.),
               (.21, .91), (.39, .602), (.68, .185), (1., 0.)]
    def point(index, t, lift=0.):
        u, v = profile[index]
        return x+w*.5*u, y+d*.5*t, z+h*v+.063*abs(t)**3+lift
    for j in range(8):
        for i in range(8):
            a, b = i/4-1., (i+1)/4-1.
            p, q = point(j, a), point(j+1, a)
            r, s = point(j+1, b), point(j, b)
            k.panel([p, q, r, s], dye)
            k.panel([(u, v, t-.053) for u, v, t in (s, r, q, p)], 'oak')
            if i > 0:
                k.beam(p, q, .034, .024, 'moss_tile' if dye == 'jade' else 'umber_tile')
            if j in (0, 7):
                edge = 0 if j == 0 else 8
                k.beam(point(edge, a, -.019), point(edge, b, -.019), .066, .085, 'tar')
        for sign in (-1, 1):
            k.beam(point(j, sign, -.01), point(j+1, sign, -.01), .093, .093, 'coal')
            u, v, m = point(j, sign*.8, -.043)
            a, _, n = point(j+1, sign*.8, -.043)
            face = [(u, v, z-.109), (a, v, z-.109), (a, v, n), (u, v, m)]
            k.extrude(face if sign > 0 else face[::-1], (0, -.075*sign, 0), 'snow')
    for sign in (-1, 1):
        edge = y+sign*d*.39
        k.box((x, edge, z-.075), (w-.027, .097, .078), 'oxblood')
        for i in (-1, 0, 1):
            mid = x+i*w*.102
            k.box((mid, edge, z+h*.233), (.029, .079, h*(.75 if i else .932)), 'oak')


def _spray(k, root, r, flower, count=11):
    # A leafy spur bends over its supporting bough. Drooping clusters have
    # their own undersides, visible from the street below the trellis.
    x, y, z = root
    for i in range(count):
        a = 2.4*i+8*x
        u, v = r*cos(a), r*sin(a)
        def p(length, wide, h):
            return x+u*length-v*wide, y+v*length+u*wide, z+r*h
        level = .761-.219*(i%5)
        k.sheet([root, p(.47, -.28, level+.226), p(1., 0., level-.139),
                 p(.51, .28, level+.19)], ('leaf', 'sage', 'turf')[i%3])
        if i%3 == 0:
            b, c, top = p(.777, 0., level+.109)
            k.drum((b, c, top-r*.45), .127*r, .286*r, .455*r, 5, flower)
            k.dome((b, c, top), .286*r, .205*r, 5, 'blossom', rings=1)


def _planter(k, x, y, z, r, flower):
    upright(k, x, y, [(z, r*.68, 'unglazed'), (z+r, r, 'unglazed'),
                       (z+r*1.19, r*1.046, 'slip'), (z+r*1.12, r*.796, 'loam')], 8)
    root = (x, y, z+r*1.64)
    k.beam((x, y, z+r), root, .032, .03, 'olive_bark')
    _spray(k, root, r*1.15, flower)


def _well(k, x, y):
    upright(k, x, y, [(.032, .241, 'quarry'), (.12, .224, 'sill'),
                       (.315, .224, 'stone'), (.362, .266, 'chalk'),
                       (.367, .184, 'quarry'), (.188, .171, 'shade'),
                       (.189, .167, 'pool')], 12)
    for s in (-1, 1):
        k.box((x+.225*s, y, .521), (.051, .068, .749), 'oak')
    k.box((x, y, .862), (.562, .101, .074), 'tar')
    turned(k, lambda a, b, t: (x+t, y+a, .702+b),
           [(-.307, .034, 'oak'), (-.092, .033, 'cut'), (-.089, .067, 'reed'),
            (.073, .061, 'reed'), (.079, .033, 'oak'), (.301, .032, 'cut')], 9)
    k.beam((x+.286, y, .706), (x+.286, y-.102, .597), .032, .04, 'oak')
    k.beam((x+.286, y-.102, .597), (x+.368, y-.102, .597), .031, .032, 'cut')
    k.box((x, y-.049, .587), (.014, .013, .246), 'reed')
    k.arch((x, y-.049, .398), .076, .014, .017, 'iron', n=6)
    upright(k, x, y-.049, [(.252, .061, 'oak'), (.347, .076, 'cut'),
                            (.391, .082, 'iron'), (.398, .071, 'cut'), (.327, .066, 'shade')], 8)


def _nursery(k):
    bay(k, -.45, .785, -.121, .717, .957, .092, 'oak')
    _scroll(k, .167, .293, .989, 1.489, 1.212, .431, 'jade')
    badge(k, .566, -.188, .891, .275, .325)
    _well(k, -.566, -.534)
    # Young trees staked in a long raised bed, rather than a hedge on the
    # property line. The well has no roof; a bucket hangs just above water.
    k.box((-.713, .35, .112), (.342, .939, .156), 'quarry')
    k.box((-.713, .35, .194), (.295, .858, .021), 'loam')
    for i in range(3):
        y = .066+.276*i
        root = (-.707, y, .204)
        bend = (-.762, y, .463)
        k.beam(root, bend, .049, .052, 'olive_bark')
        for side in (-1, 1):
            tip = (-.728+.054*side, y+.05*side, .728+.091*i+.126*side)
            k.beam(bend, tip, .036, .034, 'olive_bark')
            _spray(k, tip, .154, 'rose', 8)
    _bench(k, .616, -.572, .477, .457, .222)
    for i in range(4):
        _planter(k, .504+.222*(i%2), -.687+.214*(i//2), .222, .089, 'rose' if i%2 else 'herb')


def _bower(k, left, right, front, back, z):
    # Wisteria trails across the joists and hangs down in the open bays.
    x, y = (left+right)/2, (front+back)/2
    for u in (left, right):
        for v in (front, back):
            post(k, u, v, .034, z, .058, 'oak')
            k.beam((u, v, z-.213), (u, v+(.187 if v == front else -.187), z-.028),
                   .031, .045, 'cut')
        k.box((u, y, z-.018), (.063, back-front+.151, .058), 'oak')
    for j in range(7):
        v = front+(back-front)*j/6
        k.box((x, v, z+.031), (right-left+.188, .068, .048), 'cut')
    root = (right-.027, front+.044, .038)
    for p in ((right-.12, front+.02, z*.43), (right-.004, front, z*.74),
              (right-.092, front+.146, z+.095), (left+.057, front+.54, z+.079)):
        k.beam(root, p, .056, .05, 'olive_bark', bevel=True)
        root = p
    for j in range(8):
        u = x+.207*cos(1.931*j)
        v = front+(back-front)*j/8
        _spray(k, (u, v, z+.077), .169, 'herb', 8)
        upright(k, u, v, [(z-.323+.126*(j%2), .013, 'herb'), (z-.126, .073, 'herb'),
                          (z+.018, .049, 'purple')], 6)


def _florist(k):
    # Two staggered roof lines leave a bright, vine-covered room on the right.
    bay(k, -.788, .255, -.235, .733, 1.107, -.251)
    k.box((-.267, .321, 1.181), (.991, .819, .285), 'snow')
    screen(k, -.271, -.102, 1.113, .731, .182)
    k.box((-.272, -.067, 1.066), (1.108, .138, .081), 'oxblood')
    tiles(k, (-.269, -.209, 1.091), 1.288, .441, .124, .041, 'moss_tile', detail=0)
    hall_tiles(k, (-.276, .299, 1.341), 1.331, 1.279, .419, .111, 'peacock', 2, .432)
    _bower(k, .306, .795, -.634, .738, .955)
    rail(k, (.786, -.405), (.786, .675), .048, 7)
    _bench(k, .536, .317, .429, .715, .346)
    for i in range(3):
        _planter(k, .542, .083+i*.225, .346, .088, 'rose')
    _planter(k, .494, -.419, .034, .167, 'blossom')
    _planter(k, -.725, -.625, .034, .177, 'rose')
    badge(k, -.609, -.303, 1.031, .259, .331)
    lamp(k, .15, -.296, 1.023, .33)


def _gallery(k):
    # A pair of offset glazed peaks above a single covered walk, rather
    # than a continuous ridge. A side return encloses the garden below.
    bay(k, -.786, .779, .013, .709, 1.02, .296, deep=.19)
    balcony(k, 0., .337, 1.219, 1.662, 1.455, .759, (0., .321, 1.85, 1.17, 1.029))
    tiles(k, (-.437, .173, 1.701), .98, 1.415, .396, .128, 'jade', axis='y', gilt=True, hip=.188)
    tiles(k, (.497, .357, 1.643), .865, 1.058, .273, .088, 'peacock', axis='y', hip=.206)
    k.box((.054, .329, 1.647), (.099, 1.067, .071), 'tar')
    k.box((.054, .308, 1.709), (.117, 1.114, .048), 'copper')
    for y in (-.414, .026):
        for x in (-.757, -.132):
            post(k, x, y, 1.189 if y > 0 else .034, 1.705, .074)
        k.box((-.452, y, 1.651), (.795, .093, .095), 'oxblood')
    k.box((-.445, -.205, 1.202), (.762, .48, .092), 'oak')
    rail(k, (-.761, -.411), (-.137, -.411), 1.247, 5)
    for x in (-.754, -.131):
        rail(k, (x, -.417), (x, -.042), 1.25, 3)
        lamp(k, x+.078, -.439, 1.142, .27)
    for x in (.18, .404, .622):
        _spray(k, (x, -.069, 1.467), .117, 'rose', 6)
    k.box((.398, -.067, 1.421), (.627, .134, .083), 'unglazed')
    badge(k, .661, -.051, .966, .221, .325)
    # Low curving garden forecourt; the cut stone cap runs under the flowers.
    def border(i, dr):
        a = i*tau/14
        return -.427+(.379+dr)*cos(a), -.521-(.229+dr)*sin(a)
    for i in range(7):
        for z, h, r, mat in ((.035, .269, .079, 'snow'), (.304, .051, .104, 'quarry')):
            k.extrude([(*border(j, u), z) for j, u in ((i, r), (i, -r), (i+1, -r), (i+1, r))],
                      (0, 0, h), mat)
        _spray(k, (*border(i+.5, 0.), .364), .137, 'rose' if i%2 else 'herb', 8)
    _planter(k, .714, -.639, .036, .135, 'rose')


def _carp(k, x, y, z, length, angle, cloth):
    """Ribs, cheeks, flared fins and a forked tail. Rotate the fish off
    the drying hook and the small silvery catch becomes a parade lantern.
    """
    c, s = cos(angle), sin(angle)
    def p(t, v=0., h=0.):
        return x+length*(t*c-h*s), y+length*v, z+length*(t*s+h*c)
    prior = None
    for t, r, mat in ((0., .068, 'gold'), (.056, .124, 'honey'), (.214, .162, cloth),
                      (.251, .163, 'linen'), (.458, .151, cloth), (.51, .144, 'honey'),
                      (.729, .052, cloth)):
        ring = [p(t, .764*r*cos(i*tau/8), r*sin(i*tau/8)) for i in range(8)]
        if prior:
            k.join(prior, ring, mat)
        else:
            k.panel(ring[::-1], 'shade')
        prior = ring
    k.panel(prior, cloth)
    for sign in (-1, 1):
        k.sheet([p(.719, 0., .042*sign), p(.999, 0., .185*sign),
                 p(.914), p(.71)], 'madder' if cloth == 'spice' else cloth)
        k.sheet([p(.335, sign*.093), p(.576, sign*.202, -.109),
                 p(.462, sign*.106, -.085)], 'honey')
        turned(k, lambda a, b, v: p(.129+a, -v*sign, .033+b*sign),
               [(.081, .059, 'linen'), (.121, .055, 'linen'),
                (.123, .03, 'obsidian')], 7)
    k.sheet([p(.284, 0., .13), p(.438, 0., .219), p(.645, 0., .073)], 'honey')


def _fisher(k):
    bay(k, -.789, .266, -.083, .724, .944, -.162, 'oak')
    hall_tiles(k, (-.267, .314, .968), 1.339, 1.171, .425, .097, 'umber_tile', 1, .28)
    badge(k, .144, -.153, .882, .215, .282)
    for x in (.317, .791):
        for y in (-.437, .707):
            post(k, x, y, .034, .804, .062, 'oak')
        k.box((x, .132, .771), (.069, 1.314, .071), 'tar')
    tiles(k, (.569, .147, .825), .762, 1.536, .219, .038, 'reed', axis='y')
    # A net hanging slack towards the middle. The lines curve on the same
    # surface; their bottoms are weighted with stones.
    k.box((.561, -.439, .774), (.697, .073, .079), 'oak')
    def mesh(i, j):
        return .32+.078*i, -.453-.109*sin(j*tau/12), .751-.081*j-.093*sin(i*tau/12)
    for i in range(7):
        for j in range(6):
            k.beam(mesh(i, j), mesh(i, j+1), .014, .017, 'linen')
            k.beam(mesh(j, i), mesh(j+1, i), .014, .017, 'reed')
        if not i%2:
            k.drum(mesh(i, 6), .036, .019, .057, 6, 'sill')
    # A shallow crate of floats and the day's catch in the open yard.
    k.crate(.55, -.721, .033, .508, .274, .179)
    for i in range(5):
        k.dome((.369+i*.09, -.703, .205), .057, .084, 6, 'spice' if i%2 else 'cut', rings=2)
    for x in (-.878, -.422):
        k.box((x, -.511, .444), (.046, .042, .824), 'oak')
        k.beam((x, -.51, .818), (x+.058, -.081, .873), .038, .041, 'oak')
    k.box((-.65, -.512, .816), (.592, .051, .042), 'cut')
    _bench(k, -.651, -.551, .479, .389, .157)
    for i in range(3):
        x = -.804+i*.154
        k.box((x, -.522, .751), (.013, .015, .124), 'reed')
        _carp(k, x, -.526, .701, .392+.026*i, -tau/4, 'mist' if i%2 else 'porcelain')
    k.pot(.696, .026, .033, .121, .241, 'clay')
    k.pot(.461, .213, .033, .142, .291, 'celadon')


def _kite(k, x, y, z, r, cloth):
    # The two taut halves meet the bowed bamboo spar along a pale fold.
    top, low = (x, y, z+r*.82), (x, y, z-r*1.275)
    k.beam(top, low, .021, .021, 'reed')
    for s in (-1, 1):
        peak = (x+s*r, y+.067, z+r*.22)
        tip = (x+s*r*.587, y+.059, z-r*.528)
        mid = (x, y-.018, z)
        k.beam(peak, mid, .015, .017, 'reed')
        k.sheet([top, mid, peak], cloth)
        k.sheet([mid, tip, peak], 'linen')
        k.sheet([mid, low, tip], cloth)
        for i in range(3):
            a = (tip[0]+s*.041*sin(2*i), y+.049, tip[2]-i*r*.315)
            b = (tip[0]+s*.041*sin(2*i+2), y+.049, tip[2]-(i+1)*r*.315)
            k.beam(a, b, .014, .041, 'honey' if i%2 else cloth)


def _kites(k):
    # A high, pale fire wall and long roof balance the low bamboo workshop.
    bay(k, -.771, .792, .034, .746, 1.138, .213, wall=1, deep=.177)
    fire_wall(k, .792, .399, .984, 1.184, .578, 1)
    hall_tiles(k, (-.05, .391, 1.165), 1.747, 1.061, .551, .141, 'terra', 2, .094)
    badge(k, .594, -.041, 1.077, .237, .356)
    for x in (-.826, -.117):
        k.box((x, -.569, .623), (.051, .058, 1.178), 'oak')
        k.beam((x, -.579, .737), (x, .016, 1.091), .041, .053, 'cut')
        k.beam((x, -.562, .491), (x, -.797, .038), .047, .051, 'oak')
    k.box((-.474, -.565, 1.129), (.912, .051, .066), 'cut')
    k.box((-.476, -.563, .665), (.812, .053, .049), 'oak')
    for x, z in ((-.657, 1.129), (-.269, .665)):
        k.box((x, -.629, z), (.045, .144, .024), 'cut')
    _kite(k, -.657, -.692, 1.092, .238, 'peacock')
    _kite(k, -.269, -.686, .872, .218, 'madder')
    _bench(k, -.494, -.59, .667, .395, .263)
    for i in range(4):
        k.box((-.419-.025*i, -.652+.015*i, .279+.032*i), (.365, .23, .032),
              ('honey', 'linen', 'madder', 'indigo')[i])
    # Bamboo spars in the shade of the far wall of the court.
    k.box((.826, -.424, .251), (.089, .939, .439), 'snow')
    k.box((.828, -.421, .086), (.124, .967, .104), 'sill')
    tiles(k, (.826, -.418, .481), .217, .986, .112, .025, 'jade', axis='y', detail=0)
    for z, mat in ((.184, 'oak'), (.276, 'cut'), (.354, 'reed')):
        k.beam((.743, -.803, z), (.743, -.099, z), .05, .038, mat)
    upright(k, .599, -.563, [(.034, .101, 'cut'), (.306, .147, 'reed'),
                              (.336, .148, 'oak'), (.331, .116, 'shade')])
    for i in range(6):
        a = i*tau/6
        k.beam((.596+.063*cos(a), -.563+.064*sin(a), .313),
               (.596+.115*cos(a), -.563+.123*sin(a), .641+.064*(i%3)),
               .029, .023, 'reed')


def _festival(k):
    # Warm tall scroll roof, a much lower warehouse and an open mast yard.
    bay(k, -.765, .199, -.256, .712, 1.023, -.207)
    balcony(k, -.293, .189, 1.216, 1.639, .834, .937, (-.264, .19, 1.266, 1.376, 1.033))
    _scroll(k, -.296, .212, 1.686, 1.217, 1.356, .465, 'terra')
    badge(k, -.576, -.318, .961, .251, .325)
    lamp(k, .119, -.31, .962, .284)
    k.box((.502, .379, .41), (.609, .796, .752), 'snow')
    k.box((.514, .379, .122), (.682, .873, .18), 'sill')
    screen(k, .813, .366, .298, .472, .311, side=1)
    screen(k, .532, -.028, .298, .419, .287)
    for x in (.252, .788):
        k.box((x, .012, .494), (.084, .121, .587), 'oxblood')
    tiles(k, (.521, .351, .826), .827, 1.074, .247, .076, 'jade', axis='y', hip=.196)
    # The upper and lower carp hang from the same mast, with one tied
    # closer to the pole so the silk tails overlap only in projection.
    x, y = .827, -.591
    upright(k, x, y, [(.034, .123, 'sill'), (.241, .105, 'quarry'),
                       (.266, .041, 'bronze'), (1.907, .028, 'oxblood'),
                       (1.95, .057, 'gold'), (2.025, .016, 'gold')], 8)
    for i, (z, size, cloth) in enumerate(((1.652, .803, 'spice'), (1.243, .603, 'peacock'))):
        k.beam((x, y, z+.193), (.384, y, z+.193), .041, .039, 'cut')
        for u in (.694, .396):
            k.beam((u, y, z+.19), (u, y, z+.029), .014, .012, 'reed')
        _carp(k, .739, y, z, size, tau/2+.138+.086*i, cloth)
    _bench(k, .406, -.569, .554, .441, .261)
    for u in (.231, .409, .581):
        lamp(k, u, -.597, .482, .263)
    k.crate(-.698, -.705, .034, .367, .297, .206)
    _kite(k, -.692, -.718, .454, .171, 'peacock')


def build(k, variant):
    {'tier1e': _nursery, 'tier1f': _fisher, 'v5': _florist, 'v6': _kites,
     'tier3e': _gallery, 'tier3f': _festival}[variant](k)

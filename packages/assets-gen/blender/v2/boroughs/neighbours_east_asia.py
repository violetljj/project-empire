"""Xuanyao · seven neighbours. The trade takes the space left by the house,
not the route from the street to the recessed door. Front is -Y.
"""
from math import cos, sin, tau

from beacon_jade_ceramic import hall_tiles
from east_asia import _bench, _flue
from east_asia_lane import balcony, bay, fire_wall, flowering_branch, rail
from east_asia_roofs import badge, lamp, post, screen, tiles
from jade_lanes_joinery import street_roof, turned, upright


def _woodshed(k):
    # The long ridge runs back from the lane. The slatted lean-to is open
    # right through at knee height: the cut ends face the chopping block.
    bay(k, -.355, .794, -.378, .69, .926, .202, 'oak')
    hall_tiles(k, (.227, .16, .941), 1.429, 1.53, .403, .085, 'reed', 2, .141, axis='y')
    _flue(k, -.096, .529, .938, 1.417)
    badge(k, .614, -.445, .872, .239, .291)
    k.box((-.623, .13, .087), (.518, 1.124, .107), 'oak')
    for y in (-.393, .089, .64):
        k.box((-.845, y, .387), (.059, .075, .711), 'oak')
        k.beam((-.855, y, .685), (-.344, y, .875), .064, .052, 'cut')
    for i in range(4):
        k.box((-.852, .123, .225+i*.137), (.044, 1.111, .071), 'cut')
    tiles(k, (-.639, .129, .731), .596, 1.322, .173, .056, 'slate', axis='y', hip=.16)
    for y in (-.486, .723):
        direction = 1 if y < 0 else -1
        for j in range(3):
            for i in range(3):
                x = -.741+i*.143+.016*(j%2)
                z = .211+j*.137
                end = .017*sin(9*i+j)
                turned(k, lambda a, b, t: (x+direction*a, y-direction*t, z+b),
                       [(-.559, .068, 'olive_bark'), (end, .074, 'olive_bark'),
                        (end+.002, .058, 'cut')], 7)
    # An axe left sunk into a stump; a couple of fresh billets beside it.
    upright(k, -.53, -.717, [(.032, .189, 'olive_bark'), (.245, .154, 'olive_bark'),
                              (.253, .132, 'cut')])
    k.beam((-.555, -.717, .296), (-.192, -.668, .617), .037, .041, 'cut', bevel=True)
    k.extrude([(-.543, -.69, .214), (-.619, -.69, .331), (-.576, -.69, .377),
               (-.444, -.69, .264)][::-1], (0, -.064, 0), 'iron')
    for i in range(3):
        k.beam((.541+.087*i, -.832, .071), (.616+.081*i, -.481, .086),
               .067, .083, 'cut' if i == 1 else 'oak', bevel=True)
    k.crate(-.804, -.646, .034, .182, .265, .234)


def _spinner(k):
    # Hard gable with a fire wall to the west; the low return shelters the
    # spindle and bobbins. The near half of the wheel stands in the sun.
    bay(k, -.776, .248, -.056, .729, .954, -.294, 'oak', wall=-1)
    street_roof(k, (-.237, .342, .987), 1.146, 1.038, .364)
    fire_wall(k, -.776, .34, .973, .964, .47, -1)
    k.extrude([(.203, -.092, .928), (.203, .783, .928),
               (.203, .342, 1.358)], (.094, 0, 0), 'snow')
    k.box((.301, .338, 1.093), (.048, .052, .327), 'oak')
    for y in (-.014, .663):
        post(k, .783, y, .034, .763, .069, 'oak')
        k.box((.527, y, .743), (.608, .078, .073), 'tar')
    k.box((.79, .331, .737), (.07, .751, .089), 'oak')
    tiles(k, (.565, .328, .789), .762, 1.019, .219, .044, 'reed', axis='y')
    _bench(k, .551, .346, .453, .681, .276)
    for i in range(4):
        x, y = .457+.19*(i%2), .202+.234*(i//2)
        upright(k, x, y, [(.276, .078, 'cut'), (.304, .085, 'cut'),
                           (.316, .069, 'oak'), (.499+.045*(i%2), .068, ('wine','linen','jade','honey')[i]),
                           (.524+.045*(i%2), .084, 'cut')], 8)
    badge(k, .069, -.124, .904, .219, .311)
    x, y, z = .458, -.493, .482
    for side in (-1, 1):
        dx = side*.274
        k.box((x+dx, y, .073), (.084, .357, .08), 'oak')
        k.beam((x+dx, y+.087, .098), (x, y+.087, z), .051, .061, 'oak')
    k.box((x, y, .116), (.802, .124, .076), 'cut')
    k.beam((x, y+.124, z), (x, y-.119, z), .098, .098, 'tar')
    for i in range(16):
        def spoke(j, r):
            a = tau*j/16
            return x+r*cos(a), y, z+r*sin(a)
        k.beam(spoke(i, .305), spoke(i+1, .305), .036, .062, 'cut')
        if i%2 == 0:
            k.beam((x, y, z), spoke(i, .302), .024, .028, 'oak')
    k.beam((x, y-.116, z), (x+.084, y-.116, z-.093), .035, .037, 'gold')
    k.beam((x+.084, y-.116, z-.093), (x+.084, y-.24, z-.093), .044, .043, 'cut')
    k.box((.844, y, .306), (.059, .071, .534), 'oak')
    k.beam((.803, y, z), (.889, y, z), .013, .013, 'linen')
    for side in (-1, 1):
        k.beam((x+.232, y, z+side*.199), (.844, y, z+side*.031), .011, .011, 'linen')
    k.pot(-.734, -.411, .034, .153, .288, 'celadon')
    k.pot(-.624, -.67, .034, .126, .152, 'clay')


def _orchard(k):
    # The roof climbs to a high rear wall. Below the low side a bamboo
    # crossbar carries loops of persimmons, with fresh fruit still in trays.
    bay(k, -.793, .802, -.133, .738, .974, .104, 'oak')
    street_roof(k, (.004, .304, 1.026), 1.803, 1.215, .369, shed=True)
    k.box((0, .746, 1.058), (1.643, .087, .41), 'snow')
    for s in (-1, 1):
        edge = s*.762
        for (a, h), (b, t) in zip([(-.154, 1.013), (.341, 1.137)], [(.341, 1.137), (.768, 1.294)]):
            profile = [(edge, a, .922), (edge, b, .922), (edge, b, t), (edge, a, h)]
            k.extrude(profile if s > 0 else profile[::-1], (.069*s, 0, 0), 'plaster')
    k.box((0, .787, 1.239), (1.718, .092, .081), 'oak')
    badge(k, .606, -.202, .913, .26, .327)
    for x in (-.817, -.226):
        k.box((x, -.668, .501), (.048, .05, .934), 'oak')
        k.beam((x, -.697, .874), (x, -.117, .926), .042, .043, 'cut')
        k.beam((x, -.668, .644), (x, -.463, .888), .035, .034, 'oak')
    for j in range(6):
        k.box((-.522, -.645+j*.087, .902+j*.008), (.736, .059, .033), 'reed')
    k.box((-.52, -.661, .825), (.774, .047, .052), 'oak')
    for i in range(5):
        x, y = -.74+.109*i, -.668+.009*sin(i*3.)
        k.box((x, y, .619), (.012, .013, .441), 'reed')
        for j in range(4+i%2):
            z = .724-j*.089
            mat = ('spice', 'honey', 'terra')[(i+j)%3]
            upright(k, x, y, [(z-.039, .023, mat), (z, .051, mat), (z+.036, .034, mat)], 6)
    _bench(k, -.519, -.56, .614, .413, .195)
    _bench(k, .594, -.594, .453, .442, .266)
    for x, y, h in ((-.519, -.589, .195), (.593, -.586, .266)):
        upright(k, x, y, [(h, .162, 'reed'), (h+.067, .214, 'reed'),
                           (h+.074, .197, 'cut'), (h+.026, .15, 'loam')], 12)
        for i in range(9):
            a = i*tau/9
            k.dome((x+.135*cos(a), y+.135*sin(a), h+.053), .051, .069, 6,
                   'spice' if i%3 else 'honey', rings=2)
        k.dome((x, y, h+.037), .094, .117, 7, 'terra', rings=2)


def _parasols(k):
    # Open paper canopy in the sun, folded ones in a stand. Bending a rib
    # and the two halves of its panel together makes a shallow scalloped rim.
    bay(k, -.763, .209, -.323, .697, 1.159, -.273)
    hall_tiles(k, (-.292, .138, 1.182), 1.288, 1.587, .524, .147, 'jade', 2, .171, axis='y')
    k.box((.525, .698, .436), (.633, .08, .799), 'snow')
    k.box((.522, .715, .126), (.714, .138, .183), 'sill')
    k.box((.514, .712, .759), (.734, .116, .087), 'oxblood')
    k.box((.81, .696, .492), (.079, .116, .6), 'oxblood')
    screen(k, .536, .65, .399, .437, .346)
    for x in (.292, .81):
        post(k, x, .142, .034, .789, .067)
        k.box((x, .418, .765), (.067, .688, .088), 'oak')
        k.beam((x, .142, .554), (x, .37, .756), .047, .041, 'oak')
    k.box((.546, .142, .76), (.703, .092, .089), 'oxblood')
    tiles(k, (.541, .432, .817), .771, .832, .254, .082, 'slate')
    badge(k, -.61, -.389, 1.082, .247, .338)
    lamp(k, .14, -.384, 1.112, .322)
    _bench(k, .545, .402, .573, .398, .327)
    for i in range(6):
        k.beam((.335+.069*i, .238, .343), (.514+.063*i, .57, .354), .028, .022, 'reed')
    x, y = .541, -.455
    upright(k, x, y, [(.034, .14, 'sill'), (.096, .147, 'sill'), (.17, .058, 'quarry'),
                       (.179, .024, 'gold'), (1.092, .022, 'oak'), (1.124, .034, 'gold')])
    for i in range(12):
        def pleat(j, t):
            a = tau*(i+j)/12
            r = .402*t*(.94 if j == .5 else 1.)
            return x+r*cos(a), y+r*sin(a), 1.073-.229*t**1.4
        for u, v in ((0., .5), (.5, 1.)):
            for a, b, mat in ((.05, .323, 'honey'), (.323, .784, 'madder'),
                              (.784, .91, 'linen'), (.91, 1., 'wine')):
                k.sheet([pleat(u, a), pleat(u, b), pleat(v, b), pleat(v, a)], mat)
        k.beam((x, y, .647), pleat(0, .784), .014, .016, 'cut')
        k.beam(pleat(0, .323), pleat(0, 1.034), .013, .017, 'reed')
    upright(k, -.682, -.663, [(.033, .131, 'jade'), (.247, .166, 'jade'),
                              (.268, .174, 'gold'), (.271, .148, 'shade')])
    for i, cloth in enumerate(('indigo', 'honey', 'madder')):
        a = tau*i/3
        def fold(u, v, h):
            r = .065+.129*h
            return -.682+u+cos(a)*r, -.663+v+sin(a)*r, h
        tip = .712-.073*i
        turned(k, fold, [(.259, .026, 'oak'), (.372, .027, 'oak'), (.379, .085, cloth),
                         (tip-.072, .037, cloth), (tip-.033, .029, 'linen'), (tip, .017, 'gold')], 8)


def _herbalist(k):
    # The extra floor is a dry store. Stepped gables enclose it on both
    # sides, with only the narrow green hood over the dispensing counter.
    bay(k, -.739, .786, -.188, .701, 1.011, -.12, wall=1)
    for side, edge in ((-1, -.796), (1, .786)):
        fire_wall(k, edge, .26, 1.031, 1.669, .538, side)
    street_roof(k, (-.005, .26, 1.671), 1.587, 1.14, .467)
    _flue(k, .396, .517, 1.702, 2.164)
    k.box((0, .277, 1.287), (1.584, .878, .724), 'snow')
    for side in (-1, 1):
        for z in (1.035, 1.625):
            k.box((0, .277+side*.447, z), (1.598, .115, .108), 'oxblood')
        for x in (-.713, -.241, .241, .713):
            k.box((x, .277+side*.443, 1.316), (.074, .094, .536), 'oxblood')
        start = len(k.verts)
        for x in (-.472, 0., .472):
            screen(k, x, -.024, 1.151, .355, .359, paper='linen' if x else 'felt')
        for i in range(start, len(k.verts)):
            u, v, z = k.verts[i]
            k.verts[i] = -side*u, .277+side*(.44-v), z
    for x in (-.69, .737):
        post(k, x, -.501, .034, .949, .074)
        k.beam((x, -.502, .712), (x, -.237, .951), .061, .05, 'oak')
    k.box((.024, -.499, .918), (1.562, .092, .083), 'oxblood')
    tiles(k, (.013, -.398, .964), 1.639, .511, .151, .062, 'jade', hip=.205)
    lamp(k, -.54, -.535, .917, .303)
    badge(k, .61, -.559, .931, .247, .316)
    # Bronze pestle and mortar, graduated lidded jars and shallow bamboo
    # trays of dried roots. Keep the heavy mortar off the timber counter.
    x, y = -.574, -.717
    upright(k, x, y, [(.034, .154, 'sill'), (.187, .123, 'sill'),
                       (.219, .153, 'chalk'), (.226, .095, 'bronze'),
                       (.354, .171, 'copper'), (.384, .184, 'gold'),
                       (.381, .156, 'bronze'), (.264, .071, 'shade')], 12)
    k.beam((x-.033, y, .288), (x+.172, y-.055, .579), .072, .069, 'bronze', bevel=True)
    _bench(k, .456, -.434, .615, .291, .345)
    for x, h, mat in ((.26, .519, 'celadon'), (.447, .59, 'porcelain'), (.629, .495, 'jade')):
        upright(k, x, -.449, [(.345, .052, mat), (.407, .078, mat), (h-.031, .069, mat),
                              (h, .043, mat), (h+.027, .059, 'wine')], 8)
    for x in (.303, .644):
        upright(k, x, -.72, [(.033, .12, 'oak'), (.101, .157, 'reed'),
                              (.122, .158, 'cut'), (.089, .134, 'loam')])
        for i in range(7):
            a = i*tau/7
            k.beam((x+.045*cos(a), -.72+.025*sin(a), .101),
                   (x+.129*cos(a), -.72+.098*sin(a), .175-.017*(i%3)),
                   .043, .041, 'sage' if x < .4 else 'spice', bevel=True)


def _lantern_roof(k, x, y):
    # The octagonal belvedere has no main ridge. Each corner kicks up
    # above a shallow pocket; eight raised ribs meet at the copper finial.
    def point(i, r, z):
        a = (i-.5)*tau/8
        return x+r*sin(a), y-r*cos(a), z
    upright(k, x, y, [(1.075, .453, 'oak'), (1.22, .614, 'oxblood'),
                       (1.276, .631, 'cut')], 16)
    for i in range(8):
        foot = point(i, .519, 1.274)
        k.beam(foot, point(i, .519, 1.823), .064, .064, 'oxblood', bevel=True)
        k.beam(point(i, .519, 1.721), point(i+1, .519, 1.721), .089, .076, 'oxblood')
        rail(k, foot[:2], point(i+1, .519, 1.274)[:2], 1.272, 2)
        if i in (3, 4, 5):
            k.sheet([point(i, .513, 1.292), point(i+1, .513, 1.292),
                     point(i+1, .513, 1.687), point(i, .513, 1.687)], 'linen')
        else:
            u, v, z = point(i+.5, .473, 1.729)
            lamp(k, u, v, z, .257)
        def tile(u, t, dz=0.):
            r = .056+.727*t
            height = 1.776+.413*max(0., 1-t)**1.66+.127*(2*u-1)**2*t*t
            return point(i+u, r*(1-.065*sin(tau*u*.5)), height+dz)
        for j in range(4):
            u, v = j/4, (j+1)/4
            k.panel([tile(u, 1), tile(u, 1, -.057), tile(v, 1, -.057), tile(v, 1)], 'tar')
            k.panel([tile(u, 1, -.057), (x, y, 1.685), tile(v, 1, -.057)], 'oak')
            for a, b in ((0., .27), (.27, .58), (.58, 1.)):
                k.panel([tile(u, a), tile(u, b), tile(v, b), tile(v, a)], 'slate')
                if j == 0:
                    k.beam(tile(0, a), tile(0, b), .051, .059, 'coal')
        k.beam(tile(0, 1), tile(0, 1.057, .055), .054, .046, 'gold')
    upright(k, x, y, [(2.094, .093, 'coal'), (2.199, .089, 'copper'),
                       (2.224, .064, 'gold'), (2.281, .021, 'gold')])


def _lanterns(k):
    bay(k, -.77, .765, -.287, .682, 1.039, .219)
    tiles(k, (0., .182, 1.052), 1.841, 1.364, .178, .076, 'coal', detail=0, hip=.42)
    _lantern_roof(k, -.077, .175)
    badge(k, .605, -.351, .958, .267, .363)
    # Lanterns awaiting collection hang on a rail above a workbench.
    # One frame has not yet been papered.
    for x in (-.811, -.084):
        k.box((x, -.545, .54), (.046, .047, 1.014), 'oak')
        k.beam((x, -.545, .735), (x, -.269, .938), .042, .05, 'cut')
    k.box((-.447, -.544, 1.023), (.889, .051, .052), 'cut')
    for i, mat in enumerate(('madder', 'linen', 'madder')):
        x, y = -.685+i*.235, -.549
        z = .651+.074*(i%2)
        k.box((x, y, .791), (.017, .016, .488), 'gold')
        upright(k, x, y, [(z, .053, 'tar'), (z+.034, .066, 'gold'),
                          (z+.076, .108, mat), (z+.173, .104, mat),
                          (z+.228, .059, mat), (z+.251, .064, 'tar')], 8)
        k.drum((x, y, z-.114), .028, .015, .118, 6, 'honey')
    _bench(k, -.448, -.644, .675, .393, .253)
    for i in range(4):
        k.box((-.56+i*.017, -.662, .269+.032*i), (.309, .217, .032), ('linen','wine')[i%2])
    for i in range(8):
        u, v = cos(tau*i/8), sin(tau*i/8)
        for s in (-1, 1):
            k.beam((-.262+.066*u, -.703+.066*v, .379+s*.116),
                   (-.262+.108*u, -.703+.108*v, .379), .012, .012, 'reed')
    for z in (.264, .494):
        k.drum((-.262, -.703, z), .073, .073, .025, 8, 'cut')
    k.crate(.69, -.677, .033, .326, .305, .282)
    lamp(k, .69, -.677, .583, .305)


def _landscape(k):
    # The hanging scroll is actually rolled at the foot. Its ink washes
    # are cut to different silhouettes; a red seal sits clear of the hills.
    for z, r in ((.899, .018), (.334, .037)):
        k.beam((-.736, -.361, z), (-.228, -.361, z), 2*r, 2*r, 'cut', bevel=True)
    k.box((-.482, -.356, .617), (.425, .018, .561), 'indigo')
    k.box((-.482, -.365, .608), (.381, .012, .479), 'snow')
    for x, z, w, h, ink, y in ((-.56, .478, .192, .219, 'mist', -.373),
                               (-.435, .457, .21, .269, 'slate', -.375),
                               (-.582, .414, .141, .114, 'coal', -.377)):
        for side in (-1, 1):
            foot = (x+side*w*.5, y, z)
            knee = (x+side*w*.25, y, z+h*.734)
            k.sheet([(x, y, z), foot, knee, (x-.009, y, z+h)], ink)
    k.box((-.332, -.376, .433), (.039, .012, .041), 'madder')
    turned(k, lambda u, v, t: (-.584+u, -.376-t, .754+v),
           [(0., .048, 'madder'), (.006, .048, 'madder')], 12)


def _painter(k):
    # A long upstairs gallery looks across the shorter, open-sided studio.
    bay(k, -.163, .792, -.257, .716, 1.034, .291)
    balcony(k, .309, .105, 1.25, 1.702, .802, 1.053, (.304, .183, 1.233, 1.438, 1.057))
    tiles(k, (.309, .111, 1.702), 1.191, 1.598, .416, .139,
          'jade', detail=2, axis='y', hip=.179, gilt=True)
    badge(k, .608, -.348, .978, .234, .314)
    lamp(k, .031, -.466, 1.663, .263)
    lamp(k, .566, -.466, 1.663, .263)
    # A window facing the easel; leave a return between the two roofs.
    k.box((-.49, .674, .489), (.638, .097, .903), 'snow')
    k.box((-.493, .674, .125), (.727, .156, .186), 'sill')
    k.box((-.495, .695, .887), (.741, .124, .087), 'oxblood')
    k.box((-.797, .681, .542), (.092, .133, .697), 'oxblood')
    screen(k, -.498, .621, .339, .482, .395, wood='oxblood')
    for x in (-.798, -.17):
        post(k, x, -.337, .034, .934, .079)
        k.box((x, .175, .918), (.074, 1.112, .095), 'oxblood')
        k.beam((x, -.336, .669), (x, -.092, .896), .043, .051, 'oak')
    k.box((-.483, -.332, .923), (.743, .091, .084), 'tar')
    tiles(k, (-.534, .168, .972), .822, 1.435, .295, .061, 'coal', axis='y')
    _landscape(k)
    _bench(k, -.493, -.637, .646, .374, .282)
    k.box((-.536, -.66, .29), (.272, .227, .016), 'linen')
    upright(k, -.295, -.637, [(.281, .049, 'celadon'), (.412, .061, 'porcelain'),
                               (.421, .05, 'celadon'), (.413, .043, 'shade')], 8)
    for i in range(3):
        k.beam((-.314+.019*i, -.635, .399), (-.365+.069*i, -.63, .647-.037*i),
               .014, .017, 'cut')
    upright(k, -.725, -.679, [(.282, .067, 'coal'), (.309, .068, 'coal'),
                               (.323, .054, 'slate'), (.316, .047, 'shade')], 8)
    k.beam((-.725, -.686, .331), (-.534, -.57, .307), .022, .019, 'reed')
    upright(k, .728, -.644, [(.034, .127, 'sill'), (.23, .162, 'jade'),
                              (.246, .161, 'chalk'), (.231, .14, 'loam')])
    flowering_branch(k, .728, -.644, .237)


def build(k, variant):
    {'tier1b': _woodshed, 'tier1c': _spinner, 'tier1d': _orchard, 'v4': _parasols,
     'tier3b': _herbalist, 'tier3c': _lanterns, 'tier3d': _painter}[variant](k)

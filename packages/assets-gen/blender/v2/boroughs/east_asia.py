"""Xuanyao · streets inside the walls. +Y is the far end of each plot."""
from math import pi, sin, cos

from beacon_jade_ceramic import hall_tiles
from east_asia_lane import balcony, bay, fire_wall, flowering_branch, rail, tea_set
from east_asia_roofs import badge, lamp, post, screen, tiles
from jade_lanes_joinery import street_roof, upright


def _flue(k, x, y, foot, top):
    k.box((x, y, (foot+top)/2), (.158, .147, top-foot), 'brick')
    k.box((x, y, top-.055), (.204, .182, .077), 'sill')
    k.box((x, y, top-.009), (.129, .118, .018), 'shade')


def _bench(k, x, y, w, d, h):
    for side in (-1, 1):
        k.box((x+side*w*.352, y, .038+(h-.038)/2), (.051, d*.819, h-.038), 'oak')
    k.box((x, y, h-.023), (w, d, .046), 'cut')


def _cookhouse(k):
    # The old kitchen predates the tiled shops. A sunken iron wok and a bamboo
    # steamer share a fire; a low drying screen borrows the warmer outer wall.
    bay(k, -.772, .698, -.133, .767, .932, .015, 'oak')
    hall_tiles(k, (0, .312, .938), 1.788, 1.207, .433, .077, 'slate', 1, .181)
    badge(k, .508, -.198, .865, .242, .324)
    x, y = -.567, -.536
    upright(k, x, y, [(.031, .23, 'brick'), (.119, .248, 'brick'), (.333, .23, 'brick'),
                        (.349, .266, 'sill'), (.391, .269, 'sill')], 10)
    k.box((x, -.766, .12), (.176, .041, .156), 'shade')
    k.arch((x, -.778, .19), .091, .037, .038, 'brick', n=7)
    k.box((x, -.794, .108), (.141, .021, .028), 'spice')
    upright(k, x, y, [(.385, .116, 'iron'), (.444, .187, 'iron'), (.46, .179, 'tar'),
                        (.471, .132, 'reed'), (.542, .141, 'reed'), (.556, .144, 'cut'),
                        (.579, .067, 'straw')])
    k.beam((x+.108, y, .432), (x+.269, y-.119, .507), .029, .033, 'oak')
    _flue(k, -.712, -.351, .274, 1.191)
    for u in (-.826, -.32):
        k.box((u, -.807, .414), (.047, .048, .762), 'oak')
        k.beam((u, -.809, .584), (u, -.592, .8), .038, .037, 'cut')
    k.box((-.836, -.47, .406), (.069, .655, .743), 'lime')
    k.box((-.821, -.47, .105), (.114, .662, .139), 'brick')
    tiles(k, (-.568, -.535, .811), .709, .738, .221, .031, 'reed', detail=0)
    for x, y, r, h, mat in ((.388, -.369, .082, .143, 'clay'), (.565, -.389, .092, .238, 'reed'),
                            (.711, -.401, .064, .15, 'loam')):
        k.pot(x, y, .036, r, h, mat)
    for i in range(8):
        k.box((.858, -.756+i*.112, .235), (.045, .083, .343+.038*(i%3)), 'cut')
    k.box((.837, -.351, .263), (.054, .944, .049), 'oak')
    _bench(k, .543, -.689, .394, .269, .175)
    upright(k, .533, -.692, [(.175, .119, 'reed'), (.236, .161, 'reed'),
                                (.244, .145, 'cut'), (.193, .123, 'oak')], 10)
    for i in range(7):
        a = i*2*pi/7
        k.drum((.533+.095*cos(a), -.692+.095*sin(a), .195),
               .045, .023, .068+.015*(i%3), 6, 'straw' if i % 3 else 'spice')


def _potter(k):
    # A stepped white gable shields the kiln. The potter throws a vessel in
    # the open bay, with bisque below the shelf and glazed ware above.
    bay(k, -.804, .724, -.159, .738, 1.036, .046, wall=1)
    street_roof(k, (-.076, .297, 1.077), 1.636, 1.21, .459)
    # Close the kiln gable behind the overhanging bargeboard.
    k.extrude([(-.846, -.213, 1.012), (-.846, .788, 1.012),
               (-.846, .297, 1.566)], (.086, 0, 0), 'snow')
    for sign in (-1, 1):
        k.beam((-.857, .298, 1.476), (-.857, .298+sign*.323, 1.036), .05, .056, 'oak')
    k.box((-.847, .298, 1.285), (.061, .067, .456), 'oxblood')
    fire_wall(k, .724, .296, 1.064, 1.073, .5304, 1)
    _flue(k, .422, .449, 1.076, 1.614)
    for x in (-.826, -.331):
        post(k, x, -.778, .032, .843, .066)
    k.box((-.58, -.774, .811), (.62, .1, .085), 'tar')
    tiles(k, (-.581, -.502, .852), .687, .862, .228, .051, 'slate', axis='y', hip=.208)
    k.box((-.798, -.472, .298), (.071, .639, .551), 'plaster')
    k.box((-.579, -.311, .441), (.502, .189, .043), 'cut')
    for x in (-.791, -.379):
        k.box((x, -.285, .26), (.041, .059, .438), 'oak')
    for x, h, mat in ((-.721, .143, 'jade'), (-.567, .223, 'porcelain'), (-.418, .134, 'slate')):
        k.pot(x, -.324, .462, .065, h, mat)
    upright(k, -.583, -.653, [(.033, .179, 'sill'), (.079, .166, 'quarry'),
                                (.108, .067, 'oak'), (.232, .047, 'oak'),
                                (.248, .167, 'oak'), (.283, .173, 'cut')], 12)
    k.pot(-.583, -.653, .283, .105, .204, 'clay')
    k.box((.777, -.532, .212), (.123, .651, .352), 'snow')
    tiles(k, (.777, -.531, .413), .231, .728, .11, .017, detail=0, axis='y')
    k.pot(.451, -.719, .034, .136, .295, 'clay')
    k.pot(.58, -.478, .036, .102, .222, 'porcelain')
    badge(k, .432, -.224, .956, .263, .365)
    lamp(k, -.167, -.216, .96, .252)


def _dyers(k):
    # A through-lit working bay in the long wing; the closed room starts
    # beyond the dye bath. Leave the left approach clear of the drying rack.
    bay(k, -.806, .079, -.035, .765, 1.037, -.192, 'oak', deep=.192)
    tiles(k, (-.36, .418, 1.051), 1.18, 1.019, .322, .073, 'slate')
    k.box((.477, .372, .112), (.796, .855, .167), 'sill')
    k.box((.478, .726, .648), (.708, .097, .998), 'snow')
    k.box((.797, .34, .628), (.093, .811, 1.054), 'snow')
    k.box((.474, .154, .614), (.67, .094, 1.007), 'shade')
    screen(k, .843, .373, .466, .453, .393, side=1)
    screen(k, .473, .101, .522, .465, .352, paper='felt')
    k.box((.476, .767, .222), (.721, .067, .131), 'oxblood')
    k.box((.476, .767, 1.072), (.721, .067, .115), 'oxblood')
    for x in (.138, .811):
        k.box((x, .031, 1.103), (.091, 1.523, .095), 'oxblood')
        for y in (-.691, .038, .72):
            if y == -.691:
                post(k, x, y, .033, 1.097, .079)
            else:
                k.box((x, y, .581), (.112, .097, 1.102), 'oxblood')
        k.beam((x, -.69, .81), (x, -.429, 1.082), .054, .051, 'oak', bevel=True)
    k.box((.47, -.697, 1.062), (.816, .126, .124), 'tar')
    hall_tiles(k, (.459, .002, 1.181), .972, 1.838, .442, .143, 'coal', 2, .209, axis='y')
    badge(k, .329, -.751, 1.045, .247, .332)
    k.box((.508, -.347, .977), (.66, .056, .052), 'cut')
    for i, (x, y) in enumerate(((.476, -.501), (-.661, -.441))):
        upright(k, x, y, [(.034, .129, 'oak'), (.272, .164, 'cut'), (.279, .171, 'tar'),
                           (.31, .171, 'tar'), (.319, .15, 'cut'), (.281, .14, 'bluecloth')], 12)
        k.beam((x+.08, y, .261), (x+.173, y-.118, .574), .021, .026, 'reed')
    # Wet lengths drape from the beam into the bath; on the opposite rack
    # a folded selvage and a pale reverse distinguish dried bolts.
    for x in (-.857, -.439):
        k.box((x, -.414, .448), (.054, .061, .834), 'tar')
        k.beam((x, -.414, .55), (x, -.726, .035), .039, .05, 'oak')
    k.box((-.648, -.414, .853), (.548, .053, .056), 'cut')
    for x, y, top, width, drop, cloth in [(-.739, -.414, .86, .179, .439, 'indigo'),
                                     (-.558, -.414, .86, .14, .367, 'linen'),
                                     (.47, -.347, .985, .178, .713, 'bluecloth')]:
        _bolt(k, x, y, top, width, drop, cloth)
    k.crate(.656, -.808, .035, .245, .193, .166)
    k.pot(.271, -.783, .036, .097, .186, 'jade')


def _bolt(k, x, y, z, w, drop, mat):
    def point(u, t):
        return (x+w*(u-.5)+.031*t*t, y-.033-.142*t*t+.028*sin(7.7*u+2*t),
                z+.018-drop*t+.026*t*cos(6*u))
    for i in range(4):
        a, b = i/4, (i+1)/4
        for start, end in ((0., .42), (.42, .86), (.86, .925), (.925, 1.)):
            k.sheet([point(a, start), point(a, end), point(b, end), point(b, start)],
                    'honey' if start == .86 else mat)


def _teahouse(k):
    # A deep tea balcony replaces the little closed roof lantern. Customers
    # sit at street height under the striped outdoor shade.
    bay(k, -.783, .727, -.274, .724, 1.036, -.059)
    balcony(k, -.314, .118, 1.271, 1.713, .864, .886, (-.024, .24, 1.807, 1.326, 1.053))
    tiles(k, (-.314, .195, 1.713), 1.205, 1.25, .389, .116, 'coal', detail=2, gilt=True)
    # A second tray and low seats occupy the sheltered upstairs room.
    k.box((-.328, -.018, 1.353), (.35, .182, .114), 'oak')
    k.box((-.328, -.018, 1.409), (.393, .207, .029), 'cut')
    tea_set(k, -.328, -.005, 1.424)
    for x in (-.601, -.064):
        k.box((x, -.015, 1.326), (.117, .187, .067), 'wine')
    for x in (.245, .854):
        k.box((x, -.854, .425), (.056, .053, .789), 'oak')
        k.beam((x, -.861, .809), (x, -.268, .969), .042, .053, 'oak')
    k.box((.554, -.849, .807), (.688, .062, .059), 'cut')
    for i in range(3):
        k.cloth((.323+i*.226, -.567, .994), .226, .61, .172, .042,
                'linen' if i == 1 else 'honey', 'reed')
    _bench(k, .554, -.603, .433, .223, .331)
    for y in (-.816, -.414):
        _bench(k, .543, y, .348, .112, .184)
    tea_set(k, .554, -.587, .331)
    lamp(k, -.748, -.328, .988, .31)
    badge(k, -.456, -.341, .974, .251, .372)
    upright(k, -.612, -.662, [(.034, .157, 'sill'), (.22, .197, 'jade'), (.243, .207, 'stone'),
                               (.258, .174, 'chalk'), (.226, .15, 'loam')])
    flowering_branch(k, -.612, -.662, .234)


def _manor(k):
    # The garden gate is an actual circular opening, not a roundel on a door.
    bay(k, -.768, .768, .038, .788, 1.037, 0.)
    balcony(k, .024, .396, 1.243, 1.691, 1.123, .681, (0, .364, 1.793, 1.116, 1.043))
    tiles(k, (.024, .451, 1.691), 1.537, .921, .419, .125, 'slate',
          detail=2, gilt=True, hip=.218)
    for y in (-.683, -.242):
        for x in (-.807, -.491):
            post(k, x, y, .032, .783, .061)
    k.box((-.646, -.405, .069), (.388, .618, .064), 'sill')
    rail(k, (-.806, -.69), (-.806, -.193), .064, 5)
    tiles(k, (-.644, -.413, .796), .552, 1.024, .248, .046, 'moss_tile', axis='y', detail=0)
    for side in (-1, 1):
        lamp(k, side*.39, .037, 1.653, .248)
        lamp(k, side*.489, -.852, .886, .285)
        x = side*.735
        k.box((x, -.699, .240), (.339, .098, .418), 'snow')
        k.box((x, -.699, .456), (.366, .172, .065), 'coal')
        for j in range(10):
            # Half-round voussoirs cut directly from the plaster face.
            def edge(i, r):
                a = (-.324+.824*i/10)*pi
                return side*r*cos(a), -.636, .39+r*sin(a)
            p, q = edge(j, .403), edge(j+1, .403)
            out = side*.569
            face = [p, (out, p[1], p[2]), (out, q[1], q[2]), q]
            k.extrude(face if side > 0 else face[::-1], (0, -.157, 0), 'snow')
            trim = [edge(j, .381), edge(j, .454), edge(j+1, .454), edge(j+1, .381)]
            k.extrude(trim if side > 0 else trim[::-1], (0, -.186, 0), 'sill')
    k.box((0, -.705, .847), (1.146, .188, .126), 'snow')
    k.box((0, -.746, .903), (1.207, .223, .076), 'oxblood')
    tiles(k, (0, -.733, .941), 1.224, .442, .216, .061, 'jade', hip=.184, detail=0)
    badge(k, .698, -.798, .454, .23, .262)
    k.box((.84, -.307, .246), (.119, .794, .422), 'snow')
    k.box((.845, -.304, .46), (.157, .819, .058), 'coal')
    flowering_branch(k, .549, -.369, .056)
    for i in range(3):
        k.box((0, -.881 + i*.253, .059), (.475, .224, .024), 'quarry')


def build(k, role, variant):
    if role == 'market':
        from east_asia_lane_market import market
        market(k)
    elif role == 'house':
        {'tier1': _cookhouse, '': _potter, 'v2': _dyers, 'v3': _teahouse, 'tier3': _manor}[variant](k)
    elif role == 'town_center':
        from east_asia_civic import town
        town(k, variant)
    else:
        raise ValueError(role)

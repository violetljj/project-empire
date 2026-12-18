"""Xuanyao's joiners and the reed-working masons of the solar terraces."""
from math import cos, sin, tau

import east_asia_roofs as xu
import meso_sun_stone as sun
from works import wheel, logs, planks, winch, boulder


def _saw(k, x, y, z, span, metal='iron'):
    """A thin crosscut saw. Its teeth and the daylight under them read from the street."""
    k.box((x, y, z+.115), (span+.076, .071, .066), 'cut')
    for sign in (-1, 1):
        k.box((x+sign*span/2, y, z+.056), (.041, .067, .225), 'oak')
    k.box((x, y, z+.028), (span, .019, .056), metal)
    for i in range(11):
        u = x+span*(i/11-.5)
        k.sheet([(u, y, z), (u+span*.09, y, z), (u+span*.059, y, z-.042)], metal)


def _palette_roof(k, at, w, d, rise, sweep, detail=1):
    """Green hip tiles framing a cooler, quieter slate field."""
    mark = len(k.mats)
    xu.tiles(k, at, w, d, rise, sweep, 'slate', detail=detail, hip=.224, gilt=True)
    for i in range(mark, len(k.mats)):
        if k.mats[i] != 'slate':
            continue
        face = k.faces[i]
        x = abs(sum(k.verts[j][0]-at[0] for j in face)/len(face))
        y = abs(sum(k.verts[j][1]-at[1] for j in face)/len(face))
        if x > w*.5 - .224*min(w, d)*(1-2*y/d):
            k.mats[i] = 'jade'


def _trestle(k, x, y, z, top, width):
    for s in (-1, 1):
        k.beam((x, y+s*width*.42, z+.01), (x, y+s*.075, top),
               .065, .073, 'oak')
    k.box((x, y, top), (.09, width, .075), 'cut')
    k.box((x, y, z+(top-z)*.4), (.083, width*.75, .038), 'tar')


def _lathe_hall(k):
    _palette_roof(k, (0, .18, 1.26), 1.842, 1.187, .442, .136, 2)
    for y in (-.212, .576):
        k.box((0, y, 1.198), (1.654, .112, .129), 'oxblood')
        k.box((0, y-.003, 1.223), (1.738, .119, .017), 'gold')
        for s in (-1, 1):
            x = s*.676
            xu.post(k, x, y, .037, 1.163, .108, ornate=y < 0)
            k.drum((x, y, .037), .153, .121, .153, 8, 'quarry')
            if y < 0:
                k.box((x, .18, 1.176), (.095, 1.046, .078), 'oak')
    # Gold lattice and an amber lamp above the drive; leave the other bay open.
    xu.screen(k, 0, -.248, 1.073, .381, .119, paper='gold', wood='oxblood')
    xu.lamp(k, .658, -.308, 1.125, .281)
    xu.badge(k, -.683, -.331, 1.105, .233, .374)
    for x in (-.511, .512):
        _trestle(k, x, .003, .037, .406, .432)
        k.box((x, .003, .523), (.078, .137, .212), 'oak')
    for s in (-1, 1):
        k.box((0, .003+s*.138, .455), (1.18, .105, .081), 'tar')
    winch(k, (0, .003, .607), .105, .904)
    k.beam((-.602, .003, .607), (.577, .003, .607), .053, .053, 'iron')
    wheel(k, (-.578, .003, .607), .163, .048, 10, axis='x')
    _saw(k, -.008, .179, .751, .786)
    for x in (-.4, .385):
        k.box((x, .179, .591), (.043, .051, .306), 'oak')
    k.box((0, .601, .394), (1.281, .061, .074), 'oak')
    for x in (-.397, .364):
        k.beam((x, .585, .427), (x*.51, .585, 1.17), .042, .044, 'cut')
    for x in (-.351, .339):
        k.box((x, -.135, .517), (.041, .139, .182), 'iron')
        k.beam((x, -.132, .58), (x, -.033, .679), .025, .033, 'cut')
    logs(k, (-.462, -.66, .04), .838, .082, 3)
    for x in (.142, .715):
        k.box((x, -.683, .075), (.079, .472, .075), 'tar')
    planks(k, (.436, -.683, .112), .78, .332, 5)
    k.shrub(.805, -.428, .038, .117, 'herb')
    k.crate(.062, .617, .037, .427, .306, .283)


def _saw_loft(k):
    """A tall two-storey wheel house. The saw carriage feeds out of the low east wing."""
    x = -.376
    sun.taper(k, x, .17, .037, .98, 1.119, .27, 'stone', .033, .078)
    sun.coping(k, x, -.324, .288, .932, .18, .058, 4, 'quarry')
    xu.stairs(k, x, -.927, .567, .519, .338, 4)
    _palette_roof(k, (x, .171, 1.474), 1.094, 1.377, .373, .118)
    _palette_roof(k, (.508, .253, .933), .863, 1.243, .282, .081)
    for y in (-.208, .589):
        for s in (-1, 1):
            xu.post(k, x+s*.37, y, .301, 1.353, .083)
        k.box((x, y, 1.382), (.932, .087, .09), 'oxblood')
        xu.post(k, .787, y+.043, .037, .859, .081)
        k.box((.376, y+.043, .856), (.988, .084, .085), 'oak')
        k.beam((.787, y+.043, .577), (.595, y+.043, .828), .066, .056, 'oxblood')
    for s in (-1, 1):
        k.box((x+s*.37, .191, 1.394), (.085, 1.03, .12), 'oak')
        k.beam((x+s*.37, -.211, .383), (x, -.206, .74), .068, .067, 'oak')
    xu.screen(k, x, -.233, 1.118, .644, .19)
    xu.screen(k, -.754, .19, .724, .683, .525, side=-1)
    k.beam((-.743, -.185, .333), (-.743, .195, .716), .071, .052, 'oak')
    k.box((-.864, .169, .27), (.073, .964, .064), 'quarry')
    xu.badge(k, .697, -.251, .816, .202, .308)
    k.beam((x, -.406, .747), (x, .632, .747), .081, .081, 'tar')
    wheel(k, (x, -.331, .747), .345, .091, 16, 'oak', 'cut', teeth=True)
    wheel(k, (x+.462, -.338, .703), .104, .066, 9, 'oxblood', 'gold')
    k.beam((x+.462, -.38, .706), (.214, -.413, .49), .048, .04, 'iron')
    for v in (-.606, .36):
        _trestle(k, .486, v, .037, .243, .339)
        k.box((.47, v, .272), (.61, .107, .065), 'tar')
    for u in (.203, .724):
        k.box((u, -.19, .342), (.069, 1.349, .11), 'oak')
    logs(k, (.456, -.232, .328), 1.338, .098, 2, axis='y')
    _saw(k, .465, -.443, .634, .52)
    for u in (.203, .724):
        k.box((u, -.442, .488), (.064, .079, .324), 'cut')
    planks(k, (-.825, -.671, .037), .549, .212, 5, axis='y')
    k.pot(.866, -.65, .037, .092, .209)


def _shaft(k):
    """Ragged cutaway: a dark well inside individual voussoirs, lower on the near side."""
    x, y, n = -.264, -.334, 13
    def point(i, band):
        a = tau*i/n
        t = .016*cos(a*5)
        r = (.383, .425, .599, .642)[band] + t
        z = .238+.133*sin(a)+.035*cos(3*a)
        return x+r*cos(a), y+.846*r*sin(a), (.04, z, z+.036, .037)[band]
    k.drum((x, y, .037), .429, .423, .014, 16, 'shade')
    for i in range(n):
        a, b = ([point(j, t) for t in range(4)] for j in (i-.494, i+.494))
        for j in range(3):
            k.panel([a[j], a[j+1], b[j+1], b[j]],
                    ('shade', ('stone', 'quarry', 'sill')[i % 3], 'stone')[j])
        k.panel(a[::-1], 'sill')
        k.panel(b, 'sill')
    # The last three rungs catch the light above the shaft.
    for u in (-.104, .104):
        k.beam((x+u, -.126, .057), (x+u, .03, .475), .034, .036, 'tar')
    for i in range(3):
        k.box((x, -.108+i*.039, .151+i*.106), (.246, .031, .028), 'cut')


def _balance(k):
    _shaft(k)
    sun.taper(k, .427, .426, .037, .921, .901, .299, 'stone', .083, .129)
    for x, y, r, m in [(.672, -.114, .236, 'quarry'), (.489, -.289, .14, 'sill'),
                       (.272, .729, .203, 'stone'), (.739, .617, .203, 'quarry'),
                       (.552, -.562, .132, 'stone'), (.711, -.548, .083, 'gold'),
                       (-.459, .436, .178, 'quarry'), (-.603, .317, .11, 'stone')]:
        boulder(k, (x, y, .036), r, m)
    # One solid mortise, and two wide outriggers braced against the rock.
    x, y = .285, .135
    k.drum((x, y, .321), .225, .178, .295, 7, 'quarry')
    k.box((x, y, 1.211), (.173, .17, 1.392), 'oak')
    for t in (-1, 1):
        k.beam((x+t*.261, y-t*.237, .309), (x, y, 1.325), .096, .109, 'tar')
    for z in (.628, 1.19, 1.274, 1.741):
        k.box((x, y, z), (.229, .222, .049), 'cut' if z < 1.3 else 'iron')
    a, b = (-.811, .004, 1.737), (.89, .194, 1.469)
    k.beam(a, b, .123, .13, 'oak', True)
    k.beam((x, y, 1.146), (-.414, .049, 1.67), .077, .096, 'cut')
    k.beam(a, (x, y, 1.841), .022, .023, 'gold')
    k.beam((x, y, 1.841), b, .022, .023, 'gold')
    wheel(k, (-.716, -.063, 1.722), .112, .059, 9, 'iron', 'gold')
    winch(k, (.313, -.102, 1.053), .089, .317)
    k.beam((.277, -.18, 1.05), (-.692, -.083, 1.814), .022, .022, 'tar')
    for x0, h in ((-.582, 1.702), (.65, 1.505)):
        k.box((x0, .09+.11*x0, h), (.068, .159, .154), 'iron')
    for u in (.117, .51):
        k.beam((u, -.102, 1.047), (x, y, .947), .055, .056, 'oak')
    k.beam((.313, .064, .911), (.313, -.119, .902), .046, .052, 'oak')
    xu.badge(k, .314, -.117, .912, .228, .311)
    wheel(k, (.551, -.098, 1.053), .138, .046, 10, 'oak', 'cut', 'x')
    k.beam((.461, -.098, 1.053), (.601, -.098, 1.053), .039, .041, 'iron')
    # Box of masonry counterweights, hanging free of the rear crag.
    k.box((.718, .185, .842), (.422, .412, .076), 'tar')
    for s in (-1, 1):
        k.beam((.718+s*.195, .185-s*.167, .857), (.77, .172, 1.504), .023, .025, 'cut')
        k.box((.718+s*.102, .185, .979), (.194, .309, .208), 'sand')
    k.box((.718, .185, 1.154), (.366, .256, .126), 'quarry')
    k.box((.718, .185, .986), (.412, .324, .036), 'gold')
    cx, cy = -.732, -.073
    k.beam((cx, cy, 1.722), (cx, cy, 1.128), .028, .025, 'cut')
    k.drum((cx, cy, .66), .121, .189, .218, 10, 'tar')
    for z, r in ((.691, .143), (.851, .192)):
        k.drum((cx, cy, z), r, r, .026, 10, 'iron')
    for i in range(3):
        u, v = cos(i*tau/3), sin(i*tau/3)
        k.beam((cx, cy, 1.146), (cx+.18*u, cy+.18*v, .851), .018, .02, 'iron')
        boulder(k, (cx+.084*u, cy+.078*v, .852), .062+i*.008, ('gold','stone','sand')[i])
    # Ore barrow, stone spalls and a grounded brace on the back of the mast.
    k.beam((.558, .674, .344), (.292, .14, 1.416), .091, .092, 'oak')
    k.crate(.352, -.728, .037, .357, .307, .166)
    for i, (x0, y0, z0, r) in enumerate([
            (.258, -.763, .18, .058), (.379, -.747, .19, .065), (.346, -.677, .199, .076),
            (.617, -.761, .037, .065), (.002, .475, .037, .19), (.083, .625, .278, .13),
            (.715, .699, .284, .146), (.532, .481, .329, .104), (.68, .57, .305, .182)]):
        boulder(k, (x0, y0, z0), r, ('stone', 'sand', 'quarry', 'gold')[i % 4])
    k.shrub(.744, -.321, .037, .156, 'herb')
    k.shrub(-.767, .21, .037, .122, 'blossom')


def _cane(k, x, y, z, top, r=.04):
    k.drum((x, y, z), r, .81*r, top-z, 7, 'cut')
    for u in (z+.122, (z+top)*.5, top-.098):
        k.drum((x, y, u), 1.22*r, 1.21*r, .035, 6, 'oak')
    k.drum((x, y, top-.058), 1.16*r, 1.21*r, .031, 6, 'straw')


def _mat(k, a, b, delta, n=14):
    """Reed bundles with split, rounded ends, cut along a wavering line."""
    def point(t, h, curl=0.):
        x, y, z = [u+(v-u)*t+d*h for u, v, d in zip(a, b, delta)]
        return x, y-curl, z+curl-4*t*(1-t)*.038

    for j in range(n):
        low = -.051*cos(4*j)
        p, q, m = point(j/n, low), point((j+1)/n, low), point((j+.5)/n, low, .019)
        r, s = point(j/n, 1.), point((j+1)/n, 1.)
        mat = 'straw' if j % 7 == 2 else 'reed'
        k.panel([p, m, s, r], mat)
        k.panel([m, q, s], mat)
        k.panel([p, q, m], 'cut')
        k.panel([p, r, s, q], 'oak')
    for i in range(3):
        k.beam(point(i/3, .041, -.023), point((i+1)/3, .041, -.023), .043, .048, 'cut')


def _skids(k):
    """Canoe runners and four overlapping shed mats, stepped up the loading ramp."""
    for s in (-1, 1):
        x = s*.515
        k.box((x, 0, .092), (.106, 1.463, .109), 'oak')
        for t in (-1, 1):
            k.beam((x, t*.712, .092), (x, t*.838, .145), .105, .105, 'oak')
            k.beam((x, t*.831, .139), (x, t*.918, .266), .093, .086, 'cut', True)
        k.box((x, .003, .216), (.094, 1.314, .151), 'oxblood')
        for y in (-.539, .019, .574):
            top = .927+(y+.684)*.51+x*.123
            _cane(k, x, y, .137, top, .054)
            k.beam((x, y, top-.215), (x*.556, y, top-.081), .045, .048, 'cut')
            if s > 0:
                k.beam((-x-.109, y, top-.192), (x+.112, y, top-.056), .069, .065, 'oak')
                k.box((0, y, .264), (1.316, .101, .092), 'oak')
        k.beam((x, -.686, .859+x*.123), (x, .794, 1.55+x*.123), .073, .074, 'cut')
    for j in range(7):
        k.box((0, (j-3)*.195, .33), (1.239, .188, .055), 'cut' if j % 3 else 'oak')
    for i in range(4):
        y, z = -.711+.351*i, .963+.189*i
        _mat(k, (-.734, y, z-.071), (.733, y, z+.073), (0., .456, .154), 19)
    # A short shade flap hangs in front of the cutting cradle.
    _mat(k, (-.526, -.751, .673), (-.074, -.751, .721), (0., .084, .227), 7)
    sun.banner(k, -.285, -.755, .702, .331, .178)
    logs(k, (.192, .07, .357), 1.221, .086, 3, 'y')
    planks(k, (-.273, .159, .358), .831, .276, 4, 'y')
    sun.basket(k, -.28, -.481, .358, .138, 'cut')
    wheel(k, (-.668, -.055, .591), .233, .077, 12, 'tar', 'cut', 'x')
    k.beam((-.749, -.055, .591), (-.311, -.055, .591), .056, .055, 'tar')
    for u in (-.477, .467):
        k.beam((-.515, u, .351), (-.62, -.055, .587), .054, .049, 'oak')
    _saw(k, .191, -.563, .716, .527, 'sill')
    for u in (-.071, .455):
        k.box((u, -.561, .532), (.046, .05, .342), 'oak')
    sun.agave(k, .747, .454, .037, .181)
    planks(k, (.799, -.326, .037), .941, .229, 2, 'y')


def _sail(k):
    """A high linen awning, bellied between three short spars and one mast."""
    def point(s, t):
        h = (1-t)*(1.263-.132*s)+t*(1.886-.51*s)
        return (-.733+1.314*s+.063*t, -.233+.928*t+.063*s,
                h-.329*s*(1-s)-.463*t*(1-t)+.015*sin(12*s+3*t))

    for s in (0, 1):
        for t in (0, 1):
            x, y, z = point(s, t)
            _cane(k, x, y, .037, z+.107, .048 if t else .039)
        k.beam(point(s, 0), point(s, 1), .041, .041, 'oak')
    for i in range(8):
        a, b = i/8, (i+1)/8
        for j in range(4):
            p, q = j/4, (j+1)/4
            k.sheet([point(a, p), point(b, p), point(b, q), point(a, q)],
                    'madder' if i in (0, 7) else ('honey' if i == 1 else 'linen'))
        for t in (0, 1):
            k.beam(point(a, t), point(b, t), .03, .034, 'cut')
        x, y, z = point((a+b)/2, 0)
        k.sheet([point(a, 0), (x, y-.018, z-.077), point(b, 0)], 'spice' if i % 2 else 'wine')
        for t in (.08, .939):
            corners = [point(a,t), point((a+b)/2, t+(.12 if t < .5 else -.097)), point(b,t)]
            k.sheet([(x, y, h+.011) for x,y,h in corners], 'spice' if i % 2 else 'madder')


def _terrace(k):
    """A raked shade sail over a timber loft; a second saw bench on the street."""
    sun.taper(k, -.086, .294, .037, 1.639, 1.117, .389, 'lime', .066, .087)
    sun.taper(k, -.086, .294, .426, 1.56, 1.043, .079, 'chalk', -.024, .086)
    sun.stairs(k, -.41, -.912, .037, .386, .67, .468, 4, .066)
    _sail(k)
    for x in (-.475, .292):
        _trestle(k, x, .286, .505, .712, .482)
    for y in (.101, .479):
        k.box((-.087, y, .742), (1.254, .105, .091), 'tar')
    planks(k, (-.09, .254, .785), 1.116, .399, 4)
    k.beam((-.686, .687, .698), (-.338, .675, 1.637), .069, .071, 'cut')
    k.beam((-.654, .704, 1.604), (.645, .759, 1.179), .069, .067, 'oak')
    sun.banner(k, -.572, -.229, 1.17, .249, .319)
    for x in (.065, .717):
        _trestle(k, x, -.575, .047, .264, .487)
    logs(k, (.392, -.575, .301), .958, .102, 2)
    _saw(k, .374, -.773, .498, .733, 'coal')
    for u in (.008, .741):
        k.box((u, -.757, .381), (.057, .061, .316), 'oak')
    k.beam((-.764, .429, .612), (-.645, .694, 1.138), .046, .059, 'oak')
    wheel(k, (-.808, .273, .765), .233, .073, 11, 'oak', 'cut', 'x', True)
    k.beam((-.905, .273, .765), (-.462, .273, .765), .077, .081, 'iron')
    k.pot(-.784, -.625, .037, .134, .295)
    sun.basket(k, -.693, -.421, .037, .119, 'cut')
    sun.coping(k, .133, -.212, .478, .589, .112, .096, 4, 'lime')
    k.beam((-.695, .689, 1.61), (-.697, -.194, 1.106), .063, .055, 'oak')
    k.beam((-.737, -.164, .991), (-.709, .697, .663), .064, .059, 'cut')
    k.box((-.808, .291, .355), (.158, 1.028, .078), 'chalk')
    for i in range(3):
        x, y = -.679+i*.418, .817
        k.beam((x, y, .48), (x+.028, .687, 1.272-.103*i), .05, .067, 'cut')
    sun.agave(k, .759, .525, .037, .16)
    k.crate(.847, .068, .037, .225, .309, .257)


def _disc(k, x, y, z):
    """A solid copper-faced grinding stone. Small repaired sections of the rim."""
    def ring(r, dy):
        return [(x+r*cos(i*tau/18), y+dy, z+r*sin(i*tau/18)) for i in range(18)]

    back = ring(.419, .106)
    k.panel(back[::-1], 'sill')
    for r, dy, m in [(.456, .074, 'sill'), (.456, -.083, 'stone'), (.415, -.109, 'copper'),
                     (.385, -.117, 'jade'), (.364, -.116, 'copper'), (.142, -.109, 'copper'),
                     (.115, -.15, 'gold')]:
        face = ring(r, dy)
        for j in range(18):
            mat = 'quarry' if j in (5, 6, 14) and m == 'stone' else m
            k.panel([back[j-1], back[j], face[j], face[j-1]], mat)
        back = face
    k.panel(back, 'tar')
    for j in range(9):
        a = j*tau/9
        k.panel([(x+r*cos(a+t), y-.121, z+r*sin(a+t)) for t, r in
                 [(-.06, .187), (0., .342), (.06, .187), (0., .149)]],
                'jade' if j % 3 else 'gold')


def _mill(k):
    sun.taper(k, .021, .126, .037, 1.684, 1.398, .338, 'lime', .036, .081)
    sun.taper(k, .021, .126, .375, 1.636, 1.352, .091, 'chalk', -.039, .049)
    sun.stairs(k, -.301, -.952, .037, .544, .429, .429, 4, .057)
    sun.coping(k, .391, -.515, .457, .776, .15, .089, 4)
    # Tied windbreak above the leeward side of the wheel, not a temple roof.
    for s in (-1, 1):
        x = .705*s
        _cane(k, x, .622, .394, 1.856-.092*s, .047)
        k.beam((x, .253, .462), (x, .619, 1.248), .039, .044, 'cut')
        k.beam((x, .624, 1.363), (x*.61, .624, 1.69-.061*s), .043, .045, 'oak')
    k.beam((-.814, .622, 1.851), (.813, .622, 1.629), .068, .067, 'cut')
    for i in range(3):
        z = 1.027+i*.218
        _mat(k, (-.659, .592, z+.085), (.66, .592, z-.085), (0., .025, .257), 19)
    for x in (-.493, 0., .484):
        k.beam((x, .571, .997-.13*x), (x, .576, 1.732-.13*x), .022, .024, 'oak')
    _disc(k, .083, .131, .968)
    for y in (-.199, .423):
        sun.taper(k, .083, y, .466, .356, .224, .401, 'lime', .05)
        k.box((.083, y, .889), (.326, .228, .082), 'fossil')
        k.box((.083, y, .969), (.213, .161, .151), 'oak')
    k.beam((.083, -.513, .968), (.083, .658, .968), .095, .101, 'tar')
    wheel(k, (.083, -.407, .968), .17, .055, 11, 'oak', 'cut')
    k.beam((-.053, -.426, .955), (-.053, -.623, .955), .039, .048, 'cut')
    sun.banner(k, -.692, .474, 1.123, .183, .292)
    k.box((-.692, .542, 1.121), (.053, .204, .051), 'oak')
    # A rubble trough, low copings and a broken line of coral vine soften the plinth.
    for i in range(6):
        k.box((-.791, -.421+i*.219, .466+.005*sin(7*i)),
              (.124, .215, .151), ('chalk', 'fossil', 'lime')[i % 3])
    k.box((-.802, .145, .314), (.059, 1.234, .047), 'sand')
    sun.basket(k, -.536, -.286, .466, .141, 'copper')
    for x in (-.26, .435):
        k.box((x, .083, .528), (.105, .718, .158), 'quarry')
        k.box((x, -.287, .533), (.154, .191, .175), 'lime')
    for z, x in [(.159, .676), (.282, .501), (.365, .357)]:
        k.shrub(x, -.579, z, .122, 'rose')
    for x, y, z, r, m in [(-.593, .125, .465, .122, 'stone'), (-.51, -.087, .465, .095, 'copper'),
                           (.617, -.236, .465, .134, 'sill'), (.456, -.332, .465, .081, 'gold'),
                           (.347, -.798, .037, .095, 'stone')]:
        boulder(k, (x, y, z), r, m)
    k.shrub(.597, -.582, .418, .188, 'rose')
    sun.agave(k, -.746, -.733, .037, .196)
    k.pot(.62, .135, .466, .111, .207)


def build(k, style, role, variant):
    joiner, branch, miner = {'east_asia': (_lathe_hall, _saw_loft, _balance),
                             'meso_sun': (_skids, _terrace, _mill)}[style]
    if role == 'mining_camp':
        miner(k)
    else:
        (branch if variant == 'v2' else joiner)(k)

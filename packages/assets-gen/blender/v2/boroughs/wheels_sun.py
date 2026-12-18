"""Terrace irrigation drives the rice pounder. A palm shed shelters the maize mill."""
from math import cos, sin, tau

import east_asia_roofs as xu
import meso_sun_stone as sun
from works import boulder, lathe, spindle


def _hoop(k, at, depth, inside, outside, timber, edge, count):
    """Hollow both at the iron journal and at the wooden felloe."""
    place = lathe(at, 'x')
    def band(d, r):
        return [place(r*cos(i*tau/count), r*sin(i*tau/count), d) for i in range(count)]
    low, high = -depth/2, depth/2
    rings = [band(low, inside), band(low, outside), band(high, outside), band(high, inside)]
    for i in range(4):
        k.join(rings[i-1], rings[i], edge if i % 2 else timber)


def _runner(k, at, r, half, rice):
    """The journal, both felloes and every scoop belong to one rigid drive."""
    x, y, z = at
    place = lathe(at, 'x')
    n = 24 if rice else 16
    reach = half+.36
    spindle(k, at, .055, 2*reach, 'tar', 'x', 'cut', 10)
    spindle(k, (x-reach, y, z), .083, .066, 'iron', 'x', 'cut', 8)
    spindle(k, (x-reach-.041, y, z), .038, .026, 'gold', 'x', n=6)
    spindle(k, at, .118, 2*half+.078, 'oak', 'x', 'tar', 12)

    def p(i, radius, a, offset=0.):
        angle = i*tau/n
        return place(r*radius*cos(angle)-offset*sin(angle),
                     r*radius*sin(angle)+offset*cos(angle), a)

    for s in (-1, 1):
        u = s*half
        _hoop(k, (x+u, y, z), .055, r*.786, r*.908, 'tar', 'oak' if rice else 'cut', n)
        stripe = [[p(i, t, u+s*.029) for i in range(n)] for t in (.855, .893)]
        k.join(*stripe[::-s], 'cut' if rice else 'tar')
        spindle(k, (x+u+s*.037, y, z), .094, .039, 'iron', 'x', 'gold', 10)
        for i in range(0, n, 2):
            # A paired spoke winds gently inwards; pegged staves tie both sides.
            a = .026 if i % 4 else -.026
            k.beam(p(i, .092, u, a), p(i, .844, u), .04 if i % 4 else .049,
                   .046 if rice else .064, 'oak' if i % 4 else 'cut')
            cap = lathe(p(i, .825, u+s*.031), 'x')
            k.panel([cap(.022*cos(j*tau/5), .022*sin(j*tau/5), 0.) for j in range(5)][::s],
                    'gold')
    # Canted buckets, open towards the incoming stream. The projecting lips
    # remain inside the design radius even when a corner is directly below us.
    for i in range(n):
        j = i+.44
        d = half+.041
        lip = [p(j, a, -d, t) for a, t in ((.763, -.048), (.989, .007),
                                          (.981, .044), (.761, -.014))]
        k.extrude(lip, (2*d, 0, 0), ('cut', 'oak', 'cut', 'reed')[i % 4])
        k.beam(p(j, .779, -.002, -.029), p(j, .783, -.002, -.133),
               2*half-.022, .033, 'tar' if i % 3 else 'oak')
        if rice:
            k.beam(p(j, .966, -d+.006, .031), p(j, .966, d-.006, .031), .029, .034,
                   'reed' if i % 3 else 'cut')
        else:
            # Split, terraced blade ends are broad enough to read under the eaves.
            for s in (-1, 1):
                k.beam(p(j, .854, s*(half+.022), .006), p(j, .971, s*(half+.022), .032),
                       .035, .066, 'oak')


def _brook(k, x, floor, half, rice):
    """From the gated head to a falling spill. Three irregular threads of foam."""
    w = half+.061
    section = [(-.968, .065), (-.853, .081), (-.756, .096), (-.704, floor-.038),
               (-.526, floor-.009), (-.233, floor-.006), (.19, floor), (.399, floor+.011),
               (.557, floor+.066), (.697, floor+.159), (.826, floor+.33), (.944, floor+.335)]
    def bank(lane, q):
        shift = .056*sin(q*2.28+lane) if 0 < lane < 4 else 0.
        return x+w*(lane*.49-.981+shift)

    for i, ((y, h), (v, t)) in enumerate(zip(section, section[1:])):
        a, b = x-w, x+w
        k.panel([(a, y, h), (b, y, h), (b, v, t), (a, v, t)], 'slate')
        if not i:
            k.panel([(a, y, .037), (b, y, .037), (b, y, h), (a, y, h)], 'slate')
        for s in (-1, 1):
            u = x+s*w
            k.panel([(u, y, .037), (u, v, .037), (u, v, t), (u, y, h)][::s], 'sill')
        for j in range(4):
            m = ('copper', 'turquoise', 'copper', 'smoke')[(j+i//4) % 4]
            k.panel([(bank(j, i), y, h+.002), (bank(j+1, i), y, h+.002),
                     (bank(j+1, i+1), v, t+.002), (bank(j, i+1), v, t+.002)], m)
        for j in range(3):
            u = x+(j-1)*w*.59+.03*sin(i*2.19+j)
            def tip(f, dx):
                return (u+dx, y+(v-y)*f, h+(t-h)*f+.005)
            k.panel([tip(.06, -.017), tip(.28, .011), tip(.88-.103*(j % 2), .035),
                     tip(.535, .004)], 'porcelain' if i == 2 or (i+j) % 4 == 0 else 'slate')
    for j, (v, h, r) in enumerate([(-.253, floor, .058), (-.334, floor, .035),
                                   (-.37, floor, .049), (-.495, floor-.007, .029),
                                   (-.719, floor-.055, .036), (-.787, .094, .052),
                                   (-.831, .089, .029)]):
        u = x+.158*sin(j*4.03+.61)
        k.drum((u, v, h-.01), r, r*.64, r*.52, 5, 'porcelain' if j % 3 else 'sage')
    for s in (-1, 1):
        for j, (y, d, z) in enumerate([(-.821, .306, .201), (-.517, .312, .265),
                                      (-.165, .406, .303), (.217, .376, .318),
                                      (.552, .316, .433), (.836, .249, .604)]):
            u = x+s*(w+.079)
            # Splayed return stones, irregular only on the side away from the blades.
            v = y+d*.5
            shift = s*(.005+.005*sin(j*2.16+s))
            stone = ('quarry', 'stone', 'sill')[j % 3] if rice else ('lime', 'stone')[j % 2]
            k.extrude([(u-.108, v, .037), (u+.108, v, .037),
                       (u+.084+shift, v, z), (u-.084+shift, v, z)],
                      (0., -d, 0.), stone)
            k.box((u, y, z+.009), (.191, d-.017, .042), 'quarry' if rice else 'fossil')
        u = x+s*(w+.056)
        k.box((u, .857, .723), (.103, .119, .331), 'tar')
        k.box((u, .857, .827), (.12, .128, .047), 'cut')
    # A half-raised sluice; water runs beneath the hanging boards.
    k.box((x, .918, .771), (2*w+.263, .078, .084), 'oak')
    for j in range(2):
        k.box((x, .896, .646+.073*j), (2*w+.081, .051, .07), 'cut' if j else 'oak')
    k.box((x, .952, .296), (2*w+.159, .059, .518), 'stone' if rice else 'lime')
    k.box((x, .983, .283), (w*1.53, .019, .361), 'shade')
    for j in range(-2, 3):
        k.box((x+w*j*.276, .985, .286), (.036, .021, .387), 'oak')


def _abutments(k, at, half, rice):
    """Forked crucks rise out of a wet stone foot, clear of the turning staves."""
    x, y, z = at
    for side in (-1, 1):
        u = x+side*(half+.188)
        _hoop(k, (u, y, z), .168, .067, .122, 'iron', 'cut' if rice else 'gold', 10)
        k.box((u, y, z-.144), (.185, .37, .096), 'tar')
        for front in (-1, 1):
            v = y+front*.364
            sun.taper(k, u, v, .037, .249, .305, .326, 'stone', .031, .044)
            k.box((u, v, .382), (.223, .254, .063), 'quarry' if rice else 'sand')
            k.beam((u, v, .381), (u, y+front*.08, z-.129), .114, .114, 'oak')
            k.box((u, y+front*.143, z-.133), (.203, .046, .135),
                  'iron' if rice else 'turquoise')
        k.box((u, y, .477), (.081, .664, .079), 'cut' if rice else 'tar')


def _rushes(k, x, y, z, h):
    for i in range(8):
        a = i*2.4
        u, v = cos(a), sin(a)
        d = h*(.33+.28*cos(i*1.67))
        tip = x+u*d, y+v*d, z+h*(.87+.24*sin(i*2.39))
        k.sheet([(x-.027*v, y+.027*u, z), (x+.027*v, y-.027*u, z), tip],
                ('sage', 'leaf', 'turf')[i % 3])


def _rice_house(k):
    """Open-sided pounding room. Two pestles hang over deeply dressed mortars."""
    sun.taper(k, .566, .082, .037, .735, 1.167, .313, 'stone', .033, .102)
    k.box((.539, .109, .365), (.81, 1.264, .087), 'tar')
    for i in range(5):
        k.box((.539, .109+(i-2)*.245, .418), (.797, .237, .035), 'cut' if i % 3 else 'oak')
    for x in (.202, .874):
        for y in (-.449, .652):
            xu.post(k, x, y, .435, 1.441, .076)
        k.box((x, .107, 1.426), (.089, 1.345, .057), 'oxblood')
        k.beam((x, .641, 1.171), (x, .384, 1.406), .044, .042, 'cut')
    for y in (-.447, .653):
        k.box((.541, y, 1.386), (.812, .09, .075), 'oak')
    xu.screen(k, .883, .402, .527, .451, .745, side=1)
    xu.tiles(k, (.487, .094, 1.457), .925, 1.501, .389, .128, 'jade', axis='y',
             hip=.43, gilt=True)
    xu.badge(k, .746, -.503, 1.361, .198, .271)
    for x, elevation in [(.369, .142), (.639, .016)]:
        k.drum((x, -.287, .425), .13, .103, .179, 8, 'quarry')
        k.drum((x, -.287, .601), .121, .134, .065, 8, 'chalk')
        k.drum((x, -.287, .663), .096, .091, .009, 8, 'loam')
        k.beam((x, -.385, 1.031+elevation), (x, .375, 1.178-elevation), .083, .076, 'cut')
        k.drum((x, -.286, .674+elevation), .048, .032, .426, 7, 'oak')
    for x in (.348, .777):
        k.box((x, .063, .729), (.064, .083, .604), 'tar')
    spindle(k, (.556, .063, 1.056), .052, .493, 'oak', 'x', 'iron', 8)
    sun.stairs(k, .525, -.904, .037, .485, .396, .402, 4, .067)
    xu.lamp(k, .226, -.492, 1.365, .216)
    sun.basket(k, .57, .539, .434, .148)
    k.box((.521, .664, .812), (.676, .061, .053), 'oxblood')
    for x in (.318, .452, .581, .716):
        k.box((x, .666, .625), (.037, .034, .374), 'oak')
    # The chalk face of the bank gives way to less regular boulders at the mouth.
    for x, y, r, m in [(-.789, -.576, .158, 'quarry'), (-.857, -.429, .106, 'sill'),
                       (-.647, -.782, .137, 'stone'), (-.769, .621, .175, 'stone'),
                       (-.876, .735, .094, 'quarry'), (.092, -.798, .127, 'sill'),
                       (.207, .798, .118, 'quarry')]:
        boulder(k, (x, y, .037), r, m)
    _rushes(k, -.802, -.71, .037, .261)
    _rushes(k, -.779, .811, .037, .248)
    _rushes(k, .169, -.734, .036, .215)


def _palm(k):
    """Frayed edges and a shallow sag between the lashings on each reed mat."""
    first = len(k.verts)
    sun.palapa(k, .038, .108, 1.928, 1.725, 1.655, .447, .619)
    for side in (-1, 1):
        for i in range(13):
            q = .5+i+.116*sin(i*3.66+side)
            for along in (False, True):
                def point(offset, drop):
                    a = 2*(q+offset)/13.-1.
                    b = side*(1.+drop*.228)
                    u, v = (b, a) if along else (a, b)
                    return (.038+.8625*u, .108+.8275*v, 1.915-drop)
                length = .071+.039*sin(i*2.34+side+along)
                k.sheet([point(-.397, 0.), point(.41, 0.), point(.08, length)],
                        ('reed', 'cut', 'reed', 'straw')[i % 4])
    k.verts[first:] = [(x, y, z+.015*x-.011*y+.012*cos(7.91*z))
                       for x, y, z in k.verts[first:]]


def _maize_shed(k):
    """Palm mats pulled over a lash-bound trestle; the millstones sit outside."""
    for x in (-.71, .831):
        for y in (-.576, .735):
            sun.taper(k, x, y, .037, .279, .297, .248, 'lime', .029, .042)
            k.box((x, y, .303), (.241, .251, .064), 'quarry')
            k.drum((x, y, .334), .066, .056, 1.579, 7, 'oak')
            for z in (.412, 1.597):
                k.drum((x, y, z), .072, .072, .057, 6, 'reed')
            k.beam((x, y, 1.488), (x, y*.366+.063, 1.873), .064, .073, 'cut')
            k.beam((x, y, 1.46), (x*.503, y, 1.824), .059, .064, 'oak')
        k.box((x, .077, 1.891), (.085, 1.55, .067), 'oak')
    for y in (-.577, .734):
        k.box((.064, y, 1.832), (1.787, .089, .079), 'tar')
    _palm(k)
    sun.banner(k, .588, -.628, 1.813, .241, .365)
    for i in range(6):
        x = .217+i*.084
        k.beam((x, .749, .54), (x, .749, 1.223-.061*(i % 3)), .073, .042,
               'cut' if i % 3 else 'oak')
    for z in (.651, 1.013):
        k.box((.448, .775, z), (.779, .063, .055), 'tar')
    # A pegged vertical spindle meets the end of the horizontal drive.
    x, y = .413, -.526
    sun.taper(k, .502, .016, .037, .845, 1.687, .236, 'stone', .046, .102)
    sun.taper(k, x, y, .037, .756, .775, .261, 'lime', .029, .174)
    for z, a, b, h, mat in [(.294, .305, .31, .14, 'quarry'), (.434, .295, .297, .025, 'sill'),
                             (.458, .31, .278, .127, 'chalk'), (.583, .089, .091, .057, 'cut')]:
        k.drum((x, y, z), a, b, h, 14, mat)
    for i in range(10):
        t = tau*i/10
        k.beam((x+.116*cos(t), y+.116*sin(t), .586), (x+.246*cos(t), y+.246*sin(t), .586),
               .016, .009, 'sill')
    k.drum((x, y, .631), .034, .041, .375, 8, 'oak')
    k.drum((x, y, .828), .15, .15, .067, 10, 'tar')
    for i in range(10):
        a = i*tau/10
        k.drum((x+.132*cos(a), y+.132*sin(a), .89), .023, .022, .054, 5, 'cut')
    spindle(k, (x, -.152, .892), .041, .657, 'oak', 'y', 'cut', 8)
    spindle(k, (x, -.399, .952), .097, .056, 'cut', 'y', 'tar', 9)
    for v in (-.281, .17):
        k.box((x, v, .559), (.123, .083, .599), 'tar')
    spindle(k, (.381, .106, .893), .054, .153, 'iron', 'x', 'gold', 8)
    sun.basket(k, .784, -.84, .037, .132)
    sun.basket(k, .468, .451, .272, .162, 'spice')
    sun.agave(k, -.772, -.838, .037, .15)
    for u, v, r in [(-.58, -.782, .138), (.127, -.861, .114),
                    (-.821, .468, .135)]:
        boulder(k, (u, v, .037), r, 'lime' if v < 0 else 'stone')


def build(k, style):
    at, r, half, shed = {
        'east_asia': ((-.267, .063, 1.056), .824, .205, _rice_house),
        'meso_sun': ((-.251, .106, .893), .682, .181, _maize_shed),
    }[style]
    rice = style == 'east_asia'
    _brook(k, at[0], at[2]-r-.014, half, rice)
    _abutments(k, at, half, rice)
    shed(k)
    first = len(k.verts)
    _runner(k, at, r, half, rice)
    return first, 'MillWaterwheel', at

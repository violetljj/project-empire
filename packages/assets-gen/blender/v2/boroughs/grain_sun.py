"""The roll of a lacquered drum, the open jaws of a stone jaguar, two harvests."""
from math import cos, sin, tau

import east_asia_roofs as xu
import meso_sun_stone as sun
from works import spindle


def _cut(k, outline, back, depth, mat, side=1):
    """A mirrored relief cut towards the street. Outline in local X/Z."""
    p = [(side*x, back, h) for x, h in outline]
    if sum(p[i-1][0]*h - x*p[i-1][2] for i, (x, _, h) in enumerate(p)) < 0:
        p.reverse()
    k.extrude(p, (0, -depth, 0), mat)


def _standard(k, x, y, h, cloth):
    k.drum((x, y, .037), .126, .082, .343, 7, 'quarry')
    k.drum((x, y, .342), .048, .035, h-.284, 7, 'tar')
    k.drum((x, y, h+.053), .069, .006, .161, 6, 'gold')
    k.box((x-.168, y, h), (.563, .052, .048), 'cut')
    for i in range(5):
        def p(j, t):
            return (x-.416+j*.075+.047*t, y-.059*t+.025*cos(j*1.95),
                    h-t*(.843+.094*(j % 2))-.022*sin(.625*j))
        for a, b, m in [(0., .082, 'gold'), (.082, .717, cloth),
                        (.717, .751, 'gold'), (.751, 1., cloth)]:
            k.sheet([p(i, a), p(i+1, a), p(i+1, b), p(i, b)], m)


def _arms(k, x, y, mat, side=0):
    """Lances and painted shields share a low leaning practice rack."""
    first = len(k.verts)
    for z in (.145, .463):
        k.box((0, .061, z), (.699, .074, .086), 'oak')
    for i in range(3):
        a = (i-1)*.226
        h = .964+.108*(i % 2)
        k.box((a, .044, (h+.037)*.5), (.035, .036, h-.037), 'cut')
        k.drum((a, .044, h-.057), .045, .043, .067, 5, 'madder')
        k.drum((a, .044, h), .06, 0., .172, 5, 'iron')
        for size, offset, colour in [(1., .051, 'gold'), (.878, .006, mat)]:
            pts = [(a+u*size, .286+v*size) for u, v in
                   [(0., -.226), (.079, -.123), (.106, .147), (0., .193),
                    (-.106, .147), (-.079, -.123)]]
            if size == 1.:
                _cut(k, pts, offset, .039, colour)
            else:
                k.panel([(u, offset, h) for u,h in pts], colour)
        spindle(k, (a, -.008, .307), .043, .039, 'gold', 'y', n=6)
    for a in (-.293, .293):
        k.beam((a, .172, .052), (a, .061, .467), .041, .058, 'tar')
    for j in range(first, len(k.verts)):
        a, b, z = k.verts[j]
        k.verts[j] = (x-side*b, y+side*a, z) if side else (x+a, y+b, z)


def _war_drum(k):
    """A barrel between two trunnions; the open space below separates it from the steps."""
    h = 1.456
    def band(y, r):
        return [(r*cos(i*tau/24), y, h+r*sin(i*tau/24)) for i in range(24)]
    last = band(-.379, .738)
    k.panel(last[::-1], 'oxblood')
    for y, r, m in [(-.462, .8, 'gold'), (-.699, .855, 'oxblood'),
                    (-.954, .795, 'oxblood'), (-1.01, .777, 'gold'),
                    (-1.016, .72, 'gold'), (-1.007, .693, 'tar')]:
        rim = band(y, r)
        k.join(last, rim, m)
        last = rim
    k.panel(last, 'madder')
    for i in range(24):
        a = i*tau/24
        x, z = .647*cos(a), h+.647*sin(a)
        k.panel([(x+.019*cos(t), -1.009, z+.019*sin(t)) for t in (0., 1.57, 3.14, 4.71)], 'gold')
        r = .526 if i % 2 else .406
        k.panel([(l*cos(a+t), -1.009, h+l*sin(a+t)) for t, l in
                 [(-.103, .277), (.022, r), (.103, .277)]], 'gold')
    spindle(k, (0, -1.007, h), .236, .026, 'gold', 'y', n=16)
    for s in (-1, 1):
        k.beam((s*.673, -.69, .569), (s*.39, -.69, .913), .121, .189, 'tar')
        k.beam((s*.812, -.69, h), (s*.956, -.69, h), .119, .118, 'gold')


def _target(k, y, dye):
    for s in (-1, 1):
        k.beam((-1.86, y+.219*s, .047), (-1.809, y-.141*s, .756), .059, .04, 'tar')
    for i, (r, mat) in enumerate([(.262, 'oak'), (.214, 'reed'), (.145, dye),
                                  (.103, 'linen'), (.054, dye)]):
        spindle(k, (-1.848-.015*i, y, .559), r, .036, mat, 'x', n=10)
    for off, z in [(.072, .583), (-.061, .492)]:
        k.beam((-1.915, y+off, z), (-1.964, y+off-.117, z+.113), .012, .014, 'cut')


def _parade(k):
    """A raised drum nave between two staggered, open timber galleries."""
    sun.taper(k, 0., .184, .037, 1.986, 1.932, .423, 'stone', .061, .207)
    sun.taper(k, 0., .184, .46, 1.959, 1.921, .106, 'chalk', -.046, .143)
    sun.stairs(k, 0., -1.437, .037, 1.016, .72, .531, 6, .121)
    k.box((0., .938, 1.372), (1.928, .422, 1.624), 'oxblood')
    k.box((0., .394, 2.227), (1.787, 1.532, .36), 'tar')
    k.box((0., .387, 2.348), (2.083, 1.62, .123), 'oxblood')
    for s, floor, eave in [(-1, .468, 1.851), (1, .346, 1.768)]:
        for y in (-.602, .936):
            sun.taper(k, s*1.521, y, .037, .418, .408, floor-.119, 'quarry', .045, .068)
        k.box((s*1.293, .163, floor-.058), (.963, 1.903, .118), 'oak')
        for y in (-.612, .313, .956):
            xu.post(k, s*1.545, y, floor, eave, .128, ornate=y < 0)
            k.box((s*1.718, y, floor+.137), (.077, .077, .287), 'oxblood')
        k.box((s*1.718, .166, floor+.269), (.081, 1.824, .058), 'cut')
        k.box((s*1.545, .143, eave-.026), (.135, 1.988, .118), 'oxblood')
        k.box((s*1.196, -.612, eave-.109), (.949, .142, .142), 'oak')
        for y in (-.612, .956):
            k.beam((s*1.545, y, eave-.231), (s*1.993, y, eave+.045), .089, .078, 'oxblood')
        k.beam((s*1.545, -.612, eave-.361), (s*1.545, -.186, eave-.05), .073, .067, 'oak')
        k.box((s*1.306, -.689, eave-.111), (.717, .038, .036), 'gold')
        xu.screen(k, s*1.547, .637, floor+.265, .628, .774, side=s, paper='madder')
        xu.lamp(k, s*1.299, -.65, eave-.145, .335)
        xu.post(k, s*.929, -.644, .566, 2.147, .15, ornate=True)
        k.box((s*.929, .224, 2.135), (.149, 2.091, .118), 'oxblood')
        xu.tiles(k, (s*1.358, .039, eave), 1.637, 2.32, .53, .29,
                 'jade', axis='y', hip=.368, gilt=True)
    crest = len(k.mats)
    xu.tiles(k, (0., .463, 2.409), 3.416, 2.146, .716, .277,
             'slate', hip=.318, detail=1, gilt=True)
    for i in range(crest, len(k.faces)):
        if k.mats[i] == 'coal' and min(k.verts[j][2] for j in k.faces[i]) > 3.1:
            k.mats[i] = 'gold'
    # The front ridge sweeps back up into hooked tips, clear of the drum head.
    k.roof((0., -.415, 2.119), 2.08, 1.84, .641, 'slate', 'coal',
           sweep=.164, axis='y')
    for s in (-1, 1):
        _cut(k, [(0., 2.343), (.417, 2.211), (.768, 2.111), (0., 2.662)],
             -.936, .139, 'oxblood', s)
        k.beam((0., -1.083, 2.347), (s*.789, -1.083, 2.095), .064, .052, 'cut')
        path = [(0., 2.817), (.347, 2.587), (.693, 2.409), (1.04, 2.283), (1.13, 2.414)]
        for (x, h), (u, z) in zip(path, path[1:]):
            k.beam((s*x, -1.368, h), (s*u, -1.368, z), .045, .048, 'gold')
        k.beam((s*.926, -.663, 1.897), (s*.544, -.663, 2.193), .113, .092, 'cut')
    k.box((0., -1.098, 2.508), (.093, .076, .377), 'gold')
    first = len(k.verts)
    for x in (-.62, 0., .62):
        xu.screen(k, x, -1.161, .871, .509, .885, paper='linen')
    k.verts[first:] = [(-a, -b, z) for a, b, z in k.verts[first:]]
    k.box((0., 1.168, 1.867), (2.087, .133, .098), 'cut')
    _war_drum(k)
    _target(k, .139, 'madder')
    _standard(k, 1.809, -1.209, 3.337, 'madder')
    _arms(k, -1.235, -1.043, 'oxblood')
    _arms(k, 1.211, -1.028, 'team')


def _wings(k, s):
    """Battered stone feathers: wide at the shoulder, separated at their upturned tips."""
    for i, (x, h, stone) in enumerate([(1.597, 1.686, 'jade'), (1.932, 2.065, 'copper'),
                                        (2.246, 2.572, 'turquoise')]):
        z, y = 1.406+.217*i, -.771-.041*i
        tip, heel = h+.251+.069*i, h-.173-.041*i
        outline = [(.573, z), (x-.335, heel), (x, h), (x-.026, tip), (.568, z+.222)]
        _cut(k, outline, y, .18, 'sill', s)
        panel = [(.632, z+.037), (x-.34, heel+.038), (x-.044, h+.018),
                 (x-.068, tip-.069), (.632, z+.196)]
        for back, mat in [(y-.182, stone), (y+.002, 'jade')]:
            k.sheet([(s*a, back, b) for a, b in panel], mat)
        def vein(t, lift=0.):
            return (s*(.73+t*(x-.816)), y-.189, z+.128+t*(h-z-.08+.024*i)+lift)
        k.beam(vein(0), vein(1), .029, .032, 'gold')
        for j in range(2+i):
            u = .268+.166*j
            k.beam(vein(u, -.118), vein(u+.065, .102), .031, .037, 'jade')
        k.beam((s*(x-.063), y-.188, h-.016), (s*(x-.087), y-.188, tip-.041),
               .037, .043, 'gold')
        k.beam((s*(x-.307), y-.188, heel+.044), (s*(x-.289), y-.188, h+.062),
               .035, .034, 'sill')
    spindle(k, (s*.856, -1.02, 1.939), .192, .187, 'sill', 'y', 'gold', 10)
    spindle(k, (s*.856, -1.117, 1.939), .146, .04, 'copper', 'y', n=9)
    spindle(k, (s*.856, -1.139, 1.939), .078, .042, 'gold', 'y', n=7)


def _fang(k, s):
    prev = None
    for x, y, z, r in [(.305, -1.147, 1.102, .012), (.338, -1.175, 1.273, .059),
                       (.347, -1.154, 1.479, .089), (.345, -1.12, 1.581, .095)]:
        ring = [(s*x+r*cos(i*tau/7), y+r*sin(i*tau/7), z) for i in range(7)]
        if prev:
            k.join(prev, ring, 'fossil')
        else:
            k.panel(ring[::-1], 'chalk')
        prev = ring
    k.panel(prev, 'chalk')


def _mask(k):
    """Light comes from the left. Set yellow eyes down into black stone sockets."""
    sun.taper(k, 0, -.725, 1.514, 1.338, .675, .737, 'quarry', .051, .128)
    sun.taper(k, 0, -.667, 2.246, 1.213, .711, .128, 'stone', -.031, .112)
    for s in (-1, 1):
        for r, d, m in [(.174, .115, 'stone'), (.126, .146, 'sand'), (.084, .176, 'sill')]:
            spindle(k, (s*.612, -.974, 2.138), r, d, m, 'y', n=9)
        _cut(k, [(.086, 1.736), (.273, 1.703), (.523, 1.842),
                 (.557, 2.047), (.32, 1.997), (.081, 1.903)], -1.012, .087, 'shade', s)
        _cut(k, [(.156, 1.826), (.293, 1.784), (.432, 1.858), (.479, 1.938),
                 (.304, 1.929)], -1.086, .024, 'gold', s)
        _cut(k, [(.278, 1.86), (.331, 1.794), (.354, 1.884), (.321, 1.952)],
             -1.102, .022, 'shade', s)
        _cut(k, [(.061, 1.892), (.552, 2.003), (.579, 2.15), (.286, 2.142),
                 (.045, 2.003)], -1.002, .178, 'sill', s)
        k.beam((s*.084, -1.182, 1.914), (s*.555, -1.182, 2.041), .031, .042, 'sand')
        # Joined whisker pads, ear channels and dotted pelt markings.
        _cut(k, [(.023, 1.515), (.394, 1.455), (.548, 1.57), (.497, 1.739),
                 (.187, 1.785), (.022, 1.651)], -1.037, .189, 'lime', s)
        for j in range(3):
            k.beam((s*(.238+.012*j), -1.23, 1.561+j*.061),
                   (s*.461, -1.229, 1.59+j*.052), .02, .02, 'sill')
        _fang(k, s)
        sun.banner(k, s*.557, -1.059, 1.537, .108, .819, 'madder')
    _cut(k, [(-.127, 1.697), (.127, 1.697), (.091, 2.168), (-.091, 2.168)],
         -1.027, .151, 'quarry')
    _cut(k, [(-.248, 1.79), (-.061, 1.565), (.061, 1.565), (.248, 1.79),
             (.146, 1.885), (-.146, 1.885)], -1.123, .153, 'sill')
    for s in (-1, 1):
        _cut(k, [(.033, 1.722), (.105, 1.701), (.202, 1.795), (.069, 1.808)],
             -1.265, .021, 'shade', s)
        for u in (.054, .164):
            k.drum((s*u, -1.137, 1.401+.018*(u > .1)), .045, .071, .147, 6, 'chalk')
    for scale, y, mat in [(.122, -1.162, 'gold'), (.078, -1.181, 'copper')]:
        _cut(k, [(0., 2.196-scale), (scale, 2.196), (0., 2.196+scale), (-scale, 2.196)],
             y, .026, mat)


def _jaguar(k):
    """A tapering keep and two detached shoulders. Daylight passes under both walks."""
    for i in range(5):
        z = .037+i*.471
        w, d = 2.364-.246*i, 1.887-.18*i
        sun.taper(k, 0., .402, z, w, d, .401, 'stone', .079, .149)
        sun.taper(k, 0., .402, z+.398, w-.107, d-.136, .073,
                  'quarry' if i % 2 else 'sill', .007, .115)
        for s in (-1, 1):
            for j in range(2):
                yc = .136+.479*j
                k.box((s*(w/2-.061), yc, z+.224), (.098, .206, .193),
                      'jade' if (j+i) % 3 == 0 else 'sill')
                k.sheet([(s*(w/2-.01), yc+u*.077, z+.224+v*.082)
                         for u, v in ((0,-1),(1,0),(0,1),(-1,0))], 'sand' if j else 'copper')
        for j in range(5-i):
            x = (j-(4-i)/2)*.351
            if abs(x) > .3:
                k.box((x, .402+d/2-.039, z+.197), (.292, .116, .239), 'quarry')
                k.box((x, .402+d/2+.012, z+.197), (.083, .038, .151), 'shade')
                k.box((x, .402+d/2+.035, z+.264), (.21, .042, .039), 'sand')
        for j in range(3):
            k.box((0., .402+d/2+.026-.03*j, z+.081+.157*j),
                  (.46-.008*(3*i+j), .21, .162), ('fossil', 'lime', 'sand')[j])
    sun.taper(k, 0., -.113, 2.383, 1.382, 1.511, .244, 'stone', .069, .124)
    sun.taper(k, 0., -.113, 2.623, 1.343, 1.409, .117, 'quarry', .018, .103)
    sun.taper(k, 0., -.113, 2.735, 1.027, 1.15, .096, 'sill', .049, .091)
    k.drum((0., -.117, 2.829), .154, .141, .036, 12, 'gold')
    for i in range(16):
        a = i*tau/16
        k.panel([(r*cos(a+t), -.117+r*sin(a+t), 2.833) for t,r in
                 [(-.157, .185), (0., .315 if i % 2 else .385), (.157, .185)]],
                'gold' if i % 2 else 'sand')
    sun.stairs(k, 0., -1.424, .037, .81, .597, .567, 6, .095)
    k.box((0., -.663, .313), (1.032, .432, .552), 'stone')
    k.box((0., -.476, 1.092), (1.071, .301, 1.102), 'shade')
    for i in range(-3, 4):
        k.box((i*.111, -.638, 1.098), (.084, .047, 1.01), 'tar')
    for s, walk in [(-1, .992), (1, .822)]:
        # Long lintels bear down on the tapering piers, not a full-width plinth.
        for y in (-.614, .862):
            sun.pier(k, s*1.525, y, .037, walk-.037, .394, 'sill')
            k.beam((s*1.525, y, walk-.378), (s*1.525, .047+.184*(y > 0), walk+.028),
                   .241, .119, 'quarry')
        sun.taper(k, s*1.306, .127, walk-.009, 1.092, 2.081, .171, 'quarry', .016, .103)
        sun.taper(k, s*1.306, .127, walk+.151, 1.121, 2.092, .08, 'sill', .005, .121)
        for j in range(3):
            y = -.544+.682*j
            sun.taper(k, s*1.514, y, walk+.226, .476, .534, .198, 'stone', .014, .073)
            k.box((s*1.749, y, walk+.317), (.035, .184, .153), 'jade' if j == 1 else 'sand')
        k.beam((s*1.381, -.645, walk+.312), (s*1.65, -.901, 1.931),
               .155, .157, 'quarry')
        sun.taper(k, s*.811, -.595, .037, .73, .846, .913, 'stone', .051, .102)
        sun.taper(k, s*.795, -.588, .938, .628, .774, .725, 'quarry', .024, .07)
        sun.taper(k, s*1.203, -.562, walk+.213, .714, .57, .437, 'lime', .064, .072)
        for j in range(5):
            k.box((s*.491, -.848, .701+.211*j), (.157, .482, .203),
                  ('lime', 'quarry', 'sand')[j % 3])
            k.box((s*.491, -1.097, .709+.211*j), (.089, .034, .11),
                  'copper' if j % 2 else 'gold')
        _wings(k, s)
        sun.banner(k, s*1.226, -1.01, 1.61, .316, .799, 'honey')
        k.beam((s*1.226, -.772, 1.814), (s*1.226, -1.011, 1.604), .056, .052, 'cut')
        _arms(k, s*1.267, -1.229, 'team' if s < 0 else 'honey')
    # The carved head is a single enlarged sculpture; keep the aspect of the eyes and fangs.
    first = len(k.verts)
    _mask(k)
    k.verts[first:] = [(x*1.166, -.745+(y+.745)*1.166, 1.61+(z-1.521)*1.166)
                       for x, y, z in k.verts[first:]]
    _target(k, .136, 'copper')
    _standard(k, 1.741, .481, 3.317, 'honey')


def _crib(k, x, y, r, floor, h, woven=False):
    """Rat guards, crossed struts and close staves. No solid block below the bin."""
    n = 16 if woven else 12
    def p(i, radius, z):
        a = tau*(i+.5)/n
        return x+radius*sin(a), y-radius*cos(a), z

    for i in range(0, n, 2):
        a, b = p(i, r*.899, .042), p(i, r*.763, floor)
        k.beam(a, b, .082, .082, 'tar')
        k.box((a[0], a[1], .084), (.128, .121, .094), 'quarry')
        k.box((b[0], b[1], floor-.102), (.155, .155, .039), 'oak')
        k.beam(p(i, r*.874, .137), p(i+2, r*.772, floor-.103), .047, .049, 'oak')
    k.drum((x, y, floor-.093), r*.956, r*1.053, .095, n, 'tar')
    for i in range(n):
        mat = 'reed' if woven or i % 3 else 'cut'
        k.panel([p(i, r*.946, floor), p(i+1, r*.946, floor),
                 p(i+1, r, floor+h), p(i, r, floor+h)], mat)
        k.beam(p(i, r*.953, floor), p(i, r*1.008, floor+h),
               .031, .034, 'cut' if woven else 'oak')
        if woven:
            for width, depth, colour in ((.49, .009, 'madder'), (.31, .013, 'sand'),
                                         (.142, .017, 'wine')):
                points = []
                for a, b in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                    t = .479+b*width*.563
                    f, rad, z = .5+width*a, r*(.946+.054*t)+depth, floor+h*t
                    points.append(tuple(u+(v-u)*f for u,v in zip(p(i, rad, z), p(i+1, rad, z))))
                k.panel(points, colour)
    for t, m in ((.033, 'madder' if woven else 'oak'), (.796, 'tar'), (.922, 'oak')):
        rad = r*(.946+.054*t)+.028
        k.drum((x, y, floor+h*t), rad, rad, .055, n, m)


def _climb(k, x, y, z, d):
    for s in (-1, 1):
        u = x+s*.127
        k.beam((u, y-d, .056), (u, y, z+.102), .041, .047, 'oak')
    for j in range(6):
        t = (j+.5)/6
        k.box((x, y-d*(1.-t), .056+t*(z+.046)), (.312, .063, .032), 'cut')


def _hoist(k, x, y, z, h, reach):
    """A raised sliding hatch, two rope stays and a full, suspended cane measure."""
    top = z+h-.085
    k.box((x, y, z+.227), (.282, .046, .427), 'shade')
    k.box((x, y-.038, z+.407), (.284, .052, .17), 'cut')
    for s in (-1, 1):
        k.box((x+s*.149, y-.018, z+.234), (.042, .07, .484), 'oak')
        k.beam((x+s*.125, y-.047, z+.283), (x, y-reach*.677, top), .029, .032, 'tar')
    k.box((x, y-reach*.45, top), (.076, reach+.095, .073), 'oak')
    spindle(k, (x, y-reach, top), .056, .087, 'cut', 'x', 'iron', 7)
    k.beam((x, y-reach, top), (x, y-reach, z-.027), .017, .021, 'cut')
    for s in (-1, 1):
        k.beam((x, y-reach, z-.031), (x+s*.111, y-reach, z-.234), .014, .017, 'oak')
    sun.basket(k, x, y-reach, z-.291, .121, 'straw')


def _twin(k):
    """Paired kilned-tile silos: the low one measures rice, the tall one holds seed."""
    for x, y, r, floor in [(-.394, -.229, .404, .584), (.374, .348, .422, .822)]:
        h = .664
        _crib(k, x, y, r, floor, h)
        eave = floor+h
        k.drum((x, y, eave-.033), r*1.303, r*1.303, .065, 12, 'tar')
        k.drum((x, y, eave+.03), r*1.302, r*.254, .321, 12, 'terra' if x < 0 else 'umber_tile')
        for i in range(12):
            a = i*tau/12
            k.beam((x+.254*r*cos(a), y+.254*r*sin(a), eave+.351),
                   (x+r*1.29*cos(a), y+r*1.29*sin(a), eave+.027),
                   .031, .037, 'umber_tile' if x < 0 else 'cut')
        for i in range(6):
            a = i*tau/6
            k.beam((x+r*.92*cos(a), y+r*.92*sin(a), eave-.21),
                   (x+r*1.179*cos(a), y+r*1.179*sin(a), eave-.009), .047, .052, 'oak')
        k.drum((x, y, eave+.34), .109, .074, .073, 8, 'oak')
        k.drum((x, y, eave+.411), .049, .081, .086, 8, 'gold')
        k.drum((x, y, eave+.491), .081, 0., .082, 8, 'gold')
    _hoist(k, -.394, -.622, .584, .664, .218)
    xu.screen(k, .373, -.068, .838, .236, .351, paper='oak')
    xu.badge(k, -.689, -.537, 1.105, .175, .274)
    k.box((-.638, -.477, 1.101), (.038, .179, .052), 'cut')
    _climb(k, .373, -.082, .838, .779)
    for s in (-1, 1):
        k.beam((-.155+s*.083, .046-s*.125, .55), (.164+s*.083, .21-s*.125, .807),
               .193, .062, 'cut')
    k.crate(.738, -.243, .037)
    sun.basket(k, .708, -.568, .037, .131, 'straw')
    k.pot(-.156, -.498, .037, .128, .226)
    sun.basket(k, -.55, .45, .037, .158, 'straw')


def _maize(k):
    """A stitched maize basket. Serrated eaves cast broken shadows down the weave."""
    _crib(k, 0., .099, .633, .667, .785, True)
    for row in range(3):
        n = 30-6*row
        z, r = 1.434+.147*row, .818-.217*row
        def p(j, radial, h):
            a = tau*(j+.23*row)/n
            return cos(a)*radial, .099+sin(a)*radial, h
        k.panel([p(j, r, z) for j in range(n)][::-1], 'oak')
        for j in range(n):
            a, b = p(j, r, z), p(j+1, r, z)
            c, d = p(j+1, r-.244, z+.164), p(j, r-.244, z+.164)
            m = p(j+.52, r+.026, z+.024)
            k.panel([a, m, c, d], 'reed')
            k.panel([m, b, c], 'straw' if j % 3 else 'reed')
            k.panel([a, b, m], 'cut')
            k.sheet([a, p(j+.467, r+.013, z-.035+.013*sin(4*j)), b], 'reed')
    k.drum((0., .099, 1.858), .171, .056, .156, 10, 'reed')
    k.drum((0., .099, 1.954), .119, .116, .041, 10, 'madder')
    for i in range(8):
        a = i*tau/8
        k.beam((.036*cos(a), .099+.036*sin(a), 1.97),
               (.127*cos(a), .099+.127*sin(a), 2.061+.041*sin(5*i)), .048, .055, 'cut')
    _hoist(k, .105, -.504, .671, .732, .306)
    _climb(k, -.33, -.399, .654, .472)
    sun.banner(k, -.516, -.388, 1.251, .191, .317)
    k.box((-.503, -.292, 1.246), (.056, .227, .061), 'cut')
    sun.basket(k, .561, -.587, .037, .149)
    sun.basket(k, .369, -.755, .037, .122, 'spice')
    sun.agave(k, -.747, -.214, .037, .172)
    for i in range(3):
        k.box((.71, -.177, .069+i*.055), (.37, .294, .052), 'oak' if i % 2 else 'cut')


def build(k, style, role):
    guard, store = {'east_asia': (_parade, _twin), 'meso_sun': (_jaguar, _maize)}[style]
    (guard if role == 'barracks' else store)(k)

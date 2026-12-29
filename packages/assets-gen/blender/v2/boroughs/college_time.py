"""Two different calendars: the stepped horizon and the water-driven star drum."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from college_instruments import Dial, bay, lectern, orb
from east_asia_roofs import post, screen, tiles, plinth, stairs, lamp
from meso_sun_stone import agave, taper, coping, stairs as flight, pier, palapa


def _escapement(k, x, y):
    """Show the water wheel inside the tower, its feed and the bearing beam."""
    f = bay(x, y, -.783)
    d = Dial(f(0., .241, 1.067), -.783)
    k.beam(f(0., -.607, 1.067), f(0., .702, 1.067), .087, .102, 'tar')
    d.hoop(k, .427, .071, .092, 'oak', n=18)
    d.hoop(k, .401, .043, .051, 'gold', z=.057, n=18)
    for j in range(12):
        a = tau*j/12
        if j < 6:
            k.beam(d.p(a, -.416), d.p(a, .416), .051, .064, 'cut')
        k.beam(d.p(a, .432, -.103), d.p(a, .469, .104), .083, .064, 'copper')
    d.disc(k, .089, .113, 'gold', .018, 10)
    f.bar(k, .0, .619, .721, .083, .107, .789, 'tar')
    f.bar(k, .0, .618, 1.074, .147, .138, .111, 'gold')
    # Water passes the trailing edge of the paddle and returns to a squat cistern.
    for u, out, bottom, r, h in [(-.466, .362, 1.417, .139, .159),
                                 (0., .208, .317, .321, .211)]:
        k.drum(f(u, out, bottom), r*.69, r, h, 10, 'copper')
        k.drum(f(u, out, bottom+h-.046), r*1.067, r, .06, 10, 'gold')
        k.drum(f(u, out, bottom+h+.009), r*.864, r*.854, .013, 10, 'indigo')
    k.beam(f(-.467, .294, 1.556), f(-.303, .298, 1.518), .065, .082, 'copper')
    k.beam(f(-.464, .279, 1.427), (x-.575, y+.302, 1.621), .064, .076, 'tar')


def _star_drum(k, x, y):
    """Bronze drum with azimuth scales, a pierced sky and a sighting bar."""
    k.drum((x, y, 2.124), .169, .151, .467, 10, 'gold')
    k.drum((x, y, 2.354), .582, .657, .137, 18, 'copper')
    k.drum((x, y, 2.463), .643, .643, .095, 18, 'gold')
    k.drum((x, y, 2.542), .573, .573, .241, 18, 'indigo')
    k.drum((x, y, 2.771), .621, .624, .056, 18, 'gold')
    k.drum((x, y, 2.816), .552, .536, .049, 18, 'copper')
    base = Dial((x, y, 2.864), 0., 0.)
    base.marks(k, .529, .127, .005, 'linen', 36)
    for j in range(18):
        a = tau*j/18
        k.beam(base.p(a, .582, -.354), base.p(a, .582, -.081), .041, .041, 'gold')
        p = base.p(a+.168, .562, -.203)
        orb(k, p, .043 if j % 3 else .067, 'gold', 6, 3)
    d = Dial((x, y, 2.873), -.344, 1.415)
    d.hoop(k, .58, .081, .073, 'copper', start=0., end=pi, n=20)
    d.hoop(k, .57, .044, .037, 'gold', start=0., end=pi, z=.043, n=20)
    k.beam(d.p(.643, -.455, .118), d.p(.643, .893, .118), .091, .094, 'gold')
    k.beam(d.p(.643, -.453, .118), d.p(.643, .876, .118), .117, .091, 'oxblood')
    for t in (.773, -.227):
        k.beam(d.p(.643, t-.048, .118), d.p(.643, t+.045, .118), .144, .117, 'gold')
    d.disc(k, .123, .311, 'gold', -.104, 10)
    orb(k, d(0., .594), .082, 'gold', 8, 4)


def water(k):
    x, y = -.616, .54
    plinth(k, x, y, 1.414, 1.374, .34)
    k.box((x+.161, y+.516, .995), (.912, .235, 1.408), 'oxblood')
    k.box((x+.557, y, 1.047), (.196, 1.152, 1.422), 'tar')
    for i in (-1, 1):
        for j in (-1, 1):
            if i+j == -2:
                # Divide the southwest bay around the wheel, not across its face.
                post(k, x-.581, y+.297, .291, 1.766, .096)
                post(k, x+.289, y-.564, .291, 1.766, .096)
                k.beam((x-.581, y+.293, 1.649), (x-.571, y-.526, 1.731),
                       .081, .079, 'oxblood')
                k.beam((x+.291, y-.563, 1.416), (x-.51, y-.551, 1.711),
                       .076, .071, 'oxblood')
            else:
                post(k, x+i*.538, y+j*.546, .291, 1.766, .112)
    k.box((x, y, 1.766), (1.361, 1.353, .113), 'oxblood')
    tiles(k, (x, y, 1.862), 1.532, 1.554, .294, .129, 'moss_tile',
          detail=0, hip=.453, gilt=True)
    _escapement(k, x, y)
    _star_drum(k, x, y)
    # A separate, quieter tiled library with paper lights and a high gallery.
    plinth(k, .801, -.027, 1.162, 2.432, .293)
    k.box((.913, -.011, .903), (.736, 2.248, 1.217), 'oxblood')
    for i in (-1, 0, 1):
        a = -.053+.687*i
        screen(k, 1.289, a, .562, .447, .644, side=1)
        screen(k, .534, a, .581, .491, .658, side=-1)
    for a in (-1.118, -.382, .35, 1.064):
        post(k, .317, a, .282, 1.518, .105)
    k.box((.799, -.041, 1.521), (1.205, 2.493, .144), 'tar')
    tiles(k, (.794, -.027, 1.643), 1.292, 2.663, .735, .164,
          'coal', detail=1, axis='y', gilt=True)
    stairs(k, .85, -1.426, .703, .312, .318, 3)
    k.door(.864, -1.148, .298, .481, .918)
    standard(k, 'east_asia', (.422, -1.352, 1.515), .423, .843)
    standard(k, 'east_asia', (-1.36, .546, 1.762), .484, .927, (0., -1.))
    lamp(k, 1.222, -1.264, 1.541, .448)
    k.box((-.591, -.796, .094), (1.403, 1.137, .119), 'stone')
    k.box((-.589, -.794, .172), (1.447, 1.175, .068), 'chalk')
    lectern(k, (-.568, -.818, .197), .927, yaw=-.246, cover='oxblood', illumination='seal')


def _eclipse(k, f, z):
    """Horizon sight. An annular calendar split into limestone and jade glyphs."""
    centre = f(.0, .0, z)
    d = Dial(centre, -.421, 1.395)
    d.hoop(k, .726, .29, .227, 'stone', z=-.047, n=32)
    d.hoop(k, .848, .091, .293, 'copper', z=.01, n=32)
    d.hoop(k, .544, .087, .289, 'gold', z=.019, n=32)
    delta = tuple(t*.219 for t in d.n)
    for j in range(24):
        a = j*tau/24.
        left, right = a-.122, a+.122
        m = 'turquoise' if j % 3 == 0 else 'plaster' if j % 2 else 'sand'
        k.extrude([d.p(left, .588, -.093), d.p(left, .812, -.093),
                   d.p(right, .812, -.093), d.p(right, .588, -.093)], delta, m)
        if j % 3:
            d0 = [d.p(a, .625, .13), d.p(a+.061, .705, .13),
                  d.p(a, .769, .13), d.p(a-.061, .705, .13)]
            k.panel(d0[::-1], 'spice' if j % 2 else 'sill')
        else:
            k.beam(d.p(a, .633, .139), d.p(a, .792, .139), .052, .051, 'gold')
            k.beam(d.p(a-.087, .702, .139), d.p(a+.087, .702, .139), .049, .053, 'gold')
        r = 1.197 if j % 6 == 0 else 1.031 if j % 2 == 0 else .953
        if j in (0, 12):
            r = .963  # leave the transiting sightline clear of the cheek piers
        tip = d.p(a, r, .0)
        root = [d.p(a-.068, .869), d.p(a, .879, .087),
                d.p(a+.068, .869), d.p(a, .879, -.087)]
        for i in range(4):
            k.panel([root[i], root[i-1], tip], 'spice' if i % 2 else 'gold')
    # A solid solar disc suspended on two intersecting sighting lines.
    for a in (0., pi/2.):
        k.beam(d.p(a, -.547), d.p(a, .547), .059, .054, 'gold')
    d.disc(k, .243, .163, 'copper', -.073)
    d.disc(k, .182, .154, 'gold', .051)
    d.disc(k, .115, .067, 'amber', .193)
    for j in range(4):
        a = j*pi/2+pi*.25
        k.beam(d.p(a, .104, .217), d.p(a, .224, .127), .042, .043, 'gold')


def _gate(k, f):
    """Battered stone cheek piers and two linked stepped crenels."""
    for s in (-1, 1):
        u = .945*s
        f.bar(k, u, .0, 1.474, .647, .782, .849, 'lime')
        f.bar(k, u, .0, 1.774, .689, .837, .125, 'fossil')
        f.bar(k, u, .0, 1.986, .487, .606, .299, 'sand')
        f.bar(k, u, .0, 2.152, .541, .67, .071, 'copper')
        f.bar(k, 1.115*s, .0, 2.311, .266, .429, .27, 'lime')
        f.bar(k, 1.115*s, .0, 2.464, .292, .463, .088, 'fossil')
        f.bar(k, u, .343, 1.949, .332, .099, .198, 'turquoise')
        f.bar(k, u, .389, 1.949, .11, .075, .113, 'gold')
        f.bar(k, u, .385, 1.327, .671, .144, .135, 'turquoise')
    f.bar(k, .0, -.231, 1.571, 1.785, .35, .981, 'stone')
    f.bar(k, .0, -.207, 1.76, 1.702, .407, .095, 'sand')
    f.bar(k, .0, .0, 1.273, 1.858, .548, .318, 'lime')
    _eclipse(k, f, 2.344)


def dawn(k):
    taper(k, -.012, .433, .021, 2.856, 2.014, .463, 'lime', .117, .124)
    taper(k, -.011, .464, .461, 2.729, 1.891, .128, 'chalk', -.048)
    taper(k, -.01, .466, .572, 2.686, 1.814, .438, 'sand', .086, .114)
    coping(k, .0, .454, .988, 2.79, 1.857, .123, 8)
    flight(k, -.232, -1.389, .033, .8, 1.004, 1.074, 9, .136)
    # The measuring register wraps the side of the dais. The middle index
    # stands proud of the rest; light catches it at a shallower sun angle.
    for side in (-1, 1):
        g = bay(1.283*side, .468, side*pi/2)
        g.bar(k, 0., .035, .746, 1.635, .079, .247, 'sill')
        for i in range(-4, 5):
            u = i*.177
            g.bar(k, u, .083, .747, .152, .047, .213,
                  'turquoise' if i % 2 else 'copper')
            g.bar(k, u, .115, .75, .048, .046, .163 if i % 2 else .097, 'fossil')
        g.bar(k, .0, .124, .753, .139, .047, .049, 'gold')
    for i in range(5):
        u = -.984+.49*i
        k.box((u, 1.349, .735), (.395, .102, .281), 'sill')
        k.box((u, 1.419, .736), (.296, .061, .193), 'turquoise')
        k.box((u, 1.454, .735), (.114, .062, .111), 'sand')
    for j in range(2):
        taper(k, -1.087, -.054, 1.058+j*.209, .277-j*.067, .282-j*.062,
              .226, 'lime' if j == 0 else 'sand')
    k.box((-1.087, -.052, 1.521), (.209, .214, .093), 'turquoise')
    k.box((-1.083, -.051, 1.593), (.141, .138, .088), 'fossil')
    f = bay(.033, .487, -.421)
    _gate(k, f)
    f.hang(k, 'meso_sun', 1.737, .422, .579, u=-.951, out=.579)
    f.bar(k, -.95, .42, 1.735, .611, .099, .102, 'chalk')
    # A roofed archive at the foot of the eastern stair, fanning out into
    # the open observation deck rather than a second solid temple body.
    taper(k, .857, -.964, .026, .981, .848, .218, 'sand', .038)
    k.box((.866, -.968, .273), (1.004, .864, .081), 'fossil')
    for x in (.497, 1.22):
        for y in (-1.262, -.653):
            pier(k, x, y, .284, 1.046, .122, 'copper')
    k.box((.858, -.953, 1.339), (1.036, .812, .129), 'lime')
    k.box((.858, -.953, 1.411), (1.103, .829, .066), 'turquoise')
    palapa(k, .861, -.955, 1.455, 1.142, .858, .427, ridge=.287)
    standard(k, 'meso_sun', (1.14, -1.421, 1.331), .361, .669)
    lectern(k, (.837, -.987, .301), .581, yaw=-.216, cover='turquoise', illumination='steps')
    k.box((-1.087, -.936, .193), (.559, .744, .324), 'lime')
    k.box((-1.084, -.924, .39), (.603, .786, .112), 'chalk')
    agave(k, -1.082, -.968, .394, .363)

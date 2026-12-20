"""The King's Lists. A bent tribune faces the tilt rail, not a closed barracks.

All sightlines fall towards the street (-Y). The lance tips, both flying
standards and the curved purse box stay inside a single 3 by 3 building lot.
"""
from math import cos, pi, sin
from ford_dwellings import tiles
from ford_spur_wood import bow, loft, pier
from ford_watch import shield


def sand(k):
    # The outer bevel catches light at the street corner; the sand is worn
    # into two darker wheel tracks where the grooms rake it between passes.
    rim = [(-1.465, -.99), (-1.13, -1.428), (.96, -1.428), (1.447, -1.146),
           (1.447, 1.177), (1.21, 1.391), (-1.24, 1.391), (-1.465, 1.162)]
    k.extrude([(x, y, 0.) for x, y in rim], (0, 0, .071), 'sill')
    k.panel([(x*.99, y*.989, .073) for x, y in rim], 'sand')
    for j, y in enumerate((-.975, -.176)):
        for i in range(6):
            t = i*.418-1.262
            u = .028*sin(1.3*i+j)
            v = .026*cos(2.6*i-1.1*j)
            k.panel([(t, y+u-.059, .077), (t+.377, y+v-.067, .077),
                     (t+.316, y+.065, .077), (t+.043, y+u+.094, .077)], 'reed')
    for i in range(9):
        x = (i-4)*.245
        k.box((x, -1.375, .094), (.238, .119, .102),
              ['sill', 'quarry', 'fossil', 'quarry'][i % 4])
    for s in (-1, 1):
        for j in range(6):
            k.box((s*1.375, -.885+.343*j, .091), (.126, .33, .12), 'quarry' if j % 2 else 'sill')


def standards(k):
    # Tall at the open end, short by the squire's stairs. The swallowtails
    # point with the same wind; both point inwards of the collision hull.
    for x, y, top, length in [(-1.198, -1.09, 1.78, .699), (.666, -1.327, 1.216, .604)]:
        pier(k, x, y, .063, .367, .195, .121, 'quarry')
        k.box((x, y, .4), (.161, .145, .073), 'cut')
        k.beam((x, y, .392), (x, y, top+.096), .05, .05, 'oak')
        for z in (.533, top-.326, top+.042):
            k.box((x, y, z), (.075, .074, .06), 'gold')
        pier(k, x, y, top+.087, .162, .084, .013, 'gold')

        def point(u, t):
            return (x+length*u, y+.068*sin(6.4*u-.431*t)+.077*u,
                    top-.263*t-.077*sin(u*pi)+.069*u**3)
        for i in range(6):
            u, v = i/6, (i+1)/6
            for a, b, key in [(0., .15, 'gold'), (.15, .827, 'team'), (.827, 1., 'linen')]:
                if i == 5:
                    p = [point(u, a), point(u, b), point(v, b if b > .5 else a)]
                else:
                    p = [point(u, a), point(u, b), point(v, b), point(v, a)]
                k.panel(p, key)
                k.panel(p[::-1], key)


def fences(k):
    # Low spectator rail. No roof or high wall masking the two sand runs.
    for x in (-1.01, -.446, .204, .879):
        k.box((x, -1.366, .291), (.081, .084, .438), 'oak')
        k.box((x, -1.366, .533), (.099, .096, .055), 'cut')
    for z in (.25, .454):
        k.beam((-1.058, -1.366, z), (.951, -1.366, z), .051, .066, 'cut')
    for x, mat in [(-.713, 'oxblood'), (-.136, 'team'), (.424, 'oxblood')]:
        shield(k, x, -1.406, .416, .212, mat)
    # The long centre rail and its buffeting counterweights.
    for x in (-1.244, -.44, .44, 1.244):
        k.box((x, -.565, .319), (.086, .103, .494), 'tar')
        k.box((x, -.565, .554), (.102, .119, .085), 'gold')
        k.box((x, -.565, .144), (.193, .266, .131), 'oak')
    k.box((0., -.565, .369), (2.593, .07, .141), 'oxblood')
    k.box((0., -.565, .477), (2.606, .083, .076), 'linen')
    for i in range(7):
        k.box(((i-3)*.39, -.565, .481), (.189, .087, .078), 'madder')


def stand(k):
    # The stone steps bow inwards around the low projecting judge's box.
    for i, (y, z, span) in enumerate([(.304, .329, 2.717), (.626, .537, 2.636),
                                      (.94, .748, 2.476), (1.23, .927, 2.416)]):
        k.box((0., y, .035+z/2), (span, .353, z), 'sill' if i else 'quarry')
        k.box((0., y, .074+z), (span+.05, .35, .083), 'cut' if i else 'fossil')
        if i:
            k.box((0., y-.171, z+.041), (span+.076, .058, .061), 'oak')
    for i in range(9):
        x = (i-4)*.285
        k.box((x, 1.336, .664), (.278, .086, 1.21), 'quarry' if i % 3 else 'sill')
        k.box((x, 1.386, 1.27), (.274, .095, .068), 'fossil')
    for x in (-1.232, -.483, .483, 1.232):
        for y in (.316, 1.28):
            pier(k, x, y, .054, .562, .232, .158, 'sill')
            k.box((x, y, .607), (.213, .217, .083), 'fossil')
            k.box((x, y, 1.212), (.099, .111, 1.237), 'tar')
            k.box((x, y, 1.653), (.137, .149, .118), 'cut')
            k.beam((x, y, 1.325), (x, .799, 1.862), .073, .087, 'oak')
        k.box((x, .775, 1.793), (.094, 1.353, .093), 'oak')
    for i, (x, width) in enumerate([(-.858, .752), (0., .966), (.858, .752)]):
        for y in (.304, 1.316):
            bow(k, (x-width/2, y, 1.372), (x+width/2, y, 1.372),
                .338 if i == 1 else .292, .079, .095, steps=6)
            k.box((x, y, 1.728), (width, .1, .11), 'cut')
        k.box((x, .224, .781), (width, .074, .061), 'cut')
        k.box((x, .244, .58), (width-.056, .082, .349), 'oak')
        if i != 1:
            shield(k, x, .156, .675, .308, 'indigo')
            for sx in (-.246, .246):
                k.box((x+sx, .19, .612), (.039, .036, .302), 'cut')
    # Half octagonal royal box, with a gilded lip and knee braces.
    lip = [(-.472, .156), (-.285, -.061), (.285, -.061), (.472, .156), (.472, .316), (-.472, .316)]
    for z, h, mat in ((.369, .133, 'oak'), (.496, .317, 'oxblood'), (.811, .077, 'gold')):
        k.extrude([(x, y, z) for x, y in lip], (0, 0, h), mat)
    for x in (-.278, .278):
        k.beam((x, .205, .139), (x, -.045, .439), .083, .083, 'cut')
        k.box((x, -.061, .637), (.062, .061, .37), 'cut')
    shield(k, 0., -.12, .77, .467, 'team')


def pavilion(k):
    # A saddle-backed slate canopy. Lowered over the two side benches;
    # the centre of the ridge rises above the balcony like a crown.
    def surface(u, v):
        height = 2.11+.391*(1.-abs(u))**3+.146*u*u
        return (u*(1.207+.204*abs(v)), .752+.648*v,
                height-.383*abs(v)-.147*abs(v)*(1.-abs(v)))
    ribs = (-1., -.718, -.398, 0., .398, .718, 1.)
    stations = (-1., -.729, -.373, -.176, 0., .176, .373, .729, 1.)
    for u, v in zip(stations, stations[1:]):
        for a, b in zip(ribs, ribs[1:]):
            cover = [surface(u, a), surface(v, a), surface(v, b), surface(u, b)]
            tiles(k, cover, 'copper' if abs(u+v) < .28 else 'slate', .056)
        k.beam(surface(u, 0), surface(v, 0), .078, .081, 'gold')
        for s in (-1, 1):
            k.beam(surface(u, s), surface(v, s), .098, .113, 'oak')
            k.beam(surface(u, .983*s), surface(v, .983*s), .12, .043, 'cut')
    for u in (-1., -.176, .176, 1.):
        loft(k, [surface(u, v) for v in ribs], (1, 0, 0), .063, .059,
             'gold' if abs(u) < 1 else 'cut')
    # A continuous scalloped linen skirt cut over a dark backing.
    for i in range(13):
        u, v = 2*i/13-1., 2*(i+1)/13-1.
        def edge(t, depth):
            x, y, z = surface(t, -1.)
            return (x, y-.028-.021*sin(13*t*pi), z-.019-depth)
        p = [edge(u, 0), edge(u, .107), edge((u+v)/2, .193), edge(v, .107), edge(v, 0)]
        for panel in (p, p[::-1]):
            k.panel(panel, 'linen' if i % 2 == 0 else 'indigo')
    for s in (-1, 1):
        for t in (-1, 1):
            k.beam(surface(s, t), surface(s, 0), .078, .081, 'cut')
            k.beam((s*1.261, .795, 1.183), (s*1.267, .795+t*.486, 1.592), .073, .068, 'cut')
        k.box((s*1.26, .799, 1.19), (.079, 1.078, .094), 'oak')
        for i in range(3):
            k.box((s*1.279, .464+.252*i, .834+.147*i), (.067, .114, .564-.127*i), 'oak')
    for x, top in [(-1.195, 2.275), (0., 2.52), (1.195, 2.275)]:
        pier(k, x, .752, top-.074, .136, .133, .094, 'cut')
        pier(k, x, .752, top+.062, .173, .103, .016, 'gold')


def build(k):
    sand(k)
    stand(k)
    pavilion(k)
    fences(k)
    standards(k)

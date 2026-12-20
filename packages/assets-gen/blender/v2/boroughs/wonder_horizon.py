"""Solaris | House of the returning dawn.

A two-flight serpent stair is let into the battered stone mass. The deep lateral
courts turn back into the hill part-way up, with a much narrower porch and
the bronze dawn bird above them. Dimensions in tiles; the great stair faces -Y.
"""
from math import ceil, cos, dist, sin, tau

from meso_sun_stone import taper
from wonder_horizon_carvings import dawn, head
from wonder_orbits import silk


SOLE = .026
CROWN = 4.218
# A clear landing separates the shallower pitch from the summit flight.
FLIGHTS = ((-3.442, -1.491, SOLE, 2.162, 14), (-1.221, .233, 2.162, CROWN, 13))


def _beds(k, low, high, mat):
    """Keep the stone beds at the scale of the front returns.

    A six-tile flank mapped as one face enlarges both the joints and the grain.
    Divide only the long exposed planes into UV bays: no seams in the geometry,
    no separate brick boxes or extra thickness on the batter.
    """
    for i, b in enumerate(low):
        a, c, d = low[i-1], high[i-1], high[i]
        count = ceil(max(dist(a, b), dist(c, d))/2.21)
        left, right = a, c
        for j in range(1, count+1):
            def point(p, q):
                return tuple(v+(w-v)*j/count for v, w in zip(p, q)) if j < count else q
            u, v = point(a, b), point(c, d)
            k.panel([left, u, v, right], mat)
            left, right = u, v


def _retaining(k, profile, cut, slot, throat):
    """Shoulder of the hill around a true bite for the stair.

    The stone courses each have their own batter; the rim of one never repeats
    the footprint of the one below it. The slit leaves the rail core, below the
    crest, as load-bearing stone.
    """
    m = throat
    last = None
    for z, a, b, back, colour in profile:
        c = cut
        rim = [(-a+c, b), (-m, b), (-m, slot), (m, slot),
               (m, b), (a-c, b), (a, b+c), (a, back-c), (a-c, back),
               (-a+c, back), (-a, back-c), (-a, b+c)]
        current = [(x, y, z) for x, y in rim]
        if last is None:
            k.panel(current[::-1], colour)
        else:
            _beds(k, last, current, colour)
        last = current
    k.panel(last, 'chalk')


def _mountain(k):
    _retaining(k, [
        (SOLE, 3.453, -3.216, 3.417, 'sill'),
        (.206, 3.408, -3.178, 3.394, 'stone'),
        (.628, 3.237, -3.042, 3.21, 'quarry'),
        (.713, 3.267, -3.065, 3.247, 'sill'),
        (.814, 3.23, -3.016, 3.216, 'chalk')], .361, -2.73, 1.102)
    _retaining(k, [
        (.794, 3.114, -2.711, 3.123, 'stone'),
        (1.195, 2.992, -2.572, 2.948, 'lime'),
        (1.242, 3.047, -2.673, 3.017, 'oxblood'),
        (1.363, 3.185, -2.704, 3.136, 'fossil'),
        (1.418, 3.141, -2.643, 3.101, 'chalk')], .237, -2.107, 1.159)
    # A solid inner chamber. The surrounding ambulatory and its terminal
    # doorways are separate from this mass so low sunlight can reach the floor.
    _retaining(k, [
        (1.391, 2.054, -1.734, 2.223, 'quarry'),
        (1.617, 1.982, -1.619, 2.173, 'sill'),
        (2.553, 1.851, -1.433, 2.06, 'sand'),
        (2.812, 1.938, -1.568, 2.16, 'clay')], .117, -.707, 1.201)
    _retaining(k, [
        (2.754, 3.027, -1.849, 2.994, 'stone'),
        (2.892, 3.083, -1.89, 3.028, 'quarry'),
        (2.968, 3.051, -1.897, 2.994, 'chalk')], .234, -.626, 1.167)
    _retaining(k, [
        (2.95, 2.653, -1.251, 2.741, 'lime'),
        (3.457, 2.419, -.927, 2.482, 'plaster'),
        (3.517, 2.473, -.971, 2.545, 'clay'),
        (3.649, 2.584, -1.08, 2.633, 'fossil')], .256, -.108, 1.222)
    _retaining(k, [
        (3.633, 2.287, -.654, 2.467, 'stone'),
        (4.051, 2.067, -.406, 2.306, 'lime'),
        (4.127, 2.135, -.466, 2.383, 'sill'),
        (CROWN, 2.19, -.483, 2.419, 'fossil')], .157, .197, 1.189)


def _fret(k):
    """Reversed wave and greenstone eye, following the actual batter of the hill."""
    def course(origin, axis, fall, pitch, count):
        x, y = origin
        a, b = axis
        # Carve each silhouette into the wall. One wave fills an entire bay;
        # a second, smaller stone under the return catches the last light.
        def cut(path, depth, mat):
            back = []
            for u, v in path:
                w = pitch*(i+u-count*.5)
                t = .108+.803*v
                d = .027+fall*t
                back.append((x+a*w-b*d, y+b*w+a*d, 2.95+.507*t))
            k.extrude(back, (depth*b, -depth*a, .0), mat)

        for i in range(count):
            cut([(.021, .0), (.21, .0), (.21, .31), (.36, .31), (.36, .65),
                 (.529, .65), (.529, .99), (.189, .99), (.189, .644),
                 (.021, .644)], .081, 'clay')
            cut([(.407, .0), (.964, .0), (.964, .995), (.669, .995), (.669, .72),
                 (.789, .72), (.789, .358), (.407, .358)], .084, 'copper')
            cut([(.465, .474), (.598, .474), (.598, .591), (.465, .591)], .095, 'gold')

    for s in (-1, 1):
        course((s*2.653, .759), (0., s), .234, .69, 4)
        course((s*1.695, -1.251), (1., 0.), .324, .784, 1)
    course((.0, 2.741), (-1., .0), .259, .679, 6)


def _stair(k):
    for flight, (start, stop, foot, summit, count) in enumerate(FLIGHTS):
        dy, dz = (stop-start)/count, (summit-foot)/count
        for j in range(count):
            # Dressed nosings catch a short crescent of sunlight. The risers
            # are backed by the inclined solid; avoid alternating piano keys.
            y, z = start+j*dy, foot+(j+1)*dz
            if j == count-1:
                z += .012  # proud threshold; not coplanar with the landing
            mat = ('chalk', 'fossil', 'chalk', 'lime', 'fossil')[j % 5]
            bottom = max(z-dz-.087, .021)
            k.extrude([(-.932, y, bottom), (-.932, y+dy+.018, bottom),
                       (-.932, y+dy+.018, z), (-.932, y+.016, z),
                       (-.932, y, z-.029)], (1.864, .0, .0), mat)
        for s in (-1, 1):
            x = s*1.066
            edge = x-.195
            # The flight dies into the back of the carving, clear of its jaw.
            dy0, dz0 = (.548, .60) if not flight else (.013, .018)
            k.extrude([(edge, start+dy0, .024), (edge, stop, .024),
                       (edge, stop, summit+.092), (edge, start+dy0, foot+dz0+.092)],
                      (.39, .0, .0), 'lime')
            k.beam((x, start+dy0, foot+dz0+.164), (x, stop, summit+.167), .443, .146, 'chalk', True)
            # Overlapping copper and malachite scales light the winding ridge.
            for i in range(0 if flight else 3, 9):
                def spot(t):
                    q = (i+t)/9.
                    return (x, start+(stop-start)*q, foot+(summit-foot)*q+.236)
                k.beam(spot(.061), spot(.974), .248, .069,
                       'turquoise' if (i+flight) % 3 else 'copper', True)
            if flight == 0:
                head(k, x)
                taper(k, x, -1.364, 1.728, .535, .476, .744, 'fossil', .065)
                k.box((x, -1.366, 2.477), (.381, .395, .089), 'copper')
            else:
                taper(k, x, .242, 4.112, .564, .508, .41, 'chalk', .066)
    # The heart of the stair and the level stone between the two flights.
    for i, (front, back, low, high, _) in enumerate(FLIGHTS):
        top = -.008 if not i else -.018
        k.extrude([(-.898, front+.026, .019), (-.898, back, .019),
                   (-.898, back, high+top), (-.898, front+.026, low+.033)],
                  (1.796, 0., 0.), 'stone')
    k.box((0., -1.342, 1.093), (2.114, .325, 2.138), 'fossil')


def _pier(k, x, y, floor, rise, w, inlay):
    """Splayed column with a cut waist and a block cap; no classical bell."""
    taper(k, x, y, floor-.026, w*1.40, w*1.4, .157*rise, 'quarry', w*.151, w*.236)
    taper(k, x, y, floor+.111*rise, w*1.099, w*1.099, .651*rise, 'chalk', w*.107, w*.174)
    taper(k, x, y, floor+.749*rise, w*.92, w*.92, .084*rise, inlay, -.011, w*.154)
    taper(k, x, y, floor+.827*rise, w*.966, w*.966, .182*rise, 'fossil', -w*.189, w*.167)


def _galleries(k):
    for s in (-1, 1):
        # Broad opening along the shoulder, with roof beams perpendicular
        # to the procession. The darker inner wall stays visible through it.
        for j, y in enumerate((-1.538, -.522, .51, 1.553, 2.537)):
            _pier(k, s*2.682, y, 1.417, 1.292, .415, 'clay' if j % 2 else 'copper')
            k.beam((s*1.774, y, 2.701), (s*2.963, y, 2.701), .319, .139, 'oxblood', True)
        k.box((s*2.691, .51, 2.631), (.473, 4.611, .259), 'quarry')
        k.box((s*2.922, .515, 2.689), (.117, 4.564, .114), 'copper')
        k.box((s*2.761, .53, 1.459), (.331, 4.504, .115), 'sill')
        # The porch turns around the corner into the two forecourts.
        _pier(k, 1.596*s, -1.669, 1.411, 1.243, .386, 'clay')
        k.box((1.965*s, -1.596, 2.647), (1.51, .433, .236), 'chalk')
        k.box((1.926*s, -1.812, 2.678), (1.379, .074, .104), 'oxblood')
        for y in (-1.046, .0, 1.039, 2.056):
            k.box((s*1.948, y, 2.054), (.169, .548, .705), 'oxblood')
            k.box((s*2.041, y, 2.034), (.064, .382, .679), 'shade')
            k.box((s*2.058, y, 2.39), (.098, .539, .112), 'fossil')
        # Double procession marks the public entrance; the standards stay
        # between the stela and the stair rather than on a floating pole.
        x, y = 1.908*s, -2.018
        taper(k, x, y, 1.387, .732, .536, 1.744, 'lime', .069, .073)
        k.box((x, y, 3.116), (.772, .53, .137), 'fossil')
        k.box((x, y-.229, 3.016), (.94, .274, .181), 'copper')
        silk(k, 'meso_sun', (x, y-.409, 3.047), .841, 1.247)
        # Braziers at the threshold. Coal and cut logs rather than a flat flame.
        a, b = 2.75*s, -2.235
        taper(k, a, b, 1.402, .521, .548, .327, 'stone', .077)
        k.drum((a, b, 1.694), .204, .393, .221, 12, 'copper')
        k.drum((a, b, 1.91), .377, .361, .067, 12, 'gold')
        k.drum((a, b, 1.964), .33, .317, .069, 12, 'iron')
        for j in (-1, 0, 1):
            k.beam((a+.103*j, b-.187, 2.024),
                   (a+.143*j, b+.181, 2.042+j*.032), .092, .103, 'tar' if j else 'clay', True)
    # Keep the central opening clear from the setting sun to the inner disk.
    for x in (-1.791, -.817, .817, 1.791):
        _pier(k, x, 2.679, 1.418, 1.263, .412, 'copper')
        k.box((x, 2.601, 2.696), (.36, .796, .136), 'oxblood')
    k.box((0., 2.711, 2.62), (5.451, .374, .293), 'quarry')
    # The gilt rosette of sunset: a recessed, corbelled opening in the gallery.
    k.box((0., 2.108, 2.067), (2.031, .26, 1.269), 'clay')
    for s in (-1, 1):
        k.box((.726*s, 2.225, 2.071), (.259, .459, 1.323), 'chalk')
        k.box((s*.49, 2.24, 2.364), (.31, .388, .202), 'fossil')
        silk(k, 'meso_sun', (1.571*s, 2.99, 2.697), .779, 1.155, (-1., .0))
    k.box((.0, 2.251, 1.942), (1.16, .053, 1.144), 'shade')
    _sun(k, 2.268, 2.05, .295, 1)


def _sun(k, y, z, radius, side):
    ring = [(radius*cos(tau*i/16), y, z+radius*sin(tau*i/16)) for i in range(16)]
    k.extrude(ring[::-side], (0., .086*side, 0.), 'gold')
    for j in range(4):
        a, b = cos(tau*j/4), sin(tau*j/4)
        k.beam((.96*a*radius, y+.032*side, z+.96*b*radius),
               (1.678*a*radius, y+.042*side, z+1.678*b*radius),
               .122, .119, 'gold')


def _sanctuary(k):
    """A deep roof on two narrow stone vaults with a light-well under the bird."""
    for s in (-1, 1):
        _pier(k, s*.724, .433, CROWN, 1.468, .403, 'copper')
        _pier(k, s*1.473, .417, CROWN, 1.473, .482, 'oxblood')
        _pier(k, 1.49*s, 1.967, CROWN, 1.48, .451, 'copper')
        taper(k, s*.902, 1.414, CROWN-.016, .553, 1.467, 1.46, 'stone', .064)
        for i in range(3):
            k.box((1.552*s, .852+i*.359, 4.947), (.349, .165, 1.25), 'fossil')
        k.box((s*1.53, 1.21, 4.309), (.479, 1.337, .218), 'quarry')
        k.box((s*1.525, 1.21, 5.51), (.498, 1.39, .223), 'quarry')
        k.box((s*.61, .888, 5.522), (.316, 1.172, .254), 'fossil')
        k.box((s*.522, .758, 5.595), (.263, 1.359, .162), 'chalk')
    # The rising and setting sun can be seen from opposite sides of the shrine.
    k.box((0., 1.412, 4.402), (1.224, .847, .391), 'quarry')
    k.box((0., 1.387, 4.641), (1.153, .808, .105), 'copper')
    k.box((0., 1.65, 5.08), (1.426, .451, .841), 'oxblood')
    _sun(k, 1.435, 5.068, .249, -1)
    _sun(k, 1.859, 5.068, .256, 1)
    for z, w, d, h, dye, inset in (
        (5.643, 3.617, 2.084, .153, 'sill', -.053),
        (5.781, 3.533, 1.967, .224, 'clay', .039),
        (5.983, 3.698, 2.102, .083, 'copper', -.083),
        (6.051, 3.917, 2.249, .123, 'fossil', .052),
    ):
        taper(k, 0., 1.174, z, w, d, h, dye, inset, .111)
    for j in range(-4, 5):
        for face in (-1, 1):
            x = .374*j
            k.box((x, 1.174+.977*face, 5.895), (.242, .101, .16), 'chalk')
            k.box((x, 1.174+1.034*face, 5.895), (.137, .051, .081), 'gold' if not j % 2 else 'jade')
    taper(k, .0, 1.167, 6.148, 1.564, 1.362, .112, 'stone', .123)


def mountain(k):
    _mountain(k)
    _fret(k)
    _stair(k)
    _galleries(k)
    _sanctuary(k)
    dawn(k)

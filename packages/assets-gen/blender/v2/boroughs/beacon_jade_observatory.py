"""The calendar office and bronze armillary of the Imperial Observatory.

The gameplay role is imperial_academy, but the seat is 司天观星台. Leave the
open sky over a working instrument: the register hall is behind and below it.
"""
from math import cos, sin, tau

from beacon_jade_ceramic import hall_tiles
from east_asia_roofs import lamp, post, screen
from fortress_relief import standard


X, Y = -.394, .036
FLOOR, CENTRE = 1.046, 2.147
AZIMUTH = -.378


def _observing_floor(k):
    """A bitten-out stair, flanked by the same battered stone as the retaining wall."""
    def ring(r, front, z):
        return [(X+u, v, z) for u, v in (
            (-r+.103, front), (-.391, front), (-.391, -.691), (.391, -.691),
            (.391, front), (r-.103, front), (r, front+.104), (r, .581),
            (r-.096, .673), (-r+.109, .673), (-r, .573), (-r, front+.105))]
    prev = None
    for z, half, y, mat in (
        (.026, 1.01, -1.028, 'sill'), (.217, .984, -1.011, 'stone'),
        (.276, .995, -1.012, 'quarry'), (.836, .907, -.906, 'stone'),
        (.91, .937, -.94, 'sill'), (.972, .999, -.987, 'quarry'),
        (FLOOR, .978, -.979, 'chalk')):
        face = ring(half, y, z)
        if prev:
            k.join(prev, face, mat)
        else:
            k.panel(face[::-1], mat)
        prev = face
    k.panel(prev, 'fossil')
    for j in range(8):
        y = -1.431+j*.093
        z = .043 + (FLOOR-.036)*(j+1)/8
        k.extrude([(X-.347, y, .032), (X-.347, y+.098, .032),
                   (X-.347, y+.098, z), (X-.347, y+.009, z),
                   (X-.347, y, z-.021)], (.694, .0, .0), 'chalk' if j%3 else 'quarry')
    for s in (-1, 1):
        x = X+s*.393
        k.extrude([(x-.062, -1.412, .03), (x-.062, -.672, .03),
                   (x-.062, -.672, 1.176), (x-.062, -1.412, .196)],
                  (.124, .0, .0), 'quarry')
        k.beam((x, -1.399, .226), (x, -.684, 1.192), .153, .079, 'chalk', True)
        # Tall cheeks carry the court colours below their stone caps.
        standard(k, 'east_asia', (X+.662*s, -1.066, .954), .371, .582)
        for c in (-1, 1):
            k.beam((X+.662*s+c*.129, -.901, .946),
                   (X+.662*s+c*.129, -1.079, .955), .041, .05, 'oak')
        # Sighting stones at the ends of the horizon line. A broken rail
        # keeps the stair accessible, leaving the sun's path unobstructed.
        for u, v in ((.404, -.742), (.851, -.814), (.848, -.199), (.849, .462)):
            k.box((X+s*u, v, 1.169), (.103, .099, .286), 'quarry')
            k.drum((X+s*u, v, 1.284), .086, .061, .081, 8, 'chalk')
        k.beam((X+s*.397, -.742, 1.239), (X+s*.887, -.814, 1.239), .064, .069, 'chalk')
        k.beam((X+s*.851, -.815, 1.215), (X+s*.85, .498, 1.215), .061, .064, 'chalk')
        k.beam((X+s*.852, -.815, 1.09), (X+s*.851, .498, 1.09), .081, .082, 'stone')
    # The western face carries a little inlaid Dipper on its bronze register.
    k.box((-1.355, -.162, .571), (.099, .687, .374), 'sill')
    k.box((-1.419, -.162, .571), (.049, .572, .268), 'copper')
    stars = [(-1.445, -.162+u, .571+v) for u, v in (
        (-.236, .084), (-.143, .066), (-.068, -.016), (.023, -.024),
        (.089, .074), (.221, .035), (.173, -.081))]
    for a, b in zip(stars, stars[1:]+[stars[3]]):
        k.beam(a, b, .016, .016, 'gold')
        x, y, z = a
        k.extrude([(x+.01, y+.031*cos(j*tau/6), z-.031*sin(j*tau/6))
                   for j in range(6)], (-.034, .0, .0), 'gold')


def _archive(k):
    # A narrow register hall sits under one long swept roof. The painted posts
    # stand proud of the plaster, beyond the trellis shutters on both ends.
    k.box((.0, 1.045, .135), (2.513, .664, .224), 'stone')
    k.box((.0, 1.044, .238), (2.531, .685, .068), 'chalk')
    k.box((.0, 1.064, .879), (2.251, .397, 1.273), 'plaster')
    for x in (-1.154, -.576, .0, .576, 1.154):
        for y in (.795, 1.309):
            post(k, x, y, .255, 1.574, .087, ornate=abs(x) > 1.)
        k.beam((x, .685, 1.521), (x, 1.375, 1.521), .112, .094, 'oxblood')
    for y in (.791, 1.313):
        k.box((.0, y, 1.561), (2.51, .121, .09), 'tar')
        k.box((.0, y, 1.431), (2.399, .085, .069), 'oxblood')
        k.box((.0, y, .441), (2.367, .084, .093), 'oak')
    for x in (-.867, -.286, .286, .867):
        screen(k, x, .852, .647, .446, .718)
        k.box((x, 1.267, .987), (.411, .052, .633), 'shade')
        for u in (-.132, .0, .132):
            k.box((x+u, 1.293, .989), (.096, .035, .589), 'linen')
        k.box((x, 1.304, .813), (.458, .056, .041), 'oak')
    for s in (-1, 1):
        screen(k, s*1.135, 1.063, .596, .365, .687, side=s)
        standard(k, 'east_asia', (s*.569, 1.407, 1.483), .348, .617, (-1., .0))
    hall_tiles(k, (.0, 1.011, 1.626), 2.764, .831, .469, .172, 'coal', detail=2, hip=.416)


def _porch(k):
    # The scribes' door opens below the observatory, not onto its staircase.
    k.box((.971, -.102, .106), (.851, 1.662, .162), 'stone')
    k.box((.971, -.108, .218), (.886, 1.691, .098), 'chalk')
    for i in range(2):
        k.box((.989, -1.178+.168*i, .079+.041*i), (.634-.031*i, .205, .097+.074*i), 'quarry')
    k.box((1.016, .103, .717), (.487, 1.095, .932), 'plaster')
    for y in (-.783, -.41, .071, .604):
        for x in (.693, 1.284):
            post(k, x, y, .245, 1.229, .081)
        k.beam((.61, y, 1.185), (1.379, y, 1.185), .087, .103, 'oxblood')
    for s, x in ((-1, .692), (1, 1.281)):
        k.box((x, -.071, 1.227), (.105, 1.565, .079), 'tar')
        for y in (-.174, .315):
            screen(k, .768 if s < 0 else 1.267, y, .516, .344, .496, side=s)
    # Tall doors and sliding reed shutters in the recessed porch.
    k.box((1.011, -.444, .717), (.414, .094, .872), 'shade')
    for s in (-1, 1):
        x = 1.011+.098*s
        k.box((x, -.491, .688), (.192, .054, .801), 'oak')
        screen(k, x, -.521, .642, .137, .381, wood='oxblood')
        k.box((x-.044*s, -.529, .539), (.032, .037, .081), 'gold')
    k.box((.986, -.789, 1.068), (.614, .089, .137), 'oxblood')
    k.box((.986, -.835, 1.068), (.336, .034, .139), 'copper')
    for x in (.732, 1.236):
        k.beam((x, -.721, 1.163), (x, -.887, 1.163), .042, .047, 'oak')
        lamp(k, x, -.864, 1.159, .291)
    hall_tiles(k, (.994, -.123, 1.272), .901, 1.666, .373, .136, 'slate',
               detail=1, axis='y', hip=.397)


def _hoop(k, radius, width, depth, azimuth, tilt, z, edge, face, count=40):
    """Cast hoop with a radial edge and two engraved flat faces."""
    a, b = cos(azimuth), sin(azimuth)
    c, s = cos(tilt), sin(tilt)

    def section(i):
        u, v = cos(i*tau/count), sin(i*tau/count)
        return [(X+r*(u*a-v*b*c)+d*b*s, Y+r*(u*b+v*a*c)-d*a*s, z+r*v*s+d*c)
                for r, d in ((radius-width, -depth), (radius-width, depth),
                             (radius+width, depth), (radius+width, -depth))]

    prev = section(0)
    for i in range(1, count+1):
        row = section(i)
        for j in range(4):
            k.panel([prev[j-1], prev[j], row[j], row[j-1]], face if not j%2 else edge)
        prev = row


def _tube(k):
    """A polar sight with flared collars and a hollow eye at each end."""
    a, b, c, s = cos(AZIMUTH), sin(AZIMUTH), cos(.49), sin(.49)

    def section(t, r):
        ring = []
        for j in range(10):
            d, e = r*cos(j*tau/10), r*sin(j*tau/10)
            ring.append((X+t*c*a-d*b-e*s*a, Y+t*c*b+d*a-e*s*b, CENTRE+t*s+e*c))
        return ring

    prev = None
    for t, radius, dye in (
        (-.889, .04, 'shade'), (-.953, .04, 'iron'), (-.956, .092, 'gold'),
        (-.884, .086, 'gold'), (-.849, .058, 'copper'), (-.134, .048, 'gold'),
        (-.086, .113, 'gold'), (.012, .131, 'copper'), (.106, .094, 'gold'),
        (.127, .048, 'copper'), (.851, .058, 'gold'), (.882, .091, 'copper'),
        (.94, .09, 'gold'), (.944, .036, 'gold'), (.866, .034, 'iron')):
        ring = section(t, radius)
        if prev:
            k.join(prev, ring, dye)
        else:
            k.panel(ring[::-1], dye)
        prev = ring
    k.panel(prev, 'shade')


def _dragons(k):
    """Four counter-curved bronze supports terminate under the horizon band."""
    for i in range(4):
        a, b = cos((i+.5)*tau/4), sin((i+.5)*tau/4)
        def pt(r, u, z):
            return X+a*r-b*u, Y+b*r+a*u, z

        last = None
        for z, r, u, d, w, mat in (
            (1.139, .489, -.027, .153, .102, 'gold'), (1.249, .556, -.072, .106, .101, 'copper'),
            (1.366, .676, -.052, .091, .079, 'gold'), (1.451, .701, .017, .066, .059, 'copper'),
            (1.662, .657, .09, .056, .062, 'copper'), (1.771, .673, .083, .089, .073, 'gold'),
            (1.84, .736, .061, .111, .092, 'gold'), (1.905, .762, .021, .097, .079, 'copper'),
            (2.013, .746, .0, .079, .08, 'gold'), (2.066, .737, .0, .124, .101, 'gold')):
            ring = [pt(r+d*cos(j*tau/8), u+w*sin(j*tau/8), z) for j in range(8)]
            if last:
                k.join(last, ring, mat)
            else:
                k.panel(ring[::-1], mat)
            last = ring
        k.panel(ring, 'gold')
        k.beam(pt(.692, .032, 1.772), pt(.536, .0, 1.54), .056, .071, 'gold', True)
        k.beam(pt(.534, .005, 1.583), pt(.562, .0, 1.214), .072, .073, 'copper', True)
        for u in (-.083, .083):
            k.beam(pt(.754, .039+.41*u, 1.817), pt(.852, u*1.257, 1.988), .052, .048, 'gold', True)


def _armillary(k):
    k.drum((X, Y, FLOOR-.018), .639, .641, .085, 20, 'sill')
    k.drum((X, Y, 1.108), .672, .639, .088, 20, 'chalk')
    k.drum((X, Y, 1.182), .521, .495, .061, 20, 'copper')
    k.drum((X, Y, 1.24), .264, .194, .187, 12, 'gold')
    _dragons(k)
    _hoop(k, .754, .072, .046, .0, .0, 2.08, 'copper', 'gold')
    for i in range(24):
        a = i*tau/24
        r = .689 if not i%3 else .744
        k.beam((X+r*cos(a), Y+r*sin(a), 2.127),
               (X+.817*cos(a), Y+.817*sin(a), 2.127), .027, .021, 'copper')
    _hoop(k, .738, .035, .058, AZIMUTH, tau/4, CENTRE, 'gold', 'gold')
    _hoop(k, .679, .032, .03, AZIMUTH+tau/4, tau/4, CENTRE, 'gold', 'copper')
    # The oblique inner ring shares a diameter with the polar sight.
    _hoop(k, .574, .031, .037, -.646, 1.109, CENTRE, 'gold', 'gold', 32)
    _tube(k)


def observatory(k):
    _observing_floor(k)
    _archive(k)
    _porch(k)
    _armillary(k)

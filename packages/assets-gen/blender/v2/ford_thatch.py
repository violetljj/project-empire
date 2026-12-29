"""Combed water reed with a rolled, sparred ridge on the cottage lot."""
from math import cos, sin


def sheathing(u, side):
    # One continuous cut through the ridge roll, scalloped skirt, main
    # coat and clipped eave. A few bundles follow a slightly different
    # fall; keep them joined so there is no see-through between them.
    x = 1.196 * u
    camber = .084 * abs(u)**2.4 - .017*cos(5.8*u)
    comb = .011*cos(31*u) + .007*sin(15*u)
    hem = .021*sin(17*u) + .012*cos(27*u + side)
    brow = .223 + .022*cos(25*u)
    cut = .974 + hem
    rows = [
        (0., 1.89), (.061, 1.874), (.142, 1.807),
        (brow, 1.733 - .92*(brow - .223)),
        (brow - .017, 1.657 - .92*(brow - .223)),
        (.422, 1.456), (.659, 1.249), (.891, 1.118),
        (cut, 1.082), (cut + .021, 1.034), (cut - .011, .962),
    ]
    return [(x, side * t, z + camber + t * comb) for t, z in rows]


def spar(k, a, b, side, reverse):
    # Fold the split hazel over the actual cap stations. Flat strips
    # need only a top face, not a beam hidden inside the roof.
    edges = []
    for j, t in enumerate((0., .28, .64, 1.)):
        if reverse:
            t = 1. - t
        u = a + (b - a) * (.06 + .88*t)
        pair = []
        for shift in (-.01, .01):
            x, y, z = sheathing(u + shift, side)[j]
            pair.append((x, y, z + (.018 if reverse else .011)))
        edges.append(pair)
    for (lo, hi), (ll, hh) in zip(edges, edges[1:]):
        corners = [lo, ll, hh, hi]
        k.panel(corners if side < 0 else corners[::-1], 'cut')


def canopy(k):
    # Use the existing patina swatch. Broad shape and the dark reveal
    # beneath the folded cap are the main cues at normal play distance.
    count = 20
    if not hasattr(k, 'harvest'):
        k.harvest = []
    for side in (-1, 1):
        cross = [sheathing(2*i/count - 1, side) for i in range(count + 1)]
        for i, (left, right) in enumerate(zip(cross, cross[1:])):
            hue = 1. + .063*sin(4.76*i + .6*side) + .041*cos(1.41*i)
            for j in range(len(left)-1):
                face = [left[j], left[j+1], right[j+1], right[j]]
                light = (.87 if j < 3 else .52 if j == 3 else
                         1.07 if j < 8 else .96 if j == 8 else .72)
                dye = light * hue
                k.harvest.append((len(k.verts), (dye, .93*dye, .88*dye)))
                k.panel(face if side < 0 else face[::-1], 'reed')
            a, b = left[-1], right[-1]
            under = [a, (a[0], side*.644, 1.059), (b[0], side*.644, 1.059), b]
            k.panel(under if side < 0 else under[::-1], 'oak')

        # Close the exposed margins against the actual oak verges.
        for end, profile in ((-1, cross[0]), (1, cross[-1])):
            x = profile[0][0]
            heel = (x, 0., 1.686)
            tip = (x, side*.926, .953)
            mid = (x, side*.61, 1.171)
            for j, (p, q) in enumerate(zip(profile, profile[1:])):
                back = heel if j < 5 else mid if j < 8 else tip
                face = [p, q, back]
                if j == 4:
                    face.insert(2, mid)
                if j == 7:
                    face.insert(2, tip)
                k.panel(face if side*end < 0 else face[::-1], 'reed')
            k.beam(heel, mid, .074, .093, 'oak')
            k.beam(mid, tip, .074, .093, 'oak')
        for j in range(8):
            for reverse in (True, False):
                spar(k, -.98 + j*.245, -.735 + j*.245, side, reverse)


def fittings(k):
    from ford_livery import banner
    # The dyed cloth hangs from two sockets in the projecting eave.
    for u in (.66, .98):
        k.beam((u, -.73, 1.012), (u, -1.008, .921), .046, .056, 'oak')
    banner(k, .82, -1.076, .961, .286, .469)
    # Courses under the coping and a sooted return at the chimney mouth.
    k.box((.639, .289, 1.984), (.267, .304, .043), 'oxblood')
    for side in (-1, 1):
        k.box((.639, .289 + .126*side, 2.118), (.29, .059, .037), 'clay')
        k.box((.639 + .117*side, .289, 2.118), (.056, .195, .037), 'clay')

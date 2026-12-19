"""The three dawns: a high central challenge flanked by two low marks."""
from math import cos, pi, sin

from bastion_standards import standard
from meso_sun_stone import agave, coping, palapa, pier, stairs, taper
from range_gear import bows, quiver
from range_yards import butt, line


def _sunrise(k, x, y, h):
    """A rising sun of folded copper rays above the stepping stones."""
    def p(t, r, d):
        return x-d, y-r*cos(t), h+r*sin(t)

    for i in range(11):
        a = (i+.5)*pi/11
        t = .359 if i % 2 else .288
        rim = [p(a-.136, .181, -.008), p(a, .171, .061),
               p(a+.136, .181, -.008), p(a, .172, -.054)]
        tip = p(a, t, .003)
        for j in range(4):
            k.panel([rim[j], rim[j-1], tip], 'spice' if j % 2 else 'gold')
    for r, d, c in [(.217, .122, 'copper'), (.162, .137, 'gold'), (.081, .159, 'amber')]:
        k.extrude([p(i*pi/12, r, -.053) for i in range(13)], (-d, 0, 0), c)


def _stop(k):
    # Three offset platforms support the three legs of each butt. The stone
    # risers recess towards the number-one target at the centre of the wall.
    taper(k, .991, -.402, .023, .934, 2.067, .156, 'lime')
    taper(k, .994, -.408, .172, .781, .897, .266, 'sand', .035)
    taper(k, .996, -.408, .432, .792, .874, .069, 'fossil', .008)
    taper(k, 1.242, -.403, .167, .438, 2.037, .94, 'lime', .061)
    k.box((1.227, -.405, 1.114), (.407, 2.062, .107), 'chalk')
    for i in (-1, 1):
        y = -.408+i*.743
        k.box((1.04, y, .673), (.113, .478, .712), 'reed')
        k.box((1.036, y, 1.047), (.211, .561, .084), 'turquoise')
        pier(k, 1.205, -.405+i*.919, .184, .974, .157, 'turquoise')
    taper(k, 1.229, -.404, 1.149, .426, 1.294, .288, 'sand', .065)
    k.box((1.177, -.403, 1.416), (.387, 1.236, .079), 'fossil')
    k.box((1.041, -.412, 1.021), (.11, .756, .77), 'reed')
    for i in (-1, 0, 1):
        y = -.404+i*.449
        k.box((1.159, y, 1.504), (.222, .393, .114), 'turquoise')
        k.box((1.108, y, 1.564), (.335, .404, .072), 'fossil')
    taper(k, 1.174, -.407, 1.575, .299, .809, .169, 'lime')
    k.box((1.158, -.405, 1.737), (.326, .763, .081), 'turquoise')
    _sunrise(k, 1.121, -.405, 1.769)


def _hall(k):
    # Staircase, columns and high thatch face the approach from the west.
    x, y = -.036, .946
    taper(k, x, y, .022, 1.51, 1.013, .37, 'lime', .089, .071)
    taper(k, x, y, .384, 1.343, .852, .261, 'sand', .046)
    coping(k, x, y+.024, .621, 1.422, .822, .114, 5)
    k.box((x, .546, .528), (1.268, .11, .087), 'copper')
    base = len(k.verts)
    stairs(k, y, -1.411, .024, .596, .731, .698, 7)
    for i in range(base, len(k.verts)):
        u, v, z = k.verts[i]
        k.verts[i] = v, 2*y-u, z
    k.box((.477, .948, 1.221), (.128, .776, 1.017), 'sand')
    k.box((-.02, 1.295, 1.213), (1.182, .118, 1.), 'lime')
    for a in (-.566, .457):
        for b in (.61, 1.264):
            pier(k, a, b, .71, 1.047, .157, 'turquoise')
    k.box((-.04, .935, 1.783), (1.37, .945, .12), 'lime')
    k.box((-.038, .929, 1.836), (1.486, .996, .082), 'turquoise')
    k.box((-.038, .919, 1.904), (1.553, 1.079, .072), 'plaster')
    palapa(k, -.035, .915, 1.963, 1.786, 1.129, .575, ridge=.691)
    standard(k, 'meso_sun', (-.243, .349, 1.813), .407, .832)
    k.box((-.681, .941, 1.813), (.107, .864, .087), 'tar')
    standard(k, 'meso_sun', (-.794, .949, 1.812), .435, .638, (0., -1.))
    bows(k, line(.052, 1.058), .713, 2, width=.494, high=.868, mat='cut')
    quiver(k, (.252, .673, .721), .106, 5, 'turquoise')
    agave(k, -.562, .513, .021, .128)
    agave(k, 1.175, .977, .028, .321)
    agave(k, .893, 1.237, .029, .187)


def sun(k):
    _hall(k)
    _stop(k)
    f = line(.721, -.41, -pi/2)
    butt(k, f, -.687, .739, .257, 1.849, floor=.155, eye='spice', n=16, mark='sun')
    butt(k, f, 0., 1.068, .441, 1.969, floor=.481, rim='gold', hits=2, mark='sun')
    butt(k, f, .718, .683, .263, 1.814, floor=.155, eye='spice', n=16, mark='sun')
    quiver(k, (-.657, -1.313, .027), .116, 6, 'turquoise')

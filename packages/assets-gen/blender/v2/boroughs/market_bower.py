"""Pear blossom and the shops below the western market gallery.

One cutout already belongs to the pear. Treat it as a twig, not an entire
crown: the illuminated clusters alternate with real gaps between the limbs.
Keep the vase mouths, tree tub and bell hollow, even on the street side.
"""
from math import cos, sin, tau

from book import cross, factor, plus, unit


def bloom(brush, rng):
    """Green wood, paired leaves, pale buds and a few full five-petal flowers."""
    leaves = ((54, 78, 43), (73, 103, 48), (110, 129, 55),
              (142, 154, 68), (171, 177, 96))
    pinks = ((242, 220, 201), (247, 234, 212), (208, 167, 149), (255, 244, 222))
    root = (50., 97.)
    twigs = []
    for idx, (x, y) in enumerate(((12, 59), (83, 61), (31, 38), (89, 32),
                                  (17, 24), (56, 12), (66, 29), (39, 16))):
        stem = (50.+2.*sin(idx), 94.-idx*4.2)
        tip = (x+rng.uniform(-2., 2.), y+rng.uniform(-3., 3.))
        brush.mark(root, stem, 1.67, (100, 71, 46), .18)
        brush.mark(stem, tip, 1.03, (136, 113, 57), .39)
        twigs.append(tip)
        for j in range(11):
            f = rng.uniform(.14, 1.025)
            ax = stem[0]+(tip[0]-stem[0])*f
            ay = stem[1]+(tip[1]-stem[1])*f
            angle = rng.uniform(.24, 2.23) * (1 if j % 2 else -1)
            r = rng.uniform(6., 14.)
            to = ax+r*sin(angle), ay-r*cos(angle)
            colour = rng.choice(leaves[1:] if j > 6 else leaves[:3])
            brush.mark((ax, ay), to, r*.28, colour, .935)
            brush.mark((ax, ay), to, .37, (157, 158, 81))
    for i, (ax, ay) in enumerate(twigs):
        for j in range(2+(i % 3)):
            theta = rng.uniform(0., tau)
            cx = ax + (j % 2)*5.7*cos(theta)
            cy = ay + (j % 3)*4.1*sin(theta)
            scale = rng.uniform(3.7, 6.15) if j < 2 else 2.68
            for petal in range(5):
                ang = theta+tau*petal/5.
                end = (cx+scale*cos(ang), cy+scale*sin(ang))
                brush.mark((cx, cy), end, scale*.445, rng.choice(pinks), .68)
            brush.mark((cx-1.1, cy-.5), (cx+1., cy+.5), 1.3, (205, 128, 43))


def turn(k, x, y, z, course, sides):
    last = None
    for r, h, mat in course:
        row = [(x+r*cos(i*tau/sides), y+r*sin(i*tau/sides), z+h) for i in range(sides)]
        if last:
            k.join(last, row, mat)
        last = row
    return last


def gallery(k, rng):
    # The two halves of the pergola stop at the planter; none of the
    # slender rafters pass through a growing branch.
    for dx in (1.304, 1.403, 1.773, 1.87):
        k.box((dx, .029, 3.77), (.052, 1.523, .077), 'cut')
    for y in (-.142, .531):
        k.box((1.588, y, 3.756), (.39, .052, .068), 'oak')
    x, y = 1.612, .21
    soil = turn(k, x, y, 2.899, ((.172, 0., None), (.203, .18, 'oak'),
                                (.216, .182, 'iron'), (.221, .215, 'iron'),
                                (.206, .249, 'cut'), (.181, .243, 'cut'),
                                (.177, .221, 'tar')), 12)
    k.panel(soil, 'shade')

    def limb(a, b, r, t, sides=5):
        axis = unit(tuple(j-i for i, j in zip(a, b)))
        u = unit(cross(axis, (0, 1, 0)))
        v = cross(axis, u)
        def collar(p, w):
            return [plus(p, plus(factor(u, w*cos(i*tau/sides)),
                                 factor(v, w*sin(i*tau/sides)))) for i in range(sides)]
        k.join(collar(a, r), collar(b, t), 'tar')

    crotch = (1.551, .189, 3.504)
    cleft = (1.594, .165, 3.781)
    crown = (1.648, .135, 4.098)
    limb((x, y, 3.069), crotch, .094, .069, 7)
    limb(crotch, cleft, .073, .051, 7)
    limb(cleft, crown, .057, .024, 6)
    # The main leaders skirt the fall of the tiled part of the roof.
    for i, (start, tip) in enumerate((
            (crotch, (1.653, -.073, 3.813)), (cleft, (1.692, .453, 3.914)),
            (cleft, (1.384, .172, 3.977)), (crown, (1.592, -.069, 4.164)),
            (crown, (1.712, .291, 4.207)))):
        limb(start, tip, .039, .019)
        for j in range(5):
            a = i*1.613 + j*2.412
            c, s = cos(a), sin(a)
            rise = rng.uniform(.053, .217) - (.051 if j == 0 else 0.)
            stem = plus(tip, (.137*c, .214*s, rise))
            limb(tip, stem, .016, .009, 3)
            # Tapered fans open into the light. The base of each sprig
            # covers the end of its own twig, not the next one over.
            w = rng.uniform(.166, .254)
            fan = plus(stem, (.173*c, .221*s, rng.uniform(.148, .307)))
            across = (w*s, -w*c, w*.283*cos(a+i))
            scale = min(1., (2.295-fan[0])/max(1.e-6, abs(across[0])))
            k.sheet([plus(stem, factor(across, -.594)), plus(stem, factor(across, .594)),
                     plus(fan, factor(across, scale)), plus(fan, factor(across, -scale))],
                    'wreath_pearl')


def jar(k, x, y, z, r, h, glaze, trim):
    mouth = turn(k, x, y, z,
                 ((.65*r, 0., None), (.76*r, .13*h, glaze), (r, .59*h, glaze),
                  (.87*r, .77*h, glaze), (.49*r, .89*h, glaze),
                  (.56*r, h, trim), (.35*r, h, trim)), 9)
    k.panel(mouth, 'shade')


def wares(k, x, sign):
    # Pottery to the left, a graduated run of dry pigment jars to the right.
    if sign < 0:
        jar(k, x-.214, -1.211, .643, .126, .283, 'jade', 'gold')
        jar(k, x+.022, -1.113, .643, .106, .201, 'clay', 'porcelain')
        jar(k, x+.202, -1.25, .643, .082, .149, 'copper', 'jade')
    else:
        for i, (glaze, h) in enumerate((('spice', .235), ('turquoise', .315),
                                        ('linen', .179), ('madder', .251))):
            jar(k, x-.271+i*.179, -1.18-.083*cos(i*4.), .642, .085, h, glaze, 'gold')


def bell(k):
    a, b = -.201, -.793
    turn(k, a, b, 3.754,
         ((.063, .049, None), (.138, -.009, 'tar'), (.162, -.014, 'iron'),
          (.161, .017, 'gold'), (.121, .051, 'gold'), (.088, .148, 'gold'),
          (.047, .194, 'gold'), (.026, .217, 'iron')), 13)
    k.drum((a, b, 3.692), .029, .015, .168, 7, 'iron')

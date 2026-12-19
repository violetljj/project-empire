"""Two schools for hot climates: the shade sail and the vaulted range."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from byzantine_med import _cupola
from desert_oasis import _fronds, _room, _wind
from range_gear import bows, quiver
from range_yards import butt, line


def _sail(k):
    """A pieced striped canopy drapes between a high rod and two low props."""
    x0, x1 = .419, 1.389
    y0, y1 = -1.299, .611
    for x in (x0, x1):
        k.box((x, y0, .821), (.087, .082, 1.601), 'tar')
        k.box((x, y0, .138), (.152, .162, .219), 'lime')
        k.drum((x, y0, 1.62), .072, .032, .093, 8, 'gold')
        k.beam((x, y0, 1.167), (x, y0+.345, 1.414), .071, .066, 'oak')
        k.beam((x, y0, 1.495), (x, y1, 1.775), .052, .056, 'tar')
    k.box((.904, y0, 1.496), (1.107, .057, .072), 'oak')
    k.box((.904, y1, 1.78), (1.109, .064, .084), 'tar')
    standard(k, 'desert_oasis', (.931, y0-.073, 1.481), .522, .861)
    for i in range(7):
        mat = 'linen' if i % 2 else 'turquoise'

        def pt(t, v):
            u = (i+t)/7
            h = 1.533+.277*v-.239*u*(1-u)-.721*v*(1-v)
            h -= .023*sin(t*pi)*(.7+v*(1-v))
            return x0+u*(x1-x0), y0+(y1-y0)*v, h

        for a, b in [(0., .5), (.5, 1.)]:
            for v, w in [(0., .047), (.047, .225), (.225, .49), (.49, .727), (.727, 1.)]:
                k.sheet([pt(a, v), pt(b, v), pt(b, w), pt(a, w)], 'honey' if not v else mat)
            p, q = pt(a, 0), pt(b, 0)
            k.sheet([p, (*p[:2], p[2]-.055-.14*a*(1-a)),
                     (*q[:2], q[2]-.055-.14*b*(1-b)), q], mat)


def oasis(k):
    """A sand rampart rising into an observation terrace and its wind scoop."""
    k.box((-.446, 1.269, .709), (1.922, .297, 1.371), 'sand')
    k.box((-.449, 1.253, .147), (1.966, .441, .238), 'lime')
    k.box((-.443, 1.248, 1.399), (1.972, .337, .123), 'plaster')
    k.box((-.444, 1.226, 1.282), (1.905, .347, .084), 'turquoise')
    for i in range(6):
        x = -1.301+i*.335
        h = 1.64+.14*(i == 0 or i == 5)
        k.box((x, 1.274, (h+1.435)/2), (.174, .255, h-1.435), 'sand')
        k.box((x, 1.273, h), (.19, .263, .057), 'lime')
        k.box((x, 1.184, 1.185), (.054, .423, .057), 'oak')
    for x in (-1.301, -.369, .319):
        k.box((x, 1.201, .704), (.173, .318, 1.29), 'sand')
    # Stepped earth packed low against the wall. The tall butt is visible
    # against the parapet, not lost in the patterned canopy beside it.
    for j in range(4):
        k.box((-.528, 1.049+j*.019, .135+.224*j),
              (1.741-.012*j, .419-j*.064, .229), 'loam' if j % 2 else 'reed')
    _room(k, .919, .967, .978, .891, 1.856)
    _wind(k, .962, .987, 1.847, .643, 2.736)
    for y in (.671, 1.281):
        k.box((.391, y, .949), (.128, .154, 1.838), 'lime')
        k.box((.36, y, 1.574), (.193, .185, .175), 'plaster')
    k.box((.393, .981, 1.665), (.117, .919, .109), 'tar')
    standard(k, 'desert_oasis', (.242, .833, 1.673), .359, .7, (0., -1.))
    # A deep-set door and the longer, open-air side of the awning.
    k.door(.884, .513, .034, .491, 1.003)
    _sail(k)
    k.box((.922, -.395, .109), (1., 1.741, .162), 'lime')
    for j in range(3):
        k.box((.343, -.398-j*.311, .096), (.183, .304, .134), 'chalk')
    bows(k, line(1.18, -.367, -pi/2), .184, 4, width=1.059, high=.961)
    quiver(k, (.649, -.966, .184), .156, 7, 'turquoise')
    k.pot(.934, .221, .183, .137, .337, 'clay')
    _fronds(k, .927, .223, .509, .244)
    f = line(-.531, .698, -.032)
    butt(k, f, -.343, .964, .481, 1.942, hits=2)
    butt(k, f, .476, .642, .339, 1.781, rim='oak')
    quiver(k, (-1.331, -.617, .026), .115, 5)


def _tiles(k, f, u):
    """Actual vault with alternate stone and brick voussoirs and tile cladding."""
    steps = 11

    def p(i, radius, d):
        a = pi*i/steps
        return f(u+radius*cos(a), d, 1.154+radius*sin(a))

    def arc(inner, outer, back, front, colours):
        a, b = f.axis
        for j in range(steps):
            k.extrude([p(j, inner, back), p(j, outer, back),
                       p(j+1, outer, back), p(j+1, inner, back)],
                      (b*(front-back), -a*(front-back), 0), colours[j % len(colours)])

    arc(.39, .487, -.478, .094, ['brick'])
    a, b = f.axis
    k.extrude([p(j, .428, -.497) for j in range(steps+1)], (b*.134, -a*.134, 0), 'brick')
    arc(.382, .492, .078, .173, ['snow', 'clay'])
    arc(.482, .522, -.513, .137, ['terra'])
    for j in (2, 4, 7, 9):
        k.beam(p(j, .527, -.522), p(j, .527, .134), .037, .024, 'clay')
    f.bar(k, u, .115, 1.601, .133, .172, .155, 'plaster')
    f.bar(k, u, .187, 1.603, .051, .043, .067, 'gold')


def _lantern(k, x, y):
    """A striped octagonal fletchers' lodge, with a separate louvred drum."""
    for z, r, t, h, mat in [(0.019, .514, .505, .227, 'chalk'),
                             (.21, .464, .464, 1.413, 'brick'),
                             (1.612, .504, .507, .121, 'snow'),
                             (1.719, .451, .419, .082, 'lime'),
                             (1.787, .39, .39, .422, 'shade'),
                             (2.199, .429, .447, .08, 'snow')]:
        k.drum((x, y, z), r, t, h, 8, mat)
    for z in (.299, .831, 1.371, 1.524):
        k.drum((x, y, z), .478, .478, .068, 8, 'snow')
    for j in range(8):
        a = tau*j/8
        k.box((x+.382*cos(a), y+.382*sin(a), 1.992), (.108, .105, .417), 'brick')
    _cupola(k, x, y, 2.268, .461, .352, flutes=8)
    f = line(x, y, -pi/4)
    f.bar(k, 0., .437, 1.562, .428, .077, .067, 'gold')
    f.hang(k, 'byzantine_med', 1.563, .434, .814, out=.57)


def straits(k):
    """The twin apse range lies diagonally across a tiled square."""
    f = line(.316, .316, -pi/4)
    f.bar(k, 0., -.429, .599, 2.138, .171, 1.161, 'brick')
    for z in (.158, .521, 1.098):
        f.bar(k, 0., -.429, z, 2.165, .19, .079, 'snow')
    for u in (-1., 0., 1.):
        f.bar(k, u, -.142, .112, .251, .699, .189, 'chalk')
        f.bar(k, u, -.18, .669, .142, .608, 1.081, 'brick')
        k.drum(f(u, .111, .188), .097, .076, .864, 8, 'snow')
        k.drum(f(u, .111, 1.044), .089, .134, .073, 8, 'chalk')
        f.bar(k, u, -.148, 1.131, .236, .789, .082, 'snow')
    for s in (-1, 1):
        u = s*.5
        _tiles(k, f, u)
        f.bar(k, u, -.327, .692, .837, .094, 1.019, 'reed')
        for z in (.237, .485, .786, 1.081):
            f.bar(k, u, -.333, z, .883, .155, .051, 'oak')
        butt(k, f, u, .751+.027*s, .393, 1.535, rim='oak', eye='wine',
             hits=1 if s == -1 else 2, mark='mosaic')
    _lantern(k, -.857, .907)
    # The other end is a low bow gallery on a raised stylobate.
    k.box((.896, -.879, .153), (1.002, 1.025, .26), 'lime')
    k.box((.897, -.881, .293), (1.043, 1.054, .067), 'snow')
    for j in range(3):
        k.box((.361-.105*j, -.92, .145-.041*j),
              (.11, .604, .242-.083*j), 'chalk')
    k.box((1.323, -.906, .579), (.119, .975, .544), 'brick')
    k.box((1.319, -.913, .858), (.163, 1.011, .064), 'snow')
    bows(k, line(1.076, -.915, -pi/2), .314, 3, width=.754, high=1.083, mat='oak')
    quiver(k, (.583, -1.179, .309), .143, 6, 'wine')
    k.box((1.316, -1.262, 1.183), (.085, .091, 1.709), 'tar')
    k.beam((1.316, -1.262, 1.497), (1.098, -1.262, 1.887), .048, .041, 'oak')
    k.box((1.17, -1.262, 1.898), (.487, .065, .067), 'tar')
    standard(k, 'byzantine_med', (1.174, -1.345, 1.901), .362, .609)
    quiver(k, (-1.301, .199, .032), .148, 6)

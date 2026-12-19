"""A mounted shooting lane opposite a portable bow tent; a tiled guard school."""
from math import sin

from bastion_standards import standard
from east_asia_roofs import post, tiles
from range_gear import bank, bows, quiver
from range_yards import butt, line
from steppe_nomad import _saddle, _tug


def _saddle_roof(k):
    """A high horn at one end and a low ridge for the saddler at the other."""
    left, mid, right = -1.269, -.669, 1.131
    xknots = (left, mid, .817, right)
    heights = (1.409, 2.224, 1.893, 1.289)
    top = []
    for x, height in zip(xknots, heights):
        top.append((x, .928, height))
        k.beam((x, .928, .025), (x, .928, height+.062), .082, .081, 'tar')
        k.drum((x, .928, .033), .112, .081, .219, 8, 'oak')
        k.drum((x, .928, height-.025), .073, .055, .114, 7, 'gold')
    _tug(k, mid, .928, heights[1], .961)
    k.beam((mid+.174, .929, 2.679), (mid+.174, .856, 2.548), .043, .034, 'gold')
    for i, (a, b) in enumerate(zip(top, top[1:])):
        k.beam(a, b, .064, .054, 'tar')
        for s in (-1, 1):
            def cloth(u, v):
                x = a[0]*(1-u)+b[0]*u
                y = .928+(.484 if s > 0 else -.672)*v
                peak = a[2]*(1-u)+b[2]*u
                edge = 1.337+.081*sin(4.04*x)-.145*u*(1-u)
                sag = (.16+.211*abs(sin(x+.45)))*v*(1-v)
                return x, y, peak*(1-v)+v*edge-sag
            for j in range(5):
                l, r = j/5, (j+1)/5
                for v, t, tone in [(0., .427, 'felt'), (.427, .748, 'felt'),
                                   (.748, .795, 'honey'), (.795, .944, 'madder'),
                                   (.944, 1., 'linen')]:
                    k.sheet([cloth(l, v), cloth(l, t), cloth(r, t), cloth(r, v)], tone)
                p, q = cloth(l, 1.), cloth(r, 1.)
                fringe = .076+.03*(j % 2)
                k.sheet([p, (*p[:2], p[2]-fringe), (*q[:2], q[2]-fringe), q], 'linen')
            for u in ((0., 1.) if i == 2 else (0.,)):
                x, y, h = cloth(u, 1.)
                k.beam((x, y, .021), (x, y, h+.071), .064, .069, 'oak')
                k.beam((x, y, h-.288), (x, y-s*.276, h+.041), .059, .045, 'cut')
                k.beam((x, y, h), cloth(u, 0.), .035, .042, 'tar')
    for a, b in zip(xknots, xknots[1:]):
        k.box(((a+b)*.5, 1.376, .693), (b-a, .046, 1.289), 'felt')
        for t, m in ((.193, 'oxblood'), (1.105, 'bluecloth')):
            k.box(((a+b)*.5, 1.379, t), (b-a, .064, .059), m)
    k.box((-.931, .259, 1.187), (.758, .087, .081), 'tar')
    standard(k, 'steppe_nomad', (-.96, .17, 1.183), .471, .743)


def steppe(k):
    """Khanate: two hanging target drums, the crossing rail lashed to forked posts."""
    _saddle_roof(k)
    _saddle(k, -.143, .721, .033, s=.99, blanket='madder')
    for x in (-.353, .066):
        k.box((x, .721, .519), (.046, .443, .056), 'oak')
    bows(k, line(-1.099, .674, -1.571), .032, 2, width=.487, high=.839, mat='cut')
    f = line(.749, -.606, -1.556)
    bank(k, f, 1.668, 1.232, mat='reed', stop=-.409)
    for s in (-1, 1):
        u = .798*s
        k.beam(f(u, -.3, .026), f(u, -.152, 1.666), .101, .111, 'tar')
        k.beam(f(u, -.331, .936), f(.514*s, -.174, 1.451), .077, .085, 'oak')
        f.bar(k, u, -.173, 1.544, .131, .169, .098, 'honey')
    f.bar(k, 0., -.168, 1.479, 1.774, .142, .124, 'oak')
    for i in range(-3, 4):
        f.bar(k, i*.225, -.173, 1.482, .049, .161, .145, 'linen')
    butt(k, f, -.409, .806, .355, 1.903, hang=1.506)
    butt(k, f, .371, .918, .379, 1.861, hang=1.506, hits=2)
    # A low hitching rail, not a fence across either firing line.
    for x in (-.89, -.23):
        k.box((x, -1.387, .241), (.087, .089, .427), 'tar')
    k.box((-.56, -1.387, .378), (.789, .091, .083), 'cut')
    quiver(k, (.008, -1.324, .027), .097, 5)
    k.box((1.128, .256, 1.706), (.077, .074, 1.159), 'tar')
    k.box((1.126, .229, 2.171), (.429, .082, .067), 'oak')
    k.beam((1.126, .229, 1.944), (1.317, .229, 2.151), .051, .043, 'cut')
    standard(k, 'steppe_nomad', (1.128, .14, 2.171), .383, .583)


def _school(k):
    # Back wall carries five layers of tiled and stone coping behind the targets.
    k.box((-.093, 1.298, .182), (2.61, .255, .312), 'stone')
    k.box((-.093, 1.303, .784), (2.602, .164, .921), 'plaster')
    k.box((-.093, 1.296, 1.271), (2.669, .232, .071), 'oxblood')
    for x in (-1.346, -.417, .437, 1.137):
        k.box((x, 1.297, .746), (.104, .222, .969), 'oxblood')
        k.box((x, 1.297, .347), (.169, .286, .128), 'sill')
    tiles(k, (-.455, 1.263, 1.331), 2., .381, .207, .091,
          'moss_tile', detail=0, hip=.21)
    # An open lower hall with arrow cupboards and a narrow judging loft.
    k.box((.807, -.066, .148), (1.189, 2.407, .243), 'stone')
    k.box((.804, -.067, .303), (1.226, 2.419, .076), 'quarry')
    for i in range(3):
        k.box((.224-.076*i, -.845, .169-.049*i), (.109, .588, .288-.098*i), 'chalk')
    k.box((1.244, -.061, .873), (.176, 2.293, 1.113), 'oxblood')
    for j in range(-3, 4):
        y = j*.295-.086
        k.box((1.336, y, .893), (.043, .264, .776), 'plaster')
        k.box((1.367, y, .893), (.041, .127, .414), 'tar')
    for x in (.328, 1.294):
        for y in (-1.14, -.401, .284, 1.017):
            post(k, x, y, .339, 1.385, .112, ornate=x < .4)
        k.box((x, -.061, 1.406), (.163, 2.463, .133), 'tar')
    for y in (-1.14, -.401, .284, 1.017):
        k.box((.799, y, 1.394), (1.249, .129, .116), 'oxblood')
    tiles(k, (.772, -.079, 1.485), 1.336, 2.677, .437, .127,
          'coal', axis='y', detail=1, hip=.411)
    # The raised end is over the instructor's bay; the north roof remains low.
    k.box((.817, -.529, 1.86), (.817, 1.157, .534), 'oxblood')
    for j in (-1, 0, 1):
        k.box((.391, -.521+j*.329, 1.978), (.054, .257, .192), 'shade')
        k.box((.361, -.521+j*.329, 1.978), (.031, .038, .196), 'cut')
    k.box((.808, -.528, 2.128), (.976, 1.19, .082), 'tar')
    tiles(k, (.802, -.541, 2.187), 1.244, 1.547, .461, .112, 'moss_tile',
          axis='y', gilt=True, detail=1)
    standard(k, 'east_asia', (.791, -1.249, 1.379), .514, .904)
    standard(k, 'east_asia', (.173, -.088, 1.369), .377, .697, (0., -1.))


def xuanyao(k):
    _school(k)
    f = line(-.639, .732, -.077)
    bank(k, f, 1.511, 1.093, mat='reed', stop=-.392, uprights=3)
    butt(k, f, -.333, .824, .424, 1.909, rim='oak', hits=2, mark='stone')
    butt(k, f, .466, .608, .329, 1.886, rim='oak', mark='stone')
    bows(k, line(.579, .593, -1.571), .329, width=.492, count=2, high=.804)
    quiver(k, (.756, -.737, .321), .148)
    quiver(k, (-1.266, -.477, .021), .121, 4)

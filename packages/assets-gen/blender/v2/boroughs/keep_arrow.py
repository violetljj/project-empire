"""Garrison towers, not enlarged sentry huts. South and west are camera-facing.

The shared 2 x 2 floor is added by publish.py. Leave it uncovered where
the stair comes down, and hang the colours from the load-bearing masonry.
"""
from math import cos, sin, tau

from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, port, rake, roundel


def _turret(k):
    """Separate spiral stair, keyed into the south-east corner of the donjon."""
    x, y = .56, -.486
    stair = roundel(x, y, 12)
    courses(k, stair, [
        (.021, .357, None), (.188, .357, 'sill'), (.52, .288, 'stone'),
        (.556, .302, 'quarry'), (.62, .302, 'chalk'), (.661, .272, 'quarry')])
    for i, base in enumerate((.661, 1.55, 2.44)):
        # The openings follow the ascent rather than an axial window grid.
        slots = [int(j == (1+2*i) % 12 or j == (10+i) % 12) for j in range(12)]
        loopholes(k, stair, .272, base, base+.815, slots, .081, .308, 'stone')
        courses(k, stair, [(base+.815, .272, None), (base+.847, .283, 'chalk'),
                            (base+.89, .272, 'sill')])
    courses(k, stair, [(3.331, .272, None), (3.435, .333, 'stone'), (3.496, .333, 'chalk'),
                        (3.517, .372, 'tar'), (3.568, .375, 'cut'),
                        (3.65, .291, 'coal'), (3.855, .172, 'slate'),
                        (4.094, .048, 'slate'), (4.127, .036, 'gold')], top=True)
    for i in range(6):
        a = (i+.25)*tau/6
        k.beam((x+.293*cos(a), y+.293*sin(a), 3.646),
               (x+.041*cos(a), y+.041*sin(a), 4.11), .017, .017, 'coal')
    k.drum((x, y, 4.11), .047, .011, .17, 8, 'gold')


def _wall_walk(k, x, y):
    # A narrow open slot remains between the shaft and the projecting walk.
    # Three-stage corbels run into the stone band just under the parapet.
    for i in range(4):
        a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[i]

        def block(u, r, h, w, d, rise, mat):
            k.box((x+u*a+r*b, y+u*b-r*a, h), (w, d, rise) if a else (d, w, rise), mat)

        for j in range(-2, 3):
            u = j*.286
            block(u, .635, 2.477, .123, .127, .104, 'sill')
            block(u, .675, 2.573, .135, .168, .098, 'quarry')
            block(u, .722, 2.664, .151, .197, .093, 'chalk')
        block(0., .717, 2.857, 1.248, .185, .283, 'stone')
        block(0., .722, 3.016, 1.248, .201, .048, 'chalk')
        for t in (-1, 1):
            block(.227*t, .715, 3.175, .237, .18, .278, 'quarry')
            block(.227*t, .715, 3.333, .261, .212, .052, 'chalk')
        if i != 1:
            block(-.687, .687, 2.998, .234, .234, .619, 'stone')
            block(-.687, .687, 3.332, .266, .266, .061, 'chalk')
    # A shallow hatch on the plank deck leads to the lower ammunition store.
    k.box((x-.125, y+.18, 2.742), (.57, .405, .05), 'tar')
    for i in range(5):
        k.box((x-.125+.102*(i-2), y+.18, 2.769), (.097, .346, .018), 'oak')
    for dy in (.08, .28):
        k.box((x-.125, y+dy, 2.786), (.581, .044, .024), 'iron')


def _pentice(k):
    """A slate rain hood covers the lintel; the open lower flight stays clear."""
    for s in (-1, 1):
        x = -.156+.393*s
        k.box((x, -.716, 1.028), (.087, .093, .416), 'tar')
        k.beam((x, -.736, .96), (x, -.889, 1.222), .067, .08, 'oak')
        k.beam((x, -.61, 1.211), (x, -.92, 1.211), .092, .074, 'cut')
    k.box((-.156, -.909, 1.246), (1.023, .058, .089), 'tar')
    for j in range(4):
        m, n = -.691+j*.267, -.691+(j+1)*.267
        k.sheet([(m, -.514, 1.572), (m, -.946, 1.266),
                 (n, -.946, 1.266), (n, -.514, 1.572)], 'coal')
        k.beam((m, -.514, 1.585), (m, -.944, 1.277), .03, .03, 'oak')
    k.beam((n, -.514, 1.585), (n, -.944, 1.277), .03, .03, 'oak')


def donjon(k):
    """Shield Kingdom: a square open crown and one slate needle."""
    x, y = -.078, .083
    shell = oblong(x, y, .612, .611, .061)
    courses(k, shell, [
        (.019, .192, None), (.118, .192, 'sill'), (.164, .177, 'quarry'),
        (.22, .154, 'stone'), (.673, .042, 'stone'), (.699, .055, 'quarry'),
        (.752, .055, 'chalk'), (.786, 0., 'sill')])
    loopholes(k, shell, 0., .786, 1.57, (0, 0, 2, 0, 3, 0, 2, 0), .15, .412, 'stone')
    courses(k, shell, [(1.57, 0., None), (1.598, .029, 'sill'), (1.653, .029, 'quarry'),
                       (1.682, 0., 'chalk')])
    loopholes(k, shell, 0., 1.682, 2.445, (3, 0, 3, 0, 2, 0, 3, 0), .146, .43, 'stone')
    courses(k, shell, [(2.445, 0., None), (2.487, .019, 'chalk'), (2.525, 0., 'sill'),
                       (2.707, 0., 'stone'), (2.728, .018, 'oak')], top=True)
    for a, b in ((-1, -1), (-1, 1), (1, 1)):
        pier = oblong(x+a*.672, y+b*.671, .08, .08, .022)
        courses(k, pier, [(.028, .09, None), (.192, .09, 'sill'), (.238, .059, 'quarry'),
                          (.658, -.006, 'stone'), (.702, 0., 'sill'),
                          (.755, 0., 'chalk'), (.826, -.027, 'quarry')], top=True)
        # Long quoin stacks land on the lower water table and support the corners.
        for i in range(10):
            side = (.19, .112) if i % 2 else (.112, .19)
            k.box((x+.571*a, y+.571*b, .843+i*.171), (*side, .164),
                  'chalk' if i in (2, 5, 8) else 'quarry')
    _wall_walk(k, x, y)
    _turret(k)
    k.box((-.156, -.588, .694), (.821, .197, .947), 'stone')
    k.box((-.156, -.597, 1.179), (.881, .265, .082), 'quarry')
    k.box((-.156, -.612, 1.235), (.921, .283, .051), 'chalk')
    _pentice(k)
    port(k, -.156, -.69, .279, .484, .541, .231, 'quarry', 'chalk')
    rake(k, -.156, -.968, .567, .301, .235)
    standard(k, 'west_europe', (-.177, -.802, 2.927), .51, 1.012)
    standard(k, 'west_europe', (-.925, .078, 2.895), .482, .899, (0., -1.))


def build(k, style):
    if style == 'west_europe':
        return donjon(k)
    if style in ('desert_oasis', 'byzantine_med'):
        from keep_drum import oasis, straits
        return (oasis if style == 'desert_oasis' else straits)(k)
    if style in ('east_asia', 'meso_sun'):
        from keep_terraces import sun, xuanyao
        return (sun if style == 'meso_sun' else xuanyao)(k)
    from keep_timber import foundry, timber
    return {'nordic_viking': timber, 'ironforge_guild': foundry}[style](k)

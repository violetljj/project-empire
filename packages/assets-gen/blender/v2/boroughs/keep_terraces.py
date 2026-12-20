"""Two quite different batteries on a terrace: swept eaves and a pierced comb."""

from bastion_standards import standard
from east_asia_roofs import post, tiles
from keep_stone import courses, loopholes, oblong, port, rake


def _gallery(k, floor, lintel, r, n):
    """A ring of deep loopholes between red bracket clusters."""
    shape = oblong(0., 0., r-.064, r-.064, .035)
    loopholes(k, shape, 0., floor, lintel, (n, 0)*4, .174, .34, 'plaster', 'tar')
    k.box((0., 0., floor+.012), (2*r+.135, 2*r+.135, .082), 'oxblood')
    k.box((0., 0., lintel-.042), (2*r+.24, 2*r+.24, .133), 'tar')
    for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        post(k, r*a, r*b, floor+.021, lintel, .096, ornate=True)
    for i in range(4):
        a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[i]

        def point(u, d, v):
            return (u*a+d*b, u*b-d*a, v)

        for j in range(1, n):
            u = (r-.093)*(2*j/n-1)
            post(k, *point(u, r-.009, floor+.021), lintel, .069, foot='tar')
        for d, z, mat in [(r+.049, floor+.115, 'oxblood'),
                          (r+.046, lintel-.127, 'oxblood'), (r+.11, lintel-.026, 'cut')]:
            k.beam(point(-r-.08, d, z), point(r+.08, d, z), .067, .053, mat)


def xuanyao(k):
    """Xuanyao: the skirt roof protects the lower bow chamber from fire above."""
    shell = oblong(0., 0., .695, .646, .063)
    courses(k, shell, [
        (.018, .183, None), (.129, .183, 'sill'), (.169, .165, 'chalk'),
        (.234, .163, 'quarry'), (.779, .0, 'stone')])
    loopholes(k, shell, .0, .779, 1.402, (0, 0, 3, 0, 4, 0, 3, 0),
              .137, .326, 'stone', 'chalk')
    courses(k, shell, [(1.402, .0, None), (1.477, .083, 'sill'), (1.537, .083, 'chalk'),
                       (1.571, .059, 'quarry')], top=True)
    k.box((0., -.675, .762), (.863, .266, .912), 'stone')
    port(k, 0., -.812, .326, .526, .544, .212, 'quarry', 'chalk', wood='oxblood', trim='cut')
    for side in (-1, 1):
        for j in range(2):
            for row in range(3):
                k.box((side*(.063+.112*j), -.847, .532+row*.112), (.031, .051, .031), 'gold')
    k.box((0., -.739, 1.26), (.995, .287, .116), 'tar')
    k.box((0., -.733, 1.338), (1.057, .315, .049), 'chalk')
    rake(k, 0., -.982, .604, .223, .289, 3)
    _gallery(k, 1.584, 2.411, .658, 3)
    tiles(k, (0., 0., 2.474), 1.902, 1.81, .53, .163, 'coal', hip=.29, gilt=True)
    _gallery(k, 2.676, 3.333, .486, 2)
    tiles(k, (0., 0., 3.391), 1.695, 1.39, .522, .131, 'moss_tile',
          hip=.276, detail=2, gilt=True)
    standard(k, 'east_asia', (0., -.821, 2.379), .512, .916)
    standard(k, 'east_asia', (-.821, 0., 2.379), .472, .871, (0., -1.))


def sun(k):
    from meso_sun_keep import stair_keep
    stair_keep(k)

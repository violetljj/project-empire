"""Charting by star altitude on the steppe and by the low sun at sea."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from college_instruments import Dial, bay, lectern, orb
from nordic_viking_keel import keel
from steppe_nomad import _lodge, _fly


def _bow(k):
    """A movable bow and plumb hung above a fixed horizon ring."""
    x, y, z = .716, -.134, 2.141
    f = bay(x, y, -.749)
    arm = Dial((x, y, z), -.749, 1.371)
    level = Dial((x, y, z), -.749, .0)
    # Keep the extremities light. A wood core carries two separate metal limbs.
    arm.hoop(k, .887, .138, .131, 'oak', start=0., end=pi, n=24)
    arm.hoop(k, .862, .089, .043, 'gold', z=.071, start=0., end=pi, n=24)
    arm.marks(k, .897, .056, .097, 'tar', 41, end=pi)
    level.hoop(k, .654, .122, .096, 'copper', n=24)
    level.hoop(k, .708, .032, .117, 'gold', n=24)
    level.marks(k, .683, .086, .052, 'linen', 32)
    f.bar(k, .0, .0, z-.019, 1.978, .126, .129, 'tar')
    for sign in (-1, 1):
        joint = f(sign*.881, 0., z)
        for i in (-1, 1):
            pt = f(sign*.647, .288*i, .041)
            k.beam(pt, joint, .101, .106, 'tar')
            k.drum((pt[0], pt[1], .024), .098, .078, .182, 7, 'oak')
        k.beam(f(.653*sign, .0, .986), f(.176*sign, .0, z-.064), .077, .068, 'cut')
        f.bar(k, sign*.843, 0., 1.904, .163, .257, .092, 'gold')
        f.bar(k, sign*.754, 0., 1.148, .139, .391, .092, 'cut')
        orb(k, joint, .128, 'gold', 9, 5)
        tip = arm(.976*sign, 0., .0)
        k.beam(tip, arm(.892*sign, -.221, 0.), .068, .066, 'gold')
    k.beam(level(0., -.646), level(0., .646), .052, .062, 'oak')
    # Wind-corrected sighting arm and a distinct counterweight below the axle.
    k.beam(arm.p(.768, -.392, .127), arm.p(.768, 1.178, .127), .077, .076, 'oxblood')
    orb(k, arm.p(.768, -.377, .127), .113, 'gold')
    k.beam(arm.p(.768, 1.097, .127), arm.p(.939, 1.097, .127), .051, .068, 'gold')
    k.beam(arm(0., 0., -.082), arm(0., 0., .227), .134, .132, 'gold')
    k.beam(arm(0., 0., .191), arm(0., -.973, .191), .025, .024, 'reed')
    k.drum(arm(0., -1.214, .191), .013, .115, .262, 8, 'gold')
    k.drum(arm(0., -.963, .191), .117, .031, .12, 8, 'copper')
    k.beam(arm(0., .821), arm(0., 1.172), .053, .054, 'tar')
    for h, r in ((1.02, .089), (1.19, .068)):
        orb(k, arm(0., h), r, 'gold', 8, 4)


def grass(k):
    """Folded-felt astronomical school. Light flies leave the sky unobstructed."""
    x, y = -.592, .603
    k.drum((x, y, .017), .882, .874, .164, 20, 'tar')
    k.drum((x, y, .177), .878, .878, .052, 20, 'oak')
    _lodge(k, x, y, .215, .824, 1.147, .684, 'bluecloth', eye=.227, n=16)
    k.drum((x, y, 2.062), .207, .186, .106, 12, 'shade')
    k.drum((x, y, 2.158), .251, .248, .077, 12, 'gold')
    # Roll-back petal hood around the crown; its blue stripes face the winds.
    for i in range(8):
        a = tau*i/8
        k.beam((x+.239*cos(a), y+.239*sin(a), 2.186),
               (x+.135*cos(a), y+.135*sin(a), 2.417), .038, .034, 'cut')
    k.drum((x, y, 2.401), .189, .172, .054, 12, 'oak')
    k.dome((x, y, 2.449), .172, .093, 12, 'indigo', 3)
    k.drum((x, y, 2.505), .054, .027, .13, 7, 'gold')
    _bow(k)
    # Slung map shade, well clear of both the observation arc and reading desk.
    low = [(-1.317, -1.246, 1.263), (-.15, -1.254, 1.227),
           (-.173, -.008, 1.426), (-1.28, .138, 1.344)]
    _fly(k, (-.736, -.463, 1.822), low, inner=(2,), braid='bluecloth', simple=True)
    for u, v, h in low:
        k.box((u, v, .5*h+.032), (.067, .067, h+.033), 'tar')
        k.drum((u, v, h-.067), .057, .06, .091, 7, 'cut')
    k.box((-.717, -1.247, 1.189), (1.237, .083, .081), 'oak')
    standard(k, 'steppe_nomad', (-.973, -1.331, 1.193), .415, .729)
    k.box((-1.306, -.521, 1.058), (.077, 1.471, .102), 'oak')
    standard(k, 'steppe_nomad', (-1.399, -.346, 1.049), .467, .694, (0., -1.))
    # Lamellar folio cases in the shade; the sky chart sits in the light.
    for j in range(2):
        a = -.746+.328*j
        k.crate(a, -.672, .029, .301, .419, .224)
        for i in range(3):
            k.box((a, -.687, .282+i*.078), (.278, .374, .074),
                  ('madder', 'indigo', 'felt')[(j+i) % 3])
            k.box((a, -.711, .28+i*.078), (.285-i*.005, .035+i*.004, .081), 'tar')
    k.box((.402, -.922, .059), (1.029, .825, .058), 'oxblood')
    k.box((.406, -.923, .093), (.982, .779, .029), 'reed')
    lectern(k, (.412, -.906, .094), .782, yaw=-.241, chart=True)
    k.crate(.804, .974, .031, .518, .383, .37)
    k.crate(1.21, 1.186, .031, .274, .302, .297)


def _winds(k):
    """A compass rose with a standing gnomon and a split steering vane."""
    x, y = -.71, .224
    for z, r, s, h, m in [(.018, .748, .731, .248, 'stone'), (.259, .688, .568, .243, 'sill'),
                           (.495, .473, .428, .998, 'stone'), (1.464, .499, .547, .134, 'chalk'),
                           (1.597, .461, .316, .262, 'tar')]:
        k.drum((x, y, z), r, s, h, 9, m)
    f = bay(x, y, -.792)
    for sign in (-1, 1):
        k.beam(f(sign*.361, -.216, .463), f(sign*.594, -.302, 1.777), .124, .123, 'oak')
        k.beam(f(sign*.372, .27, .418), f(sign*.592, .203, 1.575), .102, .124, 'tar')
        k.beam(f(sign*.574, -.293, 1.642), f(sign*.606, .221, 1.628), .123, .125, 'cut')
        k.beam(f(sign*.606, -.096, 1.639), f(sign*.482, .0, 1.917), .115, .101, 'oak')
    d = Dial((x, y, 1.983), -.792, .589)
    d.disc(k, .772, .104, 'tar', -.117, 28)
    d.disc(k, .708, .063, 'indigo', -.055, 28)
    d.hoop(k, .691, .124, .131, 'cut', z=-.023, n=28)
    d.hoop(k, .759, .036, .145, 'iron', z=-.027, n=28)
    d.marks(k, .731, .084, .046, 'shade', 56)
    for i in range(16):
        a = i*tau/16
        r = .603 if not i % 4 else .486 if not i % 2 else .338
        mid = d.p(a, .189, .123)
        foot = [d.p(a-.241, .173, .014), d.p(a, r, .017), d.p(a+.241, .173, .014)]
        for j in range(3):
            k.panel([foot[j-1], foot[j], mid], 'gold' if j != 1 else 'linen')
    d.disc(k, .178, .144, 'gold', .012, 12)
    k.beam((x, y, 1.947), (x, y, 3.251), .068, .072, 'oak')
    for h, r in ((2.434, .073), (2.747, .094), (3.118, .081)):
        k.drum((x, y, h), r, r, .061, 8, 'gold')
    # Hammered vane with a broken, feathered trailing edge. Not a second flag.
    g = Dial((x, y, 2.967), -.319)
    outline = [(-.433, 0.), (-.213, -.137), (-.213, -.045), (.268, -.045),
               (.473, -.165), (.401, .0), (.473, .16), (.268, .044),
               (-.213, .044), (-.213, .131)]
    k.extrude([g(a, b, -.034) for a, b in outline], tuple(.069*t for t in g.n), 'gold')
    orb(k, (x, y, 3.246), .079, 'copper', 8, 5)


def _almanac(k, f):
    """The stone tide calendar: paint sits in a groove cut in the wood surround."""
    f.bar(k, 0., .492, .999, .389, .062, .894, 'tar')
    f.bar(k, 0., .533, .997, .31, .046, .771, 'cut')
    for i in range(-2, 3):
        h = .984+i*.146
        a, b = f(-.098, .557, h-.049), f(.091, .557, h+.048)
        k.beam(a, b, .019, .023, 'shade')
        if i % 2:
            k.beam(f(.093, .557, h-.049), f(-.101, .557, h+.048), .019, .019, 'shade')
        else:
            k.beam(f(-.086, .56, h+.047), f(.012, .56, h+.009), .017, .021, 'shade')
    for s in (-1, 1):
        f.bar(k, 0., .498, .989+s*.398, .41, .112, .082, 'iron')
        f.bar(k, s*.167, .524, .999, .043, .088, .808, 'gold')


def sea(k):
    _winds(k)
    _almanac(k, bay(-.71, .224, -.792))
    x = .704
    k.box((x, .342, .214), (1.306, 2.062, .369), 'stone')
    k.box((x, .344, .429), (1.344, 2.113, .109), 'oak')
    k.box((x, .343, .997), (1.137, 1.946, 1.086), 'tar')
    for i in range(7):
        k.box((.723, .341, .544+.141*i), (1.202, 2.027, .104), 'oak')
    for X in (.149, 1.262):
        for Y in (-.636, .303, 1.308):
            k.box((X, Y, .968), (.134, .153, 1.397), 'tar')
            k.box((X, Y, .521), (.173, .203, .202), 'cut')
            k.box((X, Y, 1.448), (.177, .214, .141), 'cut')
    for y in (-.208, .836):
        k.box((1.333, y, .989), (.052, .478, .579), 'shade')
        for i in (-1, 0, 1):
            k.box((1.372, y+.124*i, .989), (.048, .046, .577), 'cut')
        k.box((1.371, y, 1.285), (.122, .537, .073), 'tar')
        k.box((1.37, y, .669), (.139, .539, .082), 'cut')
    k.box((.692, 1.376, .971), (.533, .065, .547), 'shade')
    for x in (.49, .693, .896):
        k.box((x, 1.419, .969), (.046, .057, .534), 'cut')
    for z in (.711, 1.232):
        k.box((.69, 1.408, z), (.574, .093, .068), 'tar')
    keel(k, (.701, .213, 1.542), 2.268, 1.396, .738, .224, north=True,
         beast=.733, courses=3, boards=5, grass=2)
    k.door(.713, -.715, .475, .532, .869)
    k.box((.711, -.682, 1.421), (1.061, .136, .147), 'cut')
    for j in range(5):
        k.box((.699, -.738-.128*j, .244-.039*j), (.837, .131, .431-.082*j),
              'sill' if j % 2 else 'quarry')
    k.box((1.165, -.738, 1.373), (.406, .149, .093), 'tar')
    standard(k, 'nordic_viking', (1.167, -.854, 1.375), .404, .725)
    k.box((.095, -.384, 1.462), (.098, .639, .084), 'tar')
    standard(k, 'nordic_viking', (-.036, -.393, 1.46), .448, .8, (0., -1.))
    k.box((-.567, -.951, .105), (1.326, .822, .15), 'oak')
    lectern(k, (-.592, -.951, .168), .931, yaw=-.268, chart=True)

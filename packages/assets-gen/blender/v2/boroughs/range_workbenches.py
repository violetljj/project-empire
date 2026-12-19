"""A dragon-prowed shooting booth and a windlass-operated proving yard."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from ironforge_guild_works import bank as forge_wall, flue, hood
from nordic_viking_keel import keel, shield
from range_gear import bank, bows, quiver
from range_yards import butt, line


def _gallery(k):
    """A side-open boat hall; the shipwrights' ties hold the high gable down."""
    k.box((.002, .833, .145), (2.574, 1.026, .225), 'stone')
    for i in range(7):
        k.box((0., .389+.152*i, .259), (2.616-.016*(i % 2), .145, .083), 'oak')
    for i in range(10):
        k.box((.0, 1.277, .35+.124*i), (2.451+.116*(i % 2), .143, .122), 'tar')
    for x in (-1.159, 1.159):
        for y in (.417, 1.251):
            k.box((x, y, .923), (.164, .171, 1.416), 'tar')
            k.box((x, y, .423), (.222, .221, .297), 'oak')
            k.box((x, y, 1.444), (.221, .217, .173), 'cut')
            k.beam((x, y, 1.049), (x*.71, y, 1.516), .11, .095, 'oak')
            k.beam((x, y, 1.172), (x, .877, 1.56), .084, .101, 'cut')
        k.box((x, .843, 1.551), (.169, 1.131, .154), 'tar')
    k.box((0., .403, 1.534), (2.559, .141, .173), 'oak')
    k.box((0., 1.256, 1.547), (2.526, .171, .146), 'tar')
    keel(k, (.039, .827, 1.603), 2.605, 1.177, .666, .243, beast=.75, courses=3,
         boards=5, grass=2)
    # Split-log catchers behind the raked marks; exposed end grain at the sides.
    for i in range(8):
        k.box((-.111, .973, .351+.145*i),
              (1.962+.057*(i % 2), .183, .142), 'cut' if i in (1, 6) else 'oak')
    for x in (-1.047, -.063, .844):
        k.box((x, .869, .873), (.093, .119, 1.18), 'tar')
    k.box((-1.249, .828, 1.505), (.093, .838, .132), 'oak')
    standard(k, 'nordic_viking', (-1.367, .82, 1.486), .511, .917, (0., -1.))


def _shield_rail(k):
    """A bank of bow staves and a spare shield board on the lee side."""
    k.box((1.109, -.511, .089), (.568, 1.765, .133), 'stone')
    for i in range(4):
        k.box((.881+.147*i, -.537, .172), (.143, 1.738, .075), 'oak')
    for y in (-1.283, -.527, .227):
        k.box((1.312, y, .536), (.091, .104, .769), 'tar')
        k.beam((.946, y, .181), (1.312, y, .699), .077, .068, 'cut')
    k.box((1.31, -.526, .796), (.151, 1.727, .143), 'oak')
    k.box((1.322, -.526, .434), (.091, 1.687, .102), 'oak')
    for i, c in enumerate(('indigo', 'madder', 'oak')):
        shield(k, 1.244, -.996+i*.437, .677, .21, c, west=True)
    k.box((1.097, -1.284, .911), (.096, .117, 1.525), 'tar')
    k.box((1.093, -1.284, 1.568), (.523, .072, .076), 'cut')
    k.beam((1.093, -1.284, 1.249), (.871, -1.284, 1.573), .064, .058, 'oak')
    standard(k, 'nordic_viking', (1.094, -1.386, 1.571), .41, .636)
    quiver(k, (.934, -.973, .208), .115)


def fjord(k):
    _gallery(k)
    _shield_rail(k)
    f = line(-.156, .444)
    butt(k, f, -.426, .816, .447, 1.71, floor=.287, hits=2)
    butt(k, f, .523, .856, .391, 1.684, floor=.287, rim='oak')
    bows(k, line(-1.213, -.509, pi/2), .031, 3, width=.866, high=.884)
    quiver(k, (-1.201, -1.234, .033), .14, 5, 'indigo')


def _hoist(k, x, y, z, r):
    """Heavy cheek, narrow recessed rim and a hand crank on a keyed spindle."""
    def circle(t, d):
        return [(x+t*r*cos(i*tau/16), y-d, z+t*r*sin(i*tau/16)) for i in range(16)]
    outer = circle(1, -.047)
    for t, d, m in [(1., .046, 'iron'), (.936, .071, 'gold'),
                    (.798, .05, 'cut'), (.795, -.049, 'tar'), (1., -.047, 'iron')]:
        new = circle(t, d)
        k.join(outer, new, m)
        outer = new
    for i in range(4):
        a = .14+i*pi/4
        u, v = .849*r*cos(a), .849*r*sin(a)
        k.beam((x-u, y, z-v), (x+u, y, z+v), .061, .077, 'oak')
    k.extrude(circle(.261, -.069), (0, -.153, 0), 'iron')
    k.extrude(circle(.173, .078), (0, -.038, 0), 'gold')
    k.beam((x, y-.103, z), (x-.207, y-.103, z+.193), .057, .045, 'iron')
    k.box((x-.207, y-.127, z+.193), (.068, .096, .067), 'cut')


def _cast(k):
    # The hoist runs back into the shop. A stack of bundles behind the axle
    # arrests stray arrows; the operating wheel sits outside both firing lanes.
    f = line(.728, -.417, -pi/2)
    bank(k, f, 1.825, 1.467, mat='loam', stop=-.504, uprights=4)
    for u in (-.874, .765):
        for out in (.187, -.644):
            k.beam(f(u, out, .028), f(u, -.168, 1.913), .123, .11, 'tar')
            f.bar(k, u, out, .139, .207, .232, .223, 'stone')
        for h, d in ((.512, .66), (1.343, .383), (1.826, .301)):
            f.bar(k, u, -.204, h, .172, d, .086, 'iron')
        f.bar(k, u, -.167, 1.692, .175, .241, .257, 'oak')
        f.bar(k, u, -.169, 1.951, .205, .24, .135, 'gold')
        k.beam(f(u*.96, -.31, 1.364), f(u*.574, -.252, 1.821), .094, .083, 'oak')
    f.bar(k, 0., -.168, 1.708, 1.992, .115, .129, 'iron')
    f.bar(k, 0., -.204, 1.898, 1.958, .221, .12, 'oak')
    for s in (-1, 1):
        u = .317 if s == 1 else -.441
        r = .364 if s == 1 else .352
        for sign in (-1, 1):
            a = u+sign*r*.489
            f.bar(k, a, -.168, 1.704, .073, .175, .189, 'cut')
            f.bar(k, a, -.168, 1.683, .046, .192, .184, 'iron')
        butt(k, f, u, .92+.149*s, r, 1.887+.098*s, hang=1.689, rim='gold',
             hits=1 if s == 1 else 2, mark='iron')
    # An offset hand wheel turns a lower shaft; its chain returns beneath
    # the cheek of the main beam. The two supports form a stable triangle.
    _hoist(k, .894, -1.311, .692, .342)
    k.box((.894, -1.196, .692), (.128, .238, .128), 'iron')
    for x in (.811, .977):
        k.beam((x, -1.231, .692), (x, -1.239, 1.691), .025, .031, 'iron')
    k.box((.894, -1.348, 1.706), (.263, .097, .137), 'gold')


def iron(k):
    forge_wall(k, .651, .951, 1.39, .838, 1.543, 'brick')
    k.box((.219, .514, .805), (.468, .076, .771), 'shade')
    for j in range(5):
        k.box((.218, .471, .561+j*.125), (.435, .064, .071), 'oak')
    k.box((-.055, .902, .516), (.047, .451, .978), 'shade')
    k.box((-.084, .911, .482), (.037, .391, .896), 'oak')
    for z in (.199, .767):
        k.box((-.109, .914, z), (.035, .361, .039), 'iron')
    k.box((-.08, .902, .99), (.091, .478, .077), 'cut')
    flue(k, .813, 1.142, 1.401, 2.66, .243, hooded=True)
    k.box((.813, 1.142, 2.611), (.281, .276, .032), 'iron')
    hood(k, .309, .892, 1.581, 2.26, 1.056, .661, tile='coal', patched=True)
    k.box((-.377, 1.311, .808), (.724, .107, 1.539), 'plaster')
    for x in (-.71, -.047):
        for y in (.474, 1.317):
            k.box((x, y, .794), (.115, .107, 1.551), 'tar')
            k.box((x, y, .141), (.209, .183, .214), 'stone')
            k.box((x, y, 1.408), (.15, .134, .106), 'iron')
        k.box((x, .913, 1.533), (.124, 1.118, .109), 'oak')
    k.box((-.361, .472, 1.509), (.891, .133, .171), 'tar')
    standard(k, 'ironforge_guild', (-.392, .361, 1.481), .508, .814)
    k.box((-.716, 1.153, 1.44), (.119, .527, .119), 'tar')
    standard(k, 'ironforge_guild', (-.824, 1.137, 1.443), .399, .697, (0., -1.))
    _cast(k)
    bows(k, line(-.375, .878, -pi/2), .029, 2, width=.526, high=1.02)
    quiver(k, (-1.12, .566, .025), .153, 7)
    quiver(k, (-1.031, 1.116, .022), .119, 4)

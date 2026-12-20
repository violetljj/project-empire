"""The exchange of the four winds. Open arcades and a gilded wind rose."""
from math import sin, cos, pi, tau

from abbey_cloisters import light
from byzantine_med import _hip, _walk
from meso_sun_stone import taper, stairs
from porphyry_courses import crest, mosaic, pennon, shaft
from siege_fittings import turn
from vault_balance import balance, bullion, chest


def compass(k, x, y, z):
    """Bronze vanes above a lead drum with four sighting posts."""
    k.drum((x, y, z-.119), .261, .228, .21, 12, 'iron')
    k.drum((x, y, z+.058), .27, .28, .061, 12, 'gold')
    k.drum((x, y, z+.083), .062, .053, .857, 8, 'bronze')
    k.drum((x, y, z+.922), .091, .011, .242, 8, 'gold')

    def hoop(a, t, r, q=0.):
        u = cos(t)*r
        return x+u*cos(a)-q*sin(a), y+u*sin(a)+q*cos(a), z+.51+sin(t)*r

    for j in range(2):
        yaw = j*pi/2+.092
        for i in range(24):
            a, b = tau*i/24, tau*(i+1)/24
            points = [hoop(yaw, t, r, .018) for t, r in [(a,.387), (a,.434), (b,.434), (b,.387)]]
            k.extrude(points, (.036*sin(yaw), -.036*cos(yaw), 0.), 'bronze' if i % 6 else 'gold')
    for i in range(8):
        a = i*tau/8
        def point(t, radius, dz):
            return x+radius*cos(a+t), y+radius*sin(a+t), z+.519+dz
        r = .644 if i % 2 == 0 else .403
        u, v, w = point(-.366,.147,0.), point(0.,r,0.), point(.366,.147,0.)
        for s in [-1, 1]:
            p = point(0.,.062,s*.136)
            k.panel([u, v, p][::s], 'gold' if i % 2 == 0 else 'porcelain')
            k.panel([v, w, p][::s], 'bronze')
    for side in (-1, 1):
        k.drum((x+side*.342, y, z-.272), .049, .042, .504, 6, 'gold')


def rotunda(k, x, y, z):
    """A shallow octagonal lantern punched through between the arches."""
    for i in range(8):
        a = (i+.5)*tau/8
        u, v = x+.729*cos(a), y+.729*sin(a)
        shaft(k, u, v, z, z+.611, .072, 'porphyry')
        w = (i+1.5)*tau/8
        k.beam((u, v, z+.513), (x+.729*cos(w), y+.729*sin(w), z+.513),
               .134, .12, 'smalt', bevel=True)
        mid = (a+w)/2
        k.beam((x+.423*cos(mid), y+.423*sin(mid), z+.637),
               (x+.926*cos(mid), y+.926*sin(mid), z+.571), .061, .063, 'tar')
    k.drum((x, y, z+.581), .882, .91, .091, 16, 'sill')
    k.drum((x, y, z+.662), .929, .834, .093, 16, 'gold')

    def point(i, r, t):
        a = tau*i/16
        return x+r*cos(a), y+r*sin(a), z+t
    for i in range(16):
        for ra, rb, u, v in [(.91,.611,.696,.821), (.611,.274,.821,1.138)]:
            k.panel([point(i, ra, u), point(i+1, ra, u), point(i+1, rb, v), point(i, rb, v)], 'peacock')
            if not i % 2:
                k.beam(point(i, ra, u), point(i, rb, v), .037, .036, 'bronze')
    k.drum((x, y, z+1.033), .358, .281, .151, 16, 'gold')
    compass(k, x, y, z+1.143)


def counting_stall(k, s):
    """Shade striped with cinnabar; silk rolls to the east, bullion to the west."""
    x = 1.33*s
    k.box((x, -.919, .426), (.781, .355, .527), 'oak')
    k.box((x, -.925, .659), (.813, .394, .063), 'tar')
    for i in range(5):
        u = x+(i-2)*.15
        k.box((u, -1.103, .446), (.112, .029, .344), 'cut' if i % 2 else 'oak')
        if s < 0:
            bullion(k, u, -1.001, .689, .14)
            bullion(k, u, -.863, .689, .14)
        else:
            tint = ('purple', 'honey', 'turquoise', 'madder', 'linen')[i]
            k.drum((u, -.914, .671), .074, .069, .283+.045*cos(i*1.9), 8, tint)
            k.drum((u, -.914, .941+.045*cos(i*1.9)), .037, .037, .024, 8, 'cut')
            k.drum((u, -.914, .817), .077, .077, .031, 8, 'gold')
    for i in (-1, 1):
        u = x+.398*i
        k.beam((u, -1.093, .212), (u, -1.186, 1.223), .057, .063, 'tar')
        k.beam((u, -1.169, 1.163), (u, -.448, 1.488), .054, .044, 'oak')
    k.beam((x-.457, -1.197, 1.129), (x+.457, -1.197, 1.129), .045, .057, 'cut')
    for i in range(5):
        u = x+(i-2)*.186
        k.cloth((u, -.823, 1.479), .186, .854, .333, .061, 'madder' if i % 2 else 'linen', 'honey')


def exchange(k):
    # Low paved floor, with three steps from the square up to the colonnade.
    taper(k, 0., .318, .021, 3.727, 3.218, .174, 'quarry', .016, .226)
    taper(k, 0., .311, .189, 3.688, 3.146, .059, 'fossil', .017, .217)
    stairs(k, 0., -1.804, .034, 1.571, .596, .214, 4, .1)
    mosaic(k, 0., -.579, .248, .622)
    # The backside is the cash office, while the porte-cochère is quite open.
    taper(k, 0., 1.232, .224, 3.179, .926, 1.288, 'brick', .036, .117)
    for i in range(7):
        x = (i-3)*.413
        light(k, x, 1.708, .677, .232, .613, 'fossil', 'smalt', (0.,1.))
    k.box((0., 1.257, .457), (3.206, .912, .083), 'lime')
    _hip(k, 0., 1.277, 1.487, 3.558, 1.213, .421)
    _walk(k, [-1.71,-.968,-.484,.484,.968,1.71], -.343, .243, 1.147, 1.705, .104, .267)
    for s in (-1,1):
        start = len(k.verts)
        _walk(k, [-.861, -.293, .291, .862], 0., .249, 1.138, 1.69, .089, .189)
        turn(k, start, s*1.657, .54, s*pi/2)
        _hip(k, s*1.27, .504, 1.742, 1.208, 2.274, .46, axis='y')
        k.beam((s*.864, -.497, 1.714), (s*.864, 1.358, 1.714), .146, .135, 'porphyry')
        for v in (-.012, .763):
            shaft(k, s*.827, v, .244, 1.699, .108, stone='chalk')
        for y in (.277, 1.027):
            pennon(k, s*1.807, y, 1.451, .367, .674, s*pi/2)
        counting_stall(k, s)
    k.box((0., .346, 1.701), (1.866, 1.789, .176), 'brick')
    k.box((0., .346, 1.783), (1.926, 1.843, .077), 'fossil')
    rotunda(k, 0., .364, 1.804)
    # A steady central scale hanging between independent weighing booths.
    balance(k, 0., -.467, 1.409, angle=.0, arm=.326, depth=.574, r=.134, brass='gold')
    crest(k, .0, -.581, 1.766, .182)
    pennon(k, -.485, -.575, 1.466, .294, .794)
    pennon(k, .485, -.575, 1.466, .294, .794)
    chest(k, 1.227, -1.486, angle=-.129, sealed=True)
    for i in range(3):
        k.pot(-1.564+.216*i, -1.438-.172*(i % 2), .037, .139, .329+.081*cos(i), 'unglazed')

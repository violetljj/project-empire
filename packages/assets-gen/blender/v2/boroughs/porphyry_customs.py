"""Two courts of the first age: the customs seal and the axe.

The counting house has a deep open weighing bay and a low annexe. The garrison
looks out over a practice yard instead of raising the same building in red.
"""
from math import cos, pi, sin, tau

from abbey_cloisters import light
from byzantine_med import _arch, _cupola, _hip, _lantern, _walk
from camp_kit import lance, shield
from meso_sun_stone import stairs, taper
from porphyry_courses import STYLE, crest, half_vault, mosaic, pennon, shaft, vault_face
from siege_fittings import turn
from smith_tools import anvil
from vault_balance import bullion, chest, weigh


def customhouse(k):
    """A roof like a bound book. A larger sealed rotunda looks over the balance."""
    taper(k, 0., .25, .018, 2.69, 2.133, .201, 'quarry', .04, .169)
    taper(k, 0., .25, .203, 2.633, 2.092, .061, 'fossil', .009, .157)
    stairs(k, -.421, -1.29, .038, 1.055, .536, .226, 4, .096)
    # The back of the counting floor. Arched window lights on both faces
    # of the smaller side aisle; the half-vault is not a block of stone.
    k.box((-.394, .882, .847), (1.586, .611, 1.201), 'snow')
    for s in (-1, 1):
        u = -.394+.694*s
        k.box((u, .101, .651), (.17, .989, .788), 'brick')
        k.box((u, .093, .343), (.237, 1.274, .196), 'sill')
        k.box((u, .102, 1.439), (.207, 1.515, .159), 'porphyry')
        for v in (-.541, .369):
            shaft(k, u, v, .259, 1.011, .102, 'chalk')
        start = len(k.verts)
        _arch(k, 0., 0., 1.01, .354, .101, .278, .227, 1.41, 11)
        turn(k, start, u, -.091, -pi*.5)
    k.door(-.393, .571, .267, .611, .884)
    for u in (-.776, -.032):
        light(k, u, 1.19, .642, .326, .673, 'porphyry', 'smalt', (0., 1.))
    # The low clerks' aisle on the east side of the hall.
    _walk(k, [.344, .768, 1.187], -.596, .258, .873, 1.167, .081, .165)
    taper(k, .977, .167, .26, .532, 1.419, .443, 'brick', .02, .076)
    for i in range(3):
        shaft(k, 1.114, -.307+.435*i, .68, 1.144, .067, 'chalk')
    _hip(k, .79, .034, 1.16, 1.103, 1.62, .325, 'y')
    k.beam((1.257, -.571, 1.129), (1.257, .854, 1.129), .115, .129, 'tar')
    vault_face(k, -.391, -.603, 1.427, .754, .398, dye='smalt', crest_size=.147)
    k.beam((-1.126, -.541, 1.41), (.354, -.541, 1.41), .262, .154, 'porphyry', bevel=True)
    half_vault(k, -.393, .212, 1.487, .831, 1.886, .418, tile='terra', ribs=6)
    # The rear gable has two offset ribs and a full clerestory behind the drum.
    k.box((-.418, 1.191, 1.424), (1.625, .136, .088), 'brick')
    for dx in (-.752, 0., .759):
        k.box((-.394+dx, 1.189, .806), (.127, .137, 1.155), 'lime')
    for dx in (-.452, .416):
        k.drum((.977, .167+dx, .197), .228, .194, .521, 10, 'lime')
        k.drum((.977, .167+dx, .704), .227, .235, .051, 10, 'brick')
    # Access through the side of the office, not a solid brick infill.
    k.cloth((1.227, .082, 1.158), .414, .661, .178, .046, 'purple', 'gold')
    k.beam((1.358, -.363, .832), (1.358, .499, .906), .063, .066, 'oak')
    k.beam((1.358, -.327, .336), (1.358, -.359, 1.056), .043, .043, 'cut')
    k.beam((1.358, .424, .296), (1.358, .436, 1.171), .043, .043, 'cut')
    k.beam((1.346, -.359, .499), (1.151, -.416, .417), .059, .077, 'oak')
    k.beam((1.346, .389, .505), (1.156, .476, .392), .059, .077, 'oak')
    # Coin vault: stout outer walls, daylight high above the ledgers.
    k.drum((-.397, .741, 1.401), .591, .564, .564, 12, 'brick')
    _lantern(k, -.397, .741, 1.907, .547, .457, 12)
    _cupola(k, -.397, .741, 2.362, .616, .449, 'copper', 12, 'gold')
    for i in range(6):
        a = tau*i/6
        k.drum((-.396+.574*cos(a), .741+.574*sin(a), 1.847), .054, .047, .474, 6, 'porphyry')
    # Paired coin pennants, a sealed strongbox and a tiled mosaic under the scale.
    pennon(k, -1.078, -.704, 1.38, .343, .657)
    pennon(k, .315, -.704, 1.38, .343, .657)
    mosaic(k, -.416, -.427, .265, .343)
    weigh(k, -.4, -.36, .265, angle=.058, h=.776, arm=.357)
    chest(k, .842, -.929, angle=-.23, sealed=False)
    for i in range(3):
        bullion(k, .657+.174*i, -1.221, .041, .164)
    for i in range(6):
        x = -1.272+.181*(i % 2)
        y = -.998-.118*(i//2)
        k.drum((x, y, .034), .086, .083, .153+.039*sin(i*3.), 8, 'tar')
        k.drum((x, y, .169+.039*sin(i*3.)), .083, .073, .024, 8, 'gold')


def half_round(k, x, y, z, r, top, *, dome=False, n=16):
    """Flared base, squared corbels and a parapet cut open for the archers."""
    def ring(size, at):
        return [(x+r*size*cos(i*tau/n), y+r*size*sin(i*tau/n), at) for i in range(n)]

    prev = ring(1., z)
    for radius, w, tone in [(1.009, z+.152, 'quarry'), (.904, z+.359, 'sill'),
                            (.891, top-.595, 'lime'), (.909, top-.536, 'brick'),
                            (.881, top-.219, 'chalk'), (.89, top-.196, 'brick'),
                            (.986, top-.081, 'sill'), (.982, top, 'fossil')]:
        row = ring(radius, w)
        k.join(prev, row, tone)
        prev = row
    k.panel(prev, 'quarry')
    for i in range(n//2):
        a = (2*i+.56)*tau/n
        start = len(k.verts)
        k.box((0., -.844*r, top-.417), (.052, .09, .197), 'shade')
        k.beam((0., -.836*r, top-.264), (0., -r, top-.076), .063, .066, 'sill')
        if not dome:
            # Each merlon rises from the same annular parapet. Its rounded
            # plan follows the wall rather than sitting at the tangent.
            def wedge(f, radius, h):
                t = f*tau/n
                return r*radius*sin(t), -r*radius*cos(t), top+h
            for lo, hi, inner, outer, base, cap, tone in [
                    (-1., 1., .603, .963, -.024, .083, 'brick'),
                    (-.64, .64, .633, .953, .081, .209, 'lime'),
                    (-.517, .517, .582, 1., .205, .246, 'fossil')]:
                contour = [wedge(lo, outer, base), wedge(0, outer, base), wedge(hi, outer, base),
                           wedge(hi, inner, base), wedge(0, inner, base), wedge(lo, inner, base)]
                k.extrude(contour, (0., 0., cap-base), tone)
        else:
            k.beam((0., -.754*r, top-.018), (0., -.754*r, top+.381), .044, .051, 'tar')
            k.beam((0., -.754*r, top+.186), (0., -.975*r, top+.357), .041, .034, 'cut')
        turn(k, start, x, y, a)

    if dome:
        k.drum((x, y, top+.301), r*1.053, r*1.072, .073, 16, 'oxblood')
        k.drum((x, y, top+.362), r*1.094, r*.187, r*1.106, 16, 'terra')
        for i in range(8):
            a = tau*i/8
            k.beam((x+.188*r*cos(a), y+.188*r*sin(a), top+.362+1.106*r),
                   (x+1.094*r*cos(a), y+1.094*r*sin(a), top+.362), .026, .034, 'brick')
        k.drum((x, y, top+.339+1.105*r), r*.231, r*.037, .197, 8, 'gold')


def muster(k):
    # A stepped gallery joining a crenellated end and a taller, sheltered watch.
    taper(k, -.012, .533, .025, 2.701, 1.481, .195, 'quarry', .051, .227)
    taper(k, -.012, .522, .203, 2.634, 1.407, .063, 'sill', .013, .236)
    for s in (-1, 1):
        half_round(k, s*.938, .695, .201, .458, 1.826 if s == -1 else 1.498, dome=s == -1)
        pennon(k, .938*s, .198, 1.361, .327, .706)
    for x in (-.535, .535):
        taper(k, x, .502, .264, .278, 1.089, .862, 'brick', .056, .068)
        taper(k, x, .501, 1.111, .228, 1.073, .127, 'lime', -.031)
    for v in (.061, .895):
        _arch(k, 0., v, .961, .445, .112, .374, .267, 1.5, 13)
        k.beam((-.599, v, 1.522), (.598, v, 1.522), .277, .06, 'chalk')
    for i in range(6):
        k.box((-.507+.205*i, .461, 1.484), (.198, 1.162, .058), 'oak')
    for s in (-1, 1):
        for j in range(3):
            y = .091+j*.396
            x = s*.49
            k.beam((x, y, 1.492), (x, y, 1.886), .061, .074, 'tar')
            k.beam((x, y, 1.669), (x*.52, y, 1.883), .057, .061, 'cut')
        k.beam((s*.236, -.215, 1.404), (s*.236, -.249, .757), .049, .077, 'tar')
        k.beam((s*.236, -.249, .921), (s*.234, .028, 1.303), .051, .057, 'oak')
    _hip(k, 0., .454, 1.868, 1.407, 1.612, .416, axis='y')
    # A slatted gallery, open at knee height; projecting rafter tails
    # connect the roof to its supporting piers on both sides.
    for s in (-1, 1):
        v = .454+s*.589
        k.beam((-.62, v, 1.876), (.62, v, 1.876), .098, .082, 'tar')
        for i in range(5):
            u = -.482+i*.241
            k.beam((u, v+s*.186, 1.834), (u, v-s*.241, 1.929), .069, .058, 'cut')
        k.beam((-.478, v-s*.065, 1.644), (.478, v-s*.065, 1.644), .054, .058, 'oak')
        for u in (-.464, -.233, 0., .233, .464):
            k.beam((u, v-s*.065, 1.49), (u, v-s*.065, 1.665), .04, .046, 'cut')
    k.beam((-.361, -.223, 1.419), (.361, -.223, 1.419), .131, .126, 'cut')
    crest(k, 0., -.281, 1.39, .204)
    stairs(k, 0., -.636, .036, .668, .493, .226, 4, .068)
    # Iron over timber: the smith and the training yard share the same tools.
    anvil(k, .414, -.923, work=True)
    for i in range(4):
        x = -.959+.182*i
        k.beam((x, -.632, .037), (x, -.475, .717), .063, .075, 'tar')
        k.beam((x, -.284, .035), (x, -.506, .572), .055, .06, 'cut')
        lance(k, (x, -.431, .068), (x-.175+.04*i, -.322, 1.082+sin(i+1.)*.127), tip='iron')
    k.box((-.711, -.45, .151), (.84, .324, .141), 'oak')
    k.box((-.714, -.521, .628), (.864, .087, .105), 'cut')
    for i, u in enumerate((-.932, -.531)):
        shield(k, STYLE, u, -.644, .477, .201, i*.115, 'wine' if i else 'smalt')
    # A suspended reed target below a slanted cross-head.
    for side in (-1, 1):
        u = 1.009+side*.247
        k.beam((u, -.596, .035), (u, -.437, 1.223), .072, .066, 'tar')
        k.beam((u, -.161, .047), (u, -.455, .858), .063, .061, 'oak')
    k.box((1.009, -.443, 1.189), (.701, .073, .084), 'cut')
    for s in (-1, 1):
        k.beam((1.009+s*.128, -.459, 1.156), (1.009+s*.128, -.541, .812), .021, .022, 'oak')
    for i, (r, mat) in enumerate([(.23, 'reed'), (.158, 'madder'), (.094, 'fossil'), (.041, 'wine')]):
        k.extrude([(1.009+r*cos(j*tau/14), -.52-.04*i, .678+r*sin(j*tau/14)) for j in range(14)],
                  (0., -.042, 0.), mat)

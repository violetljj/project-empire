"""Facing the sea walls: the vaulted scriptoria and the riding school."""
from math import cos, pi, sin, tau

from abbey_cloisters import bell, light, rose
from byzantine_med import _arch, _cupola, _hip
from byzantine_med_water import _reveal, high_drum
from camp_kit import lance, shield
from meso_sun_stone import taper, stairs
from porphyry_courses import crest, crescent, half_vault, mosaic, pennon, royal_gate, shaft, vault_face, STYLE
from porphyry_groves import olive
from siege_fittings import turn
from stable_horses import horse


def belfry(k, x, y, z):
    """The gilded bell and its yoke can be seen through four lancet openings."""
    taper(k, x, y, z, .603, .605, 1.371, 'brick', .019, .083)
    taper(k, x, y, z+1.352, .542, .553, .129, 'chalk', -.065, .053)
    for side in range(4):
        first = len(k.verts)
        for t in (.346, .918):
            light(k, 0., -.307+.011*t, z+t, .237, .404, 'fossil', 'smalt')
        k.box((0., -.273, z+.811), (.504, .071, .049), 'fossil')
        k.beam((-.208, -.209, z+1.433), (-.208, -.209, z+1.939), .098, .096, 'porphyry')
        k.box((-.208, -.209, z+1.933), (.162, .161, .086), 'chalk')
        _arch(k, 0., -.211, z+1.962, .17, .066, .174, .137, z+2.227, 8)
        turn(k, first, x, y, side*pi/2)
    k.beam((x-.215, y, z+2.019), (x+.215, y, z+2.019), .059, .053, 'tar')
    bell(k, x, y, z+2.012, .146)
    taper(k, x, y, z+2.208, .579, .579, .075, 'sill', -.032, .077)
    _cupola(k, x, y, z+2.272, .322, .301, 'terra', 7, 'brick')


def conch(k, x, y, z, r, top, side):
    """A semicircle of recessed lights topped by a shallow tiled half-dome."""
    n = 10

    def pt(i, radius, at):
        angle = side+(i/n-.5)*pi*1.18
        return x+r*radius*cos(angle), y+r*radius*sin(angle), at

    prev = [pt(i, 1.068, z) for i in range(n+1)]
    for h, radius, mat in [(z+.128, 1.067, 'quarry'), (z+.177, 1.019, 'snow'),
                           (z+.226, 1.019, 'brick'), (top-.165, .984, 'snow'),
                           (top-.123, .984, 'brick'), (top-.066, 1.047, 'fossil'),
                           (top+.021, 1.087, 'chalk')]:
        arc = [pt(i, radius, h) for i in range(n+1)]
        for i in range(n):
            k.panel([prev[i], prev[i+1], arc[i+1], arc[i]], mat)
        prev = arc

    # The hidden halves of the apses are inside the nave. End each run
    # against that masonry rather than building whole, interpenetrating domes.
    for j in range(1, 5):
        a = j*pi/8
        arc = [pt(i, 1.087*cos(a), top+.021+r*.743*sin(a)) for i in range(n+1)]
        for i in range(n):
            face = [prev[i], prev[i+1], arc[i+1]]
            if j < 4:
                face.append(arc[i])
            k.panel(face, 'terra')
        prev = arc
    for i in range(-2, 2):
        a = (.5+i)*pi/4+side
        _reveal(k, x+r*cos(a), y+r*sin(a), z+.403, a, .114, top-z-.649, 'porphyry')


def cloister(k):
    # Cross-in-square church. The narrow arms end at three curved apses, not
    # three small cubes; the crossing is lit between four pendentives.
    taper(k, .0, .271, .027, 2.633, 2.266, .188, 'sill', .034, .274)
    taper(k, .0, .271, .199, 2.603, 2.245, .073, 'fossil', .018, .293)
    stairs(k, -.17, -1.349, .038, .893, .547, .226, 4, .092)
    mosaic(k, .663, -1.103, .038, .262, petals=8)
    for x, y, a in ((.828, .378, 0.), (-1.062, .378, pi), (-.143, 1.069, pi*.5)):
        conch(k, x, y, .259, .34, 1.408, a)
    taper(k, -.139, .374, .263, 1.645, 1.421, 1.259, 'snow', .009, .169)
    taper(k, -.139, .354, 1.468, 1.671, 1.472, .156, 'brick', .059, .179)
    for i in range(4):
        a = pi*i/2
        # Extrados: small terracotta vaults between the four ribs of the crossing.
        start = len(k.verts)
        # Cut back the front bay behind the doors and pull the capitals forward.
        front, length = (-.503, .658) if i == 0 else (-.578, .824)
        k.box((0., front, .891), (.744, length, 1.241), 'snow')
        k.box((0., -.587, 1.422), (.813, .848, .076), 'porphyry')
        half_vault(k, 0., -.719, 1.507, .443, .72, .381, ribs=3)
        vault_face(k, 0., -1.047, 1.486, .387, .366, dye='brick')
        rose(k, 0., -1.086, 1.626, .116, glass='smalt')
        turn(k, start, -.138, .357, a)
    # The walk to the front door sits far enough forward to look behind
    # both capitals. Rose window and bronze doors share the axis of the stair.
    royal_gate(k, -.143, -.705, .268, .661, .834, 1.514, .224, curtain=True)
    for x in (-.714, .428):
        k.box((x, -.342, 1.207), (.332, .231, .59), 'snow')
        pennon(k, x, -.561, 1.391, .267, .519)
    # The window belt is distinct from the brick at the eaves.
    k.drum((-.138, .357, 1.505), .778, .686, .342, 8, 'chalk')
    high_drum(k, -.138, .357, 1.802, .633, .54)
    _cupola(k, -.138, .357, 2.364, .693, .552, 'smalt', 14, 'gold')
    belfry(k, .921, -.467, .259)
    # Olive trees at the boundary of the court frame a view of the priest's door.
    olive(k, -1.041, -.476, .272, .628, 1.118)
    for j in range(3):
        k.shrub(-1.18+j*.15, -.657+.031*cos(j), .274, .106, 'blossom')


def school(k):
    """An open sand school. Covered seating follows the curve of the track."""
    # A two-colour ring buried in the yard; the footing still owns the street.
    k.drum((0., -.271, .027), 1.023, .986, .031, 24, 'loam')
    k.drum((0., -.271, .053), .936, .926, .012, 24, 'sand')
    for i in range(18):
        a = tau*i/18
        def p(t, r):
            return r*cos(t), -.271+r*sin(t), .066
        k.panel([p(a, .787), p(a, .804), p(a+.303, .807), p(a+.303, .789)], 'chalk')
    crescent(k, 0., -.156, .894, .414, .035, 7, 3.272, .796, 1.167)
    # The imperial box rises behind the old galleries. Shade the open front,
    # and turn the two lance heads outwards over the edge of the stand.
    taper(k, 0., .928, 1.167, .921, .651, .421, 'brick', .049, .08)
    for u in (-.373, .373):
        for v in (.702, 1.167):
            shaft(k, u, v, 1.51, 2.072, .071, 'chalk')
        k.beam((u, .624, 2.111), (u, 1.287, 2.111), .116, .093, 'tar')
        lance(k, (u, .661, 1.283), (u*1.53, .666, 2.583), tip='gold', tie='purple')
    k.box((0., 1.133, 1.773), (.683, .124, .631), 'smalt')
    light(k, 0., 1.198, 1.649, .311, .381, 'fossil', 'purple', (0., 1.))
    for side in (-1, 1):
        k.beam((side*.37, .576, 1.648), (side*.372, .396, 1.632), .061, .051, 'tar')
        k.beam((side*.369, .678, 1.476), (side*.372, .396, 1.619), .046, .049, 'oak')
    _hip(k, 0., .932, 2.113, 1.162, .948, .357)
    # A ribbon of purple cloth breaks up the repetitive edge of the balcony.
    k.cloth((0., .575, 1.769), .781, .318, .092, .069, 'purple', 'gold')
    k.box((0., .418, 1.572), (.84, .078, .198), 'porphyry')
    crest(k, 0., .362, 1.632, .167)
    for s in (-1, 1):
        x = s*1.117
        k.box((x, -.254, .816), (.442, .093, .137), 'porphyry')
        pennon(k, x, -.354, .879, .296, .51)
        for u in (-.168, .168):
            k.beam((x+u, -.253, .033), (x+u, -.253, .971), .082, .098, 'oak')
        k.beam((x, -.224, .244), (x, -.981, .206), .076, .043, 'cut')
        k.beam((x, -.896, .037), (x, -.896, .562), .091, .096, 'tar')
    # A real remount, not a flat emblem: saddlecloth and blaze read at 35°.
    first = len(k.verts)
    horse(k, (-.107, -.282), -.368, .823, 'chestnut', relaxed=True, cloth='purple')
    for i in range(first, len(k.verts)):
        x, y, z = k.verts[i]
        k.verts[i] = x, y, z+.028
    # Oxidised spurs projecting from the roof beams carry a strip of
    # crimson. Stagger the two cut tails, letting the wind fold them back.
    for s in (-1, 1):
        def flag(i, j):
            t = i*.25
            base = 2.541-.167*j
            u = s*(.373+.191*(base-1.283)/1.3)
            return u-.456*t, .666+.051*sin(5*t), base-.09*t*t+.027*sin(6*t)-.077*j*(i==4)
        for i in range(4):
            k.sheet([flag(i, 0), flag(i+1, 0), flag(i+1, 1), flag(i, 1)], 'madder')
    # The spectator's end is open. Spear rings on the left, a pegged shield on the right.
    for i in range(3):
        u = -.94-i*.119
        lance(k, (u, -.851, .035), (u+.121-i*.119, -.88, 1.529-.221*i), tip='bronze')
    k.box((-1.059, -.868, .147), (.433, .203, .207), 'tar')
    shield(k, STYLE, 1.102, -.998, .324, .225, -.12, 'smalt')

"""Royal horse post. A horseshoe of open stalls embraces an oval exercise
court. Local tiles, Blender Z up, front to -Y. Uses the six-column ward atlas.
"""
from math import cos, sin, pi, tau

from ford_river_kit import sheaf
from ford_spur_wood import bow, pier

LEFT, RIGHT = -2.09, 1.74
BAYS = 8


def station(a, r, z):
    return r * sin(a), 0.114 + 0.94 * r * cos(a), z


def height(a):
    # One lifted saddle bow, one lower horn on the pennant side.
    return 1.805 + (0.57 if a < 0 else 0.285) * (a / 2.09) ** 4


def tile(a, t):
    pitch = abs(t)
    return station(a, 0.974 + t * 0.439,
                   height(a) - 0.524 * pitch * (1.48 - 0.48 * pitch)
                   + 0.082 * (a / 2.09) ** 4 * pitch ** 3)


def gallery_roof(k):
    # Radial cuts keep each slate patch small enough for the shared atlas.
    # Continuous fascia follows the arc rather than a single straight chord.
    n = BAYS * 2
    angles = [LEFT - 0.084 + (RIGHT - LEFT + 0.168) * i / n for i in range(n + 1)]
    ribs = (-1., -0.45, 0., 0.45, 1.)

    def lip(p, q, mat):
        x, y, z = p
        u, v, w = q
        k.panel([p, (x, y, z - 0.083), (u, v, w - 0.083), q], mat)

    for a, b in zip(angles, angles[1:]):
        for s, t in zip(ribs, ribs[1:]):
            face = [tile(a, s), tile(b, s), tile(b, t), tile(a, t)]
            k.panel(face, 'slate')
            k.panel([(x, y, z - 0.079) for x, y, z in face[::-1]], 'tar')
        for t in (-1, 1):
            p, q = tile(a, t), tile(b, t)
            lip(*((p, q) if t < 0 else (q, p)), 'oak')
            k.beam(p, q, 0.047, 0.043, 'cut')
        k.beam(tile(a, 0), tile(b, 0), 0.085, 0.078, 'clay')
    for i, a in enumerate((angles[0], angles[-1])):
        for s, t in zip(ribs, ribs[1:]):
            p, q = tile(a, s), tile(a, t)
            lip(*((p, q) if i else (q, p)), 'tar')
            k.beam(p, q, 0.057, 0.062, 'gold')
    for a in (angles[0], angles[-1]):
        x, y, z = tile(a, 0)
        k.beam((x, y, z - 0.028), (x, y, z + 0.118), 0.064, 0.064, 'cut', True)
        k.box((x, y, z + 0.11), (0.087, 0.087, 0.051), 'gold')


def rail(k, a, b, r, h, w, d, key):
    k.beam(station(a, r, h), station(b, r, h), w, d, key)


def stall(k, a, b, i):
    m = (a + b) * 0.5
    # A shadowed back, pale outer infill and inset, half-open split gates.
    for r, mat, sign in ((1.29, 'shade', 1), (1.32, 'lime', -1)):
        face = [station(a, r, 0.18), station(b, r, 0.18),
                station(b, r, height(b) - 0.52), station(a, r, height(a) - 0.52)]
        k.panel(face[::sign], mat)
    rail(k, a, b, 1.315, 0.113, 0.14, 0.226, 'sill')
    rail(k, a, b, 1.329, 0.253, 0.129, 0.06, 'quarry')
    rail(k, a, b, 1.323, 0.62, 0.089, 0.056, 'oak')
    k.beam(station(a, 1.327, 0.64), station(b, 1.327, height(b) - 0.58), 0.049, 0.065, 'oak')
    # Packed earth lies underneath the stall, not through the riding ring.
    k.panel([station(a, 0.635, 0.053), station(b, 0.635, 0.053),
             station(b, 1.31, 0.053), station(a, 1.31, 0.053)], 'loam')
    k.beam(station(a, 0.66, height(a) - 0.56),
           station(b, 0.66, height(b) - 0.56), 0.099, 0.115, 'oak')
    sill = min(height(a), height(b)) - 0.806
    bow(k, station(a, 0.66, sill), station(b, 0.66, sill), 0.184, 0.065, 0.081, steps=5)
    if i in (1, 5):
        # A horse may be out; leave two dark openings for the stable hands.
        rail(k, a, b, 1.09, 0.18, 0.179, 0.224, 'oak')
        rail(k, a, b, 1.09, 0.302, 0.143, 0.041, 'reed')
        return
    rail(k, a, b, 0.693, 0.308, 0.054, 0.47, 'tar')
    for j in range(3):
        t = a + (b - a) * (j + 0.5) / 3
        rail(k, t - 0.072, t + 0.072, 0.658, 0.301, 0.041, 0.456,
             'oak' if (i + j) % 3 else 'oxblood')
    rail(k, a, b, 0.649, 0.537, 0.098, 0.058, 'cut')
    k.beam(station(a, 0.619, 0.115), station(b, 0.619, 0.502), 0.028, 0.047, 'cut')
    k.beam(station(m, 0.618, 0.461), station(m, 0.604, 0.491), 0.049, 0.049, 'gold')


def bays(k):
    angles = [LEFT + (RIGHT - LEFT) * i / BAYS for i in range(BAYS + 1)]
    for a in angles:
        h = height(a)
        for r in (0.659, 1.298):
            x, y, _ = station(a, r, 0)
            pier(k, x, y, 0, 0.214, 0.149, 0.119, 'quarry')
            k.box((x, y, 0.21), (0.135, 0.135, 0.052), 'sill')
            k.beam((x, y, 0.225), (x, y, h - 0.5), 0.083, 0.091, 'oak')
            k.beam((x, y, h - 0.537), station(a, 0.974, h - 0.107), 0.058, 0.062, 'cut')
        k.beam(station(a, 0.63, h - 0.565), station(a, 1.32, h - 0.565), 0.121, 0.086, 'tar')
        k.beam(station(a, 0.66, 0.481), station(a, 1.31, 0.481), 0.071, 0.092, 'tar')
        k.beam(station(a, 0.66, 0.193), station(a, 1.31, 0.193), 0.074, 0.232, 'oak')
    for i, (a, b) in enumerate(zip(angles, angles[1:])):
        stall(k, a, b, i)


def tack(k, a, royal):
    # Bridle on a scalloped felt saddlecloth. The bent brass shoe stands
    # clear of the cloth, so the open end reads in silhouette.
    side = -1 if royal else 1
    top = height(a) - 0.477
    def pt(x, z, offset=0.):
        u, v, _ = station(a, 0.974 + x * side, 0.)
        return u + side * offset * cos(a), v - side * offset * sin(a), z
    for r in (-0.309, 0.309):
        k.beam(pt(r, 0.305), pt(-r, 0.761), 0.05, 0.057, 'cut')
    k.beam(pt(-0.33, 0.787), pt(0.33, 0.787), 0.088, 0.074, 'oak')
    k.beam(pt(0., top - 0.104), pt(0., top + 0.356), 0.082, 0.073, 'tar')
    k.beam(pt(-0.36, top - 0.109, 0.064), pt(0.36, top - 0.109, 0.064),
           0.109, 0.087, 'cut')
    def cloth(x, fraction):
        edge = abs(x) / 0.281
        return pt(x, top - 0.113 - fraction * (0.535 - 0.116 * edge ** 2),
                  0.092 + 0.031 * cos(18 * x) * fraction)
    for j in range(6):
        l, r = 0.281 * (j - 3) / 3., 0.281 * (j - 2) / 3.
        for t, u in [(0., 0.9), (0.9, 1.)]:
            face = [cloth(l, t), cloth(r, t), cloth(r, u), cloth(l, u)]
            mat = 'honey' if t else 'bluecloth' if royal else 'madder'
            k.panel(face, mat)
            k.panel(face[::-1], mat)
    shoe = [pt(0.144 * cos(t), top - 0.32 + 0.175 * sin(t), 0.149)
            for t in (0.88 * pi + i * 1.24 * pi / 8 for i in range(9))]
    for p, q in zip(shoe, shoe[1:]):
        k.beam(p, q, 0.037, 0.043, 'gold')


def arena(k):
    def loop(a, r, h):
        return 1.16 * r * cos(a), -0.631 + 0.739 * r * sin(a), h
    def step(a, u):
        return loop(a, u + sin(a * 5) * 0.017, 0.032)
    for i in range(24):
        a, b = tau * i / 24, tau * (i + 1) / 24
        k.panel([loop(a, 0., 0.032), step(a, 0.51), step(b, 0.51)], 'sand')
        for r, s, key in ((0.51, 0.72, 'reed'), (0.72, 0.79, 'loam'),
                          (0.79, 0.96, 'sand'), (0.96, 1.045, 'sill')):
            k.panel([step(a, r), step(a, s), step(b, s), step(b, r)], key)
        k.panel([loop(a, 1.066, 0.), loop(b, 1.066, 0.), step(b, 1.045), step(a, 1.045)], 'loam')
    # A staggered opening opposite the tall gable, no fence across the entry.
    angles = (1.095, 1.186, 1.28, 1.373, 1.46, 1.68, 1.795, 1.91, 2.02, 2.132, 2.24)
    for i, a in enumerate(angles):
        x, y, _ = loop(pi * a, 1., 0.)
        height = 0.469 if i in (4, 5) else 0.345 + 0.027 * sin(i * 4.)
        k.beam((x, y, 0.), (x, y, height), 0.064, 0.067, 'oak')
        k.box((x, y, height), (0.079, 0.076, 0.038), 'cut')
        if i > 0 and i != 5:
            for z, mat in ((0.136, 'oak'), (0.281, 'cut')):
                k.beam(loop(angles[i-1] * pi, 1., z), loop(pi * a, 1., z), 0.036, 0.044, mat)


def feed(k):
    x, y = 0.957, -0.627
    for u in (x - 0.094, x + 0.094):
        for s in (-1, 1):
            k.beam((u, y + s * 0.236, 0.022), (u, y + s * 0.19, 0.235), 0.036, 0.037, 'tar')
    k.box((x, y, 0.189), (0.259, 0.48, 0.137), 'oak')
    for u in (x - 0.14, x + 0.14):
        k.box((u, y, 0.248), (0.035, 0.511, 0.049), 'cut')
    for i in range(6):
        u, v = x + 0.047 * sin(4 * i), y + (i - 2.5) * 0.071
        k.beam((u - 0.094, v, 0.249), (u + 0.076, v + 0.021, 0.276 + 0.038 * sin(i)),
               0.075, 0.091, 'straw' if i % 2 else 'reed')
    sheaf(k, 0.667, -0.446, 0.032, 0.97, 'straw')
    sheaf(k, 0.702, -0.708, 0.032, 0.76, 'reed')


def race_flag(k):
    x, y = 1.291, -0.65
    k.beam((x, y, 0.), (x, y, 2.077), 0.053, 0.051, 'oak')
    pier(k, x, y, 0., 0.226, 0.184, 0.142, 'sill')
    k.box((x, y, 2.04), (0.091, 0.083, 0.068), 'gold')
    def pt(t, s):
        return (x - t * (0.837 - s * 0.157), y - 0.078 * sin(2.6 * pi * t) - 0.067 * t * s,
                1.975 - 0.108 * t - 0.307 * s * (1. - 0.81 * t) + 0.039 * sin(2 * pi * t))
    for i in range(6):
        a, b = i / 6, (i + 1) / 6
        for u, v in ((0., 0.81), (0.81, 1.)):
            f = [pt(a, u), pt(a, v), pt(b, v), pt(b, u)]
            key = 'linen' if u else 'team'
            k.panel(f, key)
            k.panel(f[::-1], key)


def build(k):
    start = len(k.verts)
    arena(k)
    bays(k)
    gallery_roof(k)
    tack(k, LEFT, True)
    tack(k, RIGHT, False)
    race_flag(k)
    feed(k)
    pts = k.verts[start:]
    x, y, _ = zip(*pts)
    dx, dy = (min(x) + max(x)) * 0.5, (min(y) + max(y)) * 0.5
    k.verts[start:] = [(u - dx, v - dy, h) for u, v, h in pts]

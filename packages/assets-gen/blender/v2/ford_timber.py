"""The sawyer's light well. Local tiles, Blender Z up, street to -Y."""
from math import cos, sin, pi, tau
from random import Random

from ford_spur_wood import loft


def frame(k):
    # A broken roof line: the upper bank of shingles overlaps a lower
    # patched sail. Empty space under the raised ridge admits side light.
    for x in (-0.808, -0.083, 0.808):
        for y, h in ((0.779, 1.047), (0.202, 1.378)):
            k.box((x, y, 0.106), (0.142, 0.144, 0.212), 'sill')
            k.box((x, y, 0.226), (0.149, 0.151, 0.052), 'quarry')
            k.beam((x, y, 0.236), (x, y, h), 0.086, 0.084, 'oak')
        k.beam((x, 0.097, 1.412), (x, 0.914, 0.917), 0.077, 0.082, 'tar')
        k.beam((x, 0.203, 0.787), (x, 0.62, 1.121), 0.058, 0.063, 'cut')
        k.beam((x, 0.157, 0.982), (x, 0.887, 0.982), 0.09, 0.082, 'oak')
    for y, z in ((0.194, 1.323), (0.799, 1.005)):
        k.box((0., y, z), (1.792, 0.102, 0.094), 'cut')
        for side in (-1, 1):
            k.beam((side * 0.807, y, z - 0.33),
                   (side * 0.522, y, z - 0.035), 0.056, 0.064, 'oak')
    # Fresh boards stacked across three sleepers. Alternating lengths and
    # individual end battens keep the service side legible from the river.
    for x in (-0.66, -0.07, 0.66):
        k.box((x, 0.607, 0.082), (0.094, 0.549, 0.164), 'tar')
    for i in range(7):
        x = 0.052 * sin(1.35 * i)
        k.box((x, 0.582, 0.198 + 0.071 * i),
              (1.678 - 0.094 * cos(2.3 * i), 0.235, 0.061), ('cut', 'reed', 'oak')[i % 3])
    for j in range(6):
        a = 0.13 * j
        k.beam((-0.703 + a, 0.887, 0.013), (-0.587 + a, 0.802, 0.844 + 0.086 * cos(j * 5.2)),
               0.039, 0.112, ('oak', 'cut', 'tar')[j % 3])
    k.box((-0.357, 0.888, 0.362), (0.959, 0.036, 0.062), 'cut')
    # Slit of daylight and a sawtooth monitor above it.
    def tile(u, v):
        return (0.918 * u, 0.11 + v * 0.819,
                1.503 + 0.093 * u * u - 0.473 * (1.29 * v - 0.29 * v * v))
    for j in range(5):
        a, b = j * 0.4 - 1., j * 0.4 - 0.6
        for i in range(4):
            l, r = i / 4., (i + 1) / 4.
            face = [tile(a, l), tile(b, l), tile(b, r), tile(a, r)]
            k.extrude(face[::-1], (0., 0., -0.053), 'moss_tile' if i + j != 4 else 'slate')
        k.beam(tile(a, 0.), tile(b, 0.), 0.09, 0.071, 'clay')
        k.beam(tile(a, 1.), tile(b, 1.), 0.072, 0.066, 'cut')
    for x in (-1, 1):
        for i in range(4):
            k.beam(tile(x, i / 4.), tile(x, (i + 1) / 4.), 0.068, 0.057, 'cut')
    for x in (-0.81, -0.47, -0.085):
        k.box((x, 0.131, 1.278), (0.053, 0.057, 0.415), 'oak')


def sail(k):
    # The downhill edge is hitched to the log rack, not to the saw frame.
    for x in (-0.858, -0.093):
        k.beam((x, -0.374, 0.), (x, -0.463, 1.006), 0.056, 0.059, 'oak')
        k.beam((x, -0.532, 0.87), (x, 0.148, 1.08), 0.059, 0.059, 'tar')
        k.beam((x, -0.435, 0.664), (x, -0.196, 0.976), 0.042, 0.044, 'cut')
    k.box((-0.477, -0.457, 0.866), (0.936, 0.067, 0.064), 'oak')
    k.box((-0.477, 0.133, 1.153), (0.921, 0.069, 0.063), 'cut')

    def cloth(u, t):
        return (-0.943 + 0.928 * u, 0.153 - 0.734 * t,
                1.175 - 0.204 * t - 0.065 * sin(pi * t) - 0.041 * sin(pi * u)
                + 0.014 * cos(8 * pi * u) + 0.021 * t * cos(4 * pi * u))
    for j in range(8):
        a, b = j / 8, (j + 1) / 8
        for i in range(4):
            l, r = i / 4, (i + 1) / 4
            face = [cloth(a, l), cloth(a, r), cloth(b, r), cloth(b, l)]
            patch = (j, i) in ((2, 2), (3, 2), (5, 1))
            colour = 'team' if j in (0, 7) else 'reed' if patch else 'linen'
            k.panel(face, colour)
            k.panel(face[::-1], 'loam')
        x, y, h = cloth(a, 1.)
        u, v, z = cloth(b, 1.)
        k.panel([(x, y, h), (x, y, h - 0.067), ((x + u) / 2, y - 0.016, z - 0.104),
                 (u, v, z - 0.058), (u, v, z)], 'team' if j in (0, 7) else 'cut')
    for x in (-0.858, -0.093):
        k.beam((x, -0.463, 0.946), (x, -0.463, 1.012), 0.074, 0.068, 'cut')
    for j in range(7):
        x, y, z = cloth(0.271 + 0.034 * j, 0.498)
        k.beam((x, y - 0.023, z + 0.002), (x, y + 0.021, z + 0.017), 0.009, 0.008, 'tar')


def timber(k, start, direction, length, radius, seed):
    # Bark, pale sapwood and off-centre heartwood. Make both cuts distinct.
    x, y, z = start
    dx, dy = direction
    def section(end, scale, inset, eccentric):
        vertices = []
        for j in range(9):
            a = tau * (j + 0.11 * seed) / 9
            rad = radius * scale * (1. - 0.063 * end + 0.053 * sin(3 * a + seed))
            w = rad * cos(a) + radius * eccentric
            along = end * length + (2 * end - 1) * inset
            vertices.append((x + dx * along + dy * w, y + dy * along - dx * w, z + rad * sin(a)))
        return vertices
    front = section(0, 1., 0., 0.)
    back = section(1, 1., 0., 0.)
    for j in range(9):
        k.panel([front[j-1], back[j-1], back[j], front[j]],
                ('tar', 'oak', 'oxblood', 'oak', 'tar')[(j + seed) % 5])
    for end, rim in enumerate((front, back)):
        inside = section(end, 0.841, 0.004, 0.)
        heart = section(end, 0.481, 0.006, 0.099 * sin(5 * seed))
        step = -1 if end else 1
        for outer, inner, key in ((rim, inside, 'tar'), (inside, heart, 'honey')):
            for i in range(9):
                k.panel([outer[i-1], outer[i], inner[i], inner[i-1]][::step], key)
        k.panel(heart[::step], 'cut')


def stack(k):
    for y in (-0.776, -0.162):
        k.box((-0.495, y, 0.039), (0.901, 0.086, 0.078), 'tar')
    for j, (x, z, r) in enumerate(((-0.785, 0.214, 0.137), (-0.501, 0.232, 0.153),
                                   (-0.209, 0.211, 0.134), (-0.662, 0.461, 0.129),
                                   (-0.365, 0.482, 0.129), (-0.529, 0.694, 0.137))):
        timber(k, (x, -0.905 + 0.042 * cos(j * 2.4), z), (0., 1.), 0.958, r, j)
    # Two flax lashings around the whole load, visible between the eaves
    # and the freshly sawn ends.
    for y in (-0.715, -0.668):
        strap = [(x, y, z) for x, z in ((-0.924, 0.125), (-0.913, 0.29), (-0.639, 0.787),
                                          (-0.535, 0.84), (-0.421, 0.793),
                                          (-0.081, 0.286), (-0.068, 0.139))]
        loft(k, strap, (0., 1., 0.), 0.025, 0.033, 'reed')


# Local coordinates along the chute and across it.
def bed(side, run, z):
    return 0.478 + 0.96 * side - 0.28 * run, -0.419 + 0.28 * side + 0.96 * run, z


def saw(k):
    for u in (-0.238, 0.312):
        for side in (-1, 1):
            k.beam(bed(side * 0.202, u, 0.), bed(side * 0.103, u, 0.415), 0.074, 0.064, 'oak')
        k.beam(bed(-0.239, u, 0.179), bed(0.239, u, 0.179), 0.059, 0.064, 'cut')
    for side in (-1, 1):
        for i in range(2):
            k.beam(bed(side * (0.079 + 0.029 * i), -0.351, 0.373 + 0.061 * i),
                   bed(side * (0.079 + 0.029 * i), 0.655, 0.373 + 0.061 * i),
                   0.089, 0.065, 'cut' if i else 'tar')
    timber(k, bed(0., -0.463, 0.507), (-0.28, 0.96), 1.169, 0.126, 7)
    # Bow saw at the crosscut. Birch outer hoop, tarred handle and a row
    # of steel teeth rather than a modern circular saw or machine housing.
    arch = [bed(0.405 * cos(i * pi / 10), 0., 0.658 + 0.609 * sin(i * pi / 10))
            for i in range(11)]
    loft(k, arch, (-0.28, 0.96, 0.), 0.073, 0.063, 'cut')
    for side in (-1, 1):
        k.beam(bed(side * 0.404, 0., 0.518), bed(side * 0.404, 0., 0.791), 0.078, 0.072, 'tar')
        k.beam(bed(side * 0.391, 0., 0.612), bed(side * 0.462, 0., 0.612), 0.049, 0.055, 'gold')
        for h in (0.626, 0.742):
            k.beam(bed(side * 0.402, -0.047, h), bed(side * 0.402, 0.047, h),
                   0.086, 0.037, 'gold', True)
    k.beam(bed(-0.407, 0., 0.609), bed(0.407, 0., 0.609), 0.023, 0.071, 'slate')
    for i in range(17):
        x = (i - 8) * 0.044
        teeth = [bed(x - 0.022, 0., 0.581), bed(x, 0., 0.535), bed(x + 0.022, 0., 0.581)]
        k.panel(teeth, 'sill')
        k.panel(teeth[::-1], 'sill')
    # A worn tool rail carries the weight of the parked frame.
    for sign in (-1, 1):
        k.beam(bed(sign * 0.318, 0., 0.), bed(sign * 0.318, 0., 0.584),
               0.053, 0.058, 'oak')
        k.beam(bed(sign * 0.318, 0., 0.55), bed(sign * 0.413, 0., 0.55),
               0.054, 0.046, 'cut')


def chips(k):
    rng = Random(107)
    for x, y, w, d in ((0.201, -0.801, 0.233, 0.15), (0.735, 0.048, 0.19, 0.137)):
        rim = [(x + w * cos(i * tau / 9), y + d * sin(i * tau / 9), 0.) for i in range(9)]
        mid = [(x + 0.61 * w * cos(i * tau / 9), y + 0.56 * d * sin(i * tau / 9),
                0.074 + 0.012 * cos(i * 3.)) for i in range(9)]
        for j in range(9):
            k.panel([rim[j-1], rim[j], mid[j], mid[j-1]], 'sand')
        k.panel(mid, 'reed')
        for j in range(32):
            a = rng.random() * tau
            t = rng.uniform(0.1, 1.06)
            u, v = x + w * t * cos(a), y + d * t * sin(a)
            z = 0.098 * min(1., (1.1 - t) * 1.76)
            rx, ry = rng.uniform(-0.046, 0.046), rng.uniform(-0.04, 0.04)
            k.panel([(u - rx, v - ry, z), (u + ry, v - rx, z + 0.005),
                     (u + rx, v + ry, z + 0.019)], 'honey' if j % 3 else 'linen')


def build(k):
    start = len(k.verts)
    frame(k)
    sail(k)
    stack(k)
    saw(k)
    chips(k)
    pts = k.verts[start:]
    x, y, _ = zip(*pts)
    dx, dy = (min(x) + max(x)) * 0.5, (min(y) + max(y)) * 0.5
    k.verts[start:] = [(u - dx, v - dy, max(0., h)) for u, v, h in pts]

"""Gower: the whiskers, cheek, lips and chin are modelled on one skin.
The game lattice samples the same high-resolution anatomical surfaces.
Millimetres; Z up, -Y forward. No eye cards, strands or alpha layers.
"""

import numpy as np
from numpy import exp, cos, sin, pi, sqrt, maximum, minimum
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter


def sat(x):
    return np.clip(x, 0, 1)


def s(x):
    x = sat(x)
    return x * x * (3 - 2 * x)


def g(t, r):
    return exp(-np.square(t / r))


def unit(x):
    return x / maximum(1e-7, np.linalg.norm(x, axis=-1, keepdims=True))


def dense(q, k):
    return np.interp(np.arange((len(q) - 1) * k + 1) / k, np.arange(len(q)), q)


def eyes(x, z):
    u = abs(x)
    offset = 0.78 * sin(0.04 * x)
    t = (u - 34.0) / 16.6
    lobe = sat(1.0 - t * t) ** 0.715
    lid = 1578.4 + 0.56 * t + offset
    high = lid + lobe * (4.93 - 0.66 * t)
    low = lid - lobe * (4.53 + 0.41 * t)
    brow = 1597.8 + 4.82 * g(u - 43, 13) - 0.017 * maximum(u - 44, 0) ** 2 + 1.15 * sin(0.038 * x)
    return t, lobe, high, low, brow


def whiskers(x, z):
    u = abs(x)
    # Emphasise the jaw corners; leave a swept arc of cheek skin
    # between the moustache and the outer sideburn.
    lip = 1507.0 + 2.4 * g(u - 25, 9) + 1.22 * sin(x * 0.053)
    ridge = 1524.0 - 0.0057 * u * u + 1.8 * g(u - 10, 6) + 0.84 * sin(0.09 * x)
    lower = lip + 4.75 - 0.028 * maximum(u - 24, 0) ** 2
    must = s((ridge - z + 3.3) / 6.4) * s((z - lower + 1.8) / 4.6) * s((48 - u) / 11)
    growth = (
        1488 + 4 * g(u, 12) - 6 * g(u - 18, 7) + 28 * s((u - 18) / 23) + 42 * s((u - 48) / 31) + 42 * s((u - 72) / 15)
    )
    jaw = s((growth - z + 6.8) / 12.8)
    join = s((u - 25) / 8) * s((ridge + 7 - z) / 10) * s((z - 1484) / 11)
    return lip, must, maximum(jaw, join)


# Profile crosses the barb of the chin, mandible, zygoma and temples.
# Columns: Z, half width, anterior and posterior extent, in mm.
profile = np.array(
    [
        [1437, 2, -85, -80],
        [1441, 23, -104, -57],
        [1447, 36, -115, -43],
        [1459, 54, -119, -23],
        [1472, 68, -117, -3],
        [1481, 75, -110, 15],
        [1492, 79, -110, 39],
        [1507, 81, -111, 61],
        [1523, 83, -110, 81],
        [1540, 84, -104, 93],
        [1558, 86, -101, 100],
        [1575, 86, -98, 103],
        [1590, 85, -100, 104],
        [1604, 86, -102, 104],
        [1623, 85, -100, 101],
        [1644, 81, -93, 96],
        [1670, 62, -75, 74],
        [1689, 12, -15, 18],
    ]
)
contour = PchipInterpolator(profile[:, 0], profile[:, 1:])


def skin(a, z):
    r, front, back = contour(z).transpose(2, 0, 1)
    x = r * sin(a)
    x += 0.76 * sin(z * 0.032) * g(a, 0.6)
    y = 0.5 * (back + front) - 0.5 * (back - front) * cos(a)
    front_weight = s(cos(a) * 2.3)
    u = abs(x)
    lip, must, jaw = whiskers(x, z)
    t, lobe, high, low, brow = eyes(x, z)
    # Strong forehead, bridge, paired brow pads and separate glabella.
    h = 6 * g(u - 40, 24) * g(z - 1587, 49) + 7 * g(z - brow, 8) * g(u - 37, 24)
    h += 3 * g(u, 9) * g(z - 1592, 13) - 2 * g(u - 7, 2.8) * g(z - 1599, 9)
    h -= 8.5 * g(u - 34, 18) * g(z - 1578, 12)
    # Palpebral rolls and the orb; separate lower lid from cheek planes.
    h += 5.7 * g(t, 0.77) * g(z - 1578, 7)
    h += lobe * (2.82 * g(z - high, 2.1) - 1.83 * g(z - high - 3.25, 1.48) + 1.94 * g(z - low + 0.6, 2))
    h -= 2.14 * g(z - 1568 - 0.004 * (u - 34) ** 2, 2.7) * g(u - 36, 15)
    h += 7 * g(z - 1558, 15) * g(u - 47, 20) - 3.5 * g(z - 1533, 13) * g(u - 61, 12)
    # Bridge, bulb, wings, columella, nostril cuts and sidewall creases.
    h += g(x - 0.4, 10.3 + 1.8 * g(z - 1546, 7)) * (
        15.4 * g(z - 1565, 27) + 19 * g(z - 1543, 14.5) + 4.4 * g(z - 1538, 8)
    )
    h += 16 * g(u - 14, 6.45) * g(z - 1540, 7.2) + 6 * g(u, 4.2) * g(z - 1532, 5)
    h -= 6 * g(u - 11, 4.1) * g(z - 1535 - 0.13 * (u - 10), 2.25)
    h -= 2.5 * g(u - 20, 2.2) * g(z - 1541, 6.3)
    # Smile lines, perioral pad, softly upturned corners and lower vermilion.
    line = 21.0 + 0.68 * (1535 - z) - 0.005 * (1535 - z) ** 2
    h += 3.5 * g(u - 23, 19) * g(z - 1527, 17) - 3.5 * g(u - line, 2.66) * g(z - 1522, 17)
    h += 1.8 * g(u - 5, 2.35) * g(z - 1527, 8)
    h += g(u, 26) * (4.1 * g(z - lip - 4, 3.27) + 6.3 * g(z - lip + 5, 4.35) - 3.4 * g(z - lip, 1.57))
    h -= 4.1 * g(u - 29, 3.4) * g(z - lip, 5.7) + 2.2 * g(z - 1495, 3) * g(u, 16)
    # Bristle mass follows the chin instead of building a second shell.
    h += must * (5.0 + 1.8 * g(u - 15, 11)) + jaw * (3.0 + 2.6 * g(u - 24, 14))
    h -= 2.35 * g(u, 5) * g(z - 1465, 14)
    theta = x * 0.52 + 0.081 * z + 0.0027 * x * (z - 1490) + 0.57 * sin(x * 0.15 + z * 0.059)
    h += jaw * (0.88 * sin(theta) + 0.47 * sin(2.2 * theta) + 0.16 * sin(theta * 7.2))
    h += must * (0.34 * sin(z * 1.37 + 0.031 * u * u) + 0.16 * sin(z * 4.13 + 0.074 * u * u))
    y -= front_weight * h
    z = z + 5 * s((1490 - z) / 52)
    y += 7.5 * s((1497 - z) / 40)
    x *= 1 - 0.035 * g(z - 1478, 18)
    return np.stack((x, y, z), -1)


def build(add, hi):
    def emit(i, m, P, k, reverse=False, wrap=False):
        # Differentiate the dense sculpt before sampling, including at the temple seam.
        t = np.gradient(P, axis=0)
        x = np.roll(P, -1, 1) - np.roll(P, 1, 1) if wrap else np.gradient(P, axis=1)
        n = unit(np.cross(x, t))
        P = P[::k, ::k]
        n = n[::k, ::k]
        h, w, _ = P.shape
        j = np.arange(h * w).reshape(h, w)[:-1]
        q = np.roll(j, -1, 1)
        f = np.stack((j, q, q + w, j, q + w, j + w), -1)
        if not wrap:
            f = f[:, :-1]
        f = f.reshape(-1, 3)
        if reverse:
            f = f[:, ::-1]
            n = -n
        add(i, m, P.reshape(-1, 3), f, n.reshape(-1, 3))

    # Nonuniform loops: most are invested in the mouth, eyes and glabella.
    z = [
        1437,
        1441,
        1447,
        1455,
        1464,
        1474,
        1484,
        1492,
        1497,
        1501,
        1504,
        1507,
        1510,
        1514,
        1519,
        1524,
        1529,
        1533,
        1536,
        1540,
        1544,
        1549,
        1556,
        1563,
        1568,
        1571,
        1574,
        1577,
        1580,
        1583,
        1586,
        1589,
        1593,
        1598,
        1604,
        1611,
        1620,
        1630,
        1641,
        1653,
        1670,
        1689,
    ]
    A = np.r_[np.linspace(0, 0.78, 17), np.linspace(0.90, 1.5, 6), np.linspace(1.68, pi, 10)]
    A = np.r_[-A[:0:-1], A]
    a, z = np.meshgrid(dense(A, 8)[:-1], dense(z, 8))
    emit(0, "face", skin(a, z), 1 if hi else 8, wrap=True)
    # Neck and mastoid transition.
    Z = np.array(
        [
            [1345, 89, 87, 0],
            [1391, 74, 74, 0],
            [1432, 70, 70, 2],
            [1468, 69, 72, 5],
            [1504, 69, 76, 8],
            [1538, 62, 72, 6],
        ]
    )
    a, z = np.meshgrid(np.linspace(-pi, pi, 113)[:-1], dense(Z[:, 0], 8))
    rx, ry, cy = PchipInterpolator(Z[:, 0], Z[:, 1:])(z).transpose(2, 0, 1)
    sinew = 3.4 * g(abs(a) - 0.26 - 0.006 * (z - 1390), 0.16) + 3 * g(a, 0.34) * g(z - 1444, 14)
    emit(9, "skin", np.stack([(rx + sinew) * sin(a), cy - (ry + sinew) * cos(a), z], -1), 1 if hi else 8, wrap=True)
    # Short swept hair: one broad continuous crop, ridges flow behind
    # the ear and nape, thinning into the jaw rather than hanging in rods.
    a, T = np.meshgrid(np.linspace(-pi, pi, 321), np.linspace(0, 1, 111))
    u = abs(a)
    flow = a + 0.16 * (1 - T) * sin(a) + 0.038 * sin(6 * a - 5 * T) + 0.061 * T
    ridge = 1.7 * sin(17 * flow) + 1.14 * sin(31 * flow + 0.81) + 0.55 * sin(56 * flow)
    fringe = 1625 + 3.1 * sin(7 * a + 0.3) - 8 * g(u - 0.57, 0.18) - 7 * g(u - 0.12, 0.31)
    fringe -= 82 * s((u - 0.76) / 0.61) + 66 * s((u - 1.39) / 0.82) - 37 * g(u - 1.53, 0.21)
    fringe += s((u - 1.0) / 0.48) * (3.1 * sin(11 * a) + 3.4 * sin(23 * a + 0.5))
    z = fringe + T * (1697 - fringe)
    h = s((u - 1.5) / 0.76)
    r = contour(minimum(z, 1686))[..., 0] + 7 + ridge - 10 * g(T, 0.09) + h * 4
    taper = s((z - 1633) / 26)
    dome = sqrt(maximum(0.00011, 1 - ((z - 1620) / 77) ** 2))
    hem = s((u - 1.44) / 0.47) * s((0.225 - T) / 0.225)
    y = -cos(a) * (106 + ridge + g(u, 1) * 3 - 10 * g(T, 0.08) - 30 * s((z - 1640) / 43)) + 4 * h
    x = ((1 - taper) * r + taper * (94 + ridge) * dome) * sin(a) * (1 - 0.32 * hem)
    y = ((1 - taper) * y - taper * cos(a) * (113 + ridge) * dome) * (1 - 0.41 * hem)
    emit(16, "crop", np.stack((x, y, z), -1), 1 if hi else 10)
    # Shaped ear cup, helix, scapha and tragus. Parametric discs sit at
    # a slight rearward angle. Both sides share the same pigmented island.
    for side in [-1, 1]:
        a, r = np.meshgrid(
            np.linspace(-pi, pi, 209)[:-1], dense([0.025, 0.25, 0.41, 0.55, 0.69, 0.83, 0.95, 1.0, 1.14], 10)
        )
        z = 1553 + 28 * r * cos(a) + 2.2 * sin(a)
        y = -10 + 15 * r * sin(a) + 0.12 * (z - 1553)
        outer = 91 + 6 * sin(a) * r + 3.4 * cos(a) * r
        x = outer + 5.4 * g(r - 0.86, 0.14) + 3 * g(r - 0.46, 0.092) - 2.2 * g(r, 0.31) - 12 * s((r - 0.92) / 0.21)
        emit(
            3 if side < 0 else 7, "helix", np.stack((side * x, y, z), -1), 1 if hi else 10, reverse=side < 0, wrap=True
        )


def paint(p, m, UV, atlas, orm):
    # Dedicated portrait below shared workwear tiles. All coordinates derive
    # from the same landmarks as the sculpt, independent of triangle count.
    W = 1120
    H = 710
    y0 = 1326
    rng = np.random.default_rng(1824)

    def noise(n, k):
        w = gaussian_filter(n, k)
        return w / max(w.std(), 0.00001)

    Y, X = np.mgrid[0:H, 0:W]
    x = (X + 0.5) * 192 / W - 96
    z = 1700 - (Y + 0.5) * 276 / H
    u = abs(x)
    seed = rng.normal(size=x.shape)
    pores = noise(seed, 1.25)
    fine = noise(seed, (4, 0.59))
    b = np.broadcast_to([194.0, 128.0, 96.0], x.shape + (3,)).copy()

    def ink(c, w):
        b[:] += (c - b) * sat(w)[..., None]

    ink([231, 164, 122], 0.48 * g(x, 66) * g(z - 1586, 56))
    ink([232, 170, 132], 0.34 * g(x, 30) * g(z - 1609, 18))
    ink([127, 68, 46], 0.48 * g(u - 36, 25) * g(z - 1582, 14))
    ink([156, 65, 43], 0.33 * g(u - 49, 23) * g(z - 1555, 13) + 0.39 * g(u, 21) * g(z - 1541, 10))
    ink([111, 57, 42], 0.5 * g(u - 73, 10) * g(z - 1541, 22))
    ink([235, 178, 143], 0.45 * g(u - 46, 20) * g(z - 1562, 6) + 0.68 * g(x, 6) * g(z - 1552, 18))
    ink([133, 57, 32], 0.28 * g(u - 13, 4) * g(z - 1552, 13))
    ink([85, 41, 33], 0.56 * g(u - 20, 1.92) * g(z - 1540, 6.2))
    ink([53, 25, 16], 0.92 * g(u - 11, 5) * g(z - 1535 - 0.13 * (u - 10), 2.02))
    ink([82, 39, 26], 0.41 * g(x, 13) * g(z - 1531.8, 2.36))
    line = 21.0 + 0.68 * (1535 - z) - 0.005 * (1535 - z) ** 2
    ink([106, 48, 30], 0.46 * g(u - line, 1.59) * g(z - 1522, 15))
    ink([223, 161, 123], 0.48 * g(u - line - 3.3, 2.44) * g(z - 1524, 16))
    lip, must, jaw = whiskers(x, z)
    ink([126, 48, 40], 0.71 * g(z - lip - 2, 4.72) * g(x, 26))
    ink([191, 95, 77], 0.82 * g(z - lip + 4.9, 3.26) * g(x, 26))
    ink([233, 153, 124], 0.58 * g(z - lip + 4.2, 1.59) * g(x, 17))
    ink([64, 28, 20], 0.94 * g(z - lip, 1.18) * s((32 - u) / 6) + 0.66 * g(u - 28, 2.76) * g(z - lip, 3.38))
    ink([111, 46, 35], 0.51 * g(u, 20) * g(z - 1495, 3.6))
    # Patina in the beard: alternating fine interrupted light hairs and
    # broad dark clumps following a single curved direction field.
    xx = x * (1 + 0.0012 * (z - 1470)) + 0.0017 * x * (z - 1490) + 1.18 * sin(0.18 * x + 0.073 * z) + 0.16 * pores
    stripes = sin(0.33 * xx + 0.77 * sin(0.096 * z)) + sin(xx * 0.84 + 0.52 * sin(z * 0.17))
    filaments = 0.61 * sin(xx * 4.5) + 0.69 * sin(xx * 2.4 + 0.59) + 0.57 * sin(xx * 8.5) + 0.94 * fine
    ash = g(x, 25) * g(z - 1465, 25) + 0.37 * g(u - 52, 13) * g(z - 1490, 26)
    hair = [73, 46, 32] + (8 * stripes + 9 * filaments + 4 * pores + 7 * noise(seed, 8))[..., None]
    hair = hair + (ash[..., None] * [57, 59, 51]) + 8 * g(u - 20, 15)[..., None]
    ink(hair, s((jaw - 0.04 + 0.051 * fine) * 1.45))
    yy = z + 0.011 * x * x + 1.38 * sin(x * 0.22 + z * 0.16) + 0.21 * pores
    grain = 9 * sin(yy * 2.9) + 8 * sin(yy * 0.9) + 9 * noise(seed, (0.62, 4)) + 5 * pores
    ink([74, 45, 32] + (grain + 19 * g(u - 17, 11) * g(z - 1521, 7))[..., None], s(must + 0.035 * pores))
    # Aged sun spots, crow's feet and uneven growth of the brow.
    t, q, high, low, brow = eyes(x, z)
    ink([99, 46, 29], 0.36 * g(z - 1568 - 0.004 * (u - 34) ** 2, 1.47) * g(u - 36, 15))
    ink(
        [102, 52, 34],
        0.41 * g(z - 1578 - 0.23 * (u - 52), 0.86) * g(u - 54, 6)
        + 0.28 * g(z - 1577 + 0.28 * (u - 51), 0.8) * g(u - 56, 7),
    )
    ink([123, 67, 43], 0.38 * g(u - 7, 1.66) * g(z - 1599, 8))
    ink([112, 51, 29], 0.24 * sat(pores - 1.32) * g(u - 46, 26) * g(z - 1558, 24))
    b *= 1 + (seed * 0.022 + pores * 0.018 + noise(seed, 9) * 0.023)[..., None]
    ink(
        [57, 31, 22] + (7 * fine + 6 * pores)[..., None],
        0.97 * g(z - brow + 0.27 * pores, 5.31 - 0.075 * maximum(u - 22, 0)) * s((u - 10) / 7) * s((64 - u) / 12),
    )
    # Hooded upper lids, warm lower meniscus, ochre-brown iris and one
    # coherent pair of highlights. Keep pupils visible from RTS distance.
    lens = s((high - z + 0.34) / 0.79) * s((z - low + 0.34) / 0.79) * s(q * 9)
    ink([95, 42, 31], 0.62 * g(z - high - 3.38, 1.05) * q)
    ink([227, 163, 123], 0.79 * g(z - high - 1.37, 0.98) * q + 0.56 * g(z - low + 2.15, 1.13) * q)
    ink([95, 44, 31], 0.68 * g(z - low, 1.10) * q)
    ink([211, 186, 154], lens)
    ink([115, 72, 48], lens * (0.46 * g(z - high, 2.7) + 0.64 * g(abs(t) - 1, 0.3)))
    dx = x - np.sign(x) * 33.35 + 0.36
    dy = z - 1578.8 - 0.78 * sin(x * 0.04)
    rad = np.hypot(dx, dy)
    ink([36, 23, 16], lens * s((7.5 - rad) / 0.88))
    ink(
        [133, 95, 50] + (8 * sin(np.arctan2(dx, dy) * 27))[..., None],
        lens * s((6.18 - rad) / 0.92) * sat(0.64 - dy * 0.12),
    )
    ink([22, 14, 13], lens * s((4.2 - rad) / 0.87))
    ink([245, 228, 198], lens * sat((1.85 - np.hypot(dx + 2.18, dy - 1.96)) / 0.82))
    ink([48, 23, 17], 0.92 * g(z - high, 0.97) * sat(q * 5))
    atlas[y0 : y0 + H, :W] = np.clip(b, 0, 255)
    orm[y0 : y0 + H, :W, 1] = np.clip(184 - 75 * lens + 24 * jaw - 12 * g(x, 20) * g(z - 1543, 14), 80, 240)
    sel = m == "face"
    UV[sel] = np.stack(((p[sel, 0] * 1000 + 96) * W / 192, y0 + (1700 - p[sel, 2] * 1000) * H / 276), -1) / 2048
    # The nape and under-hat hair use a wrapped island; the duplicate
    # seam at ±pi keeps interpolation local even at low density.
    sel = m == "crop"
    x, y, z = p[sel].T
    a = np.arctan2(x, -y)
    UV[sel] = np.stack((1136 + 441 * (a / pi + 1), y0 + 12 + (1.697 - z) * 1430), -1) / 2048
    Y, X = np.mgrid[:H, :910]
    seed = rng.normal(size=X.shape)
    w = X + 6 * sin(0.041 * X + 0.013 * Y) + 0.041 * Y + 4 * sin(0.016 * X - 0.022 * Y)
    clumps = 10 * sin(0.092 * w) + 6 * cos(0.19 * w) + 7 * noise(seed, 7)
    strands = 8 * sin(0.87 * w) + 5 * sin(w * 2.65) + 8 * noise(seed, (7, 0.55))
    atlas[y0 : y0 + H, 1128:2038] = np.clip([63, 39, 29] + (clumps + strands)[..., None], 0, 255)
    sel = m == "helix"
    x, y, z = p[sel].T * 1000
    UV[sel] = np.stack((1848 + (y + 10) * 4, 1885 + (1553 - z) * 4), -1) / 2048
    Y, X = np.mgrid[1736:2039, 1750:1950]
    r = np.hypot((X - 1848) / 62, (Y - 1885) / 115)
    atlas[1736:2039, 1750:1950] = np.clip(
        [188, 113, 86] + (24 * g(r - 0.84, 0.13) - 53 * g(r, 0.43))[..., None], 0, 255
    )

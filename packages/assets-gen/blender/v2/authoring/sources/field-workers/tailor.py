"""Orchard | high-density cloth, leather, head and straw; derived field mesh."""

from surfaces import Sculpt, unit, ease, gauss
import numpy as np
import portrait
import lower
from numpy import sin, cos, pi

atelier = Sculpt()
patch = atelier.patch


def rings(i, m, rows, w=14, bend=None):
    a = np.arange(w) * 2 * pi / w
    P = []
    for j, row in enumerate(rows):
        z, rx, ry, *center = row
        x, y = (center + [0, 0])[:2]
        c = np.stack((x + rx * sin(a), y - ry * cos(a), np.full(w, z)), axis=-1)
        P.append(c if not bend else bend(c, a, j))
    patch(i, m, P, True)


def cable(i, m, ctrl, w=6, ell=1):
    # flowing tubular strips; each control is (x,y,z,radius)
    p = np.asarray(ctrl, float)
    t = unit(np.gradient(p[:, :3], axis=0))
    ref = np.eye(3)[np.argmin(abs(t[0]))]
    a = np.arange(w) * 2 * pi / w
    out = []
    for k, v in enumerate(t):
        X = unit(np.cross(v, ref))
        Y = np.cross(v, X)
        ref = -Y
        out.append(p[k, :3] + p[k, 3] * (cos(a[:, None]) * X + ell * sin(a[:, None]) * Y))
    patch(i, m, out, True)


def band(i, m, rows, w=10):
    # Curved front apron spanning +/- alpha. Rows=(z,rx,ry,alpha,yc)
    a = np.linspace(-1, 1, w)
    patch(
        i,
        m,
        [
            np.stack(
                [
                    sin(a * t) * x,
                    y - cos(a * t) * r - 3 * cos(11 * a + 0.004 * z) - 7 * sin(7 * a + 0.009 * z) * gauss(z - 854, 210),
                    z + np.sin(a * 4 + j * 0.31) * 4 + 10 * sin(a * 2 + 0.6) * gauss(z - 681, 159),
                ],
                -1,
            )
            for j, (z, x, r, t, y) in enumerate(rows)
        ],
    )


# Body and hands share only wrist contacts with the other worker.
from pathlib import Path

swift = np.load(Path(__file__).with_name("linen.npz"))
for i, m in [(364, "skin"), (370, "skin"), (371, "ash"), (372, "iron"), (373, "iron")]:
    sel = swift["obj"] == i
    f = swift["f"]
    lut = np.cumsum(sel) - 1
    a = 1000.0 * swift["p"][sel]
    idx = lut[f[sel[f[:, 0]]]]
    if i in (364, 370):
        side = 1 if i == 364 else -1
        x, y, z = a.T
        w = ease((z - 863) / 152)
        mid = side * (233 - 30 * w)
        x[:] = mid + (x - mid) * (1.105 + 0.14 * w) + side * (22 * w + 7 * ease((z - 850) / 42) * (1 - w))
        y[:] = (y - 15) * (1.075 + 0.20 * w) + 15
    for high in [True, False]:
        atelier.piece(high, i, m, a, idx, swift["n"][sel])
for high in [True, False]:
    portrait.build(lambda *a, **kw: atelier.piece(high, *a, **kw), high)
smooth = ease


# Hand-rolled brim: less droop at front, small wind turn behind left ear.
def straw(c, a, j):
    x, y, z = c.T
    f = ease((np.hypot(x, y) - 108) / 92)
    z += 0.083 * (5 - y) + 0.024 * x + f * (7 * sin(3 * a + 0.45) - 19) + ease((z - 1660) / 68) * 23
    x *= 1.012
    y *= 1.023
    z += 10.0 + 0.031 * (-y)
    return c


rings(
    24,
    "straw",
    [
        (1619, 100, 117),
        (1615, 126, 143),
        (1613, 159, 176),
        (1610, 199, 208),
        (1613, 207, 214),
        (1618, 207, 214),
        (1621, 201, 209),
        (1624, 149, 165),
        (1627, 107, 118),
        (1640, 104, 116),
        (1668, 101, 111),
        (1711, 91, 99),
        (1720, 85, 92),
        (1724, 69, 72),
        (1726, 28, 31),
        (1726, 1, 1),
    ],
    48,
    straw,
)
rings(
    24,
    "indigo",
    [(1626, 112, 124), (1634, 114, 128), (1650, 112, 125), (1660, 111, 124), (1665, 111, 123), (1666, 102, 114)],
    32,
    straw,
)
rings(24, "braid", [(1610, 204, 212), (1611, 209, 216), (1616, 209, 216), (1619, 206, 214)], 48, straw)
rings(24, "gold", [(1631, 116, 130), (1635, 116, 130)], 32, straw)


# Gathered overshirt, wrapped vest and scarf.
def crease(c, a, j):
    x, y, z = c.T
    scale = 1 + 0.016 * sin(9 * a + z * 0.013) + 0.021 * cos(6 * a - z * 0.012)
    x *= scale * (1 + 0.067 * ease((z - 1060) / 260))
    y *= scale
    z += 4 * sin(5 * a + z * 0.019)
    y -= 6 * gauss(z - 1280, 103) * gauss(a, 0.55)
    return c


rings(
    80,
    "linen",
    [
        (794, 202, 146),
        (800, 203, 148),
        (830, 201, 147),
        (894, 188, 139),
        (963, 166, 130),
        (1042, 146, 104),
        (1193, 158, 108),
        (1305, 182, 118),
        (1361, 183, 103),
        (1396, 145, 91),
        (1388, 64, 64),
    ],
    24,
    crease,
)
rings(
    61,
    "olive",
    [
        (943, 182, 141),
        (947, 182, 141),
        (1000, 166, 133),
        (1071, 159, 124),
        (1097, 164, 124),
        (1112, 166, 125),
        (1180, 168, 127),
        (1262, 183, 134),
        (1317, 190, 128),
        (1367, 188, 113),
        (1388, 171, 110),
        (1390, 104, 78),
        (1393, 72, 57),
    ],
    24,
    crease,
)
for s in [-1, 1]:
    k = 163 if s < 0 else 170

    def sleeve(c, a, j):
        x, y, z = c.T
        fold = 1 + sin(7 * a + s * z * 0.024) * 0.047 + sin(4 * a - s * z * 0.029) * 0.046
        x[:] = (x - c[:, 0].mean()) * fold + c[:, 0].mean()
        y[:] = (y - 19) * fold + 19
        x += s * (19 + 7 * gauss(z - 1330, 100))
        z += 7 * sin(3 * a + z * 0.011) + s * 0.21 * (x - s * 196) + 7 * sin(2 * a - s * 0.021 * z)
        return c

    rings(
        k,
        "linen",
        [
            (1042, 38, 39, 203 * s, 18),
            (1068, 51, 54, 201 * s, 23),
            (1116, 56, 61, 191 * s, 23),
            (1142, 63, 68, 190 * s, 21),
            (1153, 69, 72, 189 * s, 21),
            (1167, 59, 64, 187 * s, 23),
            (1192, 69, 71, 187 * s, 21),
            (1208, 66, 67, 186 * s, 19),
            (1216, 58, 66, 184 * s, 18),
            (1243, 71, 75, 180 * s, 18),
            (1286, 72, 83, 175 * s, 18),
            (1330, 74, 89, 165 * s, 16),
            (1364, 62, 80, 162 * s, 13),
            (1382, 54, 59, 158 * s, 8),
            (1393, 37, 39, 141 * s, 4),
            (1395, 2, 2, 132 * s, 4),
        ],
        17,
        sleeve,
    )
    rings(
        k,
        "cuff",
        [
            (1046, 39, 42, 203 * s, 18),
            (1041, 50, 54, 203 * s, 20),
            (1051, 57, 60, 203 * s, 20),
            (1075, 60, 63, 201 * s, 20),
            (1079, 54, 58, 200 * s, 20),
            (1086, 64, 65, 199 * s, 21),
            (1102, 64, 67, 195 * s, 21),
            (1117, 58, 62, 190 * s, 22),
            (1114, 45, 49, 190 * s, 22),
        ],
        17,
        sleeve,
    )
    # apron braces
    cable(
        80,
        "leather",
        [
            (s * 89, -139, 1232, 14),
            (s * 95, -133, 1248, 17),
            (s * 111, -121, 1308, 17),
            (s * 124, -94, 1371, 17),
            (s * 114, -54, 1395, 14),
            (s * 116, -10, 1400, 14),
            (s * 115, 59, 1394, 14),
            (s * 114, 98, 1367, 14),
            (s * 96, 118, 1260, 15),
            (s * 53, 120, 1110, 14),
            (s * 49, 106, 1061, 12),
        ],
        7,
    )
    rings(94, "brass", [(1238, 3, 4, s * 97, -148), (1246, 8, 8, s * 97, -148), (1253, 4, 4, s * 97, -148)], 7)
band(
    80,
    "apron",
    [
        (1056, 185, 160, 1.09, -19),
        (1089, 182, 146, 1.08, -14),
        (1117, 177, 143, 1.06, -12),
        (1144, 182, 142, 0.97, -11),
        (1179, 186, 142, 0.80, -10),
        (1198, 187, 149, 0.72, -7),
        (1231, 184, 149, 0.661, -7),
        (1255, 186, 146, 0.66, -11),
        (1264, 186, 146, 0.66, -10),
    ],
    17,
)
# Piped apron edge, stitch rail and reinforced patch corners
for side in (-1, 1):
    cable(
        80,
        "welt",
        [
            (side * 159, -87, 1064, 4),
            (side * 154, -92, 1110, 5),
            (side * 132, -116, 1181, 4),
            (side * 114, -131, 1232, 5),
            (side * 113, -131, 1263, 5),
        ],
        6,
    )
cable(
    80, "welt", [(179 * sin(a), -12 - 147 * cos(a), 1263 + 2 * sin(5 * a), 4) for a in np.linspace(-0.67, 0.67, 18)], 5
)


# Knotted kerchief with a central dipped fold, alternate warp and seam.
def cowl(c, a, j):
    t = np.minimum(a, 2 * pi - a)
    c[:, 2] -= (83 + 6 * sin(a * 6 + j)) * gauss(t, 0.81) + 9 * sin(a + 0.3)
    c[:, 1] -= gauss(t, 0.86) * [42, 40, 35, 32, 35, 32, 33, 41, 42, 43, 34, 19][j]
    c[:, 2] += gauss(t, 1.14) * [0, 1, 1, 1, 4, 5, 7, 8, 9, 14, 21, 34][j]
    return c


rings(
    82,
    "indigo",
    [
        (1381, 79, 101),
        (1388, 130, 129),
        (1395, 142, 133),
        (1401, 138, 131),
        (1410, 130, 126),
        (1413, 140, 131),
        (1427, 133, 124),
        (1434, 114, 116),
        (1439, 117, 113),
        (1450, 105, 105),
        (1452, 83, 90),
        (1447, 62, 66),
    ],
    26,
    cowl,
)
rings(
    80,
    "indigo",
    [
        (1306, 12, 17, 0, -161),
        (1314, 22, 26, 1, -164),
        (1330, 26, 25, 3, -160),
        (1344, 23, 26, 0, -159),
        (1352, 14, 20, 0, -158),
    ],
    12,
)
for s in [-1, 1]:

    def tie(c, a, j):
        u, v, z = c.T
        v += 6 * cos(2 * a + 0.9 * j) + 0.18 * s * (u - u.mean())
        z += s * (u - u.mean()) * 0.38
        return c

    rings(
        80,
        "indigo",
        [
            (1185 + 16 * s, 4, 4, 36 * s, -175),
            (1207 + 16 * s, 21, 12, 34 * s, -176),
            (1222 + 16 * s, 29, 13, 32 * s, -175),
            (1269, 24, 12, 26 * s, -176),
            (1295, 17, 11, 18 * s, -169),
            (1321, 13, 10, 13 * s, -166),
        ],
        12,
        tie,
    )
lower.make(band, rings, cable, crease)
atelier.save()

"""Role-specific profiles and attachment points, not uniform-kit recolours."""

import numpy as np
from workbench import (
    ASH,
    BLUE,
    BRONZE,
    GOLD,
    HIDE,
    IRON,
    JADE,
    LACQUER,
    OBSIDIAN,
    ROPE,
    SILVER,
    SOOT,
    TEAM,
    V,
    X,
    Y,
    Z,
    frame,
    unit,
)


def haft(b, o, d, start, end, r, mat=ASH):
    b.rod(o + start * d, o + end * d, r, mat, steps=12)
    for a in [start, -43, 36, end - 9]:
        b.rod(o + a * d, o + (a + 8) * d, r + 2, BRONZE, 2)
    b.rod(o - 36 * d, o + 36 * d, r + 1, HIDE, 2)
    for a in range(-35, 36, 10):
        b.rod(o + a * d, o + (a + 4) * d, r + 1.7, ROPE, 0, 8)


def point(b, o, d, t):
    x, _y, z = frame(d, X)
    b.lathe(o, d, [(-27, 11), (0, 12), (5, 9), (12, 9)], BRONZE, 2, 12)
    if not t:
        b.plate(
            o,
            x,
            z,
            [(-42, -9), (-18, 0), (0, -4), (18, 0), (42, -9), (29, 12), (6, 16), (-6, 16), (-29, 12)],
            10,
            GOLD,
            3,
        )
    b.plate(o, x, z, [(0, 97), (-18, 34), (-5, 4), (5, 4), (18, 34)], 9, IRON, 3, SILVER, 0.28)
    b.rod(o + 9 * z, o + 84 * z, (6, 1.6), SILVER, 2, 6)


def axe(b, o, d, f, backup=False):
    d = unit(d)
    x, y, z = frame(d, f)
    o = o - z * 4
    if backup:
        b.rod(o - 68 * z, o + 153 * z, 10, ASH, 3)
    else:
        haft(b, o, z, -64, 153, 11)
    h = o + 120 * z
    # Offset the mass above the eye and drop the beard below it.
    b.plate(
        h,
        x,
        z,
        [
            (-34, -14),
            (-33, 19),
            (12, 21),
            (89, 54),
            (102, 24),
            (109, -16),
            (100, -62),
            (83, -37),
            (48, -15),
            (30, -10),
            (18, -14),
        ],
        24,
        IRON,
        3,
        SILVER,
        0.15,
    )
    b.plate(
        h,
        x,
        z,
        [(87, 52), (92, 52), (106, 20), (112, -17), (102, -64), (93, -46), (100, -11), (95, 22)],
        18,
        SILVER,
        3,
    )
    b.block(h, x, z, 29, 46, 32, BRONZE, 2, GOLD)
    b.rod(h - 19 * y, h + 19 * y, 5, GOLD, 1)
    for i in [-1, 1]:
        b.plate(h + y * 12.1 * i, x, z, [(31, 5), (62, 14), (75, 6), (60, -3)], 2, GOLD, 1)
    b.rod(h - 34 * z, h - 24 * z, 13, BLUE, 2)


def bill(b):
    p = b.pat
    i = p.index
    x, y, z = p.p.T
    b.drop |= (x < -100) & (y >= 895) & (z > 135) & ~((i >= 16597) & (i < 16869))
    b.pin("bill", 255, slice(25469, 26150))
    o = V(-180, 1004, 192)
    u = unit(X + 0.32 * Z)
    q = unit(np.cross(u, Y))
    b.plate(
        o,
        u,
        Y,
        [
            (-11, -42),
            (-22, 9),
            (-30, 63),
            (-28, 116),
            (-19, 157),
            (-1, 191),
            (3, 134),
            (17, 105),
            (51, 77),
            (71, 51),
            (80, 24),
            (80, -8),
            (63, 15),
            (44, 30),
            (19, 39),
            (11, 21),
            (11, -42),
        ],
        19,
        IRON,
        3,
        SILVER,
        0.17,
    )
    b.plate(
        o,
        u,
        Y,
        [(-13, 6), (-34, 59), (-31, 119), (-15, 173), (-1, 191), (-17, 134), (-24, 101), (-23, 63)],
        16,
        SILVER,
    )
    b.lathe(o, Y, [(-62, 13), (-57, 16), (-44, 14), (20, 15), (27, 11)], SOOT)
    for h in [-50, -37, 11]:
        b.rod(o + Y * h, o + Y * (h + 7), 16, BRONZE, 2, 12)
    for side in [1, -1]:
        b.plate(o + q * 10 * side, u, Y, [(-7, 26), (-6, 93), (-2, 145), (2, 85), (2, 28)], 3, GOLD, 1)
    for a in [29, 49]:
        h = o + u * a + Y * (87 - a * 0.71)
        b.rod(h - 12 * q, h + 12 * q, 4, BRONZE, 1, 8)
    b.rod(o - 99 * Y, o - 62 * Y, 11, TEAM, 2)


def rider(b):
    p = b.pat
    i = p.index
    b.drop |= ((i >= 9465) & (i < 10901)) | ((i >= 16210) & (i < 16839))
    b.pin("dart", 255, b.drop.copy())
    o = V(-252, 1036, 154)
    d = unit(V(0.02, 0.927, -0.37))
    haft(b, o, d, -313, 356, 8)
    point(b, o + 353 * d, d, True)
    x, y, _z = frame(d)
    for f in [x, -x, y, -y]:
        b.plate(o - 285 * d, f, d, [(6, 0), (17, -10), (18, 28), (6, 64)], 3, TEAM, 2)
    b.rod(o - 208 * d, o - 194 * d, 10, BLUE, 2)
    b.rod(o + 294 * d, o + 326 * d, 10, TEAM, 2)


def swordsman(b):
    p = b.pat
    idx = p.index
    is_desert = p.i == 3
    blade = (p.links == 255) & (idx > 23200)
    b.drop |= blade
    b.pin("blade", 255, blade)
    o = V(-151, 422, 65)
    d = unit(V(-0.203, 0.391, 0.9))
    x, y, z = frame(d, Y)
    if not is_desert:
        haft(b, o, d, -243, 520, 11, LACQUER)
        point(b, o + 520 * d, d, False)
        for a in [392, 424, 438]:
            b.rod(o + a * d, o + (a + 9) * d, 13, GOLD, 2)
        b.rod(o + 448 * d, o + 485 * d, 13, TEAM, 2)
        return
    haft(b, o, d, -52, 75, 9, HIDE)
    b.lathe(o - 65 * d, d, [(-1, 6), (4, 13), (14, 16), (19, 9)], GOLD, 2)
    b.plate(
        o,
        x,
        z,
        [
            (-64, 72),
            (-47, 55),
            (-15, 48),
            (17, 49),
            (43, 40),
            (56, 25),
            (50, 51),
            (26, 64),
            (7, 66),
            (-9, 60),
            (-39, 63),
        ],
        16,
        GOLD,
        3,
    )
    shape = [
        (-12, 60),
        (15, 60),
        (17, 145),
        (29, 212),
        (48, 266),
        (76, 312),
        (120, 350),
        (169, 374),
        (86, 360),
        (43, 338),
        (16, 301),
        (-6, 238),
        (-15, 154),
    ]
    b.plate(o, x, z, shape, 14, IRON, 3, SILVER, 0.17)
    b.plate(
        o,
        x,
        z,
        [
            (-14, 69),
            (-16, 154),
            (-7, 238),
            (15, 302),
            (43, 340),
            (86, 362),
            (169, 374),
            (92, 353),
            (50, 333),
            (24, 296),
            (4, 234),
            (-5, 151),
        ],
        11,
        SILVER,
        3,
    )
    for s in [1, -1]:
        b.plate(
            o + y * s * 7,
            x,
            z,
            [(2, 68), (8, 68), (11, 142), (21, 209), (45, 276), (16, 212), (3, 145)],
            2,
            GOLD,
            1,
        )


def nord(b):
    p = b.pat
    b.drop |= (p.links == 255) & (p.index >= 32315)
    b.pin("axe", 255, slice(32315, 33381))
    axe(b, V(-171, 440, 80), V(-0.131, 0.784, 0.607), -X)


def snare(b):
    p = b.pat
    b.drop |= p.links == 255
    b.pin("macana", 255, p.links == 255)
    o = V(-147, 425, 67)
    d = unit(V(-0.13, 0.25, 0.959))
    x, y, z = frame(d, Y)
    haft(b, o, d, -46, 61, 10)
    b.plate(
        o,
        x,
        z,
        [(-13, 34), (-29, 78), (-25, 250), (-21, 272), (21, 272), (25, 250), (29, 78), (13, 34)],
        19,
        LACQUER,
        3,
        HIDE,
    )
    for s in [-1, 1]:
        for i in range(6):
            b.plate(
                o + z * (72 + 32 * i),
                x * s,
                z,
                [(20, 1), (41, 4), (43, 17), (38, 30), (21, 31)],
                13,
                OBSIDIAN,
                3,
                IRON,
                0.26,
            )
        for h in [63, 259]:
            b.rod(o + z * h - y * 11, o + z * h + y * 11, 8, GOLD, 1)
        b.plate(o + y * 10 * s, x, z, [(0, 84), (-14, 158), (0, 241), (14, 158)], 3, JADE, 2, GOLD, 0.22)


def rail(b):
    p = b.pat
    b.drop |= (p.links == 255) & (p.index >= 25118)
    b.pin("hammer", 255, b.drop.copy())
    d = unit(V(0.858, 0.502, 0.134))
    o = V(-150, 493, 165)
    x, y, z = frame(d, Y - Z * 0.35)
    haft(b, o, d, -33, 531, 15)
    h = o + 483 * d
    # Rail section: anvil and striking shoe connected by a narrower web.
    b.block(h, x, z, 152, 92, 59, SOOT, 3, IRON)
    for s in [-1, 1]:
        a = h + x * 74 * s
        b.block(a, x, z, 39, 117, 108, IRON, 3, SILVER)
        b.block(a + x * 23 * s, x, z, 12, 91, 87, SILVER, 2)
        b.block(h + y * 32 * s, x, z, 92, 69, 12, BRONZE, 2, GOLD)
        b.block(h + y * 40 * s, x, z, 30, 47, 8, SOOT, 1)
        for a in [-32, 32]:
            for c in [-21, 21]:
                q = h + x * a + z * c + y * s * 37
                b.rod(q, q + y * s * 6, 6, GOLD, 1, 6)
    for a in [359, 388, 417]:
        b.rod(o + z * a, o + z * (a + 15), 19, BRONZE, 2, 12)

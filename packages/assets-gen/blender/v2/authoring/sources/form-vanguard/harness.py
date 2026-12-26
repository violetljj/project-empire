"""Defensive kit and stowed equipment. Use the same anchors at every rank."""

from math import cos, sin, tau

import arsenal
import numpy as np
from workbench import (
    ASH,
    BLUE,
    BRONZE,
    CLOTH,
    GLASS,
    GOLD,
    HIDE,
    IRON,
    JADE,
    LACQUER,
    LINEN,
    OBSIDIAN,
    ROPE,
    SILVER,
    SOOT,
    TEAM,
    V,
    X,
    Y,
    Z,
    unit,
)


def manor(b):
    arsenal.bill(b)
    i = b.pat.index
    b.drop |= ((i >= 26232) & (i < 27568)) | ((i >= 31584) & (i < 31626))
    b.pin("kettle", 51, slice(33, 3784))
    o = V(0, 844, 36)
    b.lathe(o, Y, [(-12, 101), (-7, 104), (-3, 99), (14, 61), (22, 56)], IRON, steps=36, oval=1.04)
    b.ring(o - Y * 7, Y, 103, 3, BRONZE, 2, 36, 1.04)
    b.lathe(o, Y, [(12, 64), (16, 66), (26, 59)], TEAM, 2, 32, 1.08)
    b.pin("sheaf", 33, slice(18429, 19495))
    # Folded collar with embroidered edging.
    b.lathe(V(0, 706, 16), Y, [(0, 118), (12, 112), (39, 69), (46, 55)], CLOTH, 3, 26, 0.77)
    b.ring(V(0, 716, 16), Y, 112, 4, LINEN, 2, 26, 0.77)
    q = V(0, 606, -80)
    b.block(q, X, Y, 112, 168, 54, HIDE, 2, BRONZE)
    for a in range(-3, 4):
        f = q + X * a * 13 - Z * (33 - 0.8 * a * a)
        tip = f + X * 5 * a + Y * (155 - 6 * abs(a))
        b.rod(f - Y * 82, tip, 7, ROPE, 2, 6)
        b.rod(tip, tip + Y * 28, (12, 2), GOLD, 2, 6)
    for a in [79, -49]:
        b.block(q + Y * a - Z * 23, X, Y, 108, 19, 58, TEAM, 2, BRONZE)


def outrider(b):
    arsenal.rider(b)
    b.pin("panniers", 17, slice(20431, 20755))
    # Coil of rawhide tied to the off saddle; three loops with a working end.
    o = V(242, 667, -204)
    b.block(o - 35 * X, Z, Y, 154, 139, 51, HIDE, 3, BRONZE)
    for i in range(3):
        b.ring(o + 10 * X * i, X, 88 + 4 * i, 9, ROPE, 3, 32, 1.27, Z)
    for a in [-1, 1]:
        b.block(o + Y * 111 * a, X, Y, 51, 43, 29, BLUE, 2, GOLD)
    b.rod(o + 27 * X - Y * 94, o + 37 * X + Z * 64 - Y * 184, 6, ROPE, 2)
    for z in [-1, 1]:
        q = o + V(-54, 0, z * 98)
        b.plate(q, Z, Y, [(-21, 48), (21, 48), (17, -112), (0, -142), (-17, -112)], 9, TEAM, 2, GOLD)
        b.rod(q - Y * 115, q - Y * 115 + X * 11, 8, BRONZE, 1)
    # A pair of javelins on the other side, inclined for a backwards draw.
    b.pin("reserve", 17, slice(26166, 26477))
    for k in [0, 1]:
        q = V(-262 - 13 * k, 618, -112 - 56 * k)
        d = unit(Y * 0.55 - Z)
        b.rod(q - d * 155, q + d * 394, 7, ASH, 2)
        arsenal.point(b, q + d * 394, d, True)
    b.block(V(-269, 658, -202), Z, Y, 142, 68, 45, HIDE, 2, GOLD)
    b.pin("hat", 51, b.pat.links == 51)
    b.lathe(V(0, 1274, 7), Y, [(0, 75), (8, 86), (32, 83), (40, 69)], HIDE, 3, 28, 1.05)
    b.ring(V(0, 1281, 7), Y, 81, 6, LINEN, 2, 24, 1.09)


def bow(b):
    i = b.pat.index
    b.drop |= ((i >= 12417) & (i < 12790)) | ((i >= 17723) & (i < 18474))
    b.pin("straw", 51, slice(359, 3913))
    o = V(0, 830, 19)
    b.lathe(o, Y, [(-7, 139), (0, 145), (6, 142), (27, 108), (68, 27), (72, 12)], ROPE, 3, 40)
    b.ring(o, Y, 143, 5, LACQUER, 3, 40)
    b.lathe(o, Y, [(58, 49), (75, 21), (85, 9)], TEAM, 2, 24)
    b.ring(o + Y * 60, Y, 45, 3, GOLD, 2)
    for a in np.arange(14) * tau / 14:
        d = X * cos(a) + Z * sin(a)
        b.rod(o + 6 * Y + 142 * d, o + 62 * Y + 42 * d, 2.3, ASH, 1, 6)
    b.pin("lantern", 33, slice(18474, 19227))
    q = V(-114, 444, 47)
    b.rod(q + Y * 43, q + V(35, 111, -7), 4, HIDE, 2)
    b.lathe(q, Y, [(-43, 25), (-32, 38), (-12, 44), (15, 44), (33, 39), (42, 24)], GLASS, 3, 16)
    for h in [-46, 43]:
        b.rod(q + h * Y, q + (h + 6) * Y, 29, LACQUER, 2)
    for h in [-23, -7, 7, 23]:
        b.ring(q + h * Y, Y, 43, 2, BRONZE, 1, 16)
    b.rod(q - 47 * Y, q - 78 * Y, (4, 10), CLOTH, 2)
    b.block(V(-61, 462, 83), X, Y, 28, 81, 10, LACQUER, 2, GOLD)
    for h in [449, 462, 477]:
        b.block(V(-61, h, 89), X, Y, 16, 5, 4, GOLD, 1)
    # The donor has flexing limbs and two independently drawn string segments.
    # Shorten both without moving the grip or the nock off the draw line.
    b.pin("bow", 153, slice(4674, 5535))
    for sign in [-1, 1]:
        o = V(169, 515, 123)
        q = o + Y * sign * 49
        b.rod(q, q + Y * sign * 14, 12, GOLD, 2)
        b.rod(q + Y * sign * 14, q + Y * sign * 41, 10, LACQUER, 2)


def shield(b):
    p = b.pat
    arsenal.swordsman(b)
    desert = p.i == 3
    lo, hi = (20539, 23731) if desert else (20800, 24118)
    i = p.index
    b.drop |= (i >= lo) & (i < hi)
    b.pin("shield", 153, slice(lo, hi))
    q = V(194, 524, 216)
    if not desert:
        edge = [
            (-123, 147),
            (-111, 201),
            (-86, 230),
            (0, 251),
            (86, 230),
            (111, 201),
            (123, 147),
            (114, -59),
            (87, -142),
            (46, -218),
            (0, -271),
            (-46, -218),
            (-87, -142),
            (-114, -59),
        ]
        b.plate(q, X, Y, edge, 39, BRONZE, 3, GOLD)
        b.plate(q + Z * 17, X, Y, np.array(edge) * 0.938, 19, TEAM, 3, BLUE)
        # Running-water chevrons and a gate arch.
        f = q + Z * 27 + Y * 37
        for s in [-1, 1]:
            b.block(f + X * s * 56, X, Y, 20, 151, 16, GOLD, 2)
            for h in [-70, -7, 56, 120, 179]:
                u = q + Z * 26 + X * 96 * s + Y * h
                b.rod(u, u + Z * 9, 7, SILVER, 1, 8)
        b.plate(
            f,
            X,
            Y,
            [
                (-66, 69),
                (-64, 98),
                (-43, 129),
                (0, 151),
                (43, 129),
                (64, 98),
                (66, 69),
                (46, 69),
                (43, 89),
                (26, 113),
                (0, 127),
                (-26, 113),
                (-43, 89),
                (-46, 69),
            ],
            16,
            GOLD,
            2,
        )
        for h, w in [(-82, 90), (-133, 69), (-179, 42)]:
            b.plate(
                q + Z * 28 + h * Y,
                X,
                Y,
                [(-w, 43), (0, 8), (w, 43), (w, 22), (0, -14), (-w, 22)],
                9,
                BLUE,
                2,
                SILVER,
            )
        b.pin("ridge", 51, p.links == 51)
        crown = V(0, 860, 43)
        b.plate(
            crown,
            Z,
            Y,
            [(-55, 15), (-61, 72), (-47, 89), (42, 105), (51, 102), (29, 72), (18, 38), (12, 24)],
            21,
            CLOTH,
            3,
            GOLD,
            0.14,
        )
        b.ring(crown - Y * 6, Y, 64, 5, GOLD, 2, 28, 1.16)
        b.pin("shield", 153, slice(lo, hi))
    else:
        b.lathe(q, Z, [(-26, 146), (-21, 157), (7, 158), (14, 143), (31, 89), (37, 43)], TEAM, 3, 36)
        b.ring(q + Z * 7, Z, 151, 9, BRONZE, 3, 36)
        b.ring(q + Z * 28, Z, 95, 5, GOLD, 2, 36)
        for a in np.arange(12) * tau / 12:
            d = X * cos(a) + Y * sin(a)
            t = unit(np.cross(Z, d))
            b.plate(q + Z * 22, d, t, [(95, 0), (121, -14), (145, 0), (121, 14)], 10, GOLD, 1)
        # A trio of split bells below the boss, following the left wrist.
        for a in [-1, 0, 1]:
            h = q + X * a * 85 + Y * (25 * a * a - 158)
            b.ring(h, Z, 13, 4, GOLD, 2, 12, 0.92)
            b.lathe(h - Y * 53, Y, [(0, 20), (6, 20), (24, 15), (34, 11), (39, 5)], GOLD, 2, 12)
            b.rod(h - Y * 62, h - Y * 52, 6, SOOT, 1)
        b.drop |= (i >= 6648) & (i < 7822)
        b.pin("scarf", 51, slice(0, 3627))
        h = V(0, 794, 47)
        b.lathe(h, Y, [(-39, 64), (-29, 68), (-13, 64), (5, 64)], BLUE, 3, 24, 1.1)
        b.ring(h - Y * 10, Y, 64, 3, GOLD, 1, 24, 1.09)
        # Wrapped headcloth; tails cross behind the neck rather than hanging
        # from the breastplate. The top fold leans towards the shield arm.
        crown = V(0, 843, 37)
        b.lathe(crown, Y, [(0, 63), (11, 74), (31, 79), (57, 73), (71, 54), (77, 33), (80, 9)], LINEN, 3, 28, 1.06)
        for k in [0, 1, 2]:
            axis = unit(Y + X * (0.17 * (-1) ** k) + Z * 0.09)
            b.ring(crown + Y * (15 + k * 18), axis, [72, 76, 72][k], 9, LINEN, 2, 28, 1.07)
        b.ring(crown + Y * 17, unit(Y + 0.15 * X + 0.07 * Z), 78, 4, BLUE, 2, 28, 1.03)
        b.rod(crown + Y * 8 + Z * 78, crown + Y * 8 + Z * 88, 12, GOLD, 1, 10)
        for s in [-1, 1]:
            u = unit(s * X + Z * 0.14)
            b.plate(
                crown + s * X * 22 - Z * 59,
                u,
                Y,
                [(-26, 23), (21, 38), (60, -69), (55, -109), (22, -139), (11, -87), (-19, -50)],
                15,
                LINEN,
                3,
            )
        b.pin("shield", 153, slice(lo, hi))
    b.lathe(q, Z, [(28, 47), (39, 49), (46, 42), (60, 28), (66, 6)], BRONZE, 3, 20)
    b.ring(q + Z * 43, Z, 44, 4, GOLD, 2)


def fjord(b):
    arsenal.nord(b)
    p = b.pat
    b.drop |= (p.index >= 33381) & (p.links == 34)
    b.pin("rack", 34, p.links == 33)
    q = V(0, 605, -97)
    b.block(q, X, Y, 150, 154, 43, HIDE, 3, BRONZE)
    for s in [-1, 1]:
        d = unit(Y + s * X * 0.68)
        arsenal.axe(b, q + d * 7 - Z * (38 + 14 * s), d, s * X, True)
        b.block(q - X * 54 * s - Y * 29 - Z * 39, d, np.cross(Z, d), 41, 38, 61, TEAM, 2, GOLD)
    b.pin("band", 51, p.links == 51)
    b.ring(V(0, 848, 35), Y, 57, 6, BLUE, 2, 24, 1.24)


def sun(b):
    arsenal.snare(b)
    p = b.pat
    b.pin("crown", 51, p.links == 51)
    q = V(0, 849, 25)
    b.lathe(q, Y, [(-8, 59), (-2, 64), (13, 63), (19, 57)], GOLD, 3, 24, 1.22)
    for k in range(-4, 5):
        a = k * 0.205
        d = Y * cos(a) + X * sin(a)
        x = unit(np.cross(d, Z))
        base = q + d * 37 - Z * (48 - 1.4 * k * k)
        h = 144 - 5 * abs(k)
        b.plate(
            base,
            x,
            d,
            [(-6, -31), (-18, 64), (-15, h - 36), (-3, h), (10, h - 30), (19, 76), (14, 18), (9, -33)],
            8,
            JADE if k % 2 == 0 else BLUE,
            3,
        )
        b.plate(base, x, d, [(-15, h - 36), (-3, h), (10, h - 30), (13, h - 56)], 10, GOLD, 2)
        b.rod(base + d * 3 + Z * 5, base + d * (h - 29) + Z * 5, (3, 1), LINEN, 1, 6)
    # Mesh carried from the free forearm, weighted along the lower edge.
    b.pin("net", 137, slice(3563, 4762))
    o = V(161, 396, 36)
    for z in [0, 8]:
        b.ring(o + z * Z, Z, 47, 7, ROPE, 2, 18, 0.7)
    for k in range(6):
        h = o + X * (k - 2.5) * 10 - Y * 27
        dest = o + X * (k - 2.5) * 24 - Y * (134 + 9 * (k % 2))
        b.rod(h, dest, 4, ROPE, 3, 6)
        b.rod(h, dest - X * 36 + Y * 16, 3, ROPE, 2, 6)
        b.rod(dest - Y * 15, dest + Y * 8, 10, OBSIDIAN, 2, 8)
    for k in range(4):
        q = o - Y * (110 - k * 22)
        d = V(55 - 5 * k, 0, 0)
        b.rod(q - d, q + d, 3, ROPE, 1, 6)


def maul(b):
    arsenal.rail(b)
    p = b.pat
    b.drop |= p.links == 34
    b.pin("spikes", 34, p.links == 33)
    q = V(0, 608, -101)
    b.block(q, X, Y, 168, 182, 80, HIDE, 3, BRONZE)
    for i in range(-2, 3):
        h = q + X * i * 31
        d = unit(Y + 0.09 * i * X)
        u = unit(np.cross(d, Z))
        o = h + d * (175 - 21 * abs(i))
        b.rod(h + d * 77, o, 11, SOOT, 3, 6)
        b.block(o, u, d, 36, 21, 35, IRON, 2, SILVER)
    for h in [-68, 62]:
        b.block(q + Y * h, X, Y, 174, 21, 89, BRONZE, 2, GOLD)
    b.pin("apron", 33, p.links == 33)
    o = V(0, 580, 98)
    b.plate(
        o,
        X,
        Y,
        [(-78, 107), (78, 107), (63, -42), (87, -173), (42, -187), (-45, -187), (-87, -173), (-63, -42)],
        11,
        HIDE,
        3,
        BRONZE,
    )
    b.block(o - Y * 36, X, Y, 156, 37, 24, SOOT, 2)
    b.block(o - Y * 36 + Z * 15, X, Y, 49, 40, 12, BRONZE, 2, GOLD)
    for s in [-1, 1]:
        b.rod(o + Y * 56 + X * s * 59, o + Y * 136 + X * s * 92 - Z * 64, 13, HIDE, 2)
        for h in [87, 7, -145]:
            q = o + Y * h + X * s * 56
            b.rod(q, q + Z * 11, 6, GOLD, 1, 8)


styles = (manor, outrider, bow, shield, fjord, shield, sun, maul)

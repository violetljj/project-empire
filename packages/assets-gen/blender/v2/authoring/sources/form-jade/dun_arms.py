"""The war door & ring dao, fitted to the thumb-first Warden grip."""

from math import cos, sin

import qiang_kit as q
from dun_design import GOLD, IVORY, PAINT, RED
from march_arms import POINTS, forward, frame
from mathutils import Vector as V
from mathutils.geometry import tessellate_polygon
from regalia import Forge, X, Y, Z, angles, paint, seq


def shield():
    center = V(POINTS[True, 1][3])
    wood = paint("Dun · elm", (0.165, 0.071, 0.023), 0, 0.59, 90)
    shell = paint("Dun · shell white", (0.95, 0.81, 0.57), 0.08, 0.46)
    ground = paint("Dun · soot", (0.012, 0.025, 0.038), 0.15, 0.43, 77)
    scarlet = paint("Dun · lacquer", (0.64, 0.046, 0.011), 0.1, 0.41, 142)

    def point(x, z, d=0):
        # Coordinates in units of the vector painting; positive Z is down.
        u = 0.0025 * x
        return center + V((u, -0.161 + 0.76 * u * u + 0.04 * u - d, -0.1575 - z * 0.0025))

    def board(u, z, d=0):
        w = 99 - max(z - 165, 0) * 32 / 43 - max(-187 - z, 0) * 28 / 18
        return point(u * w, z - max(0, -187 - z) / 18 * 11 * (1 - abs(u)), d)

    grid = seq(9, 208, 165)[:-1] + seq(96, 165, -187)[:-1] + seq(6, -187, -205)
    columns = seq(58, -1, 1)
    f = Forge()
    f.panel([[board(u, z) for u in columns] for z in grid], ground, False)
    f.panel([[board(u, z, -0.028) for u in columns] for z in grid], wood, False, True)

    # Lift the brush strokes slightly above the curved face. Split long
    # chords until they follow its camber to within a tenth of a millimetre.
    def triangle(a, b, c, m):
        if max(a.x, b.x, c.x) - min(a.x, b.x, c.x) > 9:
            a, b, c = sorted([a, b, c], key=lambda v: v.x)
            mid = (a + c) * 0.5
            triangle(a, mid, b, m)
            triangle(mid, b, c, m)
            return
        pts = [point(p.x, p.y, 0.001) for p in [a, b, c]]
        if (pts[1] - pts[0]).cross(pts[2] - pts[0]).y > 0:
            pts.reverse()
        if m not in f.m:
            f.m.append(m)
        f.indices.append(f.m.index(m))
        f.f.append(tuple(range(len(f.v), len(f.v) + 3)))
        f.v.extend(pts)

    def stroke(color, poly):
        pts = [V((x, y, 0)) for x, y in poly]
        for a, b, c in tessellate_polygon([pts]):
            triangle(pts[a], pts[b], pts[c], color)

    for s in [-1, 1]:
        for dye, pts in PAINT:
            stroke(
                {GOLD: q.gilt, IVORY: shell, RED: scarlet}[dye],
                [(s * x, z) for x, z in pts],
            )
        for r, m, d in [(9, ground, 0.002), (4, scarlet, 0.003)]:
            f.panel(
                [
                    [point(39 * s + r * k * cos(a), -73 - r * k * sin(a), d) for a in angles(28)]
                    for k in (1, 0.001)
                ],
                m,
            )
    for z, r, w in [(-165, 27, 18), (-79, 34, 12), (84, 36, 13)]:
        stroke(q.gilt, [(0, z - r), (w, z), (0, z + r), (-w, z)])
    for i in range(1, 9):
        f.pipe([board(-1 + 2 * i / 9, z, -0.028) for z in grid], 0.0017, q.hide)
    f.finish("Escutcheon • Beast")
    f = Forge()
    edges = [[board(s, z, -0.014) for z in grid] for s in (-1, 1)]
    edges += [[board(u, z, -0.014) for u in columns] for z in (-205, 208)]
    rim = edges[0][:-1] + edges[2][:-1] + edges[1][:0:-1] + edges[3][:0:-1]
    f.pipe(rim, 0.019, scarlet, True, n=16)
    f.pipe([p - Y * 0.019 for p in rim], 0.004, q.gilt, True)
    for path in edges:
        for p in path[4::10]:
            f.stud(p - Y * 0.021, 0.0085, q.gilt)
    f.finish("Escutcheon • vermilion rim")
    f = Forge()
    ring = point(0, -15, 0.017)
    f.pipe(
        [ring + 0.055 * (X * cos(a) + Z * sin(a)) for a in angles(58)],
        0.010,
        q.gilt,
        True,
        n=12,
    )
    f.panel(
        [
            [ring - Y * d + r * (X * cos(a) + Z * sin(a)) for a in angles(40)]
            for r, d in [
                (0.052, -0.025),
                (0.049, 0.001),
                (0.041, 0.007),
                (0.021, 0.013),
                (0.001, 0.014),
            ]
        ],
        q.lapis,
    )
    f.stud(ring - Y * 0.005, 0.028, q.gilt)
    f.finish("Escutcheon • knocker")
    f = Forge()
    for s in [-1, 1]:
        a = center + Z * (0.109 * s)
        f.pipe([a, a - Y * 0.092, a - Y * 0.139], 0.016, q.gilt, n=16)
        f.panel(
            [[point(x, -63 - s * 43.6 + z, -0.039) for x in seq(36, -92, 92)] for z in [-7, 7]],
            q.hide,
            False,
        )
        for x in [-80, -43, 43, 80]:
            f.stud(point(x, -63 - s * 43.6, -0.038), 0.009, q.gilt)
    f.pipe([center + Z * z for z in seq(28, -0.118, 0.118)], 0.0146, q.hide, n=24)
    f.pipe(
        [center + Z * (-0.103 + a * 0.00161) + 0.0146 * (X * cos(a) + Y * sin(a)) for a in seq(490, 0, 128)],
        0.0009,
        q.red,
    )
    f.finish("Escutcheon • grip")


def dao():
    _, _, wrist, center, axis = forward(True)
    x, y, z = map(V, frame(axis, center - wrist).T)

    def p(u, v, d):
        return V(center) + x * u + y * v + z * d

    f = Forge()
    f.pipe([p(0.0, 0.0, k) for k in seq(16, -0.119, 0.09)], 0.0138, q.hide, n=24)
    f.pipe(
        [p(0.0136 * cos(a), 0.0136 * sin(a), -0.104 + 0.00159 * a) for a in seq(540, 0, 108)],
        0.0016,
        q.red,
    )
    f.finish("Sword • braided hilt")
    f = Forge()
    f.pipe(
        [p(0, 0.033 * cos(a), -0.147 + 0.033 * sin(a)) for a in angles(70)],
        0.0095,
        q.gilt,
        True,
        n=16,
    )
    for d in [-0.113, -0.092, 0.066, 0.097]:
        f.pipe(
            [p(0.016 * cos(a), 0.016 * sin(a), d) for a in angles(42)],
            0.0045,
            q.gilt,
            True,
        )
    f.panel(
        [
            [p(0.032 * r * cos(a), 0.058 * r * sin(a), d) for a in angles(54)]
            for d, r in [
                (0.068, 0.41),
                (0.076, 0.84),
                (0.077, 0.92),
                (0.08, 1),
                (0.087, 1),
                (0.09, 0.89),
                (0.092, 0.57),
            ]
        ],
        q.gilt,
    )
    f.finish("Sword • annular pommel")
    # Heavy back on -Y, narrow polished bevel on +Y; flat point swept
    # back to the spine. The indexed fingertip and edge lead the cut.
    f = Forge()
    edge = paint("Dun · burnished silver", (0.90, 0.92, 0.95), 0.68, 0.23)
    spine = paint("Dun · forged iron", (0.205, 0.265, 0.33), 0.76, 0.39)
    cross = [
        (1, -0.85),
        (0.84, -0.45),
        (0.96, -0.35),
        (0.89, 0.33),
        (0.09, 1),
        (-0.09, 1),
        (-0.89, 0.33),
        (-0.96, -0.35),
        (-0.84, -0.45),
        (-1, -0.85),
    ]
    stations = [
        (0.091, 0.033),
        (0.11, 0.033),
        (0.18, 0.032),
        (0.516, 0.030),
        (0.789, 0.028),
        (0.855, 0.028),
        (0.894, 0.021),
        (0.951, 0.0006),
    ]
    f.panel(
        [[p(0.006 * u, -0.026 + w * (v + 0.85), d) for u, v in cross] for d, w in stations],
        q.steel,
    )
    f.m.extend([edge, spine])
    for i in range(len(f.indices)):
        f.indices[i] = [2, 2, 0, 1, 1, 1, 0, 2, 2, 2][i % 10]
    blade = f.finish("Sword • hollow bevel")
    for poly in blade.data.polygons:
        poly.use_smooth = False

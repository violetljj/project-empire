"""Regalia and working weapons. All fittings are measured from the posed hand."""

from math import cos, pi, sin, tau

import bpy
from mathutils import Vector

X, Y, Z = [Vector(v) for v in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]]


def surface(name, c, metal=0.0, rough=0.48):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*c, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF").inputs
    p["Base Color"].default_value = m.diffuse_color
    p["Roughness"].default_value = rough
    p["Metallic"].default_value = metal
    return m


class Cast:
    def __init__(self):
        self.p, self.q, self.k, self.m = [], [], [], []

    def face(self, f, m):
        if m not in self.m:
            self.m.append(m)
        self.k.append(self.m.index(m))
        self.q.append(f)

    def sheet(self, rows, mat, loop=True, lids=True):
        n = len(rows[0])
        base = len(self.p)
        for i, row in enumerate(rows):
            self.p.extend(row)
            a = base + i * n
            if i:
                for j in range(n if loop else n - 1):
                    b = a + (j + 1) % n
                    self.face([a + j - n, b - n, b, a + j], mat(i - 1, j) if callable(mat) else mat)
        if lids:
            self.face(list(range(base + n - 1, base - 1, -1)), mat(0, 0) if callable(mat) else mat)
            self.face(list(range(a, a + n)), mat(len(rows) - 2, 0) if callable(mat) else mat)

    def revolve(self, o, shape, m, n=24):
        self.sheet(
            [
                [o + Z * z + r * (X * cos(t * tau / n) + Y * sin(t * tau / n)) for t in range(n)]
                for z, r in shape
            ],
            m,
        )

    def line(self, pts, r, m, n=8):
        rows = []
        y = Y
        for i, p in enumerate(pts):
            axis = (pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]).normalized()
            x = axis.cross(y).normalized()
            y = x.cross(axis)
            rows.append([p + r * (x * cos(j * tau / n) - y * sin(j * tau / n)) for j in range(n)])
        self.sheet(rows, m)

    def emit(self, name, bone, smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.p, [], self.q)
        for m in self.m:
            mesh.materials.append(m)
        for f, k in zip(mesh.polygons, self.k):
            f.material_index = k
            f.use_smooth = smooth and len(f.vertices) == 4
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        obj["joint"] = bone
        bpy.context.scene.collection.objects.link(obj)
        return obj


def leather_grip(c, o, h, r, mats, count):
    c.revolve(o, [(-h, r * 0.93), (-h + 0.002, r), (h - 0.002, r), (h, r * 0.93)], mats[1])
    rows = []
    for j in range(24 * count + 1):
        t = j * tau / 24
        radial = X * cos(t) + Y * sin(t)
        z = (2 * h) / (count + 1)
        rows.append(
            [
                o + radial * (r + x) + Z * (-h + (j / 24 + f) * z)
                for f, x in [(0, 0), (0.08, 0.0013), (0.86, 0.0011), (1, 0)]
            ]
        )
    c.sheet(rows, lambda i, j: mats[i // 24 % len(mats)], False, False)


def spear(h):
    o = Vector((h.x, h.y, 0))
    c = Cast()
    brass = surface("Fittings · vermeil", (0.63, 0.33, 0.082), 0.81, 0.30)
    steel = surface("Fittings · gunmetal", (0.105, 0.093, 0.085), 0.75, 0.35)
    blade = surface("Blade · temper", (0.38, 0.39, 0.42), 0.83, 0.25)
    edge = surface("Blade · hone", (0.72, 0.72, 0.69), 0.86, 0.21)
    wood = [
        surface("Ash · grain", (0.292 * t, 0.119 * t, 0.037 * t))
        for t in (1, 0.81, 1.11, 0.92, 1.02, 1.0, 0.91)
    ]
    strap = [surface("Grip · calf", (0.096 * t, 0.031 * t, 0.012 * t)) for t in (1, 0.79, 1.16, 0.87)]
    c.revolve(
        o,
        [(0.03, 0.019), (0.75, 0.018), (1.12, 0.016), (1.24, 0.016), (1.93, 0.018), (2.04, 0.016)],
        lambda i, j: wood[(3 * j + j // 3) % 7],
        36,
    )
    c.revolve(o, [(0, 0.022), (0.003, 0.024), (0.097, 0.021), (0.102, 0.0215), (0.106, 0.019)], steel)
    leather_grip(c, h, 0.134, 0.017, strap, 24)
    for z in [0.009, 0.09, h.z - 0.137, h.z + 0.137, 1.792, 1.804, 1.984, 2.008, 2.073]:
        r = 0.024 if z < 0.05 else 0.0215
        c.revolve(
            o, [(z - 0.004, r - 0.002), (z - 0.002, r), (z + 0.002, r), (z + 0.004, r - 0.002)], brass
        )
    c.revolve(
        o,
        [
            (1.989, 0.021),
            (1.997, 0.023),
            (2.007, 0.022),
            (2.012, 0.019),
            (2.066, 0.014),
            (2.088, 0.015),
            (2.099, 0.012),
        ],
        blade,
    )
    c.revolve(o, [(1.902, 0.0183), (1.98, 0.0183)], strap[2])
    c.emit("Spear • ash & ferrules", "prop_r")
    c = Cast()
    profile = [
        (1, 0),
        (0.66, 0.32),
        (0.26, 0.52),
        (0.075, 0.93),
        (0, 1),
        (-0.075, 0.93),
        (-0.26, 0.52),
        (-0.66, 0.32),
    ]
    profile += [(-a, -b) for a, b in profile]
    c.sheet(
        [
            [o + X * a * w + Y * b * d + Z * z for a, b in profile]
            for z, w, d in [
                (2.085, 0.012, 0.013),
                (2.103, 0.021, 0.013),
                (2.133, 0.033, 0.0125),
                (2.155, 0.033, 0.012),
                (2.228, 0.025, 0.01),
                (2.345, 0.009, 0.005),
                (2.411, 0.0002, 0.0002),
            ]
        ],
        lambda i, j: edge if j % 8 in [0, 3, 4, 7] else steel if j % 8 in (2, 5) else blade,
    )
    c.emit("Spear • hollow ground", "prop_r", False)
    banner(o, brass)


def banner(o, gold):
    c = Cast()
    blue = surface("Pennant · sapphire", (0.02, 0.039, 0.162))
    cross = surface("Pennant · linen", (0.89, 0.79, 0.555))

    def flag(u, v, bias=0):
        fork = max(0, 1 - abs(v * 2 - 1) * 1.9)
        t = u * (1 - 0.38 * fork * u**3)
        return o + Vector(
            (
                0.012 + 0.259 * t,
                0.028 * t + 0.032 * sin(10 * t + 0.84 * v) * t + 0.012 * sin(8 * t) - bias,
                1.842
                + 0.135 * v
                - 0.091 * t**1.45
                + 0.023 * sin(t * 8 + v) * t
                + 0.008 * t * t * v
                + 0.029 * fork * t * t,
            )
        )

    c.sheet([[flag(i / 42, j / 28) for i in range(43)] for j in range(29)], blue, False, False)
    for v in [0, 1]:
        c.line([flag(i / 48, v) for i in range(49)], 0.0013, gold)
    for z in [1.847, 1.969]:
        c.revolve(o, [(z - 0.009, 0.019), (z - 0.007, 0.021), (z + 0.007, 0.021), (z + 0.009, 0.019)], blue)
    obj = c.emit("Spear • swallowtail", "prop_r")
    obj.modifiers.new("Double cloth", "SOLIDIFY").thickness = 0.001
    c = Cast()
    for sign in [-1, 1]:
        for j in range(4):
            a = j * pi / 2

            def silk(x, y, a=a, sign=sign):
                return flag(
                    0.234 + (x * cos(a) - y * sin(a)) / 0.259,
                    0.51 + (x * sin(a) + y * cos(a)) / 0.135,
                    0.002 * sign,
                )

            c.sheet(
                [
                    [
                        silk((i / 12 - 0.5) * (0.024 + 0.017 * (k / 12) ** 3), k / 12 * 0.051)
                        for i in range(13)
                    ]
                    for k in range(13)
                ],
                cross,
                False,
                False,
            )
    c.emit("Spear • cross pattée", "prop_r")


def bow(h):
    c = Cast()
    back = surface("Yew · sap", (0.595, 0.305, 0.081))
    belly = surface("Yew · heart", (0.316, 0.115, 0.023))
    horn = surface("Bow · horn", (0.059, 0.022, 0.01), 0.08, 0.29)
    brass = surface("Bow · gilt", (0.68, 0.336, 0.06), 0.77, 0.29)
    string = surface("Bow · flax", (0.118, 0.067, 0.026))
    strap = [surface("Bow · oxhide", (0.077 * t, 0.028 * t, 0.013 * t)) for t in (1, 0.78, 1.25, 0.89)]
    D = Vector((-0.91, 0.414, 0))
    S = Z.cross(D)

    def stave(t):
        u = abs(t)
        return h + Z * (0.892 * t - 0.032 * t * t) + D * (0.205 * (u**1.84) - 0.042 * u**15)

    def ring(t, scale=1):
        d = (stave(t + 0.001) - stave(t - 0.001)).normalized()
        a = S.cross(d)
        u = abs(t)
        w = (0.019 - 0.009 * u - 0.003 * u**6) * scale * min(1, 0.70 + max(0, u - 0.086) * 12)
        depth = (0.015 - 0.007 * u) * scale * min(1, 0.80 + max(0, u - 0.086) * 10)
        return [stave(t) + a * w * cos(j * tau / 20) + S * depth * sin(j * tau / 20) for j in range(20)]

    c.sheet(
        [ring(i / 110) for i in range(-110, 111)],
        lambda i, j: (
            horn if i < 6 or i >= 214 else brass if j in (4, 15) else back if j in range(5, 15) else belly
        ),
    )
    leather_grip(c, h, 0.084, 0.0145, strap, 17)
    for s in (-1, 1):
        for t in [0.106, 0.116, 0.921, 0.934, 0.947, 0.957]:
            c.sheet(
                [
                    ring(s * t + f, r)
                    for f, r in [(-0.003, 1.01), (-0.002, 1.10), (0.002, 1.10), (0.003, 1.01)]
                ],
                brass if t not in (0.116, 0.934) else horn,
            )
        for i in range(5):
            c.sheet(
                [
                    ring(s * (0.968 + 0.003 * i) + f, r)
                    for f, r in [(-0.0015, 1), (-0.001, 1.16), (0.001, 1.16), (0.0015, 1)]
                ],
                string,
            )
    tips = [stave(s * 0.977) for s in (-1, 1)]
    c.line(tips, 0.00138, string)
    for z, r in [(0, 0.0021), (0.026, 0.0028)]:
        height = 0.091 if z == 0 else 0.003
        c.line(
            [tips[0].lerp(tips[1], 0.5) + Z * (z + s * height) for s in (-1, 1)],
            r,
            horn if z == 0 else brass,
        )
    return c.emit("Longbow • yew, horn & flax", "prop_l")

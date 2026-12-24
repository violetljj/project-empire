"""Closed gloves fitted to separately measured sword and bridle bores."""

from math import cos, pi, sin

import bmesh
from hussar_stations import ARMS, AXIS, EDGE, FLAT, GRIP, REIN
from mathutils import Vector as V
from regalia import Forge, Z, angles, disk, dyes, lathe, paint, seq


def refit(sc):
    # Recut the two unchanged V2 sleeves along the new arm chain. The new
    # bent-finger shells replace the old glove from the lining mask.
    old = [V(v) for v in ((-0.1939, -0.0121, 2.2076), (-0.341, -0.066, 1.973), (-0.5263, -0.2216, 2.0038))]
    new = list(map(V, ARMS[-1]))
    for ob in list(sc.objects):
        if ob.hide_render or ob.type != "MESH":
            continue
        if ob.name.startswith(("Arm •", "Forearm •")) and ob.data.vertices[0].co.x < 0:
            j = 0 if ob.name.startswith("Arm") else 1
            p = old[j + 1] - old[j]
            q = new[j + 1] - new[j]
            turn = p.rotation_difference(q)
            for v in ob.data.vertices:
                u = v.co - old[j]
                v.co = (
                    new[j]
                    + turn @ u
                    + q.normalized() * (q.length - p.length) * (u.dot(p) / p.length_squared)
                )
            ob.data.update()
        if ob.name == "M.Body":
            mesh = bmesh.new()
            mesh.from_mesh(ob.data)
            bmesh.ops.delete(mesh, geom=[v for v in mesh.verts if v.co.z < 2.155], context="VERTS")
            # Tuck the remnant of the base-model shoulders under the
            # closed stand collar without affecting the exposed throat.
            for v in mesh.verts:
                x, y, z = v.co
                t = max(0, min(1, (2.343 - z) / 0.026))
                v.co.x = x * (1 - 0.484 * t)
                v.co.y = -0.039 + (y + 0.039) * (1 - 0.297 * t)
            mesh.to_mesh(ob.data)
            mesh.free()


def tube(f, points, radii, material, n=16):
    """Smooth independent phalanges. Transport the section to avoid twisted tips."""
    import mathutils.geometry as geo

    pts = []
    sizes = []
    for i in range(len(points) - 1):
        start = points[i]
        end = points[i + 1]
        before = points[max(0, i - 1)]
        after = points[min(len(points) - 1, i + 2)]
        run = geo.interpolate_bezier(start, start + (end - before) / 6, end - (after - start) / 6, end, 6)
        for j, q in enumerate(run[:5]):
            pts.append(q)
            sizes.append((radii[i] * (5 - j) + radii[i + 1] * j) / 5)
    pts.append(points[-1])
    sizes.append(radii[-1])
    axis = (pts[1] - pts[0]).normalized()
    u = axis.orthogonal().normalized()
    rows = []
    for j, (q, r) in enumerate(zip(pts, sizes, strict=True)):
        d = (pts[min(j + 1, len(pts) - 1)] - pts[max(j - 1, 0)]).normalized()
        u = axis.rotation_difference(d) @ u
        v = d.cross(u)
        rows.append([q + r * (u * cos(a) + v * sin(a)) for a in angles(n)])
        axis = d
    f.panel(rows, material)


def glove(side):
    right = side < 0
    _steel, _gold, _dark, _bright = dyes()
    tan = paint("Cordovan", (0.117, 0.043, 0.018), 0.027, 0.47, 528)
    umber = paint("Fawn leather", (0.173, 0.072, 0.026), 0.024, 0.51, 680)
    c = V(GRIP if right else REIN)
    axis = V(AXIS) if right else Z
    edge = V(EDGE) if right else V((-0.357, -0.934, 0.0)).normalized()
    inside = axis.cross(edge) * (-side)
    wrist = V(ARMS[side][2])
    gauge = 1.0 if right else 0.89

    # X points to the thumb web, Y towards the guard and Z towards the index.
    def point(x, y, z):
        return c + gauge * (inside * x + edge * y) + axis * z

    def shell(t, w, h, z, x):
        base = point(x, t, z)
        blend = min(1, max(0, (-t - 0.037) / 0.051))
        base = base.lerp(wrist + (t + 0.081) * edge, blend)
        return [base + w * inside * cos(a) - side * h * axis * sin(a) for a in angles(36)]

    f = Forge()
    # The tube runs along edge; the four knuckles land in front of the wrist.
    profiles = [
        (-0.107, 0.007, 0.006, 0, 0),
        (-0.098, 0.044, 0.044, 0, 0),
        (-0.082, 0.042, 0.041, -0.01, -0.003),
        (-0.066, 0.034, 0.041, -0.009, -0.01),
        (-0.048, 0.033, 0.047, -0.005, -0.017),
        (-0.036, 0.027, 0.052, -0.003, -0.024),
        (-0.016, 0.017, 0.051, -0.002, -0.033),
        (0.001, 0.014, 0.044, 0, -0.031),
        (0.006, 0.007, 0.034, 0, -0.03),
    ]
    rows = [shell(*v) for v in profiles]
    f.panel(rows, tan)
    f.finish("Gauntlet • Metacarpal")
    f = Forge()
    for j in range(4):
        z = 0.036 - j * 0.0235
        # The index and little finger wrap at slightly different angles.
        tip = 0.006 * j
        pts = [
            point(-0.034, -0.032, z - 0.002),
            point(-0.038, -0.006, z),
            point(-0.031, 0.016 - tip * 0.35, z + 0.0006),
            point(-0.013, 0.027 - tip * 0.11, z),
            point(0.009, 0.027 - tip * 0.13, z - 0.001),
            point(0.022, 0.012, z - 0.003),
            point(0.024, -0.002, z - 0.004),
            point(0.019, -0.012, z - 0.006),
            point(0.017, -0.013, z - 0.006),
        ]
        r = 0.0119 - 0.00030 * j
        tube(
            f,
            pts,
            [r * v for v in (0.53, 1.05, 1.04, 0.972, 0.91, 0.90, 0.86, 0.62, 0.054)],
            tan if j % 2 else umber,
        )
    f.finish("Gauntlet • Fingers")
    f = Forge()
    # The thumb crosses from the thenar mound over the curled index.
    pts = [
        point(0.003, -0.064, -0.011),
        point(0.013, -0.048, 0.009),
        point(0.022, -0.031, 0.025),
        point(0.026, -0.007, 0.041),
        point(0.031, 0.016, 0.043),
        point(0.026, 0.032, 0.035),
        point(0.013, 0.044, 0.024),
        point(0.004, 0.044, 0.022),
    ]
    tube(f, pts, [0.007, 0.021, 0.021, 0.017, 0.015, 0.014, 0.012, 0.002], umber)
    f.finish("Gauntlet • Thumb")


def saber():
    p, a, e, n = map(V, (GRIP, AXIS, EDGE, FLAT))
    steel, gold, dark, bright = dyes()
    f = Forge()
    lathe(
        f, p, a, [(-0.145, 0.009), (-0.138, 0.017), (-0.092, 0.015), (0.088, 0.0155), (0.106, 0.017)], dark
    )
    for t in seq(18, -0.119, 0.093):
        lathe(f, p, a, [(t - 0.002, 0.015), (t, 0.0166), (t + 0.002, 0.015)], gold)
    lathe(
        f, p, a, [(-0.155, 0.001), (-0.151, 0.019), (-0.137, 0.024), (-0.125, 0.021), (-0.119, 0.015)], gold
    )
    lathe(f, p, a, [(0.082, 0.016), (0.087, 0.021), (0.097, 0.021), (0.106, 0.015)], bright)
    # D bow on the cutting side with enough space to see the whole fist.
    f.pipe(
        [
            p + a * q + e * k
            for q, k in [
                (0.070, -0.086),
                (0.092, -0.072),
                (0.103, -0.027),
                (0.104, 0.055),
                (0.094, 0.080),
                (0.073, 0.093),
                (0.033, 0.095),
                (-0.036, 0.087),
                (-0.096, 0.059),
                (-0.130, 0.025),
                (-0.132, 0.0),
            ]
        ],
        0.0078,
        gold,
        False,
        16,
    )
    f.stud(p + a * 0.07 - e * 0.086, 0.0145, bright)
    for s in (-1, 1):
        disk(f, p + a * 0.099 + s * 0.009 * n, s * n, 0.020)
    f.finish("Lance • shaft and guard")
    f = Forge()
    flat = paint("Mirror polished edge", (0.768, 0.78, 0.803), 0.89, 0.177)

    # Spine is blunt (-u); the long ground bevel tapers to zero on +u.
    def blade(t, u, x):
        r = (0.024 + 0.006 * sin(pi * t) + 0.015 * t**5) * (1 - t**13) ** 0.56
        return p + a * (0.103 + 1.128 * t) + e * (r * u - 0.126 * t**2 - 0.067 * t**5) + n * x * (1 - t**6)

    profile = [
        (-1, -0.003),
        (-0.94, -0.006),
        (-0.7, -0.007),
        (-0.61, -0.005),
        (-0.24, -0.005),
        (-0.16, -0.007),
        (0.47, -0.006),
        (0.60, -0.005),
        (1, 0),
        (0.60, 0.005),
        (0.47, 0.006),
        (-0.16, 0.007),
        (-0.24, 0.005),
        (-0.61, 0.005),
        (-0.7, 0.007),
        (-0.94, 0.006),
        (-1, 0.003),
    ]
    rows = [[blade(t, u, x) for u, x in profile] for t in seq(101, 0, 0.999999)]
    # Sweep x=flat and u=edge in right-handed (flat, -edge, axis) order.
    f.panel(rows, steel)
    f.m.append(flat)
    for j in range(len(rows) - 1):
        for k in (7, 8):
            f.indices[j * len(profile) + k] = len(f.m) - 1
    for s in (-1, 1):
        f.pipe([blade(t, -0.45, 0.0051 * s) for t in seq(62, 0, 0.628)], 0.0017, bright)
    f.finish("Lance • shaft eagle saber")

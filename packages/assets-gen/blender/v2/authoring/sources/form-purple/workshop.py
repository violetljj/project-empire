"""Byzantine military workshops. Metres, forward -Y, +Z up."""

from math import cos, pi, sin, tau

from catalog import themes
from mathutils import Vector as V
from regalia import Forge, X, Z, angles, lathe, paint, seq


def dyes(role):
    global \
        under, \
        tin, \
        brass, \
        bright, \
        crimson, \
        field, \
        ochre, \
        wine, \
        ivory, \
        nut, \
        leather, \
        jet
    under = paint("Basileia / undercloak", (0.045, 0.020, 0.026), 0.02, 0.61)
    tin = paint("Basileia / hammered steel", (0.34, 0.346, 0.334), 0.78, 0.38)
    brass = paint("Basileia / orichalcum", (0.54, 0.255, 0.073), 0.715, 0.42)
    bright = paint("Basileia / tessera", (0.88, 0.555, 0.191), 0.68, 0.35)
    crimson = paint("Basileia / alizarin", (0.41, 0.037, 0.032), 0.01, 0.55, 470)
    field = paint("Basileia / Field blue", (0.045, 0.13, 0.305), 0, 0.68, 500)
    ochre = paint("Basileia / saffron", (0.553, 0.219, 0.046), 0, 0.61, 490)
    wine = paint("Basileia / porphyry", (0.198, 0.026, 0.077), 0, 0.68, 550)
    ivory = paint("Basileia / unbleached linen", (0.73, 0.565, 0.33), 0.01, 0.59)
    nut = paint("Basileia / oiled walnut", (0.050, 0.015, 0.008), 0.02, 0.59)
    leather = paint("Basileia / hide", (0.159, 0.055, 0.023), 0.11, 0.49)
    jet = paint("Basileia / hair", (0.017, 0.008, 0.005), 0, 0.75)


def done(f, name, bone, thick=0):
    ob = f.finish(name, thick)
    ob["joint"] = bone
    return ob


def scales(name, bone, at, cols, tiers, rev=False, loop=False):
    """Each leaf has its own convex face and a dipped rim; relief transfers to the shell."""
    f = Forge()
    curtain = "Apron" in name or "Skirt" in name
    horse = name.startswith(("Saddle", "Barding", "Breast"))
    n = 96 if loop else 97

    def surface(u, v, d):
        if curtain:
            d += 0.008 * cos(tau * cols * u) * (1 - v)
            v += 0.023 * (1 - v) * (1 + cos(tau * cols * u))
        return at(u, v, d)

    def row(v, d=0):
        return [surface(i / 96, v, d) for i in range(n)]

    f.panel([row(v) for v in seq(28)], wine if curtain else under, loop, rev)
    if curtain:
        for j in range(cols):

            def p(x, v, j=j):
                return surface(
                    (j + 0.5 + 0.479 * x) / cols, v + 0.046 * x * x * (1 - v), 0.01
                )

            f.panel(
                [[p(x, v) for x in seq(10, -1, 1)] for v in seq(14)],
                leather if j % 2 else wine,
                False,
                rev,
            )
            f.pipe([p(x, 0.025) for x in seq(10, -1, 1)], 0.005, bright)
            f.pipe([p(0, v) for v in seq(10, 0.185, 0.815)], 0.0028, brass)
            f.stud(p(0, 0.104), 0.009, bright)
    else:
        for j in range(tiers):
            for i in range(cols):

                def leaf(x, t, i=i, j=j):
                    u = (i + 0.5 + 0.478 * x) / cols
                    v = (j + 0.02 + 0.982 * t + 0.33 * x * x * (1 - t)) / tiers
                    return surface(u, v, 0.008 - 0.003 * abs(x) ** 1.33 - 0.004 * t)

                metal = tin if (i + j) % 6 and j != tiers - 1 else brass
                if "Shin" in name:
                    metal = leather if j % 2 else nut
                if horse and (j + i // 3) % 6 == 0:
                    metal = bright
                f.panel(
                    [
                        [leaf(x, t) for x in seq(6, -1, 1)]
                        for t in (0, 0.04, 0.26, 0.74, 1)
                    ],
                    metal,
                    False,
                    rev,
                )
                f.pipe([leaf(x, 0.03) for x in seq(6, -1, 1)], 0.0016, bright, n=5)
                f.stud(leaf(0, 0.76), 0.0035, nut)
    for v, d, r, mat in (
        (0, 0.005, 0.007, crimson),
        (0.045, 0.009, 0.003, bright),
        (1, 0.004, 0.006, brass),
    ):
        f.pipe(row(v, d), r, mat, loop)
    if not loop:
        for u in [0, 1]:
            f.pipe([surface(u, v, 0.005) for v in seq(30)], 0.005, brass)
    return done(f, name, bone, 0.0015)


def medallion(name, bone, center, normal, radius):
    """Enamelled gold disk, four seed pearls and a cloisonné paired leaf."""
    f = Forge()
    normal = normal.normalized()
    x = Z.cross(normal).normalized()
    z = normal.cross(x)

    def p(a, r, d):
        return center + radius * (d * normal + r * (x * cos(a) + z * sin(a)))

    lathe(
        f,
        center,
        normal,
        [
            (d * radius, r * radius)
            for d, r in [
                (-0.27, 0.05),
                (-0.14, 1),
                (0.012, 1),
                (0.05, 0.94),
                (0.065, 0.001),
            ]
        ],
        wine,
    )
    for r, w, m in [(0.98, 0.061, brass), (0.8, 0.029, bright)]:
        f.pipe([p(a, r, 0.059) for a in angles(52)], w * radius, m, True)
    for a in angles(4):
        f.stud(p(a + pi / 4, 0.62, 0.061), 0.087 * radius, ivory)
        f.panel(
            [
                [
                    p(
                        a + x * (0.24 + 0.14 * v),
                        0.17 + 0.59 * v,
                        0.096 + 0.024 * (1 - x * x),
                    )
                    for x in seq(6, -1, 1)
                ]
                for v in seq(5)
            ],
            bright,
            False,
            True,
        )
    f.stud(center + normal * (0.066 * radius), 0.211 * radius, brass)
    done(f, name, bone)


def crown(role, center, labels):
    """Six-spange helmets with riveted eyebrow band, bronze nasal and plume socket."""
    cap, aventail, tuft = labels
    _, _, _, _, _, h, armored = themes[role]
    C = V(center)
    # Veteran changes the posed brow nonlinearly. Derive the fore/aft station
    # from the actual forehead, not from the dress form's eye projection.
    import bpy

    bpy.context.view_layer.update()
    obj = bpy.data.objects.get("M.Body") or bpy.data.objects.get("F.Body")
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    skull = [mesh.matrix_world @ v.co for v in mesh.data.vertices]
    band = [v.y for v in skull if abs(v.z - C.z) < 0.007 and abs(v.x) < 0.105]
    if band:
        C.y = (min(band) + max(band)) * 0.5
    f = Forge()
    metal = role == "Cheira" or armored

    def shape(a, v):
        radius = 0.111 * (1 - v**1.91) ** 0.59 + 0.008 * v
        if not metal:
            radius += 0.019 * sin(pi * v) ** 0.66 + 0.004 * sin(8 * a + 3 * v) * v
        if role == "Toxon":
            radius *= 0.801
        return C + V(
            (
                radius * sin(a),
                -1.19 * radius * cos(a) + 0.012 * v * v,
                0.128 * v + 0.001 * (h - 33) * v**2,
            )
        )

    rows = [[shape(a, v) for a in angles(72)] for v in seq(28)]
    f.panel(rows, tin if metal else wine)
    for i, m, r in [(0, brass, 0.007), (3, bright, 0.004)]:
        f.pipe(rows[i], r, m, True)
    for a in angles(12):
        f.stud(shape(a, 0.056), 0.005, bright)
        if metal:
            f.pipe([shape(a, v) for v in seq(16, 0.1, 1)], 0.004, brass)
    if not metal or role == "Cheira":
        f.pipe(
            rows[2],
            0.006 if role == "Toxon" else 0.015,
            field if not metal else tin,
            True,
            14,
        )
    top = shape(0, 1)
    lathe(
        f,
        top,
        Z,
        [(-0.01, 0.019), (0.001, 0.022), (0.014, 0.017), (0.023, 0.004)],
        brass,
    )
    if armored:
        f.panel(
            [
                [
                    shape(0, 0.045)
                    + V((u * (0.012 - 0.006 * sin(pi * v)), -0.019 * v, -0.081 * v))
                    for u in seq(8, -1, 1)
                ]
                for v in seq(8)
            ],
            brass,
            False,
            True,
        )
    done(f, cap, "head", 0.003)
    if armored:

        def cheek(u, v, d):
            a = 0.65 + u * (tau - 1.3)
            r = 0.136 - 0.031 * v + d
            return C + V(
                (
                    r * sin(a),
                    0.007 - 1.18 * r * cos(a),
                    -0.204 * (1 - v) + 0.011 * v + 0.059 * cos(a) * (1 - v),
                )
            )

        scales(aventail, "head", cheek, 15, 5)
    if role not in ("Klibanos", "Pelekys"):
        return
    f = Forge()
    for j, a in enumerate(angles(19)):

        def q(t, a=a):
            r = 0.011 + 0.034 * sin(pi * t) ** 0.85
            return top + V(
                (
                    r * cos(a),
                    0.294 * t**1.63 - 0.045 * sin(pi * t),
                    0.134 * sin(pi * t**0.73)
                    - 0.083 * t * t
                    + r * sin(a) * sin(pi * t),
                )
            )

        rows = []
        for t in seq(23):
            direction = (q(min(1, t + 0.02)) - q(max(0, t - 0.02))).normalized()
            y = direction.cross(X).normalized()
            rows.append(
                [
                    q(t)
                    + (0.005 + 0.013 * sin(pi * t) ** 0.65) * (X * cos(b) + y * sin(b))
                    for b in angles(8)
                ]
            )
        f.panel(rows, crimson if j % 3 else wine)
    done(f, tuft, "head")

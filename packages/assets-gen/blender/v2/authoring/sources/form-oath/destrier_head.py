"""Equine face: orbital rims, lip line, nostrils, ears and an irregular white star."""

from math import cos, exp, pi, sin, tau

from destrier import D, N, X, face, sample
from destrier_mesh import Sculpt, material
from mathutils import Vector


def dot(m, o, c, x, y, z):
    def p(t, a):
        return c + z * sin((t - 0.5) * 3.127) + cos((t - 0.5) * 3.127) * (x * cos(a) + y * sin(a))

    o.ring(p, 13, 20, m)


def ear(s, ob, bay, lining, black):
    # Rolled outer lip and cupped inner pinna.
    section = [
        (0.0, 0.025, 0.021, 0.00),
        (0.028, 0.030, 0.027, 0.005),
        (0.052, 0.035, 0.029, 0.016),
        (0.084, 0.033, 0.025, 0.029),
        (0.116, 0.023, 0.018, 0.024),
        (0.145, 0.011, 0.009, 0.010),
        (0.157, 0.002, 0.002, 0.000),
    ]
    p = face(0.022, s * 1.6) + Vector((-s * 0.013, -0.018, -0.023))
    v = Vector((s * 0.36, -0.93, 0))
    u = Vector((s * 0.93, 0.36, 0))

    def pos(t, a):
        w, d, f = sample(section, t * 0.157)
        x = sin(a)
        c = cos(a)
        furrow = f * exp(-(((a + pi) % tau - pi) ** 2) / 0.53)
        return (
            p
            + Vector((s * (0.046 * t - 0.013 * t * t), -0.018 * t - 0.037 * t * t, 0.157 * t))
            + u * (w * x)
            + v * (d * c - furrow)
        )

    ob.ring(
        pos,
        30,
        36,
        lambda i, j: black if i > 24 else lining if 6 < i < 23 and (j < 6 or j >= 30) else bay,
    )
    for sign in [-1, 1]:
        ob.path(
            [pos(0.23 + 0.68 * i / 13, sign * 0.868) for i in range(14)],
            lambda t: 0.0003 + 0.00225 * sin(pi * t),
            black,
            7,
        )


def eye(s, ob, shades):
    dark, umber, lid, sclera, iris, pupil, glint = shades
    # The globe meets the lids along a tilted almond, not an exposed ball.
    axial = 0.189
    centre = 1.181
    out = (s * X * 0.915 + N * 0.405).normalized()
    lvl = face(axial, s * centre)
    w = (s * X * 0.405 - N * 0.915).normalized()
    h = -D

    # Blend toward a tangent plane over the eye socket. Inner corner is lower.
    def corner(a, r=1):
        x = cos(a) * 0.0275 * r
        y = sin(a) * r * (0.0137 if sin(a) > 0 else 0.0108) * (1 - 0.29 * cos(a) ** 2)
        return x, y + x * 0.19

    def position(x, y, height):
        return lvl + w * x + h * y + out * height

    def dome(r, a):
        x, y = corner(a, r)
        return position(x, y, 0.009 + 0.008 * (1 - r * r))

    ob.ring(
        lambda t, a: dome(0.002 + 0.998 * t, a),
        16,
        48,
        lambda i, j: sclera if i > 14 and abs(sin(j * tau / 48)) < 0.266 else pupil,
    )
    # A horizontal pupil and an amber limbic ring, under the tear film.
    for rad, m, scale, dy in [
        (0.0118, iris, 0.865, -0.001),
        (0.0089, pupil, 0.449, -0.001),
    ]:

        def irispoint(t, a, rad=rad, scale=scale, dy=dy, m=m):
            x = rad * cos(a) * t
            y = scale * rad * sin(a) * t + dy
            q = y - x * 0.19
            r2 = (x / 0.0275) ** 2 + (
                q / ((0.0137 if q > 0 else 0.0108) * (1 - 0.13 * (x / 0.0118) ** 2))
            ) ** 2
            return position(x, y, 0.01765 - 0.008 * r2 + (0.00075 if m == pupil else 0))

        ob.ring(lambda t, a: irispoint(0.003 + 0.997 * t, a), 9, 36, m)
    # Exterior eyelid folds blend down through the cheek.
    rims = [
        (1, 0.009),
        (1.04, 0.0102),
        (1.13, 0.011),
        (1.21, 0.010),
        (1.39, 0.007),
        (1.51, 0.004),
        (1.61, 0.006),
        (1.78, 0.006),
        (2.03, 0.002),
        (2.52, -0.008),
    ]

    def orbit(r, j, top):
        a = tau * j / 48
        x, y = corner(a, r)
        f = min(1, max(0, (r - 1) / 1.25))
        target = face(axial - y, s * (centre + x / 0.132))
        local = position(x, y, 0)
        return local.lerp(target, f) + out * top

    ob.link(
        [[orbit(r, j, b) for j in range(48)] for r, b in rims],
        lambda i, j: dark if i < 2 else lid if i < 5 else umber,
        lids=False,
    )
    for a, b, sz in [(-0.006, 0.004, 0.0023), (-0.0025, 0.003, 0.00075)]:
        dot(glint, ob, position(a, b, 0.0166), sz * w, sz * h * 0.74, sz * out * 0.75)
    # Soft crease and lower orbital half-rings. The inside corner turns down.
    for sign, r, rad, offset in [
        (-1, 1.89, 0.00185, 0.0025),
        (1, 1.74, 0.0028, 0.0028),
    ]:
        points = []
        for i in range(24):
            angle = sign * (0.512 + 2.2 * i / 23)
            x, y = corner(angle, r)
            pos = face(axial - y, s * (centre + x / 0.132))
            points.append(pos + out * (offset * sin(pi * i / 23) ** 0.75 - 0.002))
        ob.path(points, lambda t, rad=rad: 0.0002 + rad * sin(pi * t), umber, 8, (0, 0, 1))
    # Rake the short lashes up, toward the temple.
    for i in range(17):
        angle = 0.16 + 2.65 * i / 16
        p = dome(1, angle)
        vec = w * 0.003 + h * (0.001 + 0.0025 * sin(angle)) + out * 0.004
        ob.path(
            [p, p + vec * 0.48, p + vec + 0.001 * h],
            lambda t: 0.00062 * (1.1 - t),
            dark,
            5,
        )


def muzzle(s, ob, smoke, lips, deep):
    # Soft nostril with a darker, asymmetric recessed vestibule.
    def rim(r, a, lift):
        x = 0.226 * cos(a) * r * (1 - 0.333 * sin(a))
        y = 0.037 * sin(a) * r + 0.033 * x
        angle = 1.018 + x
        normal = N * cos(angle) + X * s * sin(angle)
        return face(0.529 - y, s * angle) + normal * lift

    rows = [
        (0.004, 0.004),
        (0.25, 0.004),
        (0.56, 0.005),
        (0.70, 0.008),
        (0.79, 0.012),
        (0.88, 0.014),
        (0.99, 0.012),
        (1.07, 0.008),
        (1.28, 0.001),
        (1.49, -0.007),
    ]
    ob.link(
        [[rim(r, tau * j / 44, h) for j in range(44)] for r, h in rows],
        lambda i, j: deep if i < 3 else lips if i < 7 else smoke,
        lids=False,
    )
    # Extend from the anterior lip roll back to the bit.
    for delta, k, m in [
        (0, 0.0029, deep),
        (0.006, 0.0036, lips),
        (-0.005, 0.0027, smoke),
    ]:
        path = []
        for i in range(49):
            u = i / 48
            a = 1.34 + 0.903 * u
            d = 0.596 - 0.084 * u**1.49
            path.append(face(d + delta, s * a) + D * 0.0009 + s * 0.0009 * X)
        ob.path(
            path,
            lambda u, k=k: 0.0001 + k * (0.42 + sin(pi * u) ** 0.59),
            m,
            10,
            (0, 1, 0),
        )
    # Muzzle whiskers.
    for i in range(12):
        a = 0.954 + 0.581 * i / 11
        root = face(0.578 + 0.008 * sin(i * 3), s * a)
        v = 0.013 * s * X + 0.014 * D + 0.006 * N * sin(3 * i)
        ob.path(
            [root - 0.003 * s * X, root + 0.55 * v, root + v],
            lambda t: 0.00038 * (1.15 - t),
            smoke,
            4,
        )


def star(ob, white):
    def mark(i, j):
        t = i / 65
        d = 0.086 + 0.180 * t
        a = (j / 16 - 0.5) * 2
        w = sample(
            [
                (0, 0.005),
                (0.08, 0.13),
                (0.27, 0.30),
                (0.415, 0.241),
                (0.56, 0.115),
                (0.74, 0.074),
                (0.97, 0.009),
                (1, 0.001),
            ],
            t,
        )[0]
        u = (
            a * (w + 0.018 * sin(131 * t + 2 * a) + 0.012 * sin(59 * t - 4 * a))
            + 0.039 * sin(t * 5)
            - 0.045
        )
        return face(d, u) + 0.00072 * N

    ob.link([[mark(i, j) for j in range(17)] for i in range(66)], white, False, False)


def build():
    ob = Sculpt()
    dark = material("Lashes", (0.004, 0.002, 0.002), 0.46)
    umber = material("Orbit", (0.028, 0.010, 0.005), 0.59, 0, 319)
    lid = material("Eyelids", (0.022, 0.010, 0.008), 0.36)
    sclera = material("Sclera", (0.108, 0.068, 0.042), 0.22)
    iris = material("Dark hazel", (0.032, 0.012, 0.005), 0.29)
    pupil = material("Pupil", (0.002, 0.001, 0.0006), 0.27)
    glint = material("Catchlight", (0.62, 0.57, 0.48), 0.15)
    smoke = material("Charcoal", (0.026, 0.019, 0.016), 0.53, 0, 380)
    lips = material("Muzzle", (0.022, 0.016, 0.014), 0.48, 0, 340)
    deep = material("Nostril", (0.0013, 0.0009, 0.0006), 0.99)
    deep.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.055
    velvet = material("Pinna", (0.050, 0.015, 0.007), 0.56, 0, 342)
    lining = material("Inner ear", (0.021, 0.012, 0.009), 0.67)
    white = material("Star", (0.722, 0.649, 0.528), 0.61, 0, 332)
    for s in (-1, 1):
        ear(s, ob, velvet, lining, dark)
        eye(s, ob, (dark, umber, lid, sclera, iris, pupil, glint))
        muzzle(s, ob, smoke, lips, deep)
    star(ob, white)
    ob.emit("Eyes • blaze • ears • muzzle")

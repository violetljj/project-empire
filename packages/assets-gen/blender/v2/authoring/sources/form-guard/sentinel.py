"""Kingdom of the Shield • fitted kettle hat, mail standard, embroidered tabard."""

import itertools
from math import cos, exp, pi, sin, sqrt, tau

import bpy
from mathutils import Vector

from sentinel_arm import sleeves
from sentinel_mail import Forge, angles, mail, paint


def mix(a, b, t):
    return a + (b - a) * t


def finish(joint, function, *args):
    before = set(bpy.context.scene.objects)
    function(*args)
    for ob in set(bpy.context.scene.objects) - before:
        ob["joint"] = joint


def kettle(mat):
    steel, gold, dark, bright = mat
    dome = Forge()

    def p(a, h, r, extra=0):
        return Vector(
            (
                (0.112 * r + extra) * sin(a),
                -0.053 - (0.134 * r + extra) * cos(a),
                h + (0.025 + 0.015 * max(0, r - 1)) * r * cos(a) + 0.014 * max(0, r - 1) + extra * 0.26,
            )
        )

    # Hammered flare: deep rear skirt, a shallower turn above the eyes.
    brim = [
        (1.646, 1.473),
        (1.649, 1.475),
        (1.652, 1.46),
        (1.654, 1.437),
        (1.656, 1.425),
        (1.658, 1.41),
        (1.682, 1.095),
        (1.684, 1.06),
        (1.686, 1.039),
        (1.69, 1.018),
        (1.694, 1.013),
        (1.697, 1.011),
    ]

    def curve(h, r):
        return [p(a, h, r) for a in angles(100)]

    dome.panel([curve(h, r) for h, r in brim], steel)

    def skull(a, t, e=0):
        return p(a, 1.696 + (0.123 + e) * sin(t), 1.011 * cos(t), e * cos(t))

    dome.panel([[skull(a, i * pi / 80.2) for a in angles(100)] for i in range(41)], steel)
    dome.finish("Head | kettle hat", 0.003)
    trim = Forge()
    for i, r, m in [
        (0, 0.004, gold),
        (3, 0.0011, dark),
        (5, 0.0009, bright),
        (9, 0.0014, dark),
        (10, 0.0024, gold),
    ]:
        trim.pipe(curve(*brim[i]), r, m, True)
    for a in angles(20):
        trim.stud(p(a, 1.663, 1.351), 0.0039, gold)
    for a in angles(12):
        trim.stud(p(a, 1.703, 1.012), 0.0031, bright)
    for a in angles(4):
        trim.pipe([skull(a, i * pi / 80, 0.0005) for i in range(41)], 0.0028, dark)
    trim.finish("Head | rolled welt, latten pins")
    crest = Forge()

    def rib(t, u):
        # Constant width strapping continues over the dome to the nape.
        return Vector(
            (
                0.015 * u,
                -0.053 - 0.138 * cos(t) * (1 - 0.009 * u * u),
                1.696 + 0.127 * sin(t) * (1 - 0.009 * u * u) + 0.025 * cos(t),
            )
        )

    rows = [[rib(i * pi / 80, j / 5) for j in range(-5, 6)] for i in range(81)]
    crest.panel(rows, gold, False).finish("Head | sagittal reinforcing strip", 0.002)
    edge = Forge()
    for i in (0, -1):
        edge.pipe([row[i] for row in rows], 0.0017, bright)
    for i in range(9):
        t = 0.1 + i * (pi - 0.2) / 8
        center = rib(t, 0)
        edge.stud(center, 0.0057, dark)
        edge.stud(center + Vector((0, -cos(t), sin(t))) * 0.0019, 0.0052, bright)
    edge.stud(rib(pi / 2, 0), 0.009, gold)
    edge.finish("Head | cap rivets")


def coif(dark):
    # The low row traces the breast and scapulae, then flattens out over the deltoids.
    def cape(a, t):
        c, s = cos(a), sin(a)
        r = 0.201 - 0.10 * t + 0.005 * sin(9 * a + t * 4) * sin(pi * t)
        x = r * s * (1 + 0.11 * c * c * (1 - t))
        y = (
            -0.022
            - 0.024 * t
            - (0.173 - 0.057 * t) * c * (1 + 0.14 * s * s * (1 - t))
            - 0.011 * max(0, -c) ** 2 * (1 - t) ** 2
            + 0.011 * max(0, c) ** 2 * (1 - t) ** 2
        )
        z = (
            mix(1.404 + 0.061 * s * s, 1.53, t)
            + 0.008 * sin(3 * a + 0.7) * sin(pi * t)
            + 0.003 * sin(7 * a + t * 5) * (1 - t)
        )
        return Vector((x, y, z))

    # Ring count shrinks toward the neck. Keep shared boundary at each change.
    def hood(a, t):
        x = (0.101 - 0.005 * t + 0.002 * sin(t * 6) + 0.0022 * sin(10 * a + t * 4) * sin(t * pi / 2)) * sin(
            a
        )
        y = -0.046 - 0.008 * t - (0.116 + 0.009 * t) * cos(a)
        return Vector(
            (x, y, 1.53 + 0.167 * t + 0.018 * cos(a) * t + 0.004 * sin(a * 5 + 4 * t) * sin(t * pi / 2))
        )

    def face(t):
        return 0.763 * sqrt(max(0, 1 - (max(0, 1 - t * 3)) ** 2)) - 0.054 * sin(pi * t)

    base = Forge()
    low = [[cape(a, i / 24) for a in angles(112)] for i in range(25)]
    base.panel(low, dark)
    high = [
        [hood(mix(face(i / 24), tau - face(i / 24), j / 64), i / 24) for j in range(65)] for i in range(25)
    ]
    base.panel(high, dark, False)
    base.finish("Head | padded arming hood", 0.009)
    welt = Forge()
    welt.pipe([row[0] for row in high[::-1]] + [row[-1] for row in high[1:]], 0.0038, dark)
    welt.pipe(low[0], 0.003, dark, True)
    welt.finish("Head | arming cap brim")
    for start, end, n in [(0, 8, 108), (8, 15, 92), (15, 22, 76)]:
        rows = [[cape(a, i / 22) for a in angles(n)] for i in range(start, end)]
        mail("Head | mail standard", rows)
    rows = []
    for i in range(24):
        t = i / 23
        cut = face(t) + 0.018 * (i % 2)
        rows.append([hood(mix(cut, tau - cut, j / 53), t) for j in range(54)])
    mail("Head | mail coif", rows, False)


def tabard(gold):
    blue = paint("Woad", (0.020, 0.033, 0.125), 0, 0.74, 800, 0.24)
    silk = paint("Orphrey", (0.57, 0.317, 0.09), 0.22, 0.52, 410, 0.31)
    linen = paint("Bone-white appliqué", (0.86, 0.72, 0.48), 0, 0.72, 590, 0.22)
    dims = [
        (1.059, 0.174, 0.124, -0.042),
        (1.101, 0.174, 0.124, -0.042),
        (1.109, 0.184, 0.13, -0.042),
        (1.119, 0.187, 0.138, -0.042),
        (1.134, 0.186, 0.137, -0.04),
        (1.16, 0.181, 0.135, -0.039),
        (1.22, 0.19, 0.145, -0.037),
        (1.285, 0.209, 0.158, -0.035),
        (1.317, 0.22, 0.158, -0.033),
        (1.36, 0.226, 0.151, -0.028),
        (1.405, 0.228, 0.145, -0.023),
        (1.46, 0.197, 0.11, -0.025),
        (1.49, 0.162, 0.093, -0.035),
        (1.51, 0.134, 0.084, -0.036),
        (1.52, 0.102, 0.075, -0.034),
    ]

    def cloth(a, z, offset=0):
        for lo, hi in itertools.pairwise(dims):
            if z <= hi[0]:
                break
        rx, ry, y = [mix(lo[i], hi[i], (z - lo[0]) / (hi[0] - lo[0])) for i in (1, 2, 3)]
        d = z - 1.102
        # Side tension below armhole, shallow gathers at the leather belt.
        s, c = sin(a), cos(a)
        wave = sin(13 * a + sin(32 * d) + 0.42) + 0.54 * cos(23 * a - 9 * d) + 0.31 * sin(31 * a + 16 * d)
        fold = wave * (0.005 * exp(-(((d - 0.037) / 0.05) ** 2)) + (0.001 + 0.004 * abs(s) ** 3))
        fold += 0.0019 * exp(-(((d - 0.025) / 0.056) ** 2)) * cos(32 * a - 12 * d)
        fold += 0.0038 * sin(121 * d + 8 * a + 1.9 * sin(4 * a)) * exp(-(((d - 0.024) / 0.04) ** 2))
        gather = min(1, max(0, (z - 1.101) * 83))
        e = offset + fold * gather
        return Vector((s * (rx + e), y - c * (ry + e) * (1 + 0.19 * s * s * gather), z))

    shirt = Forge()
    rows = [[cloth(a, mix(1.059, 1.52, i / 80)) for a in angles(132)] for i in range(81)]
    shirt.panel(rows, blue).finish("Chest | gathered surcoat", 0.004)
    braid = Forge()
    for side in (0, pi):
        for sign in (-1, 1):
            seam = []
            for i in range(55):
                z = 1.075 + 0.419 * i / 54
                a = side + sign * (1.23 - 0.31 * exp(-(((z - 1.324) / 0.138) ** 2)))
                seam.append([cloth(a + t * 0.028, z, 0.0023) for t in (-1, 0, 1)])
            braid.panel(seam, silk, False)
            for j in (0, -1):
                braid.pipe([r[j] for r in seam], 0.0013, gold)
    braid.finish("Chest | cloth of gold braid")
    for side in (0, pi):

        def point(x, z, side=side):
            return cloth(side + x / (0.208 + 0.21 * z), 1.268 + z, 0.0028)

        badge = Forge()
        # Four concave-ended, flaring arms, built directly on the folds.
        badge.panel(
            [[point(i * 0.003, j * 0.003) for i in range(-6, 7)] for j in range(-6, 7)], linen, False
        )
        for k in range(4):
            a = k * pi / 2

            def arm(t, u, a=a):
                x = (0.018 + 0.03 * t**2.75) * u
                y = 0.018 + 0.099 * t + 0.011 * t**4 * u * u
                return point(x * cos(a) - y * sin(a), y * cos(a) + x * sin(a))

            patch = [[arm(i / 28, j / 6) for j in range(-6, 7)] for i in range(29)]
            badge.panel(patch, linen, False)
            for j in (0, -1):
                badge.pipe([p[j] for p in patch], 0.00088, silk)
            badge.pipe(patch[-1], 0.00088, silk)
        badge.finish("Chest | cross pattée")


def beard(body):
    """Place cropped bristles in the actual evaluated chin and upper lip surface."""
    from random import Random

    from mathutils.bvhtree import BVHTree

    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    rng = Random(329)
    colors = [
        paint("Stubble " + str(i), c, 0, 0.68)
        for i, c in enumerate([(0.039, 0.021, 0.014), (0.086, 0.041, 0.022), (0.168, 0.087, 0.041)])
    ]
    brush = Forge()
    for i in range(-55, 56):
        for j in range(75):
            x = (i + rng.random()) * 0.0011
            z = 1.535 + (j + rng.random()) * 0.00112
            d = abs(x)
            lower = z < 1.561 + 0.052 * (min(1, d / 0.056) ** 1.45) + 0.006 * exp(-((d / 0.011) ** 2))
            upper = 1.59 - 0.008 * (d / 0.03) < z < 1.603 - 0.014 * (d / 0.034) ** 2 and d < 0.036
            if not (upper or lower):
                continue
            if rng.random() > 0.89 - 0.15 * (d > 0.04):
                continue
            root, norm, _, _ = bvh.ray_cast(Vector((x, -0.31, z)), Vector((0, 1, 0)), 0.213)
            if root is None or norm.y > -0.1:
                continue
            skew = rng.uniform(-0.37, 0.37) + (0.71 if upper else 0.17) * (1 if x > 0 else -1)
            shaft = (norm * 0.73 + Vector((skew, 0, -1))).normalized()
            root -= norm * 0.00047
            tip = root + shaft * rng.uniform(0.0026, 0.0049)
            r = 0.00038 * rng.uniform(0.65, 1.23)
            u = shaft.orthogonal().normalized() * r
            v = shaft.cross(u)
            rays = (u, v, -u, -v)
            brush.panel([[root + a for a in rays], [tip + a * 0.16 for a in rays]], rng.choice(colors))
    brush.finish("Head | cropped beard")


def outfit(body, rig):
    steel = paint("Polished steel", (0.345, 0.343, 0.375), 0.82, 0.405, 265, 0.34)
    gold = paint("Old gold", (0.54, 0.285, 0.066), 0.76, 0.33)
    dark = paint("Undercoat", (0.041, 0.029, 0.025), 0.16, 0.67, 400)
    bright = paint("Rolled brass", (0.745, 0.465, 0.154), 0.82, 0.26)
    mat = (steel, gold, dark, bright)
    finish("head", beard, body)
    finish("head", kettle, mat)
    finish("neck_01", coif, dark)
    finish("spine_03", tabard, gold)
    for side in ("l", "r"):
        sleeves(rig, side, mat, finish)

"""Articulated shoulder lames, rolled galloons and quilted sleeve shells."""

from math import cos, exp, pi, sin, tau

from mathutils import Vector

from sentinel_mail import Forge, angles, paint


def pauldrons(start, end, s, mat):
    steel, gold, dark, bright = mat
    # Axes of the deltoid, the mantle is tipped in to meet the chest.
    up = (start - end).normalized().lerp(Vector((0, 0, 1)), 0.58).normalized()
    front = Vector((0, -1, 0))
    out = up.cross(front).normalized() * s
    front = out.cross(up).normalized() * s
    core = start + out * 0.001
    armor = Forge()
    trim = Forge()
    for idx in range(3):

        def p(a, t, idx=idx):
            # Upper cap and two graduated lames sliding beneath it.
            b = a * (2.07 - 0.1 * idx - 0.13 * t)
            r = 0.127 - 0.009 * idx
            z = -0.023 - 0.046 * idx + 0.029 * abs(a) ** 2 - 0.012 * (1 - a * a)
            if idx == 0:
                lat = t * 1.568
                h = z * (1 - t) + 0.114 * sin(lat)
                flat = cos(lat) * (0.948 + 0.052 * cos(lat))
            else:
                h = z + 0.065 * t
                flat = 1 - 0.09 * t
            return (
                core
                + out * (r * cos(b) * flat - (0.046 * t * t if not idx else 0))
                + front * ((r + 0.007) * sin(b) * flat)
                + up * h
            )

        steps = 14 if idx else 28
        rows = [[p(i / 36, j / steps) for i in range(-36, 37)] for j in range(steps + 1)]
        armor.panel(rows, steel, False, s > 0)
        for k in (0, -1):
            path = [row[k] for row in rows]
            trim.pipe(path, 0.0045 if not idx else 0.003, gold)
        trim.pipe(rows[0], 0.0045 if not idx else 0.0038, gold)
        trim.pipe(rows[1], 0.0013, bright)
        trim.pipe(rows[2], 0.001, dark)
        for sign in (-1, 1):
            for t in (0.102, 0.31, 0.53, 0.73) if not idx else (0.23,):
                center = p(sign * 0.946, t)
                trim.stud(center, 0.0056, dark)
                trim.stud(center + (center - core + up * 0.05 * idx).normalized() * 0.0018, 0.0052, bright)
            if idx:
                trim.stud(p(sign * 0.64, 0.22), 0.0044, bright)
    armor.finish("Upper arm | overlapping lames", 0.004)
    trim.finish("Upper arm | brass caulking")


def frame(start, end, s):
    axis = (start - end).normalized()
    x = Vector((s, 0, 0))
    u = (x - axis * x.dot(axis)).normalized()
    v = axis.cross(u)
    return axis, lambda a: u * cos(a) + v * sin(a)


def sleeve(start, end, s, quilt):
    _axis, normal = frame(start, end, s)

    def point(a, t):
        p = end.lerp(start, t)
        w = 0.073 + 0.013 * t + 0.004 * sin(t * pi)
        if t < 0:
            w += 0.045 * t
        if t > 0.97:
            w -= 0.16 * (t - 0.97)
        w += 0.0056 * sin(30 * t + 1.6 * sin(2 * a + 5 * t) + 0.8 * cos(3 * a - 5 * t))
        w += 0.0028 * sin(47 * t - 0.6 * sin(a * 5) - 1.4 * cos(a * 2))
        w += 0.0015 * cos(7 * a + 12 * t)
        # Diamond stitching pressed into two layers of wool.
        for bias in (-1, 1):
            w -= 0.0022 * exp(-8 * (1 - cos(a * 10 + bias * t * 33)))
        return p + normal(a) * w

    rows = [[point(a, -0.195 + i * 1.335 / 90) for a in angles(96)] for i in range(91)]
    Forge().panel(rows, quilt).finish("Upper arm | gambeson", 0.003)
    threads = Forge()
    yarn = paint("Flax thread", (0.032, 0.021, 0.014), 0, 0.74)
    for sign in (-1, 1):
        for j in range(10):
            run = []
            for i in range(58):
                t = -0.06 + i * 0.012
                a = (j * tau - sign * 33 * t) / 10
                run.append(point(a, t) + normal(a) * 0.00145)
            threads.pipe(run, 0.00079, yarn, n=5)
    threads.finish("Upper arm | quilting seams")


def cuff(start, end, s, mat, quilt):
    steel, gold, dark, bright = mat
    axis, normal = frame(start, end, s)
    leather = paint("Buckskin", (0.131, 0.049, 0.022), 0, 0.58, 420)

    def roll(t, a):
        r = (
            0.049
            + 0.018 * t
            + 0.009 * sin(t * pi)
            + 0.0058 * sin(t * 30 + 1.61 * cos(3 * a + 3 * t))
            + 0.0022 * cos(51 * t + 1.4 * sin(a * 4))
        )
        r = min(r, 0.039 + 0.031 * t + 0.35 * max(0, t - 0.795))
        return end.lerp(start, t) + normal(a) * r

    rows = [[roll(0.12 + 1.05 * j / 65, a) for a in angles(72)] for j in range(66)]
    Forge().panel(rows, quilt).finish("Forearm | bunched sleeve", 0.003)

    def base(a, t, off=0):
        h = -0.008 + t * (0.204 + 0.014 * cos(a))
        r = 0.046 + 0.027 * t + 0.004 * sin(t * pi) - 0.001 * sin(3 * t * pi)
        return end + axis * h + normal(a) * (r + off)

    glove = Forge()
    glove.panel([[base(a, m / 16) for a in angles(64)] for m in range(17)], leather)
    glove.finish("Forearm | leather backing", 0.004)
    bindings = Forge()
    for m in (0.122, 0.836):
        rows = [[base(a, m + j / 50, 0.002) for a in angles(64)] for j in range(-2, 3)]
        bindings.panel(rows, dark)
        for i in (-1, 0):
            bindings.pipe(rows[i], 0.0016, leather, True)
        for a in (pi - 0.14, pi + 0.14):
            bindings.stud(base(a, m, 0.002), 0.0036, bright)
        buckle = [
            base(a, m + t, 0.0045)
            for a, t in [
                (pi - 0.175, -0.061),
                (pi + 0.175, -0.061),
                (pi + 0.175, 0.061),
                (pi - 0.175, 0.061),
            ]
        ]
        bindings.pipe(buckle, 0.00195, gold, True)
        bindings.pipe([base(pi, m - 0.057, 0.005), base(pi, m + 0.021, 0.005)], 0.00153, bright)
    for m in (0.01, 0.98):
        bindings.pipe([base(a, m, 0.002) for a in angles(72)], 0.0034, dark, True)
    bindings.finish("Forearm | buckled bands")

    def plate(a, t):
        return base(a * 2.103, 0.063 + 0.878 * t - 0.061 * t**5 * a * a, 0.005 + 0.005 * exp(-abs(a) * 12))

    rows = [[plate(i / 28, j / 24) for i in range(-28, 29)] for j in range(25)]
    Forge().panel(rows, steel, False).finish("Forearm | fluted vambrace", 0.003)
    braid = Forge()
    for i in (-1, 0):
        braid.pipe(rows[i], 0.0037, gold)
        braid.pipe([r[i] for r in rows], 0.0027, gold)
    braid.pipe([r[28] for r in rows], 0.0013, bright)
    for sign in (-1, 1):
        for t in (0.075, 0.928):
            for a in (0.61, 0.936):
                q = plate(sign * a, t)
                braid.stud(q, 0.005, dark)
                braid.stud(q + normal(sign * a * 2.103) * 0.002, 0.0047, bright)
    braid.finish("Forearm | reinforcing ribs")


def sleeves(rig, side, mat, finish):
    upper = "upperarm_" + side
    lower = "lowerarm_" + side
    s = 1 if side == "l" else -1

    def joint(name):
        return rig.matrix_world @ rig.pose.bones[name].head

    start, mid, end = joint(upper), joint(lower), joint("hand_" + side)
    quilt = paint("Charcoal wool", (0.068, 0.054, 0.045), 0, 0.8, 510, 0.25)
    finish(upper, sleeve, start, mid, s, quilt)
    finish(upper, pauldrons, start, mid, s, mat)
    finish(lower, cuff, mid, end, s, mat, quilt)

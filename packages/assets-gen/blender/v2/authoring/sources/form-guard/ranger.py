"""Blue cross field archer. Coordinates in the standing posture's metric frame."""

import itertools
from math import cos, exp, pi, sin, sqrt, tau

from ranger_kit import Maker, V, X, Y, lin, palette, quiver


def profile(rows, z):
    for i, (a, b) in enumerate(itertools.pairwise(rows)):
        if z <= b[0]:
            t = max(0, (z - a[0]) / (b[0] - a[0]))
            before = rows[max(0, i - 1)]
            after = rows[min(len(rows) - 1, i + 2)]
            return [
                (1 - t) * (1 - t) * ((1 + 2 * t) * u + t * 0.5 * (v - p))
                + t * t * ((3 - 2 * t) * v - (1 - t) * 0.5 * (q - u))
                for p, u, v, q in zip(before[1:], a[1:], b[1:], after[1:])
            ]
    return rows[-1][1:]


def buckle(q, p, horiz, vert, w, h, r):
    def loc(x, y):
        return p + x * horiz + y * vert

    path = []
    for i in range(4):
        a = i * pi / 2
        center = loc((w - r) * cos(a + pi / 4) * sqrt(2), (h - r) * sin(a + pi / 4) * sqrt(2))
        path.extend([center + r * (cos(s) * horiz + sin(s) * vert) for s in lin(4, a, a + pi / 2)])
    q.tube(path, 0.00255, "brass", 8, True)
    q.tube([loc(0, -h), loc(0, h)], 0.0018, "brass")
    q.tube([loc(0, 0), loc(w, 0)], 0.0019, "gilt")


def bodice(colors):
    q = Maker(colors)
    silhouette = [
        (0.907, 0.207, 0.154, -0.033),
        (0.971, 0.182, 0.134, -0.046),
        (1.028, 0.155, 0.119, -0.055),
        (1.06, 0.147, 0.115, -0.055),
        (1.113, 0.145, 0.115, -0.053),
        (1.161, 0.151, 0.122, -0.05),
        (1.217, 0.16, 0.134, -0.047),
        (1.252, 0.162, 0.128, -0.044),
        (1.29, 0.17, 0.112, -0.04),
        (1.34, 0.182, 0.092, -0.035),
        (1.376, 0.088, 0.064, -0.024),
    ]

    def opening(z):
        return 0.039 + 0.139 * max(0, (1.051 - z) / 0.14) ** 1.72 + 0.207 * max(0, (z - 1.278) / 0.1) ** 1.2

    def jerkin(a, z, d=0, quilt=True):
        u, v, y = profile(silhouette, z)
        if quilt:
            b = pi * z / 0.072
            up = abs(sin(a * 9 + b))
            down = abs(sin(a * 9 - b))
            d += 0.0044 * (up * down) ** 0.36 - 0.0022 * (exp(-25 * up * up) + exp(-25 * down * down))
        return V(((u + d) * sin(a), y - (v + d) * cos(a), z + 0.0034 * sin(5 * a + z * 7)))

    q.grid(
        [[jerkin(a, z, -0.004, False) for a in lin(60, 0, tau)[:-1]] for z in lin(22, 0.912, 1.371)],
        "burnt",
        True,
    )
    for side in (-1, 1):

        def row(t, z):
            return opening(z) + (pi - opening(z)) * t

        steps = lin(108)
        if side < 0:
            steps.reverse()
        q.grid([[jerkin(side * row(t, z), z) for t in steps] for z in lin(84, 0.907, 1.376)], "doe")
        for offset, r, m in ((0, 0.005, "cord"), (0.095, 0.003, "hide"), (0.125, 0.00125, "flax")):
            q.tube(
                [jerkin(side * (opening(z) + offset), z, 0.003, False) for z in lin(46, 0.907, 1.359)], r, m
            )
        q.grid(
            [
                [jerkin(side * (opening(z) + t * 0.105), z, 0.0035, False) for t in lin(3)]
                for z in lin(38, 0.907, 1.359)
            ],
            "burnt",
        )
        for z in (0.91, 0.918):
            q.tube(
                [jerkin(side * row(t, z), z, 0.0045, False) for t in steps],
                0.0039 if z < 0.914 else 0.00185,
                "cord",
            )
        q.tube([jerkin(side * 1.38, z, 0.004, False) for z in lin(24, 0.91, 1.34)], 0.0038, "hide")
    # Brass eyelets, waxed crossed lacing and double topstitch.
    heights = lin(6, 1.093, 1.296)
    for z in heights:
        for side in (-1, 1):
            p = jerkin(side * (opening(z) + 0.052), z, 0.003, False)
            q.button(p, -Y, 0.0067)
            q.button(p - 0.003 * Y, -Y, 0.0038, "burnt")
    for a, b in itertools.pairwise(heights):
        for s in (-1, 1):

            def lace(t, a=a, b=b, s=s):
                z = a + t * (b - a)
                return jerkin(
                    s * (1 - 2 * t) * (opening(z) + 0.052),
                    z,
                    0.007 + (0.0045 + s * 0.003) * sin(pi * t),
                    False,
                )

            q.tube([lace(t) for t in lin(10)], 0.0024, "cord", 7)

    # Baldric, sunk into the waist belt. The outer edge stands proud of the chest.
    def sling(t, x, h=0):
        z = 1.048 + 0.311 * t - 0.68 * x
        a = -1.35 + 2.232 * t + 0.241 * sin(pi * t) + x / 0.144
        k = max(0.0, min(1.0, (z - 1.055) / 0.043))
        rise = k * k * (3 - 2 * k)
        return jerkin(a, z, h - 0.002 + rise * (0.019 + 0.005 * sin(t * pi)), False)

    q.grid(
        [
            [
                sling(t, x, k)
                for x, k in [
                    (-0.021, -0.007),
                    (-0.022, -0.001),
                    (-0.02, 0.001),
                    *((edge, 0.001) for edge in lin(8, -0.02, 0.02)[1:]),
                    (0.022, -0.001),
                    (0.021, -0.007),
                    (-0.021, -0.007),
                ]
            ]
            for t in lin(52)
        ],
        "hide",
    )
    for s in (-1, 1):
        q.tube([sling(t, s * 0.019, 0.001) for t in lin(55)], 0.00185, "cord")
        for i in range(38):
            q.tube([sling(t, s * 0.015, 0.0014) for t in (i / 38, (i + 0.58) / 38)], 0.00073, "flax", 5)
    t = 0.62
    n = (sling(t, 0.003) - sling(t, -0.003)).normalized()
    v = (sling(t + 0.01, 0) - sling(t - 0.01, 0)).normalized()
    buckle(q, sling(t, 0, 0.005), n, v, 0.0255, 0.02, 0.007)
    for t in (0.36, 0.4, 0.44):
        q.button(sling(t, 0, 0.001), -Y, 0.0034)
    q.finish("Ranger | diamond gambeson")["joint"] = "spine_02"


def mantle(colors):
    q = Maker(colors)

    def hem(a):
        # Clasp at front, falling to a low point at center back.
        return (
            1.333
            - 0.167 * abs(sin(a)) ** 0.92
            - 0.228 * max(0, -cos(a)) ** 2
            + 0.148 * max(0, -cos(a)) * abs(sin(a))
        )

    def silk(a, t, h=0):
        s, c = sin(a), cos(a)
        # Bias gathers run outwards from a tight keyhole neckline.
        pleat = (
            0.0049 * sin(14 * a + 2 * t) + 0.0023 * sin(22 * a - 2.7 * t) + 0.006 * sin(7 * a + 1.2 * t)
        ) * sin(pi * t * 0.96)
        x = 0.073 + 0.149 * (1 - (1 - t) ** 3) + 0.073 * t + 0.011 * max(0, s) ** 3 * t
        depth = 0.076 + 0.056 * (1 - (1 - t) ** 3) + (0.051 - 0.032 * c**14 if c > 0 else 0.022) * t
        y = -0.023 - c * (depth + h + pleat)
        z = (
            1.367
            + 0.05 * s * s
            + 0.024 * max(0, -c)
            + (hem(a) - 1.367 - 0.05 * s * s - 0.024 * max(0, -c)) * (0.31 * t + 0.69 * t * t)
            + 0.005 * sin(8 * a + 1) * t
        )
        return V((s * (x + pleat + h), y, z + 0.008 * s * s * sin(t * pi)))

    ring = lin(144, -pi, pi)[:-1]
    q.grid([[silk(a, t) for a in ring] for t in lin(38, 1, 0)], "woad", True)
    q.grid([[silk(a, t, -0.0065) for a in ring] for t in lin(28)], "velvet", True)
    q.grid([[silk(a, 1, h) for a in ring] for h in (-0.0065, 0)], "brass", True)
    for t, h, r, m in [
        (1, -0.002, 0.004, "brass"),
        (0.98, 0.0, 0.002, "gilt"),
        (0.962, 0, 0.00135, "flax"),
    ]:
        q.tube([silk(a, t, h) for a in ring], r, m, 8, True)
    q.cross(lambda x, z: silk(-0.79 + x - 0.35 * z, 0.692 - z + 0.187 * x, 0.0028), 0.248, 0.22)
    q.cross(lambda x, z: silk(pi - 0.254 + x, 0.649 - z, 0.003), 0.235, 0.206)
    # The hood is cut as one returned surface with softened overlapping ridges.
    folds = [
        (0.0, 0.125, 0.107, 0.005),
        (0.009, 0.167, 0.115, 0.002),
        (0.017, 0.181, 0.124, 0.004),
        (0.028, 0.182, 0.128, 0.003),
        (0.042, 0.173, 0.121, 0.003),
        (0.050, 0.141, 0.108, 0.004),
        (0.059, 0.148, 0.12, 0.005),
        (0.069, 0.15, 0.12, 0.003),
        (0.078, 0.141, 0.117, 0.004),
        (0.091, 0.112, 0.091, 0.004),
        (0.096, 0.12, 0.098, 0.003),
        (0.104, 0.116, 0.091, 0.002),
        (0.111, 0.099, 0.087, 0.002),
        (0.113, 0.072, 0.069, 0.0),
        (0.105, 0.063, 0.061, 0.0),
        (0.055, 0.047, 0.047, 0.0),
    ]

    def hood(row, a):
        t, x, r, k = row
        f = k * cos(6 * a + t * 26) + 0.0018 * sin(a * 11)
        front = cos(a)
        sag = 0.046 * max(0, front) ** 2 + 0.038 * max(0, -front) ** 3
        z = (
            1.379
            + 0.77 * t
            - sag * (1 - 0.03 * t / 0.113)
            + 0.005 * sin(3 * a + 39 * t)
            + 0.005 * sin(a + 45 * t)
        )
        return V(((x + f) * sin(a), -0.023 - (r + f + 0.026 * max(0, 1 - t / 0.1)) * front, z))

    # Two passes round the returned selvage without inflating the whole hood.
    for _ in range(2):
        folds = (
            [folds[0]]
            + [
                tuple((1 - u) * k + u * l for k, l in zip(row, nextrow))
                for row, nextrow in itertools.pairwise(folds)
                for u in (0.24, 0.76)
            ]
            + [folds[-1]]
        )
    q.grid([[hood(row, a) for a in ring] for row in folds], "woad", True)
    pin = V((0, -0.182, 1.332))
    q.spin(
        pin,
        -Y,
        [(-0.065, 0.013), (-0.008, 0.017), (-0.005, 0.025), (0.001, 0.024), (0.003, 0.021)],
        "burnt",
        40,
    )
    q.button(pin, -Y, 0.0215)
    q.spin(pin, -Y, [(0.006, 0.021), (0.009, 0.021), (0.011, 0.018), (0.009, 0.015)], "gilt", 40, False)
    q.button(pin - 0.008 * Y, -Y, 0.012, "brass")
    q.button(pin - 0.014 * Y, -Y, 0.005, "gilt")
    q.finish("Ranger | cross and mantle")["joint"] = "spine_03"


def sleeve(colors, rig, side, s):
    q = Maker(colors)
    top = rig.pose.bones["upperarm_" + side].head.copy()
    elbow = rig.pose.bones["lowerarm_" + side].head.copy()
    wrist = rig.pose.bones["hand_" + side].head.copy()
    upper = (elbow - top).normalized()
    lower = (wrist - elbow).normalized()
    ring = lin(40, 0, tau)[:-1]

    def frame(d):
        # Angle 0 on the outer side of each arm
        v = d.cross(X).normalized()
        u = v.cross(d)
        return u, v

    u, v = frame(upper)

    def linen(t, a):
        angle = t * 31 + 1.12 * sin(2 * a + 6 * t) + 0.87 * cos(3 * a - t * 4)
        fold = 0.0056 * sin(angle) + 0.0018 * sin(angle * 2 + 0.7)
        radius = (
            0.061
            - 0.009 * t
            + fold * min(1, 1.3 * t)
            + 0.002 * sin(a * 7 + t * 13)
            + 0.004 * exp(-51 * (0.78 - t) ** 2)
        )
        if t < 0.2:
            radius *= 0.65 + 1.75 * t
        if t > 0.96:
            radius *= sqrt(1.0 - min(1.0, (t - 0.96) / 0.221) ** 2)
        return top.lerp(elbow, t) + radius * (u * cos(a) + v * sin(a))

    q.grid([[linen(t, a) for a in ring] for t in lin(52, -0.09, 1.18)], "amber", True, True)
    q.tube([linen(t, 0.36 if s > 0 else pi - 0.36) for t in lin(40, 0.05, 0.925)], 0.0016, "flax")
    q.finish("Ranger | gathered ochre " + side)["joint"] = "upperarm_" + side
    q = Maker(colors)
    u, v = frame(lower)

    def vambrace(t, a, h=0):
        r = 0.0515 - 0.02 * t + 0.0051 * sin(pi * t)
        return elbow.lerp(wrist, t) + (r + h) * (u * cos(a) + v * sin(a))

    def cuff(t, a):
        z = t * 44 + 1.29 * sin(a * 2)
        return vambrace(
            t,
            a,
            0.0044 + 0.0038 * sin(z) + 0.0011 * sin(a * 9 + t * 10) - 0.009 * exp(-800 * (t - 0.227) ** 2),
        )

    q.grid([[cuff(t, a) for a in ring] for t in lin(21, -0.131, 0.225)], "amber", True, True)
    q.grid(
        [
            [vambrace(t, a, h) for a in ring]
            for t, h in [
                (0.19, -0.009),
                (0.184, 0.006),
                (0.195, 0.007),
                (0.223, 0.004),
                (0.442, 0.002),
                (0.63, 0.0015),
                (0.896, 0.002),
                (0.981, 0.004),
                (0.995, 0.001),
                (0.989, -0.005),
            ]
        ],
        "burnt",
        True,
        True,
    )
    for t in (0.209, 0.24, 0.942, 0.972):
        q.tube([vambrace(t, a, 0.0037) for a in ring], 0.0014, "cord", 7, True)
    for a in (pi * 0.5, pi * 1.5):
        q.tube([vambrace(t, a, 0.0029) for t in lin(20, 0.232, 0.95)], 0.00135, "cord")
    for t in (0.379, 0.742):
        q.grid(
            [
                [vambrace(t + f, a, h) for a in ring]
                for f, h in [
                    (-0.058, 0.001),
                    (-0.053, 0.006),
                    (-0.047, 0.007),
                    (0.047, 0.007),
                    (0.053, 0.006),
                    (0.058, 0.001),
                ]
            ],
            "doe",
            True,
        )
        for j in (-1, 1):
            q.tube([vambrace(t + j * 0.042, a, 0.007) for a in ring], 0.0011, "cord", 6, True)
        a = 0.63 if s > 0 else pi - 1.05
        tangent = -sin(a) * u + cos(a) * v
        buckle(q, vambrace(t, a, 0.009), tangent, lower, 0.012, 0.013, 0.004)
        for j in range(3):
            hole = a + s * (0.527 + 0.196 * j)
            q.button(vambrace(t, hole, 0.007), u * cos(hole) + v * sin(hole), 0.0019, "burnt")
    q.finish("Ranger | grained bracer " + side)["joint"] = "lowerarm_" + side


def outfit(body, rig):
    colors = palette()
    bodice(colors)
    sleeve(colors, rig, "l", 1)
    sleeve(colors, rig, "r", -1)
    mantle(colors)
    quiver(colors)

"""Tailored slashed velvet cap, two unpaired flights and a swallow yoke."""

from math import cos, exp, pi, sin, tau

from greaves_craft import material
from heraldbow_arms import part
from ranger import profile
from ranger_kit import Maker, V, X, Y, Z, lin, palette


def dyes():
    m = palette()
    m.update(
        field=material("Martin / field", (0.021, 0.076, 0.207), 0.74),
        ink=material("Martin / ink", (0.016, 0.023, 0.04), 0.52),
        cream=material("Martin / linen", (0.69, 0.571, 0.372), 0.79),
        wax=material("Martin / wax", (0.34, 0.037, 0.012), 0.37),
        curl=material("Martin / curls", (0.038, 0.014, 0.008), 0.56),
    )
    m["amber"] = m["cream"]
    return m


def bill(m):
    q = Maker(m)
    angles = lin(116, 0, tau)[:-1]

    def crown(a, t, h=0):
        w, b, z = profile(
            [
                (0, 0.106, 0.132, 1.585),
                (0.228, 0.112, 0.134, 1.636),
                (0.411, 0.146, 0.152, 1.659),
                (0.633, 0.147, 0.145, 1.707),
                (0.878, 0.092, 0.093, 1.745),
                (1, 0.001, 0.002, 1.757),
            ],
            t,
        )
        fold = (0.007 * sin(10 * a + t * 3) + 0.004 * cos(18 * a - 2 * t)) * sin(pi * t)
        tip = 0.036 * sin(a) * (1 - t) + 0.016 * cos(a) ** 3
        return V(
            (
                (w + h + fold) * sin(a) - 0.052 * t,
                -0.027 - (b + h + fold) * cos(a),
                z + tip * (1 - t) + 0.017 * sin(a) * sin(pi * t),
            )
        )

    q.grid([[crown(a, t) for a in angles] for t in lin(53)], "field", True, True)
    part(q, "Cap", "head")
    q = Maker(m)
    for i in range(8):
        q.tube([crown(i * pi / 4, t, 0.0011) for t in lin(40, 0.29, 0.999)], 0.0019, "ink", 8)
    q.grid([[crown(a, t, 0.008) for a in angles] for t in lin(16, -0.015, 0.32)], "ink", True)
    for t in [0, 0.044, 0.285, 0.32]:
        q.tube([crown(a, t, 0.009) for a in angles], 0.0024, "gilt", 8, True)
    for a in lin(36, 0, tau)[:-1]:
        q.button(crown(a, 0.162, 0.007), V((sin(a), -cos(a), 0.06)), 0.005, "brass")
    part(q, "Fillet", "head")
    q = Maker(m)
    root = crown(0.93, 0.246, 0.01)
    for i in range(2):

        def quill(t, i=i):
            return root + V(
                (
                    (0.209 + 0.039 * i) * t,
                    0.071 * t,
                    0.037 * t + (0.106 - 0.074 * i) * sin(t * 1.92) + 0.042 * t * t * (1 - i),
                )
            )

        def blade(t, u, i=i):
            cut = 1 - 0.51 * sum(
                exp(-(((t - x - 0.075 * u) / 0.012) ** 2))
                for x in [0.23, 0.344, 0.367, 0.468, 0.608, 0.814]
            )
            w = sin(pi * t) ** 0.78 * (0.034 - 0.006 * i) * cut * u
            return quill(t) + V((-0.66 * w, -0.009 * u * u * sin(t * pi), w))

        for side in [-1, 1]:
            q.grid(
                [
                    [blade(t, u) + Y * (0.0008 * side) for t in lin(110, 0.001, 0.999)]
                    for u in lin(8, -1, 1)[::-side]
                ],
                "ivory" if not i else "cream",
            )
        q.tube([quill(t) - 0.002 * Y for t in lin(54)], 0.002, "brass", 8)
        for t in lin(27, 0.08, 0.854):
            for s in [-1, 1]:
                q.tube(
                    [blade(t + 0.08 * u, u * s) - Y * 0.0012 for u in lin(7)],
                    0.0007,
                    "cream" if not i else "ivory",
                )
    part(q, "Flights", "head")
    q = Maker(m)
    d = V((0.71, -0.69, 0))
    q.button(root, d, 0.035, "gilt")
    q.button(root + 0.007 * d, d, 0.029, "ink")
    q.button(root + 0.024 * d, d, 0.018, "wax")
    for a in lin(14, 0, tau)[:-1]:
        q.button(root + 0.012 * d + 0.025 * (Z * cos(a) + Z.cross(d) * sin(a)), d, 0.0038, "gilt")
    part(q, "Seal", "head")


def curls(m):
    q = Maker(m)
    for j in range(19):
        a = 0.813 + j * (tau - 1.626) / 18
        direction = V((sin(a), -cos(a), 0))
        lateral = Z.cross(direction)

        def lock(t, a=a, direction=direction, lateral=lateral):
            length = 0.191 + 0.019 * sin(5 * a) - 0.056 * cos(a)
            return (
                V((0.083 * sin(a), -0.025 - 0.116 * cos(a), 1.64 - t * length))
                + direction * (-0.019 * (1 - t) ** 4 + 0.013 * sin(3 * t) + 0.009 * sin(8 * t + a))
                + 0.009 * lateral * cos(t * 6 + 5 * a)
            )

        def point(t, u, direction=direction, lateral=lateral):
            return lock(t) + (0.021 * (1 - 0.96 * t**6)) * (lateral * sin(u) + direction * cos(u))

        q.grid([[point(t, u) for u in lin(16, 0, tau)[:-1]] for t in lin(28, 1, 0)], "curl", True, True)
        for k in [0.14, 0.47, -0.61]:
            q.tube([point(t, k + 0.32 * sin(t * 4)) for t in lin(23, 0.04, 0.889)], 0.00081, "hide")
    part(q, "Locks", "head")


def mantle(m):
    def shoulder(a, t, h=0):
        s, c = sin(a), cos(a)
        w, b, z = profile(
            [
                (0, 0.067, 0.081, 1.425),
                (0.25, 0.16, 0.127, 1.399),
                (0.51, 0.224, 0.158, 1.358),
                (0.72, 0.266, 0.168, 1.303),
                (1, 0.287, 0.178, 1.251),
            ],
            t,
        )
        fold = t * (0.005 * sin(10 * a + t * 3) + 0.003 * cos(16 * a - t * 4))
        z += t * t * (-0.075 * abs(c) ** 6 - 0.068 * abs(s) ** 5 + 0.011 * sin(4 * a))
        b += t * (0.018 * max(0, c) ** 6 - 0.03 * max(0, s) ** 2)
        return V(((w + h + fold) * s, -0.027 - (b + h + fold) * c, z))

    ring = lin(160, 0, tau)[:-1]
    q = Maker(m)
    q.grid([[shoulder(a, t) for a in ring] for t in lin(52, 1, 0)], "field", True)
    q.grid([[shoulder(a, t, -0.006) for a in ring] for t in lin(31)], "ink", True)
    part(q, "Yoke")
    q = Maker(m)
    for lo, hi, key in [(0.01, 0.119, "ink"), (0.755, 0.832, "cream"), (0.926, 1, "brass")]:
        q.grid([[shoulder(a, t, 0.002) for a in ring] for t in lin(6, hi, lo)], key, True)
        for t in [lo, hi]:
            q.tube([shoulder(a, t, 0.003) for a in ring], 0.003, "gilt", 8, True)
    for a in lin(48, 0, tau)[:-1]:
        q.button(shoulder(a, 0.885, 0.002), V((sin(a), -cos(a), 0.32)), 0.0032, "gilt")
    part(q, "Yoke trim")
    q = Maker(m)
    axis = V((0, -0.86, 0.51))
    p = shoulder(0, 0.49, 0.002)
    q.button(p, axis, 0.054, "brass")
    q.button(p + 0.016 * axis, axis, 0.045, "ink")
    q.cross(lambda x, z: p + axis * 0.045 + X * x + axis.cross(X) * z, 0.033, 0.033)
    for s in [-1, 1]:
        for j in range(2):
            q.tube(
                [
                    shoulder(s * (0.21 + t * 0.887), 0.43 + 0.056 * j + 0.14 * sin(pi * t), 0.007)
                    for t in lin(32)
                ],
                0.0029,
                "gilt",
            )
        q.button(shoulder(s * 1.11, 0.464, 0.005), V((s * 0.66, -0.48, 0.61)), 0.024, "gilt")
    part(q, "Clasp")


def tunic(m):
    def body(a, t, h=0):
        w, b, y = profile(
            [
                (0, 0.201, 0.15, -0.042),
                (0.17, 0.191, 0.139, -0.046),
                (0.388, 0.144, 0.114, -0.052),
                (0.52, 0.147, 0.114, -0.051),
                (0.69, 0.166, 0.139, -0.048),
                (0.84, 0.176, 0.122, -0.038),
                (1, 0.13, 0.09, -0.033),
            ],
            t,
        )
        r = (
            0.003 * cos(13 * a + t * 5)
            + 0.002 * cos(21 * a - t * 4)
            + 0.004 * sin(16 * a) * (1 - t) ** 4
        )
        return V(
            (
                (w + h + r) * sin(a),
                y - (b + h + r) * cos(a),
                0.874 + 0.491 * t + 0.004 * sin(a * 5 + t * 4),
            )
        )

    q = Maker(m)
    ring = lin(140, 0, tau)[:-1]
    q.grid([[body(a, t) for a in ring] for t in lin(58)], "cream", True)
    for a in [-0.91, 0.91, -1.56, 1.56, pi]:
        q.tube([body(a, t, 0.0008) for t in lin(44)], 0.0021, "burnt", 8)
    part(q, "Doublet", "spine_02")

    def tab(u, t, h=0):
        return body(u * (0.515 + 0.24 * t), t, 0.005 + h) - Z * (0.047 * (1 - abs(u)) * (1 - t) ** 5)

    q = Maker(m)
    q.grid([[tab(u, t) for u in lin(52, -1, 1)] for t in lin(51)], "field")
    part(q, "Tab", "spine_02")
    q = Maker(m)
    for s in [-1, 1]:
        q.tube([tab(s, t, 0.002) for t in lin(41)], 0.004, "gilt", 8)
        for t in lin(22, 0.02, 0.79):
            q.button(tab(0.91 * s, t, 0.002), V((s * 0.41, -0.96, 0)), 0.0032, "brass")
    for t in [0.164, 0.503]:
        q.grid(
            [[tab(u, t + 0.096 * abs(u) + v, 0.003) for u in lin(40, -1, 1)] for v in lin(4, 0, 0.052)],
            "cream",
        )
    q.tube([tab(u, 0.007, 0.002) for u in lin(42, -1, 1)], 0.004, "gilt")
    part(q, "Chevron", "spine_02")


def gaiter(m, rig, side):
    q = Maker(m)
    bone = "calf_" + side
    shin = rig.pose.bones[bone]
    centre = shin.tail.lerp(shin.head, 0.778) + Y * 0.009

    def point(a, t, h=0):
        return centre + V(
            ((0.078 + h) * sin(a), -(0.088 + h) * cos(a), 0.051 * t - 0.024 * max(0, cos(a)) ** 6)
        )

    ring = lin(64, 0, tau)[:-1]
    q.grid([[point(a, t) for a in ring] for t in lin(8)], "ink", True)
    for t in [0.02, 0.943]:
        q.tube([point(a, t, 0.001) for a in ring], 0.0035, "gilt", 8, True)
    for a in lin(15, 0, tau)[:-1]:
        q.button(point(a, 0.5, 0.002), V((sin(a), -cos(a), 0)), 0.006, "brass")
    part(q, "Spats", bone)

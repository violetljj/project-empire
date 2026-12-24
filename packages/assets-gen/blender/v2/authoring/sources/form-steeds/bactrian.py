"""Bactrian saddle camel • two dorsal fat pads, split upper lip, callused
knees and two-toed feet. The saddle nest and lower joint axes are the only
measures inherited from the horse. Dimensions in metres.
"""

from math import cos, pi, sin

import deel as d
from cavalier_motion import REIN
from destrier import sample
from destrier_mesh import Sculpt, clay
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq

# y, width, back and belly. The flat .55m saddle clearance is intentional.
BODY = [
    (-0.87, 0.025, 1.22, 1.19),
    (-0.79, 0.153, 1.32, 1.032),
    (-0.621, 0.276, 1.473, 0.919),
    (-0.464, 0.287, 1.507, 0.897),
    (-0.249, 0.31, 1.476, 0.856),
    (0.041, 0.347, 1.484, 0.839),
    (0.269, 0.34, 1.457, 0.878),
    (0.527, 0.291, 1.473, 0.918),
    (0.729, 0.272, 1.457, 0.972),
    (0.862, 0.254, 1.424, 0.985),
    (1.005, 0.133, 1.299, 1.072),
    (1.067, 0.018, 1.195, 1.178),
]
# t, y, z, width, depth. Throat dips ahead of brisket before turning up.
NECK = [
    (0, -0.572, 1.261, 0.207, 0.189),
    (0.16, -0.835, 1.264, 0.174, 0.185),
    (0.33, -1.096, 1.302, 0.132, 0.167),
    (0.51, -1.226, 1.461, 0.112, 0.135),
    (0.716, -1.296, 1.801, 0.098, 0.117),
    (0.861, -1.329, 2.054, 0.093, 0.102),
    (1, -1.416, 2.19, 0.073, 0.078),
]
# y, width, crown, jaw
HEAD = [
    (-1.868, 0.011, 2.045, 2.025),
    (-1.847, 0.063, 2.084, 1.999),
    (-1.791, 0.082, 2.112, 1.967),
    (-1.737, 0.065, 2.124, 1.978),
    (-1.649, 0.059, 2.148, 2.003),
    (-1.544, 0.099, 2.224, 2.018),
    (-1.458, 0.118, 2.255, 2.05),
    (-1.389, 0.093, 2.254, 2.106),
    (-1.346, 0.011, 2.189, 2.16),
]
FORE = [
    (0.057, -0.604, 0.059, 0.079),
    (0.114, -0.555, 0.048, 0.065),
    (0.187, -0.519, 0.052, 0.064),
    (0.24, -0.513, 0.033, 0.038),
    (0.357, -0.517, 0.031, 0.036),
    (0.454, -0.537, 0.048, 0.05),
    (0.49, -0.536, 0.057, 0.056),
    (0.546, -0.531, 0.041, 0.046),
    (0.71, -0.489, 0.056, 0.069),
    (0.891, -0.465, 0.075, 0.081),
    (1.039, -0.5, 0.131, 0.167),
    (1.222, -0.559, 0.117, 0.152),
]
HIND = [
    (0.052, 0.681, 0.06, 0.071),
    (0.109, 0.718, 0.052, 0.073),
    (0.184, 0.749, 0.051, 0.058),
    (0.239, 0.761, 0.033, 0.041),
    (0.402, 0.743, 0.032, 0.044),
    (0.515, 0.76, 0.047, 0.056),
    (0.568, 0.768, 0.058, 0.06),
    (0.63, 0.724, 0.049, 0.057),
    (0.776, 0.611, 0.071, 0.084),
    (0.929, 0.558, 0.086, 0.112),
    (1.103, 0.641, 0.13, 0.184),
    (1.213, 0.701, 0.105, 0.149),
]


def section(y, a, profile=BODY):
    r, upper, lower = sample(profile, y)
    return V((r * sin(a), y, lower + 0.5 * (upper - lower) * (1 + cos(a))))


def throat(t, a, h=0):
    y, z, w, b = sample(NECK, t)
    y1, z1, *_ = sample(NECK, min(1, t + 0.006))
    y0, z0, *_ = sample(NECK, max(0, t - 0.006))
    normal = V((0, z1 - z0, y0 - y1)).normalized()
    return V((0, y, z)) + X * (w + h) * sin(a) + normal * (b + h) * cos(a)


def dorsal(fore, t, a):
    u = t * pi
    center = (-0.496 if fore else 0.656) + (0.047 if fore else 0.089) * t
    k = sin(u) ** 0.46 * (1.3 - 0.77 * t)
    return V(
        (
            0.216 * k * sin(a),
            center - 0.264 * k * cos(a),
            1.2 + t * (0.605 if fore else 0.739),
        )
    )


def limb(s, fore, z, a=0):
    y, r, w = sample(FORE if fore else HIND, z)
    stagger = (0.103 if fore else 0.076) * max(0, 1 - z / 1.08)
    c = V((s * (0.174 + 0.016 * max(0.0, 1.0 - z)), y - s * stagger, z))
    return c + V((r * sin(a), -w * cos(a), 0))


def body():
    coat = paint("Bactrian • summer wool", (0.308, 0.137, 0.047), 0, 0.818, 524)
    sole = paint("Bactrian • pad", (0.055, 0.027, 0.018), 0, 0.74)
    wool = paint("Bactrian • fleece", (0.169, 0.06, 0.019), 0, 0.91, 385)
    eye = paint("Bactrian • eye", (0.021, 0.009, 0.004), 0, 0.18)
    skin = Sculpt()
    skin.ring(lambda t, a: section(-0.87 + t * 1.937, a), 104, 72, coat)
    skin.ring(throat, 104, 65, coat)
    skin.ring(lambda t, a: section(-1.868 + 0.522 * t, a, HEAD), 67, 62, coat)
    pads = Sculpt()
    face = Sculpt()
    for fore in [True, False]:
        skin.ring(lambda t, a, fore=fore: dorsal(fore, t, a), 60, 60, coat)
        for s in [-1, 1]:
            skin.ring(
                lambda t, a, s=s, fore=fore: limb(s, fore, 0.057 + 1.154 * t, a),
                68,
                36,
                coat,
            )
            c = limb(s, fore, 0.072, 0) + Y * 0.078
            for j in [-1, 1]:
                # Each half has a broad common pad and a splayed nail.
                def toe(t, a, c=c, j=j):
                    z, r, w, h = sample(
                        [
                            (0, 0, 0.02, 0.049, -0.024),
                            (0.14, 0.003, 0.047, 0.105, -0.032),
                            (0.32, 0.024, 0.053, 0.108, -0.031),
                            (0.76, 0.066, 0.048, 0.086, -0.012),
                            (1, 0.117, 0.021, 0.039, 0.038),
                        ],
                        t,
                    )
                    return V(
                        (
                            c.x + j * (0.035 - 0.017 * t + 0.008 * cos(a)) + r * sin(a),
                            c.y + h - w * cos(a),
                            z,
                        )
                    )

                pads.ring(toe, 27, 34, sole)
                pads.path(
                    [toe(t, 0) for t in [0.19, 0.32, 0.43, 0.52]], 0.016, d.roan, 12
                )
    for s in [-1, 1]:
        root = V((0.056 * s, -1.398, 2.218))

        def ear(t, a, s=s, root=root):
            r = 0.041 * sin(pi * t) ** 0.46
            return root + V(
                (
                    s * 0.041 * t + r * sin(a),
                    0.067 * t - 0.47 * r * cos(a),
                    0.122 * t - 0.032 * t * t,
                )
            )

        skin.ring(ear, 26, 21, coat)
        c = V((s * 0.106, -1.515, 2.172))
        face.ring(
            lambda t, a, c=c: (
                c + 0.019 * V((sin(a) * sin(t * pi), cos(a) * sin(t * pi), cos(t * pi)))
            ),
            21,
            22,
            eye,
        )
        face.path(
            [
                c + V((s * 0.014, 0.03 * t, 0.022 - 0.016 * t * t))
                for t in seq(18, -1, 1)
            ],
            0.006,
            wool,
        )
        face.path(
            [
                V(
                    (
                        s * (0.058 + 0.008 * sin(pi * t)),
                        -1.84 + 0.043 * t,
                        2.076 + 0.012 * t,
                    )
                )
                for t in seq(10)
            ],
            0.008,
            eye,
        )
        face.path(
            [
                V(
                    (
                        s * (0.074 + 0.008 * sin(pi * t)),
                        -1.824 + 0.088 * t,
                        2.018 - 0.017 * sin(pi * t),
                    )
                )
                for t in seq(22)
            ],
            0.004,
            eye,
        )
        face.path(
            [
                V((s * (0.019 + 0.044 * t), -1.85 + 0.026 * t, 2.038 - 0.024 * t))
                for t in seq(12)
            ],
            0.011,
            wool,
        )
    clay(skin.emit("Anatomy & coat"))
    face.emit("Eyes • lip • crest")
    pads.emit("Hooves • split toe")
    tail = Sculpt()
    for j in range(9):
        tail.path(
            [
                V(
                    (
                        0.018 * sin(j + 5 * t) + 0.031 * t * t,
                        0.948 + 0.196 * t + 0.024 * cos(j) * (0.43 + t),
                        1.286 - (0.781 + 0.041 * cos(1.87 * j)) * t,
                    )
                )
                for t in seq(32)
            ],
            lambda t: 0.007 + 0.011 * sin(2 * pi * t) ** 2 - 0.003 * t,
            wool,
        )
    tail.emit("Switch • brush")
    tuft = Sculpt()
    for j in range(26):
        a = 2.743 + 0.031 * j
        t = 0.283 + 0.026 * (j % 9)
        p = throat(t, a)
        tuft.path(
            [
                p
                + V(
                    (
                        0.009 * sin(u * 6 + j),
                        -0.023 * sin(pi * u),
                        -0.127 * u - 0.043 * sin(j) * u,
                    )
                )
                for u in seq(18)
            ],
            lambda u: 0.013 - 0.011 * u,
            wool,
        )
    for fore in [True, False]:
        for j in range(14):
            p = dorsal(fore, 0.963, j * 0.457)
            tuft.path(
                [
                    p
                    + V(
                        (
                            0.018 * sin(6 * t + j),
                            0.069 * t,
                            t * (0.073 + 0.018 * sin(j)),
                        )
                    )
                    for t in seq(12)
                ],
                lambda t: 0.019 - 0.014 * t,
                wool,
            )
    tuft.emit("Mane • Bactrian")


def trail():
    f = Forge()
    for y in [-1.705, -1.427]:
        for h in [0, 0.026]:
            f.pipe(
                [
                    section(y + h, a, HEAD) + V((0.011 * sin(a), 0, 0.012 * cos(a)))
                    for a in angles(40)
                ],
                0.011,
                d.roan,
                True,
            )
    for s in [-1, 1]:
        f.pipe(
            [
                V((s * x, y, z))
                for x, y, z in [
                    (0.08, -1.697, 2.028),
                    (0.127, -1.542, 2.071),
                    (0.133, -1.414, 2.137),
                ]
            ],
            0.015,
            d.copper,
        )
        p = V((s * 0.081, -1.697, 2.028))
        f.pipe(
            [p + 0.037 * (Y * cos(a) + Z * sin(a)) for a in angles(40)],
            0.007,
            d.copper,
            True,
        )
        start = p + 0.037 * Y
        lead = Forge()
        end = V(REIN) + s * 0.053 * Z
        route = [
            (0, *start),
            (0.22, s * 0.19, -1.251, 1.761),
            (0.42, s * 0.273, -0.918, 1.727),
            (0.68, s * 0.299, -0.633, 1.831),
            (0.89, s * 0.155 + 0.101, -0.471, 1.914),
            (1, *end),
        ]
        lead.pipe([V(sample(route, t)) for t in seq(54)], 0.011, d.k.hide)
        lead.finish("Bridle • Lead leather")
    f.finish("Bridle • Sun curb")
    f = Forge()
    lathe(f, V(REIN), Z, [(-0.057, 0.013), (0.057, 0.013)], d.k.hide)
    f.finish("Bridle • Hand knot")
    f = Forge()
    for t in [0.246, 0.293]:
        f.pipe([throat(t, a, 0.017) for a in angles(54)], 0.019, d.jade, True)
    for a in seq(7, 1.3, 5.01):
        p = throat(0.269, a, 0.024)
        lathe(
            f,
            p,
            -Z,
            [(0, 0.014), (0.061, 0.015), (0.088, 0.03), (0.095, 0.036)],
            d.copper,
            14,
        )
        f.stud(p - 0.103 * Z, 0.012, d.sable)
    f.finish("Breast collar • Caravan bells")


def pack(s):
    f = Forge()
    # Deep saddle bag arched over each side of the rear hump.
    p = V((s * 0.362, 0.573, 1.214))
    rows = []
    for h, r in [
        (-0.197, 0.106),
        (-0.181, 0.177),
        (-0.13, 0.206),
        (0.019, 0.216),
        (0.152, 0.199),
        (0.183, 0.158),
        (0.192, 0.002),
    ]:
        rows.append([p + V((r * 0.506 * sin(a), r * cos(a), h)) for a in angles(40)])
    f.panel(rows, d.roan, True, True)
    for i in [1, 4, 5]:
        f.pipe(rows[i], 0.009, d.copper, True)
    for j in [-1, 1]:
        f.pipe(
            [p + V((s * 0.109, u, 0.066 + 0.045 * j)) for u in seq(15, -0.147, 0.147)],
            0.013,
            d.k.hide,
        )
        f.pipe(
            [V((s * 0.113, 0.458 + j * 0.113, 1.592)), p + V((0, j * 0.119, 0.121))],
            0.017,
            d.k.hide,
        )
    f.finish("Saddle • Caravan bag")
    d.badge(p + s * 0.113 * X, s * X, 0.061, "Saddle • Twin horn", "")


def build(feet):
    from tack import saddle

    body()
    trail()
    saddle(feet)
    for s in [-1, 1]:
        pack(s)
    f = Forge()
    for fore in [True, False]:
        for t in [0.57, 0.612]:
            f.pipe([dorsal(fore, t, a) for a in angles(54)], 0.017, d.blue, True)
    f.finish("Saddle • Wind braid")

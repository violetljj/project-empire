"""Dromedary sculpt in metres, -Y forward. Single continuous flank/withers/crest loft.
The lower leg pivots are the saddle rig's neutral stations; the pads are not horse hooves.
"""

from math import cos, pi, sin

import bactrian
from destrier import sample
from destrier_mesh import Sculpt, clay
from mathutils import Vector as V
from regalia import paint, seq

# y, half width, spine and underside. A broad ribcage bridges the low neck and one swept hump.
CHEST = [
    (-0.961, 0.019, 1.184, 1.148),
    (-0.862, 0.125, 1.373, 1.037),
    (-0.737, 0.223, 1.514, 0.957),
    (-0.622, 0.279, 1.576, 0.899),
    (-0.512, 0.293, 1.581, 0.846),
    (-0.331, 0.308, 1.516, 0.805),
    (-0.213, 0.324, 1.482, 0.817),
    (0.030, 0.348, 1.496, 0.851),
    (0.184, 0.362, 1.514, 0.867),
    (0.272, 0.353, 1.571, 0.878),
    (0.395, 0.338, 1.708, 0.882),
    (0.538, 0.322, 1.789, 0.903),
    (0.626, 0.315, 1.788, 0.936),
    (0.723, 0.292, 1.719, 0.975),
    (0.842, 0.261, 1.604, 1.011),
    (0.938, 0.185, 1.478, 1.061),
    (1.033, 0.108, 1.391, 1.139),
    (1.071, 0.019, 1.265, 1.241),
]
NECK = [
    (0, -0.512, 1.342, 0.222, 0.242),
    (0.112, -0.688, 1.312, 0.203, 0.213),
    (0.215, -0.866, 1.222, 0.184, 0.188),
    (0.342, -1.018, 1.192, 0.173, 0.176),
    (0.459, -1.191, 1.247, 0.157, 0.157),
    (0.569, -1.305, 1.388, 0.135, 0.145),
    (0.704, -1.363, 1.612, 0.111, 0.126),
    (0.838, -1.386, 1.861, 0.11, 0.122),
    (0.937, -1.425, 2.063, 0.107, 0.116),
    (1, -1.513, 2.154, 0.084, 0.093),
]
HEAD = [
    (-1.983, 0.009, 2.015, 1.999),
    (-1.965, 0.048, 2.058, 1.978),
    (-1.924, 0.083, 2.103, 1.964),
    (-1.855, 0.089, 2.128, 1.974),
    (-1.768, 0.077, 2.147, 1.990),
    (-1.697, 0.075, 2.159, 1.982),
    (-1.612, 0.094, 2.176, 1.943),
    (-1.547, 0.111, 2.211, 1.928),
    (-1.469, 0.124, 2.237, 1.951),
    (-1.397, 0.112, 2.229, 2.021),
    (-1.328, 0.058, 2.174, 2.089),
    (-1.293, 0.007, 2.132, 2.124),
]
FORE = [
    (0.043, -0.573, 0.045, 0.058),
    (0.102, -0.556, 0.052, 0.064),
    (0.171, -0.522, 0.046, 0.048),
    (0.242, -0.515, 0.036, 0.039),
    (0.39, -0.521, 0.035, 0.039),
    (0.472, -0.535, 0.054, 0.059),
    (0.5, -0.531, 0.059, 0.067),
    (0.563, -0.525, 0.046, 0.052),
    (0.708, -0.504, 0.062, 0.083),
    (0.851, -0.476, 0.079, 0.107),
    (1.051, -0.527, 0.131, 0.201),
    (1.258, -0.564, 0.117, 0.179),
    (1.406, -0.566, 0.069, 0.124),
]
HIND = [
    (0.042, 0.697, 0.047, 0.056),
    (0.113, 0.721, 0.058, 0.064),
    (0.179, 0.758, 0.046, 0.051),
    (0.272, 0.754, 0.037, 0.039),
    (0.402, 0.741, 0.035, 0.037),
    (0.507, 0.759, 0.049, 0.057),
    (0.55, 0.775, 0.06, 0.069),
    (0.585, 0.775, 0.057, 0.071),
    (0.626, 0.728, 0.059, 0.071),
    (0.762, 0.625, 0.075, 0.093),
    (0.882, 0.573, 0.088, 0.122),
    (1.006, 0.569, 0.102, 0.183),
    (1.204, 0.732, 0.126, 0.17),
    (1.414, 0.791, 0.091, 0.149),
]


def section(y, a):
    r, top, low = sample(CHEST, y)
    # Convex haunches, narrow the top of the stored fat rather than adding a cone.
    z = low + (top - low) * (0.5 + 0.5 * cos(a))
    r *= 1 - 0.16 * max(0, (z - 1.473) / 0.315) ** 1.17
    return V((r * sin(a), y, z))


def foot(sole, sgn, front, coat, pad, nail):
    joint = bactrian.limb(sgn, front, 0.058)
    centre = V((joint.x, joint.y + 0.058, 0))
    # A broad common pad, open cleft and two individually angled ivory nails.
    sole.ring(
        lambda t, a: (
            centre
            + V(
                (
                    0.098 * sin(pi * t) ** 0.57 * sin(a),
                    0.013 - 0.101 * sin(pi * t) ** 0.56 * cos(a),
                    0.001 + 0.083 * t,
                )
            )
        ),
        26,
        35,
        pad,
    )
    for j in [-1, 1]:

        def toe(t, a, j=j):
            r = sin(pi * t) ** 0.613
            return centre + V(
                (
                    j * (0.042 + 0.013 * cos(a)) + 0.053 * r * sin(a),
                    -0.047 - 0.11 * r * cos(a),
                    0.002 + 0.118 * t - 0.019 * max(0, cos(a)) * sin(pi * t),
                )
            )

        sole.ring(toe, 29, 33, coat)

        def tip(t, a, j=j):
            r = sin(pi * t) ** 0.63
            return centre + V(
                (
                    0.058 * j + 0.038 * r * sin(a),
                    -0.138 - 0.035 * r * cos(a) + 0.019 * t,
                    0.003 + 0.073 * t,
                )
            )

        sole.ring(tip, 22, 25, nail)
        sole.path([tip(0.815, a) for a in seq(23, -1.45, 1.45)], 0.005, pad)
    sole.path(
        [centre + V((0, -0.116 - 0.02 * t, 0.011 + 0.032 * t)) for t in seq(9)],
        0.005,
        pad,
    )


def body():
    coat = paint("Dromas • summer fawn", (0.47, 0.244, 0.091), 0, 0.78, 465)
    wool = paint("Dromas • hackle", (0.226, 0.096, 0.035), 0, 0.83, 489)
    dark = paint("Dromas • hide", (0.063, 0.028, 0.015), 0, 0.73)
    nail = paint("Dromas • horn", (0.224, 0.145, 0.093), 0, 0.48, 445)
    pad = paint("Dromas • pad", (0.109, 0.061, 0.036), 0, 0.813, 436)
    skin = Sculpt()
    tuft = Sculpt()
    sole = Sculpt()
    skin.ring(lambda t, a: section(-0.961 + t * 2.032, a), 148, 88, coat)
    skin.ring(bactrian.throat, 139, 72, coat)
    skin.ring(lambda t, a: bactrian.section(-1.983 + 0.69 * t, a, HEAD), 77, 71, coat)
    for s in [-1, 1]:
        for fore in [False, True]:
            skin.ring(
                lambda t, a, s=s, fore=fore: bactrian.limb(
                    s, fore, 0.043 + 1.363 * t, a
                ),
                89,
                42,
                coat,
            )
            foot(sole, s, fore, coat, pad, nail)
            # Callused carpus and a pronounced calcaneal tuber.
            base = bactrian.limb(s, fore, 0.493 if fore else 0.567, 0)
            if fore:
                sole.ring(
                    lambda t, a, b=base: (
                        b
                        + V(
                            (
                                0.039 * sin(t * pi) * sin(a),
                                0.007 - 0.017 * sin(t * pi) * cos(a),
                                0.092 * (t - 0.5),
                            )
                        )
                    ),
                    24,
                    26,
                    pad,
                )
            else:
                skin.ring(
                    lambda t, a, b=base: (
                        b
                        + V(
                            (
                                0.042 * sin(t * pi) * sin(a),
                                0.134 - 0.03 * sin(t * pi) * cos(a),
                                0.099 * (t - 0.5),
                            )
                        )
                    ),
                    29,
                    25,
                    coat,
                )
    muzzle(skin, tuft, coat, wool, dark)
    clay(skin.emit("Anatomy & coat"))
    sole.emit("Hooves • split toe")
    for j in range(152):
        # Spread short guard hairs across the ridge; no tuft perched on the apex.
        y = 0.316 + 0.467 * ((j * 0.618) % 1)
        p = section(y, ((j * 0.287) % 1 - 0.5) * 1.27)
        tuft.path(
            [
                p
                + V(
                    (
                        0.003 * sin(j + 7 * t),
                        0.049 * t,
                        0.015 * t + 0.024 * sin(pi * t) + 0.008 * sin(j) * t,
                    )
                )
                for t in seq(10)
            ],
            lambda t: 0.009 * (1 - t * 0.92),
            wool if j % 5 == 0 else coat,
            6,
        )
    for j in range(91):
        # A ragged beard reaches from under the throat to the hinge of the jaw.
        a = pi + sin(j * 2.71) * 0.578
        p = bactrian.throat(0.623 + 0.306 * ((j * 0.637) % 1), a)
        tuft.path(
            [
                p
                + V(
                    (
                        0.008 * sin(j + 7 * t),
                        -0.033 * t + 0.021 * sin(pi * t + j),
                        -(0.043 + 0.092 * ((j * 0.165) % 1)) * t,
                    )
                )
                for t in seq(12)
            ],
            lambda t: 0.012 * (1 - 0.96 * t),
            wool,
            6,
        )
    for j in range(42):
        p = bactrian.throat(0.51 + 0.411 * ((j * 0.527) % 1), sin(2.46 * j) * 0.423)
        tuft.path(
            [
                p + V((0.006 * sin(9 * t + j), 0.043 * t, 0.021 * sin(t * 5 + j)))
                for t in seq(13)
            ],
            lambda t: 0.01 - 0.009 * t,
            coat,
            7,
        )
    tuft.emit("Mane • Bactrian")
    tail = Sculpt()
    for j in range(15):
        tail.path(
            [
                V(
                    (
                        0.017 * sin(j + t * 6) + 0.022 * t * t,
                        1.003 + 0.134 * t + 0.028 * cos(j) * (0.31 + t),
                        1.334 - (0.709 + 0.081 * sin(j)) * t,
                    )
                )
                for t in seq(28)
            ],
            lambda t: 0.012 + 0.006 * sin(pi * t) - 0.004 * t,
            wool if j % 3 else dark,
        )
    tail.emit("Switch • brush")


def muzzle(skin, tuft, coat, wool, dark):
    face = Sculpt()
    paler = paint("Dromas • cheek", (0.539, 0.311, 0.161), 0, 0.77, 489)
    iris = paint("Dromas • iris", (0.024, 0.01, 0.003), 0, 0.199)
    for s in [-1, 1]:
        ear = V((0.068 * s, -1.366, 2.167))
        skin.ring(
            lambda t, a, s=s, c=ear: (
                c
                + V(
                    (
                        0.055 * s * t + 0.043 * sin(a) * sin(t * pi),
                        0.092 * t + 0.047 * cos(a) * sin(t * pi),
                        0.106 * t,
                    )
                )
            ),
            25,
            26,
            coat,
        )
        face.path(
            [
                ear + V((s * (0.021 + 0.038 * t), 0.082 * t - 0.02, 0.089 * t))
                for t in seq(12)
            ],
            lambda t: 0.015 * sin(pi * t) ** 0.5 + 0.0005,
            wool,
            10,
        )
        # Low split upper lip, resting lower jaw and mouth seam with upturned corners.
        skin.ring(
            lambda t, a, s=s: V(
                (
                    s * 0.034 + 0.049 * sin(pi * t) ** 0.58 * sin(a),
                    -1.995 + 0.135 * t,
                    2.001 + 0.041 * sin(pi * t) ** 0.55 * cos(a),
                )
            ),
            29,
            26,
            coat,
        )
        face.path(
            [
                V(
                    (
                        s * (0.035 + 0.043 * sin(0.73 * pi * t)),
                        -1.983 + 0.178 * t,
                        1.977 - 0.012 * sin(t * pi) + 0.034 * t * t,
                    )
                )
                for t in seq(29)
            ],
            0.005,
            dark,
        )
        face.path(
            [
                V(
                    (
                        s * (0.045 + 0.032 * sin(t * pi * 0.89)),
                        -1.96 + 0.068 * t,
                        2.072 + 0.022 * t,
                    )
                )
                for t in seq(14)
            ],
            0.009,
            dark,
        )
        for j in [-1, 1]:
            face.path(
                [
                    V(
                        (
                            s * (0.05 + 0.031 * sin(t * pi * 0.89)),
                            -1.96 + 0.07 * t,
                            2.072 + 0.021 * t + j * 0.011 * sin(pi * t),
                        )
                    )
                    for t in seq(15)
                ],
                0.005,
                paler,
            )
        eye = V((s * 0.115, -1.552, 2.137))
        face.ring(
            lambda t, a, s=s, c=eye: (
                c
                + V(
                    (
                        0.022 * sin(t * pi) * sin(a),
                        0.031 * sin(t * pi) * cos(a),
                        0.019 * cos(t * pi),
                    )
                )
            ),
            22,
            29,
            iris,
        )
        face.path(
            [
                eye + V((0.012 * s, -0.042 + 0.087 * t, 0.028 * sin(pi * t) + 0.004))
                for t in seq(21)
            ],
            0.011,
            wool,
        )
        face.path(
            [
                eye + V((0.011 * s, -0.041 + 0.076 * t, -0.017 * sin(pi * t) + 0.002))
                for t in seq(20)
            ],
            0.005,
            paler,
        )
        for j in range(11):
            t = 0.13 + j * 0.071
            p = eye + V((s * 0.017, -0.038 + 0.077 * t, 0.017 * sin(pi * t) + 0.003))
            face.path([p, p + V((s * 0.017, -0.009, 0.01))], 0.0022, dark, 6)
        for j in range(18):
            p = V(
                (
                    s * (0.022 + 0.045 * sin(4 * j)),
                    -1.923 + 0.151 * ((j * 0.529) % 1),
                    1.977 + 0.026 * ((j * 0.529) % 1) + 0.006 * sin(j),
                )
            )
            tuft.path(
                [
                    p
                    + V(
                        (
                            0.005 * cos(t * pi + j),
                            0.017 * t,
                            -(0.027 + 0.017 * sin(11 * j)) * t,
                        )
                    )
                    for t in seq(9)
                ],
                lambda t: 0.009 - 0.008 * t,
                wool,
                7,
            )
    face.ring(
        lambda t, a: V(
            (
                0.074 * sin(a) * sin(pi * t) ** 0.68,
                -1.993 + 0.214 * t,
                1.948 + 0.026 * t + 0.039 * cos(a) * sin(pi * t) ** 0.69,
            )
        ),
        37,
        32,
        paler,
    )
    face.path(
        [V((0, -1.987 + 0.015 * sin(pi * t), 1.985 + 0.051 * t)) for t in seq(16)],
        0.003,
        dark,
    )
    face.emit("Eyes • lip • crest")

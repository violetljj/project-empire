"""Twin mirrors, short scale tassets over silk and peaked articulated shoulder caps."""

from math import cos, pi, sin

import qiang_kit as dye
from mathutils import Vector as V
from qiang_kit import lamellar, seal, sweep
from sentinel_mail import Forge, angles


def moon(s):
    # Tilt the rim around the ribs. A gold crescent rises around a lacquer sun.
    def point(x, z, d):
        return V(
            (
                s * (0.094 + 0.082 * x + 0.028 * d),
                -0.194 + 0.032 * x - 0.085 * d,
                1.332 + 0.089 * z,
            )
        )

    t = Forge()
    rows = [
        [point(r * sin(a), r * cos(a), d) for a in angles(80)]
        for r, d in [
            (0.93, -0.49),
            (1, -0.1),
            (1, 0.021),
            (0.97, 0.068),
            (0.92, 0.073),
            (0.87, 0.077),
            (0.78, 0.131),
            (0.54, 0.186),
            (0.31, 0.223),
            (0.003, 0.242),
        ]
    ]
    t.panel(rows, dye.ink, True, s > 0)
    t.pipe(rows[3], 0.0057, dye.gilt, True)
    for p in rows[6][::5]:
        t.stud(p, 0.0025, dye.gilt)
    rays = []
    for i in range(54):
        a = pi * (-0.31 + 1.11 * i / 53)
        u = sin(i * pi / 53)
        r = 0.674 - 0.145 * u
        rays.append(
            [
                point(
                    (r + 0.16 * u * cos(b)) * sin(a),
                    -(r + 0.16 * u * cos(b)) * cos(a),
                    0.248 - 0.108 * (r + 0.16 * u * cos(b)) ** 2 + 0.041 * sin(b),
                )
                for b in angles(12)
            ]
        )
    t.panel(rays, dye.gilt, True, s > 0)
    t.stud(point(-0.186, 0.26, 0.159), 0.017, dye.red)
    seal(t, "Moon mirror", "spine_03")


def yoke(s):
    t = Forge()
    rows = []
    for j in range(25):
        v = j / 24
        r = 0.126 - 0.041 * sin(pi * v) - 0.081 * v**4
        rows.append(
            [
                V(
                    (
                        s * (0.245 + 0.076 * v**2 + sin(a) * r),
                        -0.013 - 0.152 * cos(a) * (1 - 0.745 * v**2),
                        1.417 + 0.158 * v + 0.038 * sin(a),
                    )
                )
                for a in angles(64)
            ]
        )
    lid = [p.lerp(V((0.321 * s, -0.013, 1.583)), 0.996) for p in rows[-1]]
    t.panel([*rows, lid], dye.ink, True, s < 0)
    t.m.append(dye.red)
    t.indices[-64:] = [1] * 64
    for j in (0, 3, 24):
        t.pipe(
            rows[j], 0.0062 if j != 3 else 0.0032, dye.gilt if j != 3 else dye.red, True
        )
    for p in rows[6][::4]:
        t.stud(p, 0.0049, dye.gilt)
    for k in (0, 8, 16, 24, 32):
        t.pipe([row[k] for row in rows[6:]], 0.0031, dye.gilt)
    seal(t, "Wing ridge", "upperarm" + ("_l" if s > 0 else "_r"))


def coat():
    def chest(a, v, d):
        rx = 0.174 + 0.026 * v + 0.021 * sin(pi * v)
        ry = 0.146 - 0.042 * v + 0.043 * sin(pi * v)
        return V(
            (
                (rx + d) * sin(a),
                -0.036 - (ry + d) * cos(a),
                1.047 + 0.426 * v + 0.036 * cos(2 * a) * v,
            )
        )

    lamellar("Brigade shell", "spine_03", chest, 28, 7)
    t = Forge()
    rows = sweep(
        t,
        [
            (1.441, 0.204, 0.146, -0.035),
            (1.485, 0.221, 0.13, -0.037),
            (1.518, 0.168, 0.122, -0.043),
            (1.556, 0.092, 0.104, -0.047),
        ],
        dye.red,
        0.024,
    )
    for j in range(3):
        t.pipe(
            [
                V(
                    (
                        (0.17 + 0.005 * j) * sin(a),
                        -0.041 - (0.151 + 0.005 * j) * cos(a),
                        1.499 - 0.014 * j - 0.039 * cos(a),
                    )
                )
                for a in angles(64)
            ],
            0.013,
            [dye.gilt, dye.ink, dye.red][j],
            True,
        )
    seal(t, "Cross collar", "neck_01")
    for s in [-1, 1]:
        moon(s)
        yoke(s)
        dye.limbwear(s)
    t = Forge()
    rows = sweep(
        t,
        [
            (1.008, 0.202, 0.179, -0.031),
            (1.028, 0.204, 0.179, -0.031),
            (1.068, 0.2, 0.177, -0.031),
            (1.114, 0.19, 0.17, -0.031),
        ],
        dye.hide,
    )
    for j in (0, 3):
        t.pipe(rows[j], 0.007, dye.gilt, True)
    for p in rows[2][::3]:
        t.stud(p, 0.007, dye.gilt)
    seal(t, "Waist", "pelvis")
    t = Forge()
    t.panel(
        [
            [
                V((sin(a) * r * 0.079, -0.214 - d, 1.065 + cos(a) * r * 0.062))
                for a in angles(4)
            ]
            for r, d in [(1, -0.015), (1, 0), (0.83, 0.006), (0.1, 0.019)]
        ],
        dye.gilt,
        True,
        True,
    )
    t.stud(V((0, -0.231, 1.065)), 0.018, dye.red)
    seal(t, "Buckle", "pelvis")
    t = Forge()
    hem = sweep(
        t,
        [
            (0.564, 0.273, 0.217, -0.031),
            (0.628, 0.26, 0.204, -0.031),
            (0.761, 0.241, 0.177, -0.031),
            (0.94, 0.201, 0.145, -0.031),
            (1.041, 0.188, 0.141, -0.03),
        ],
        dye.silk,
        0.052,
    )
    t.pipe(hem[0], 0.008, dye.red, True)
    seal(t, "Tunic", "pelvis", 0.002)
    for s in [-1, 1]:

        def skirt(a, v, d, s=s):
            return V(
                (
                    s * (0.268 - 0.077 * v + d) * sin(a),
                    -0.031 - (0.225 - 0.064 * v + d) * cos(a),
                    0.641 + 0.397 * v + 0.051 * sin(a) * (1 - v),
                )
            )

        lamellar("Split skirt", "pelvis", skirt, 13, 6, 0.257, pi - 0.257, s < 0)
        rows = [
            [
                V(
                    (
                        0.001 * (7.3 - 1.42 * v) * k,
                        -0.03
                        + s
                        * (
                            0.257
                            - 0.075 * v
                            - 0.012 * (k / 13) ** 2
                            + 0.005 * sin(1.25 * k + 2 * v)
                        ),
                        0.537 + 0.467 * v + 0.067 * (abs(k) / 13) * (1 - v),
                    )
                )
                for k in range(-13, 14)
            ]
            for v in [i / 32 for i in range(33)]
        ]
        t = Forge()
        t.panel(rows, dye.silk, False, s > 0)
        for edge in [rows[0], [row[0] for row in rows], [row[-1] for row in rows]]:
            t.pipe(edge, 0.0051, dye.gilt)
        seal(t, "Apron", "pelvis", 0.003)

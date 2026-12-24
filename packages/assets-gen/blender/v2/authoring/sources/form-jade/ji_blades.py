"""Air between the gold branches is geometry; opposing crescents are edged outwards."""

from math import cos, sin

import qiang_kit as dye
from mathutils import Vector as V
from motion_arms import STAFF
from qiang_kit import seal, sweep
from sentinel_mail import Forge, angles, paint


def pole():
    x, y = STAFF[:2]
    wood = paint("Ji · Black cherry", (0.127, 0.031, 0.012), 0, 0.53, 344, 0.46)
    burnish = paint("Ji · Blue steel", (0.202, 0.283, 0.36), 0.79, 0.34)
    edge = paint("Ji · White steel", (0.84, 0.90, 0.93), 0.66, 0.27)
    bronze = dye.gilt
    t = Forge()
    rims = sweep(
        t,
        [
            (h, r, r, y, x)
            for h, r in [
                (0.011, 0.001),
                (0.02, 0.022),
                (0.069, 0.022),
                (0.074, 0.0178),
                (0.22, 0.0178),
                (0.287, 0.0178),
                (1.075, 0.0178),
                (1.246, 0.0178),
                (1.764, 0.0178),
                (1.845, 0.0178),
                (2.122, 0.0185),
                (2.223, 0.016),
            ]
        ],
        wood,
    )
    for j in (1, 2, 4, 5, 8, 9, 10):
        t.pipe(rims[j], 0.004, bronze, True)
    for a, b in [(0.22, 0.287), (1.764, 1.845)]:
        t.pipe(
            [
                V((x + 0.0181 * cos(u * 33), y + 0.0181 * sin(u * 33), a + u * (b - a)))
                for u in (i / 190 for i in range(191))
            ],
            0.002,
            dye.red,
        )
    seal(t, "Shaft", "prop_r")
    t = Forge()
    rims = sweep(
        t,
        [
            (z, r, r, y, x)
            for z, r in [
                (2.112, 0.021),
                (2.128, 0.029),
                (2.151, 0.031),
                (2.164, 0.032),
                (2.181, 0.023),
                (2.212, 0.023),
                (2.223, 0.029),
                (2.234, 0.018),
            ]
        ],
        bronze,
        0.026,
    )
    for j in [1, 3, 6]:
        t.pipe(rims[j], 0.0035, dye.ink, True)
    for p in rims[2][::4]:
        t.stud(p, 0.004, dye.red)
    seal(t, "Socket", "prop_r")

    # Ridge and two stepped bevels. Each section goes counterclockwise
    # viewed from the tip. Shared blade normal under the outside bevel.
    def blade(name, rings):
        t = Forge()
        rows = []
        for z, origin, r, d in rings:
            rows.append(
                [
                    V((x + origin + (-k if "West" in name else k) * r, y + h * d, z))
                    for k, h in [
                        (1, 0),
                        (0.95, 0.23),
                        (0.61, 0.61),
                        (0.54, 0.71),
                        (0.11, 0.84),
                        (0, 1),
                        (-0.11, 0.84),
                        (-0.83, 0.51),
                        (-1, 0),
                        (-0.83, -0.51),
                        (-0.11, -0.84),
                        (0, -1),
                        (0.11, -0.84),
                        (0.54, -0.71),
                        (0.61, -0.61),
                        (0.95, -0.23),
                    ]
                ]
            )
        t.panel(rows, burnish, True, "West" in name)
        t.m.append(edge)
        for i in range(len(t.indices)):
            j = i % 16
            if j in (0, 1, 14, 15) or ("Willow" in name and j in (6, 7, 8, 9)):
                t.indices[i] = 1
        seal(t, name, "prop_r")

    blade(
        "Willow spine",
        [
            (z, 0, r, d)
            for z, r, d in [
                (2.196, 0.018, 0.016),
                (2.265, 0.021, 0.014),
                (2.39, 0.015, 0.012),
                (2.444, 0.018, 0.012),
                (2.481, 0.036, 0.012),
                (2.493, 0.035, 0.011),
                (2.523, 0.028, 0.010),
                (2.597, 0.014, 0.006),
                (2.696, 0.0007, 0.00073),
            ]
        ],
    )
    for s, name in [(-1, "West"), (1, "East")]:
        rings = []
        for i in range(52):
            u = i / 51
            arc = 4 * u * (1 - u)
            rings.append(
                (
                    2.157 + 0.427 * u,
                    s * (0.065 + 0.077 * arc),
                    0.00051 + 0.028 * arc,
                    0.00049 + 0.0104 * arc**0.53,
                )
            )
        blade(name + " crescent", rings)
        t = Forge()
        for out in [-1, 1]:
            beam = []
            for j in range(21):
                u = j / 20
                radius = 0.012 + 0.010 * (2 * u - 1) ** 4
                beam.append(
                    [
                        V(
                            (
                                x + s * (0.006 + 0.117 * u),
                                y + 0.009 * cos(a),
                                2.362 + out * (0.057 + 0.048 * u) + radius * sin(a),
                            )
                        )
                        for a in angles(18)
                    ]
                )
            t.panel(beam, bronze, True, s < 0)
            for turn in (-1, 1):
                t.stud(
                    V((x + 0.02 * s, y + turn * 0.01, 2.362 + out * 0.063)),
                    0.006,
                    dye.red,
                )
        seal(t, "Branch", "prop_r")

    t = Forge()
    for j, a in enumerate(angles(19)):
        rows = []
        for i in range(23):
            u = i / 22
            r = 0.02 + u * (0.044 + 0.021 * cos(7 * a)) + 0.009 * sin(5 * u + 3 * a)
            h = 2.149 - u * (0.176 + 0.052 * cos(5 * a))
            center = V(
                (x + r * cos(a + 0.3 * u), y + r * sin(a + 0.3 * u) + 0.037 * u**2, h)
            )
            rows.append(
                [
                    center + V((cos(b), sin(b), 0)) * (0.009 * (1 - 0.91 * u**2))
                    for b in angles(10)
                ]
            )
        t.panel(rows, dye.red if j % 3 else dye.vermilion, True, True)
    seal(t, "Tassel", "prop_r")

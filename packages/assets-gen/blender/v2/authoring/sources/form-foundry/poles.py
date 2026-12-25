"""Two stations on a standard ash haft. Heavy wing is a swung axe, not another fantasy crescent."""

from math import pi, sin

import bpy
import harness as h
from mathutils import Vector as V
from regalia import Forge, Z, lathe, seq


def forge(tag, base):
    from motion_arms import STAFF
    from qiang_kit import seal

    before = set(bpy.data.objects)
    base()
    for ob in set(bpy.data.objects) - before:
        if any(n in ob.name for n in ("Tassel", "crescent", "Branch")):
            bpy.data.objects.remove(ob, do_unlink=True)
    x, y = STAFF[:2]
    heavy = tag == "Cleaver"
    root = V((x, y, 0))
    if heavy:
        # East is the top of the shaft in the actual thrust. The dropping blade goes west.
        # Keep the two semantic labels for the existing blade-direction witness.
        for side, label, sections in [
            (
                -1,
                "West crescent",
                [
                    (2.177, 0.183, 0.185),
                    (2.196, 0.157, 0.187),
                    (2.219, 0.114, 0.193),
                    (2.257, 0.016, 0.202),
                    (2.291, 0.008, 0.207),
                    (2.347, 0.006, 0.211),
                    (2.415, 0.008, 0.211),
                    (2.457, 0.015, 0.207),
                    (2.484, 0.096, 0.202),
                    (2.506, 0.132, 0.193),
                    (2.543, 0.177, 0.179),
                ],
            ),
            (
                1,
                "East crescent",
                [
                    (2.216, 0.165, 0.167),
                    (2.236, 0.14, 0.164),
                    (2.257, 0.112, 0.156),
                    (2.294, 0.06, 0.143),
                    (2.312, 0.008, 0.126),
                    (2.351, 0.003, 0.101),
                    (2.392, 0.009, 0.054),
                    (2.419, 0.016, 0.017),
                ],
            ),
        ]:
            f = Forge()
            rows = []
            for height, inner, outer in sections:
                weight = min(1, (outer - inner) * 25)
                rows.append(
                    [
                        V((x + side * (inner + (outer - inner) * t), y + d * weight, height))
                        for t, d in [
                            (1, 0),
                            (0.945, 0.005),
                            (0.837, 0.008),
                            (0.233, 0.013),
                            (0.083, 0.016),
                            (0, 0.013),
                            (0, -0.013),
                            (0.083, -0.016),
                            (0.233, -0.013),
                            (0.837, -0.008),
                            (0.945, -0.005),
                        ]
                    ]
                )
            f.panel(rows, h.steel, True, side < 0)
            f.m.append(h.edge)
            for i in range(len(f.indices)):
                if i % 11 in (0, 1, 9, 10):
                    f.indices[i] = 1
            seal(f, label, "prop_r")
        f = Forge()
        lathe(
            f,
            root,
            Z,
            [
                (2.22, 0.019),
                (2.248, 0.038),
                (2.273, 0.028),
                (2.397, 0.027),
                (2.411, 0.034),
                (2.449, 0.019),
            ],
            h.copper,
            14,
        )
        for z in [2.273, 2.346, 2.413]:
            for s in [-1, 1]:
                f.stud(root + V((-0.041, 0.014 * s, z)), 0.009, h.brass)
        for j in range(3):
            f.pipe(
                [
                    root + V((-0.035 - t * 0.132, -0.014 + 0.006 * t, 2.289 + 0.054 * j + 0.014 * t * t))
                    for t in seq(17)
                ],
                0.0023,
                h.copper,
            )
        seal(f, "Branch", "prop_r")
    f = Forge()
    length = 0.137 if heavy else 0.294
    rows = [
        [
            root
            + V(
                (
                    length * u + 0.014 + 0.056 * (abs(v - 0.5) - 0.5) * u**5,
                    -0.012 + 0.031 * sin(u * 7 + v) * u,
                    2.121 - (0.086 if heavy else 0.123) * v - 0.063 * u * u - 0.017 * sin(pi * u),
                )
            )
            for u in seq(39)
        ]
        for v in seq(15)
    ]
    from broadcloth import line

    line(f, rows, h.wool if heavy else h.field, V((0, 1, 0)))
    for i in [0, -1]:
        f.pipe(rows[i], 0.004, h.copper)
    for x in [0.018, 0.041]:
        lathe(
            f,
            root + Z * (2.087 - x),
            Z,
            [(-0.005, 0.019), (-0.004, 0.024), (0.005, 0.025), (0.007, 0.018)],
            h.ox,
            18,
        )
    seal(f, "Tassel", "prop_r")

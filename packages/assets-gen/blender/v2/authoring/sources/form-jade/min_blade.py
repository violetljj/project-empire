"""Hand-forged brush knife. Coordinates are palm-frame metres; +y is the cutting side."""

from math import cos, pi, sin

import qiang_kit as q
from regalia import Forge, angles, paint, seq


def chopper(grip, x, y, z):
    def done(f, tag):
        f.finish("Lower | prop_r | " + tag)["joint"] = "prop_r"

    wood = paint("Min · pear", (0.243, 0.101, 0.031), 0.0, 0.53, 212, 0.43)
    bloom = paint("Min · bloom", (0.095, 0.151, 0.182), 0.58, 0.41)
    f = Forge()
    rows = []
    for h, r in [
        (-0.113, 0.001),
        (-0.113, 0.02),
        (-0.11, 0.022),
        (-0.096, 0.021),
        (-0.075, 0.015),
        (-0.055, 0.01235),
        (0.055, 0.01235),
        (0.074, 0.016),
        (0.15, 0.021),
        (0.18, 0.018),
        (0.194, 0.001),
    ]:
        offset = 0.009 * max(0, (-0.079 - h) / 0.034) ** 2
        rows.append(
            [
                grip + z * h + y * offset + (x * cos(a) + y * sin(a)) * r
                for a in angles(40)
            ]
        )
    f.panel(rows, wood)
    f.pipe(rows[3], 0.002, q.hide, True)
    for i in range(0, 40, 4):
        f.pipe([row[i] for row in rows[1:-1]], 0.0004, q.hide, n=4)
    done(f, "pear haft")
    f = Forge()
    for t in seq(11, 0.079, 0.132):
        f.pipe(
            [
                grip
                + z * (t + 0.003 * sin(a))
                + (x * cos(a) + y * sin(a)) * (0.016 + 0.061 * (t - 0.075))
                for a in angles(40)
            ],
            0.0035,
            q.red,
            True,
        )
    f.panel(
        [
            [grip + z * h + (x * cos(a) + y * sin(a)) * r for a in angles(36)]
            for h, r in [(0.137, 0.019), (0.141, 0.022), (0.183, 0.024), (0.185, 0.001)]
        ],
        bloom,
    )
    for s in [-1, 1]:
        f.stud(grip + x * (s * 0.022) + z * 0.154, 0.004, q.gilt)
    done(f, "twine")
    # Belly and hooked nose form a single manifold loft. Grinding line follows the sweep.
    f = Forge()
    rows = []
    for t in seq(54):

        def profile(u, k, t=t):
            back = -0.006 - 0.012 * t
            width = 0.025 + 0.068 * min(1, t * 9) - 0.024 * sin(pi * t) + 0.099 * t**8
            h = 0.169 + t * 0.293 - t**7 * u**2 * 0.048
            h += 0.016 * (1 - t) ** 5 * u
            w = (0.011 - 0.005 * t) * (1 - 0.44 * u - 0.44 * max(0, (u - 0.78) / 0.22))
            return grip + z * h + y * (back + u * width) + x * k * w

        rows.append(
            [
                profile(u, k)
                for k in [1, -1]
                for u in (
                    [0, 0.08, 0.32, 0.59, 0.78, 1]
                    if k == 1
                    else [1, 0.78, 0.59, 0.32, 0.08, 0]
                )
            ]
        )
    rows.append([v.lerp(sum(rows[-1], grip * 0) / 12, 0.999) for v in rows[-1]])
    f.panel(rows, bloom)
    f.m.append(q.steel)
    for i in range(len(f.indices)):
        f.indices[i] = int(i % 12 in (4, 5, 6))
    for j in [1, 10]:
        f.pipe([row[j] for row in rows[9:49]], 0.0015, q.steel)
    done(f, "Hewing hook")

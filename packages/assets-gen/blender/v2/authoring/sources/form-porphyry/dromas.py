"""A one-humped dromedary. Entry points: dune(bridled=False), dune(), saddle(feet)."""

from math import cos, pi, sin

import bactrian
import workshop as w
from mathutils import Vector as V
from regalia import Forge, X, Z, angles, lathe, seq


def dune(bridled=True):
    """Build only the mount. No garments, rider, saddle, stirrups or panniers.

    Bare pack animal: with delivery.py's normal import paths in Blender, call
    dromas.dune(bridled=False). For the standard two reins, initialise the
    form-steeds deel palette first (k.hide, jade, copper, sable). All surfaces
    are in metres, -Y forward. Use palfrey.pose for a Knight-mounted rider.
    """
    from unittest.mock import patch

    import desert

    # Keep the two-humped camel's profiles intact for a mixed scene.
    with patch.multiple(
        bactrian,
        NECK=desert.NECK,
        HEAD=desert.HEAD,
        FORE=desert.FORE,
        HIND=desert.HIND,
    ):
        desert.body()
        if bridled:
            bactrian.trail()


def bridge(side):
    def cloth(u, v, d=0):
        low = 0.947 + 0.108 * abs(2 * u - 1) + 0.024 * sin(pi * 5 * u)
        y = 0.162 + 0.682 * u + 0.082 * (1 - v)
        x = 0.383 + 0.021 * sin(11 * u + 3 * v) - 0.151 * v**6
        return V((side * (x + d), y, low + (1.484 - low) * v))

    f = Forge()
    lines = [[cloth(u, v) for u in seq(51)] for v in seq(44)]
    f.panel(lines, w.field, False, side < 0)
    for i, m in [(0, w.bright), (3, w.wine), (6, w.brass)]:
        f.pipe(lines[i], 0.012, m)
    for i in [0, -1]:
        f.pipe([line[i] for line in lines], 0.009, w.ochre)
    w.done(f, "Saddle • Silk bedspread", "", 0.004)
    f = Forge()
    for u in seq(11, 0.069, 0.974):
        p = cloth(u, 0)
        lathe(
            f,
            p,
            -Z,
            [(0, 0.007), (0.027, 0.014), (0.046, 0.008), (0.102, 0.021)],
            w.wine if u < 0.5 else w.ochre,
            10,
        )
        f.stud(p - 0.025 * Z, 0.014, w.bright)
    f.finish("Saddle • Geometric fringe")
    # Canteen, circular shoulder straps and a side-bound cane stopper.
    p = V((side * 0.414, 0.603, 1.334))
    f = Forge()
    rows = [
        [p + V((side * 0.077 * k * sin(a), -0.176 * k * cos(a), z)) for a in angles(44)]
        for z, k in [
            (-0.19, 0.11),
            (-0.161, 0.684),
            (-0.06, 1),
            (0.032, 0.96),
            (0.096, 0.682),
            (0.153, 0.32),
            (0.191, 0.22),
        ]
    ]
    f.panel(rows, w.leather, True, side < 0)
    for i in [1, 4, 5]:
        f.pipe(rows[i], 0.008, w.nut, True)
    lathe(
        f,
        p,
        Z,
        [(0.17, 0.038), (0.196, 0.034), (0.204, 0.045), (0.221, 0.036), (0.222, 0.001)],
        w.brass,
    )
    f.pipe(
        [
            p + V((side * 0.002, 0.057, 0.12)),
            V((side * 0.314, 0.757, 1.552)),
            V((side * 0.162, 0.775, 1.638)),
            V((side * 0.092, 0.604, 1.754)),
        ],
        0.016,
        w.leather,
    )
    f.pipe(
        [
            p + V((side * 0.002, -0.068, 0.119)),
            V((side * 0.302, 0.354, 1.534)),
            V((side * 0.156, 0.342, 1.633)),
            V((side * 0.052, 0.424, 1.67)),
        ],
        0.017,
        w.nut,
    )
    f.finish("Saddle • Bridge waterskin")
    w.medallion("Saddle • Daystar", "", p + X * side * 0.077, side * X, 0.065)


def saddle(feet):
    from tack import saddle as seat

    seat(feet)
    for side in [-1, 1]:
        bridge(side)
    # The saddle is strapped around the ribcage ahead of the single hump.
    from desert import section

    f = Forge()
    for y, mat in [(-0.321, w.nut), (-0.302, w.brass), (-0.282, w.wine)]:
        hoop = []
        for a in angles(60):
            v = section(y, a)
            v.x *= 1.065
            v.z += 0.016 * cos(a)
            hoop.append(v)
        f.pipe(hoop, 0.013, mat, True)
    f.finish("Saddle • Wind braid")

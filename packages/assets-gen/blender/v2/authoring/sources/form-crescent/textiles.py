"""Camel and horse furniture. Side-woven straps sit outside the hump; the seat stays forward."""

from math import cos, pi, sin

import workshop as w
import zellij
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq


def tassel(f, p, length):
    lathe(
        f,
        p,
        -Z,
        [(0, 0.006), (0.013, 0.011), (0.023, 0.017), (0.039, 0.011), (length, 0.027)],
        w.crimson,
        13,
    )
    f.stud(p - 0.026 * Z, 0.018, w.brass)
    for a in angles(5):
        f.pipe(
            [p - 0.029 * Z, p + V((0.023 * sin(a), 0.023 * cos(a), -length))],
            0.004,
            w.wine,
        )


def panel(r, s):
    royal = r.code == "Hilal"
    horse = r.code == "Rih"

    def loom(u, v, d=0):
        y = 0.184 + 0.675 * u + 0.097 * (1 - v)
        if royal:
            low = 0.881 + 0.073 * (abs(2 * u - 1) ** 1.6)
        elif horse:
            low = 1.097 + 0.075 * cos(2 * pi * u)
        else:
            low = 1.021 + 0.093 * u - 0.082 * sin(pi * u) ** 3
        x = (
            (0.411 if horse else 0.381)
            + 0.021 * sin(11 * u + v) * (0.75 - 0.24 * v)
            - (0.241 if horse else 0.169) * v**8
            + 0.012 * (1 - v)
        )
        return V((s * (x + d), y, low + ((1.557 if horse else 1.508) - low) * v))

    f = Forge()
    rows = [[loom(u, v) for u in seq(62)] for v in seq(56)]
    f.panel(rows, w.field, False, s < 0)
    for j in [0, 2, 8, 12, 18]:
        f.pipe(
            rows[j],
            0.011,
            w.brass
            if j in (0, 12)
            else w.wine
            if royal
            else w.ivory
            if j == 2
            else w.crimson,
        )
    for i in (0, -1):
        f.pipe([line[i] for line in rows], 0.011, w.brass if royal else w.nut)
    w.done(f, "Saddle • Silk loom", "", 0.004)
    f = Forge()
    for center in seq(7, 0.083, 0.916):
        for d, mat in [(0.06, w.bright), (0.03, w.ochre)]:
            f.pipe(
                [
                    loom(center + x, 0.217 + v, 0.014)
                    for x, v in [(0, -d * 1.39), (-d, 0), (0, d * 1.39), (d, 0)]
                ],
                0.006,
                mat,
                True,
            )
        f.stud(loom(center, 0.22, 0.013), 0.011, w.brass)
    if royal:
        for j, u in enumerate(seq(9, 0.019, 0.976)):
            tassel(f, loom(u, 0, 0.011), 0.138 + 0.013 * (j % 2))
        for u in seq(4, 0.11, 0.94):
            f.pipe([loom(u, v, 0.013) for v in seq(28, 0.341, 0.86)], 0.009, w.brass)
        zellij.crescent(f, loom(0.51, 0.559, 0.026), Y * s, Z, 0.105)
    elif horse:
        for u in seq(12, 0.07, 0.921):
            f.pipe([loom(u, 0), loom(u, 0) - Z * 0.071], 0.008, w.ivory)
    else:
        for u in seq(16, 0.014, 0.978):
            f.pipe([loom(u, 0), loom(u, 0) - Z * 0.069], 0.008, w.nut)
        for v in [0.407, 0.473, 0.596, 0.65, 0.705]:
            f.pipe(
                [loom(u, v, 0.012) for u in seq(52)],
                0.009,
                w.ochre if v < 0.5 else w.crimson,
            )
    w.done(f, "Saddle • Geometric silk", "")
    if r.code == "Naqa":
        jar(s)
    if horse:
        zellij.badge("Saddle • Daystar", "", loom(0.586, 0.541, 0.017), s * X, 0.071)


def jar(s):
    p = V((s * 0.44, 0.551, 1.295))
    f = Forge()
    clay = paint("Qamar • burnished jar", (0.35, 0.115, 0.051), 0.12, 0.424, 160)
    xy = [
        (-0.147, 0.043),
        (-0.134, 0.087),
        (-0.06, 0.116),
        (0.03, 0.119),
        (0.085, 0.084),
        (0.114, 0.038),
        (0.151, 0.035),
        (0.157, 0.046),
        (0.168, 0.046),
    ]
    f.panel(
        [
            [p + V((s * 0.64 * r * sin(a), r * cos(a), z)) for a in angles(48)]
            for z, r in xy
        ],
        clay,
        True,
        s > 0,
    )
    for z, r in xy[1:6:2]:
        f.pipe(
            [p + V((s * 0.644 * r * sin(a), r * cos(a), z)) for a in angles(40)],
            0.007,
            w.brass,
            True,
        )
    lathe(f, p, Z, [(0.155, 0.027), (0.179, 0.032), (0.184, 0.002)], w.nut)
    for k in [-1, 1]:
        f.pipe(
            [
                p + V((0, k * 0.038, 0.134)),
                p + V((0, k * 0.112, 0.147)),
                p + V((0, k * 0.116, 0.051)),
            ],
            0.011,
            clay,
        )
        f.pipe(
            [
                p + V((0, k * 0.109, 0.124)),
                V((s * 0.362, 0.535 + k * 0.112, 1.48)),
                V((s * 0.157, 0.482 + k * 0.145, 1.646)),
                V((s * 0.057, 0.572, 1.745)),
            ],
            0.011,
            w.leather,
        )
    f.finish("Saddle • Bridge pottery")


def collar(royal):
    from unittest.mock import patch

    import bactrian
    from desert import NECK

    with patch.object(bactrian, "NECK", NECK):
        if royal:

            def cover(u, v, d):
                a = (u - 0.5) * pi * 1.446 + pi
                return bactrian.throat(0.219 + v * 0.251, a, 0.019 + d)

            w.scales("Breast collar • Cashmere pectoral", "", cover, 23, 5)
            f = Forge()
            for u in seq(14, 0.052, 0.949):
                tassel(f, cover(u, 0.149, 0.024), 0.136)
            w.done(f, "Breast collar • Geometric pendants", "")
        else:
            f = Forge()
            for j, t in enumerate([0.226, 0.245, 0.268, 0.374, 0.393]):
                f.pipe(
                    [bactrian.throat(t, a, 0.014) for a in angles(60)],
                    0.008,
                    w.ochre if j % 2 else w.brass,
                    True,
                )
            f.finish("Breast collar • Cashmere wind bands")


def mount(r, feet, mats):
    import regiments
    import tack

    if r.mount == "camel":
        from unittest.mock import patch

        import dromas

        dromas.dune()
        with patch.object(dromas, "bridge", lambda s: panel(r, s)):
            dromas.saddle(feet)
        collar(r.code == "Hilal")
    else:
        from types import SimpleNamespace

        import cavalier_horse
        import destrier
        import trappings

        destrier.build()
        trappings.groom(r)
        cavalier_horse.bridle(mats)
        tack.saddle(feet)
        regiments.saddle_fit()
        for side in (1, -1):
            panel(r, side)
        trappings.extras(SimpleNamespace(code="Swift", tool=r.tool))

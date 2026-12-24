"""Hussar fittings, asymmetric travel mantle, mounted wing and dress harness."""

from math import cos, exp, pi, sin

import destrier
from mathutils import Vector as V
from regalia import (
    Forge,
    X,
    Y,
    Z,
    angles,
    cloth,
    disk,
    dyes,
    insignia,
    lathe,
    paint,
    seq,
)


def pinion(f, root, direction, width, quill, vein):
    """Hollow ridged eagle feather. Cambered vanes along a gilt rachis."""
    normal = X
    plane = normal.cross(direction).normalized()
    unit = direction.normalized()
    normal = unit.cross(plane).normalized()

    def shaft(t):
        return root + t * direction + plane * (width * 1.17 * sin(t * pi)) + 0.012 * normal * sin(t * pi)

    def vane(t, a):
        radius = width * (0.021 + sin(t * pi) ** 0.689) * (0.81 + 0.23 * t)
        ripple = 0.0012 * cos(a * 2 + t * 137)
        return (
            shaft(t) + plane * cos(a) * radius + normal * (0.0035 * sin(a) + 0.006 * cos(a) ** 2 + ripple)
        )

    rows = [[vane(t, a) for a in angles(16)] for t in seq(45)]
    f.panel(rows, quill)
    for s in (-1, 1):
        f.pipe([shaft(t) + normal * s * 0.0044 for t in seq(28, 0, 0.83)], 0.0019, vein)


def flight():
    blue, ivory, braid, _ = cloth()
    _steel, gold, dark, bright = dyes()
    white = paint("Osprey", (0.718, 0.647, 0.448), 0.11, 0.44, 812)
    rust = paint("Vermilion", (0.196, 0.011, 0.014), 0, 0.59, 476)
    # Seat-mounted, not an extension of the rider's spine. The outward
    # curvature leaves the rider free to lean, parry, and turn his head.
    f = Forge()

    def rail(t):
        return V(
            (-0.167 - 0.077 * t - 0.033 * sin(pi * t), 0.295 + 0.389 * t - 0.12 * t * t, 1.608 + 1.388 * t)
        )

    rows = []
    for t in seq(71):
        pts = []
        for a in angles(24):
            r = 0.028 - 0.007 * t
            pts.append(rail(t) + V((r * cos(a), 0.044 * sin(a), -0.006 * sin(a))))
        rows.append(pts)
    f.panel(rows, dark)
    for j in range(2):
        s = 2 * j - 1
        for u in (-0.024, 0.024):
            f.pipe([rail(t) + V((s * (0.023 - 0.006 * t), u, 0)) for t in seq(57)], 0.006, gold)
        for t in seq(11, 0.103, 0.972):
            f.stud(rail(t) + X * s * (0.028 - 0.007 * t), 0.007, bright)
        disk(f, rail(0.072) + X * s * 0.021, s * X, 0.058)
    for t in [0.062, 0.117, 0.154, 0.188, 0.968, 0.994]:
        f.pipe(
            [
                rail(t) + V(((0.031 - 0.006 * t) * cos(a), 0.047 * sin(a), -0.007 * sin(a)))
                for a in angles(32)
            ],
            0.006,
            bright,
            True,
        )
    f.finish("Saddle • Falcon arch")
    f = Forge()
    for j in range(14):
        t = j / 13
        d = V((-0.019 - 0.039 * t, 0.241 + 0.239 * sin(1.99 * t), -0.117 + 0.427 * t**1.638))
        pinion(f, rail(0.247 + 0.751 * t), d, 0.049 + 0.009 * t, white if j % 4 != 1 else ivory, braid)
    f.finish("Saddle • Falcon wing")
    # A half-circle pelisse attached at the left clavicle, lined in gold.
    f = Forge()

    def fly(t, u, d=0):
        v = t * 0.94 + t**4 * (0.111 - 0.191 * (1 - abs(u)) ** 4)
        billow = 0.027 * sin(6 * t + 7 * u) * t + 0.073 * sin(4 * t) * t
        return V(
            (
                0.186 + 0.079 * t + u * (0.104 + 0.186 * t) + billow + d,
                -0.079 + v * 0.962 - 0.048 * u * (1 - v),
                2.298
                + (0.039 + 0.025 * u * u) * exp(-(((t - 0.129) / 0.144) ** 2))
                - 0.071 * u * u
                - 0.636 * v
                - 0.121 * u * t
                + 0.082 * t * sin(8 * t + 4 * u)
                + 0.042 * t * sin(11 * u + 2 * t)
                + 0.076 * t * t
                + 0.029 * sin(3 * u + 3 * t),
            )
        )

    rows = [[fly(t, u) for u in seq(66, -1, 1)] for t in seq(82)]
    f.panel(rows, rust, False)
    for row in ([r[0] for r in rows], [r[-1] for r in rows], rows[-1]):
        f.pipe(row, 0.006, braid)
    for s in (-1, 1):
        f.pipe([fly(t, s * 0.938, 0.002) for t in seq(74)], 0.0025, bright)
    f.pipe([fly(0.975, u) for u in seq(68, -1, 1)], 0.003, bright)
    f.finish("Chest | Pelisse", 0.005)
    # Appliqué follows the warp and folds over the outside of the mantle.
    f = Forge()

    def crest(x, z):
        t = 0.557 - z / 0.975
        u = -x / 0.224
        q = fly(t, u)
        n = (fly(t, u + 0.002) - q).cross(fly(t + 0.002, u) - q).normalized()
        return q + 0.007 * n

    insignia(f, crest, 0.119, braid)
    f.finish("Chest | Cloak cross", 0.002)
    f = Forge()
    for i in range(4):
        f.pipe([fly(t, -0.84 + 0.151 * i, 0.003) for t in seq(24, 0, 0.351)], 0.003, bright)
    pt = V((0.163, -0.144, 2.218))
    n = V((0.61, -0.72, 0.25)).normalized()
    disk(f, pt, n, 0.044)
    f.stud(pt + n * 0.017, 0.022, blue)
    for j in range(2):
        f.pipe(
            [
                pt.lerp(V((-0.158, -0.134, 2.225)), t)
                + V((0, -0.097 * sin(pi * t), -(0.056 + 0.016 * j) * sin(pi * t)))
                for t in seq(42)
            ],
            0.004,
            bright,
        )
    disk(f, V((-0.158, -0.134, 2.225)), V((-0.61, -0.72, 0.25)), 0.027)
    f.finish("Chest | Gorget chain")


def honours():
    """Harness jewels spaced along the actual breast strap and brow band."""
    blue, ivory, braid, _hide = cloth()
    _steel, _gold, _dark, bright = dyes()
    f = Forge()
    for s in (-1, 1):

        def arc(t, s=s):
            a = min(1, t * 1.49) * pi / 2
            return V((s * (0.337 * sin(a) + 0.016 * t), -0.895 + 0.63 * t**1.88, 1.31 + 0.225 * t * t))

        for j in range(2):
            f.pipe(
                [
                    arc(t) + V((s * 0.008, -0.006, -0.027 - 0.012 * j - 0.084 * sin(pi * t)))
                    for t in seq(60, 0, 0.967)
                ],
                0.005,
                braid,
            )
        for i in range(7):
            t = 0.11 + i * 0.138
            n = V((s * t * 1.5, -0.841 + t * 0.41, 0.16)).normalized()
            p = arc(t) + n * 0.011
            disk(f, p, n, 0.021 if i % 2 == 0 else 0.015)
            f.stud(p + n * 0.006, 0.009, blue)
            if i % 2 == 0:
                lathe(
                    f,
                    p - Z * 0.028,
                    -Z,
                    [(0, 0.006), (0.016, 0.014), (0.048, 0.008), (0.058, 0.001)],
                    bright,
                    10,
                )
    p = V((0, -0.919, 1.286))
    disk(f, p, -Y, 0.086)
    lathe(f, p, -Y, [(0.016, 0.068), (0.023, 0.062), (0.023, 0.002)], blue)
    insignia(f, lambda x, z: p + V((x, -0.026, z)), 0.048, ivory)
    f.finish("Breast collar • Parade")
    f = Forge()

    def brow(t):
        a = t * 1.179
        return destrier.face(0.125 + 0.061 * (1 - t * t), a) + 0.019 * (X * sin(a) + destrier.N * cos(a))

    for off in [0.0, 0.018]:
        f.pipe([brow(t) + destrier.N * 0.003 - Z * off for t in seq(66, -1, 1)], 0.005, bright)
    k = brow(0) + destrier.N * 0.005
    disk(f, k, destrier.N, 0.041)
    f.stud(k + destrier.N * 0.009, 0.023, blue)
    for t in seq(12, -0.96, 0.96):
        f.stud(brow(t) - Z * 0.009, 0.007, braid)
    f.finish("Destrier • Eyes • Forelock jewel")
    for s in (-1, 1):
        f = Forge()
        for j in range(4):
            y = 0.414 + 0.072 * j
            p = destrier.barrel(y, 2.09)
            p.x = s * (p.x + 0.049)
            p.z -= 0.011
            lathe(
                f,
                p,
                -Z,
                [(-0.016, 0.006), (0.011, 0.018), (0.021, 0.009), (0.081, 0.022), (0.092, 0.001)],
                blue,
                18,
            )
            for t in (0.014, 0.024):
                f.pipe(
                    [p + V((0.013 * cos(a), 0.013 * sin(a), -t)) for a in angles(16)], 0.003, bright, True
                )
        f.finish("Barding • Fringe")

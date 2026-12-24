"""Tarred leather cowl over a riveted blue mantle. Cross on the spine, not under the load."""

from math import cos, pi, sin

from mathutils import Vector as V
from regalia import Forge, X, Z, angles, cloth, disk, dyes, insignia, paint, seq


def hood():
    steel, gold, dark, bright = dyes()
    blue, ivory, braid, hide = cloth()
    rust = paint("Cinnabar wax", (0.199, 0.052, 0.018), 0.045, 0.52, 353)
    f = Forge()

    def crown(a, t, d=0):
        r = (1 - t**2.2) ** 0.50
        r *= 1 + 0.035 * cos(12 * a) * (1 - t**6)
        return V(
            (
                (0.113 * r + d) * sin(a),
                -0.076 + 0.033 * t**3 - (0.143 * r + d) * cos(a),
                1.645 + 0.184 * t + 0.061 * cos(a) * (1 - t),
            )
        )

    f.panel([[crown(a, t) for a in angles(120)] for t in seq(44, 0, 0.99999)], rust)
    f.finish("Spangenhelm • skull", 0.004)
    f = Forge()
    f.panel([[crown(a, t, 0.005) for a in angles(120)] for t in seq(8, 0, 0.18)], dark)
    for t in (0, 0.18):
        f.pipe([crown(a, t, 0.006) for a in angles(100)], 0.003, gold, True)
    for a in angles(24):
        f.stud(crown(a, 0.081, 0.005), 0.0042, bright)
    for a in angles(6):
        f.pipe([crown(a, t, 0.003) for t in seq(53, 0.186, 0.998)], 0.004, braid)
    disk(f, crown(0, 0.999), Z, 0.021)
    f.finish("Spangenhelm • quilting")
    f = Forge()
    for s in (-1, 1):

        def at(t, u):
            a = 0.894 + 1.345 * u + t * 0.073
            return V(
                (
                    s * (0.114 - 0.024 * t) * sin(a),
                    -0.076 - (0.143 - 0.018 * t) * cos(a),
                    1.66 + 0.05 * cos(a) - 0.106 * t - 0.02 * sin(pi * u) * t,
                )
            )

        rows = [[at(t, u) for u in seq(25)] for t in seq(24)]
        f.panel(rows, hide, False, s > 0)
        f.pipe(
            [i[0] for i in rows] + rows[-1][1:] + [i[-1] for i in rows[-2::-1]],
            0.004,
            gold,
        )
        disk(f, at(0.36, 0.45), X * s, 0.026)
    f.finish("Spangenhelm • ear folds", 0.005)
    f = Forge()
    neck = [
        [
            crown(a, 0.035, -0.004)
            - Z * t * (0.136 + 0.047 * cos(a))
            + V((0.009 * sin(a), -0.011 * cos(a), 0)) * t * t
            for a in seq(46, 1.74, 2 * pi - 1.74)
        ]
        for t in seq(26)
    ]
    f.panel(neck, hide, False, True)
    f.pipe(neck[-1], 0.003, gold)
    f.finish("Spangenhelm • nape", 0.004)


def doublet():
    steel, gold, dark, bright = dyes()
    blue, ivory, braid, hide = cloth()
    russet = paint("Bay coat", (0.138, 0.047, 0.019), 0.01, 0.566, 339)

    def contour(a, t, d=0):
        r = (
            0.177
            + 0.05 * sin(1.99 * t) ** 2
            - 0.091 * t**9
            + 0.003 * sin(a * 16 + 1.6 * t)
        )
        h = 0.119 + 0.051 * sin(2.45 * t) ** 2 - 0.03 * t**7
        return V(((r + d) * sin(a), -0.037 - (h + d) * cos(a), 1.064 + 0.429 * t))

    f = Forge()
    f.panel([[contour(a, t) for a in angles(104)] for t in seq(42)], russet)
    for a in angles(16):
        f.pipe([contour(a, t, 0.002) for t in seq(42, 0, 0.6)], 0.0023, dark)
    f.finish("Chest | slashed cuirass")
    f = Forge()

    def cape(a, t, d=0):
        base = 0.31 + 0.279 * sin(a) ** 2 + 0.123 * cos(a)
        return contour(
            a, base + (1 - base) * t, 0.012 + d + 0.006 * sin(12 * a + t * 2.17)
        )

    rows = [[cape(a, t) for a in angles(144)] for t in seq(44)]
    f.panel(rows, blue)
    for i in (0, 3):
        f.pipe(rows[i], 0.0037 if not i else 0.0025, braid, True)
    f.finish("Chest | storm cape", 0.006)
    f = Forge()

    def patch(x, z):
        a = pi + x / 0.211
        base = 0.31 + 0.279 * sin(a) ** 2 + 0.123 * cos(a)
        return cape(a, (0.551 + z / 0.429 - base) / (1 - base), 0.005)

    insignia(f, patch, 0.112, ivory, braid)
    f.finish("Chest | cross pattée")
    f = Forge()
    for j in range(2):
        f.panel(
            [
                [
                    V(
                        (
                            (0.155 - 0.018 * j + 0.021 * cos(t)) * sin(a),
                            -0.053 - (0.157 - 0.019 * j + 0.021 * cos(t)) * cos(a),
                            1.467
                            + 0.041 * j
                            + 0.031 * sin(t)
                            + 0.013 * sin(4 * a + j)
                            - 0.012 * cos(a),
                        )
                    )
                    for a in angles(88)
                ]
                for t in seq(17, -2.5, 2.59)
            ],
            blue,
        )
    f.finish("Head | folded hood")

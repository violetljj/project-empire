"""Fishtail stock, faceted blued barrel, pierced guard, moving serpentine & glowing cord."""

from math import pi, sin

from gunner_stations import BORE, BUTT, FRONT, GRIP, MUZZLE, PIVOT, REST
from mathutils import Matrix
from mathutils import Vector as V
from regalia import Forge, cloth, disk, dyes, lathe, paint, seq


def make():
    steel, gold, dark, bright = dyes()
    _, _, braid, hide = cloth()
    wood = paint("Polished pear wood", (0.234, 0.069, 0.025), 0.026, 0.37, 238, 0.45)
    gunmetal = paint("Burnished flint", (0.114, 0.134, 0.153), 0.82, 0.326, 227, 0.25)
    coal = paint("Spent coal", (0.008, 0.006, 0.005))
    amber = paint("Ember", (1, 0.171, 0.013), 0.08, 0.66)
    rope = paint("Waxed wick", (0.58, 0.33, 0.14))
    mat = Matrix(REST.tolist())
    right, back, up = mat.col

    def p(x, t, z):
        return V(GRIP) + mat @ V((x + 0.052 * max(0, min(1, (-t - 0.045) / 0.105)), -t, z))

    def stock(f, sections, m):
        rows = []
        for t, w, b, h in sections:
            k = min(0.006, w * 0.38, (h - b) * 0.4)
            edge = [
                (w, b + k),
                (w, h - k),
                (w - k, h),
                (-w + k, h),
                (-w, h - k),
                (-w, b + k),
                (-w + k, b),
                (w - k, b),
            ]
            rows.append([p(x, t, z) for x, z in edge])
        f.panel(rows, m)

    f = Forge()
    stock(
        f,
        [
            (-BUTT, 0.001, 0.087, 0.09),
            (-BUTT, 0.029, 0.061, 0.134),
            (-0.146, 0.029, 0.063, 0.134),
            (-0.121, 0.025, 0.077, 0.132),
            (-0.07, 0.024, 0.076, 0.124),
            (-0.023, 0.029, 0.062, 0.119),
            (0.022, 0.033, 0.056, 0.117),
            (0.154, 0.034, 0.057, 0.115),
            (0.282, 0.033, 0.063, 0.114),
            (0.34, 0.029, 0.079, 0.111),
            (0.556, 0.026, 0.087, 0.111),
            (0.596, 0.022, 0.094, 0.109),
            (0.598, 0.002, 0.101, 0.103),
        ],
        wood,
    )
    for s in [-1, 1]:
        f.pipe(
            [
                p(s * x, t, z)
                for x, t, z in [
                    (0.029, -0.15, 0.079),
                    (0.026, -0.121, 0.088),
                    (0.024, -0.07, 0.087),
                    (0.029, -0.02, 0.067),
                    (0.034, 0.15, 0.072),
                    (0.034, 0.281, 0.079),
                    (0.027, 0.36, 0.096),
                    (0.026, 0.564, 0.101),
                ]
            ],
            0.0028,
            braid,
        )
    f.finish("Sword • fishtail stock")
    f = Forge()
    stock(
        f,
        [
            (-BUTT - 0.005, 0.001, 0.092, 0.093),
            (-BUTT - 0.004, 0.031, 0.057, 0.137),
            (-0.15, 0.031, 0.058, 0.137),
            (-0.149, 0.021, 0.068, 0.127),
        ],
        gold,
    )
    for s in [-1, 1]:
        for j in range(3):
            f.stud(p(0.031 * s, -0.156, 0.122 - 0.024 * j), 0.0043, bright)
        disk(f, p(0.026 * s, -0.121, 0.104), right * s, 0.017)
    f.finish("Sword • heel iron")

    f = Forge()
    lathe(
        f,
        p(0, 0, BORE),
        -back,
        [
            (-0.057, 0.002),
            (-0.055, 0.034),
            (-0.05, 0.036),
            (0.077, 0.036),
            (0.243, 0.032),
            (0.674, 0.029),
            (0.767, 0.03),
            (0.829, 0.038),
            (MUZZLE, 0.04),
            (MUZZLE, 0.023),
            (0.788, 0.022),
        ],
        gunmetal,
        12,
    )
    lathe(f, p(0, 0, BORE), -back, [(0.782, 0.001), (0.787, 0.023), (0.833, 0.023)], coal, 16)
    f.finish("Sword • barrel")
    for t, r in [
        (-0.039, 0.036),
        (0.133, 0.035),
        (0.323, 0.032),
        (0.555, 0.031),
        (0.763, 0.032),
        (0.845, 0.041),
    ]:
        f = Forge()
        lathe(
            f,
            p(0, t, BORE),
            -back,
            [
                (-0.012, r - 0.002),
                (-0.009, r + 0.002),
                (0.005, r + 0.002),
                (0.009, r + 0.003),
                (0.012, r - 0.002),
            ],
            bright,
            24,
        )
        if 0 < t < 0.6:
            stock(f, [(t + dt, r, 0.055 if t < 0.31 else 0.073, BORE) for dt in [-0.009, 0.009]], gold)
            for s in [-1, 1]:
                f.stud(p(r * s, t, 0.103), 0.004, bright)
        f.finish("Sword • chased ferrule")
    f = Forge()
    lathe(
        f,
        p(0, 0, 0.077),
        -back,
        [(0.306, 0.009), (0.639, 0.009), (0.643, 0.011), (0.672, 0.011), (0.676, 0.001)],
        hide,
        20,
    )
    lathe(f, p(0, 0.657, 0.077), -back, [(-0.018, 0.012), (0.017, 0.012), (0.019, 0.001)], gold)
    f.pipe([p(0, 0.782, 0.156), p(0, 0.782, 0.181), p(0, 0.8, 0.157)], 0.006, gold)
    f.finish("Sword • rammer")
    for j, t in enumerate([0, FRONT]):
        f = Forge()
        lathe(
            f,
            p(0, t, 0),
            up,
            [
                (-0.068, 0.002),
                (-0.066, 0.021),
                (-0.056, 0.021),
                (-0.045, 0.017),
                (0.045, 0.017),
                (0.059, 0.024),
                (0.079, 0.025),
            ],
            wood,
            24,
        )
        for z in (-0.057, 0.055):
            lathe(
                f,
                p(0, t, z),
                up,
                [(-0.006, 0.022), (-0.004, 0.023), (0.005, 0.023), (0.006, 0.018)],
                gold,
            )
        for z in seq(9, -0.042, 0.041):
            lathe(f, p(0, t, z), up, [(-0.002, 0.017), (0.001, 0.018), (0.002, 0.017)], dark, 16)
        f.finish("Sword • " + ("foregrip" if j else "trigger"))
    f = Forge()
    f.pipe(
        [
            p(0, t, z)
            for t, z in [
                (0.009, -0.062),
                (0.049, -0.066),
                (0.087, -0.029),
                (0.102, 0.018),
                (0.096, 0.049),
                (0.083, 0.058),
            ]
        ],
        0.006,
        gold,
    )
    f.pipe(
        [p(0, t, z) for t, z in [(0.074, 0.061), (0.063, 0.029), (0.061, 0.012), (0.072, 0.004)]],
        0.005,
        steel,
    )
    f.pipe(
        [p(0, t, z) for t, z in [(FRONT, -0.061), (0.304, -0.059), (0.348, 0.009), (0.387, 0.092)]],
        0.009,
        hide,
    )
    f.finish("Sword • scalloped guard")
    f = Forge()
    disk(f, p(-0.038, 0.044, 0.104), -right, 0.024)
    lathe(
        f,
        p(-0.048, 0.096, 0.12),
        up,
        [(-0.023, 0.005), (-0.012, 0.026), (0.003, 0.021), (0.003, 0.002)],
        gold,
        24,
    )
    f.finish("Sword • pan")
    f = Forge()
    f.pipe(
        [
            p(PIVOT[0], t, z)
            for t, z in [
                (0.044, 0.104),
                (0.02, 0.13),
                (0.011, 0.163),
                (0.018, 0.178),
                (0.037, 0.183),
                (0.055, 0.178),
                (0.065, 0.172),
            ]
        ],
        0.009,
        gunmetal,
    )
    disk(f, p(-0.049, 0.044, 0.104), -right, 0.009)
    lathe(f, p(-0.044, 0.058, 0.181), up, [(-0.013, 0.012), (0.003, 0.012), (0.005, 0.004)], bright)
    f.pipe(
        [p(-0.044, 0.058 + 0.047 * t, 0.178 - 0.018 * t + 0.006 * sin(pi * t)) for t in seq(16)],
        0.006,
        rope,
    )
    f.stud(p(-0.044, 0.105, 0.16), 0.009, amber)
    f.finish("Sword • serpentine")

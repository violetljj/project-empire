"""Elm stock, bronze rocker, red sliding magazine and triple bolt bed."""

from math import sin

from mathutils import Matrix
from mathutils import Vector as V
from regalia import Forge, lathe, paint, seq
from lian_kit import dyes, sun
from lian_stations import GRIP, REST, FRONT, PIVOT, WIDTH, TIP, CATCH, STRING


def make():
    ink, gold, red, team, hide = dyes()
    wood = paint("Elm", (0.186, 0.061, 0.017), 0.02, 0.47, 210, 0.54)
    horn = paint("Horn", (0.115, 0.044, 0.023), 0.07, 0.37, 345, 0.37)
    cord = paint("Silk cord", (0.6, 0.421, 0.22), 0, 0.57, 401, 0.28)
    basis = Matrix(REST.tolist())
    side, rear, up = basis.col

    def at(x, t, z):
        return V(GRIP) + basis @ V((x, -t, z))

    def beam(f, profile, mat, s=0.004):
        rows = []
        for t, w, z, h in profile:
            rows.append(
                [
                    at(x, t, d)
                    for x, d in [
                        (w, z + s),
                        (w, h - s),
                        (w - s, h),
                        (-w + s, h),
                        (-w, h - s),
                        (-w, z + s),
                        (-w + s, z),
                        (w - s, z),
                    ]
                ]
            )
        # Close the cut ends by tapering both end rings to the centre.
        for i in [0, -1]:
            centre = sum(rows[i], V((0, 0, 0))) / len(rows[i])
            cap = [centre.lerp(k, 0.002) for k in rows[i]]
            rows.insert(0, cap) if not i else rows.append(cap)
        f.panel(rows, mat)

    f = Forge()
    beam(
        f,
        [
            (-0.219, 0.006, 0.117, 0.131),
            (-0.215, 0.03, 0.11, 0.137),
            (-0.176, 0.03, 0.108, 0.14),
            (-0.109, 0.031, 0.106, 0.141),
            (-0.035, 0.038, 0.076, 0.143),
            (0.061, 0.044, 0.071, 0.143),
            (0.312, 0.043, 0.075, 0.143),
            (0.51, 0.041, 0.073, 0.143),
            (0.53, 0.039, 0.083, 0.135),
            (0.535, 0.005, 0.101, 0.118),
        ],
        wood,
    )
    for x in [-0.035, -0.012, 0.012, 0.035]:
        f.pipe([at(x, t, 0.144) for t in [-0.015, 0.105, 0.48, 0.52]], 0.004, gold)
    for s in [-1, 1]:
        f.pipe(
            [
                at(s * (0.031 if t < 0 else 0.04), t, z)
                for t, z in [(-0.196, 0.122), (-0.092, 0.12), (0.136, 0.1), (0.513, 0.11)]
            ],
            0.003,
            red,
        )
    f.finish("Sword • elm")
    f = Forge()
    for t in [0.029, 0.205, 0.295, 0.49]:
        beam(f, [(t + d, 0.046, 0.069, 0.145) for d in [-0.012, 0.012]], ink)
        for s in [-1, 1]:
            f.stud(at(s * 0.046, t, 0.102), 0.008, gold)
    f.finish("Sword • rail clamps")
    f = Forge()
    # A hooded channel leaves a physical opening for the arrows at the floor.
    beam(
        f,
        [
            (0.061, 0.006, 0.214, 0.244),
            (0.065, 0.046, 0.176, 0.276),
            (0.088, 0.047, 0.174, 0.288),
            (0.421, 0.046, 0.174, 0.287),
            (0.456, 0.045, 0.174, 0.266),
            (0.461, 0.007, 0.211, 0.234),
        ],
        red,
    )
    for z in [0.182, 0.269]:
        beam(f, [(0.061, 0.049, z, z + 0.012), (0.453, 0.049, z, z + 0.012)], gold)
    for t in [0.091, 0.403]:
        beam(f, [(t + d, 0.05, 0.174, 0.292) for d in [-0.013, 0.013]], ink)
    for s in (-1, 1):
        for k in range(3):
            f.pipe(
                [at(0.048 * s, t, 0.207 + k * 0.017) for t in seq(24, 0.111, 0.383)], 0.0044, horn
            )
        for t in [0.091, 0.403]:
            for z in [0.196, 0.256]:
                f.stud(at(s * 0.051, t, z), 0.006, gold)
        sun(f, at(s * 0.054, 0.248, 0.228), s * side, 0.047)
    f.finish("Sword • hopper")
    f = Forge()
    for x in [-0.023, 0, 0.023]:
        lathe(f, at(x, 0.104, 0.292), -rear, [(0, 0.006), (0.289, 0.006), (0.293, 0.002)], horn, 12)
    f.finish("Sword • lid grooves")
    f = Forge()
    # Guide cheeks keep the box above the string and the grip below it.
    for t in [0.108, 0.317]:
        for x in [-0.012, 0.012]:
            f.pipe([at(x, t, 0.117), at(x, t, 0.202)], 0.005, ink)
    f.finish("Sword • slide")
    for t, name in [(0, "rocker grip"), (FRONT, "cradle")]:
        f = Forge()
        lathe(
            f,
            at(0, t, 0),
            up,
            [
                (-0.086, 0.001),
                (-0.081, 0.02),
                (-0.065, 0.02),
                (-0.06, 0.016),
                (0.05, 0.016),
                (0.064, 0.021),
                (0.099, 0.023),
                (0.105, 0.002),
            ],
            hide,
            32,
        )
        for z in [-0.067, 0.066]:
            lathe(
                f,
                at(0, t, z),
                up,
                [(-0.006, 0.018), (-0.004, 0.022), (0.005, 0.022), (0.006, 0.018)],
                gold,
                24,
            )
        for z in seq(8, -0.054, 0.048):
            lathe(f, at(0, t, z), up, [(-0.003, 0.016), (0.001, 0.017), (0.003, 0.016)], horn, 19)
        f.finish("Sword • " + name)
    f = Forge()
    pivot = V(GRIP) + basis @ V(PIVOT)
    lathe(
        f,
        pivot,
        side,
        [
            (-0.083, 0.001),
            (-0.08, 0.021),
            (-0.072, 0.029),
            (0.072, 0.029),
            (0.08, 0.021),
            (0.083, 0.001),
        ],
        ink,
        28,
    )
    for s in [-1, 1]:
        sun(f, pivot + s * side * 0.081, s * side, 0.019)
    f.finish("Sword • bronze pin")
    f = Forge()
    for s in (-1, 1):

        def link(x, t, z):
            return at(s * x, t, z)

        f.pipe(
            [
                link(0.065, t, z)
                for t, z in [
                    (0, 0.101),
                    (0.037, 0.18),
                    (0.123, 0.282),
                    (0.153, 0.325),
                    (0.207, 0.326),
                ]
            ],
            0.013,
            gold,
            False,
            14,
        )
        f.pipe(
            [link(0.063, t, z) for t, z in [(0.014, 0.151), (0.127, 0.307), (0.197, 0.312)]],
            0.005,
            ink,
        )
        f.pipe([link(0.065, 0.207, 0.326), link(0, 0.207, 0.326)], 0.015, hide)
    f.finish("Sword • rocker")
    for s in [-1, 1]:

        def arc(q, d=0, h=0, s=s):
            # Recurved horn ears; most of the flex comes from the inner limb.
            return at(
                s * q * WIDTH,
                0.483 - (0.483 - TIP) * q * q - 0.05 * sin(q**3 * 3.14159) + d,
                0.109 + 0.045 * q + h,
            )

        f = Forge()
        for k, length in enumerate([1, 0.84, 0.57]):

            def strip(q, k=k):
                w = (0.041 - 0.024 * q) * (1 - 0.08 * k)
                return [
                    arc(q, -0.014 * k + 0.009 * d, w * z)
                    for d, z in [
                        (-1, -0.85),
                        (-1, 0.85),
                        (-0.75, 1),
                        (0.75, 1),
                        (1, 0.85),
                        (1, -0.85),
                        (0.75, -1),
                        (-0.75, -1),
                    ]
                ]

            f.panel([strip(q) for q in seq(64, 0, length)], ink if not k else horn, True, s < 0)
        f.finish("Sword • horn limb")
        f = Forge()
        for q in [0.135, 0.268, 0.56, 0.768, 0.944]:
            h = 0.044 - 0.024 * q
            depth = 0.041 if q < 0.6 else 0.022
            f.pipe(
                [arc(q, y, z * h) for y, z in [(0.012, -1), (0.012, 1), (-depth, 1), (-depth, -1)]],
                0.0058,
                red if q in [0.268, 0.768] else gold,
                True,
            )
        f.stud(arc(1), 0.016, gold)
        f.pipe([arc(q, 0.006, 0.041 - 0.024 * q) for q in seq(48)], 0.0038, gold)
        f.finish("Sword • horn bindings")
        f = Forge()
        f.pipe(
            [at(0.023 * s, CATCH, STRING).lerp(arc(1), u) for u in seq(28)], 0.0044, cord, False, 11
        )
        f.finish("Sword • cord")
    f = Forge()
    f.pipe([at(x, CATCH, STRING) for x in seq(9, -0.025, 0.025)], 0.0053, cord)
    f.finish("Sword • saddle")
    for x in [-0.023, 0, 0.023]:
        f = Forge()
        p = at(x, CATCH, STRING)
        lathe(f, p, -rear, [(0, 0.004), (0.004, 0.007), (0.492, 0.007), (0.493, 0.001)], wood, 16)
        lathe(
            f,
            p,
            -rear,
            [(0.47, 0.005), (0.475, 0.01), (0.485, 0.01), (0.491, 0.014), (0.565, 0.0001)],
            ink,
            4,
        )
        lathe(f, p, -rear, [(0.458, 0.007), (0.459, 0.008), (0.472, 0.008)], gold, 12)
        f.finish("Sword • bolt")

"""Mason's wedge, day counters and a pressed horn shield. Pose-space metres."""

from math import pi, sin, cos
from mathutils import Vector as V
from march_arms import forward, frame, POINTS
from regalia import Forge, seq, angles, lathe, Y, Z
from inlay import bead, put, cabochon


def axe(d):
    # Match the old palm basis and friction radius; +y is the edge normal
    # at contact, z points OUT through the web of the thumb.
    _, _, wrist, grip, axis = forward(False)
    x, y, z = map(V, frame(axis, grip - wrist).T)

    def p(h, w=0, l=0):
        return V(grip) + z * h + y * w + x * l

    f = Forge()
    f.panel(
        [
            [p(h, r * sin(a), r * cos(a)) for a in angles(40)]
            for h, r in (
                (-0.113, 0.002),
                (-0.111, 0.022),
                (-0.093, 0.022),
                (-0.082, 0.0154),
                (-0.055, 0.01235),
                (0.055, 0.01235),
                (0.11, 0.016),
                (0.269, 0.019),
                (0.344, 0.022),
                (0.38, 0.023),
                (0.39, 0.011),
                (0.392, 0.001),
            )
        ],
        d.leather,
    )
    for h in (-0.107, -0.081, 0.095, 0.263, 0.281, 0.373):
        f.pipe(
            [
                p(h, (0.021 if h < 0 else 0.019) * sin(a), (0.021 if h < 0 else 0.019) * cos(a))
                for a in angles(38)
            ],
            0.003,
            d.bark,
            True,
        )
    for s in (-1, 1):
        f.pipe(
            [p(0.089 + 0.19 * t, 0.017 * sin(t * 8 + s), 0.017 * cos(t * 8 + s)) for t in seq(61)],
            0.001,
            d.flax,
            n=5,
        )
    put(f, "Grip haft", "prop_r")
    f = Forge()

    # Small chipped faces alternate across the cutting arc. A full-thickness
    # poll sticks out at the other end of the mortise.
    def wedge(t, a):
        extent = 0.027 + 0.028 * t + 0.017 * t**4
        h = 0.328 + extent * cos(a) - 0.007 * t
        w = -0.059 + t * (0.223 - 0.024 * cos(a) ** 2)
        l = (0.0236 - 0.022 * t**3) * sin(a) * (0.97 + 0.031 * cos(a * 7 + t * 11))
        return p(h, w, l)

    f.panel([[wedge(t, a) for a in angles(28)] for t in seq(25)], d.glass)
    for j, side in enumerate((0.0, 1.0)):
        r = [wedge(side, a) for a in angles(28)]
        c = sum(r, V()) / len(r)
        f.panel([r, [p.lerp(c, 0.999) for p in r]], d.flint, True, not j)
    for j in range(14):
        a = j * pi / 7
        f.panel(
            [
                [wedge(t, a + g) + x * 0.0005 * sin(a + g) for g in seq(6, 0, pi / 7)]
                for t in (0.87 + 0.06 * cos(j * 6), 1)
            ],
            d.flint if j % 3 else d.glass,
            False,
        )
    put(f, "Obsidian wedge", "prop_r")
    f = Forge()
    for side in (-1, 1):
        for k in range(4):
            f.pipe(
                [
                    p(0.318 + 0.054 * sin(a), side * 0.026 * sin(a) + 0.005 * k - 0.0075, 0.026 * cos(a))
                    for a in angles(60)
                ],
                0.0034,
                d.flax if k % 2 else d.bark,
                True,
            )
    put(f, "Binding axe", "prop_r")


def disc(d, is_king):
    # The ritual collar overlaps the previous shaft. The light can pass
    # through the splayed eclipse screen and the twenty count apertures.
    f = Forge()
    stem = V((-0.36, -0.3492, 1.45 if is_king else 1.779))
    r = 0.121 if is_king else 0.146
    c = stem + Z * r
    lathe(
        f,
        stem,
        Z,
        [
            (-0.051, 0.02),
            (-0.043, 0.031),
            (-0.032, 0.022),
            (-0.016, 0.019),
            (-0.002, 0.029),
            (0.021, 0.028),
            (0.064, 0.014),
            (0.09, 0.014),
            (0.11, 0.001),
        ],
        d.gold,
        29,
    )

    def wheel(a, t, h=0):
        return c + V((sin(a) * r * t, -h, cos(a) * r * t))

    for radius, metal in ((1, d.gold), (0.939, d.sun), (0.784, d.leather), (0.656, d.jade)):
        f.pipe([wheel(a, radius) for a in angles(82)], 0.007, d.gold if is_king else metal, True, n=12)
    for i, a in enumerate(angles(20)):
        f.pipe([wheel(a, t) for t in (0.655, 0.793, 1)], 0.005, d.sun)
        bead(f, wheel(a, 0.875, 0.004), -Y, 0.009, d)
        if is_king and i not in (9, 10, 11):
            f.panel(
                [
                    [wheel(a + k * w, t, h) for k, h in [(-1, 0), (0, 0.012), (1, 0)]]
                    for t, w in ((0.961, 0.117), (1.1, 0.147), (1.37 if i % 2 else 1.29, 0.004))
                ],
                d.gold if i % 2 else d.jade,
                False,
            )
    put(f, "Wheel", "prop_r")
    f = Forge()
    if is_king:
        cabochon(f, d, c - Y * 0.001, r * 0.493)
        for i in angles(4):
            f.pipe([wheel(i, t) for t in (0.25, 0.64)], 0.007, d.gold)
    else:
        f.panel(
            [
                [
                    wheel(a, t, h)
                    for t, h in ((0.42 - 0.285 * cos(a + 0.61), 0.001), (0.53, 0.012), (0.66, 0.002))
                ]
                for a in angles(64)
            ],
            d.clay,
            True,
            True,
        )
        for side in (-1, 1):
            f.pipe(
                [c + V((0.04 * side + 0.012 * cos(a), -0.008, -0.089 + 0.04 * sin(a))) for a in angles(33)],
                0.0038,
                d.gold,
                True,
            )
            bead(f, c + V((0.041 * side, -0.01, -0.131)), -Y, 0.009, d)
    put(f, "Eclipse", "prop_r")


def dart(d):
    f = Forge()

    def face(a, r):
        x = r * sin(a)
        return V(POINTS[True, 1][3]) + V((x, -0.169 + 0.87 * r * r + 0.082 * x, r * cos(a)))

    for i, a in enumerate(angles(7)):
        f.panel(
            [
                [face(a + w * k, t) - 0.002 * Y * (1 - abs(k)) for k in seq(7, -1, 1)]
                for t, w in (
                    (0.059, 0.136),
                    (0.112, 0.309),
                    (0.125, 0.309),
                    (0.131, 0.15),
                    (0.162, 0.15),
                    (0.195, 0.016),
                )
            ],
            d.gold if i % 2 else d.chalk,
            False,
        )
        bead(f, face(a + 0.44, 0.153), -Y, 0.012, d)
    f.pipe([face(a, 0.199) for a in angles(96)], 0.004, d.gold, True)
    put(f, "Shield stair", "prop_l", 0.0022)


def flare(d):
    # Follow the curved face of the charge case. Pitch of the spiral
    # increases toward the rim, where the flamelike legs turn outward.
    f = Forge()

    def fire(a, r):
        return V((r * sin(a), -0.682 + 1.295 * r * r, 1.182 + r * cos(a)))

    for j, a in enumerate(angles(5)):

        def ray(t, u):
            r = 0.009 + 0.083 * t + 0.004 * sin(pi * t)
            w = 0.022 + 0.418 * sin(pi * t) ** 0.67
            return fire(a + 1.926 * t - 0.352 * sin(6.28 * t) + w * u, r) - Y * 0.002

        f.panel([[ray(t, u) for u in seq(6, -1, 1)] for t in seq(22)], d.flax if j % 2 else d.gold, False)
        f.pipe([ray(t, 1) for t in seq(21)], 0.0018, d.sun)
    f.pipe([fire(a, 0.092) - Y * 0.0003 for a in angles(64)], 0.0036, d.gold, True)
    bead(f, fire(0, 0), -Y, 0.019, d)
    put(f, "Flint sun", "prop_r", 0.0017)


def fit(r, d):
    if r.stock == "Petard":
        flare(d)
    if r.stock == "Min":
        axe(d)
    if r.stock == "Dart":
        dart(d)
    if r.stock in ("Di", "Chan"):
        disc(d, r.stock == "Di")

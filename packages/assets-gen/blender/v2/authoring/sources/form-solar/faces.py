"""Profile-fitted war masks and ceremonial fans. The wearer's sightline is Z=1.666."""

from math import sin, cos, pi, exp
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, seq, angles
from inlay import put, bead, feather, ell, braid


def portrait(body, r, d):
    # Independent correctives on the intact 13,380 point cage: cheek, chin and nose.
    key = body.shape_key_add(name="Sol · " + r.cn, from_mix=False)
    key.value = 1
    weight = 0.83 if r.crown == "豹" else 0.47 if r.crown in ("鹰", "束", "发") else 0.62

    def curve(x, y):
        return exp(-x * x - y * y)

    for base, point in zip(body.data.shape_keys.key_blocks["Basis"].data, key.data):
        x, y, z = base.co
        if r.role == "Archer":
            z += 0.111
        if r.crown in ("巾", "束", "发") and z > 1.701 and abs(x) < 0.115:
            # Allow for the compressed hair sheet above the temples. The
            # correction is zero below the hairline, before the brow moves.
            blend = min(1, (z - 1.701) / 0.036)
            fit = blend * blend * (3 - 2 * blend)
            point.co += V((-0.104 * x, -0.060 * (y + 0.038), -0.0095)) * fit
        if y > -0.054 or abs(x) > 0.103 or z < 1.514:
            continue
        jaw = curve((abs(x) - 0.054) / 0.052, (z - 1.571) / 0.03)
        cheek = curve((abs(x) - 0.059) / 0.038, (z - 1.622) / 0.027)
        nose = curve(x / 0.019, (z - 1.619) / 0.02)
        point.co += V(
            (
                x * (0.073 * cheek + weight * 0.126 * jaw + 0.14 * nose),
                -0.0052 * cheek + 0.002 * nose,
                0.002 * jaw,
            )
        )
    for pixel in body.data.color_attributes["Glaze"].data:
        a, b, c, w = pixel.color
        pixel.color = (a * 0.69, b * 0.547, c * 0.461, w)
    for i, m in enumerate(body.data.materials):
        if any(t in m.name.lower() for t in ("smoked hide", "glove")):
            body.data.materials[i] = d.skin


def hair(r, d):
    f = Forge()

    # Taller at the brow and low behind the ear. The crown and the hairline overlap.
    def cap(t, a):
        phi = t * 1.566
        rim = 1.595 + 0.104 * cos(a) + 0.019 * cos(2 * a)
        return V(
            (0.103 * sin(a) * cos(phi), -0.032 - 0.133 * cos(a) * cos(phi), rim + (1.796 - rim) * sin(phi))
        )

    f.panel([[cap(t, a) for a in angles(88)] for t in seq(28)], d.hair)
    for i in angles(66):
        f.pipe([cap(t, i + 0.18 * t) + 0.0004 * Z for t in seq(25, 0.01, 0.73)], 0.0015, d.hair)
    if r.crown in ("发", "束", "巾"):
        ell(f, V((0, 0.086, 1.716)), (0.057, 0.062, 0.059), d.hair)
        for s in (-1, 1):
            start = V((0.05 * s, 0.048, 1.652))
            braid(
                f, [start + V((0.01 * s * sin(pi * t), 0.022 * t, -0.125 * t)) for t in seq(32)], 0.016, d
            )
            ell(f, start + V((0.005 * s, 0.018, -0.109)), (0.022, 0.021, 0.011), d.flax)
    put(f, "Hair", "head")
    if r.crown == "发":
        return
    f = Forge()
    for s in (-1, 1):
        p = V((0.093 * s, -0.054, 1.612))
        axis = V((0.839 * s, -0.538, 0))
        r0 = 0.024 if r.crown in ("豹", "鹰", "日") else 0.016
        bead(f, p, axis, r0, d)
        if r.hem < 0.65 or r.totem:
            ell(f, p + axis * 0.004 - Z * 0.034, (0.0068, 0.007, 0.019), d.jade, 16)
    put(f, "Earspools", "head")


def cowl(r, d):
    f = Forge()
    fur = r.crown == "豹"

    def hood(t, a):
        k = 0.115 * (1 - t**2.11) ** 0.51 + 0.002
        level = 1.511 + 0.182 * (max(cos(a), 0) ** 0.75)
        return V((k * sin(a), -0.035 - 1.267 * k * cos(a), level + (1.811 - level) * t))

    f.panel([[hood(t, a) for a in angles(108)] for t in seq(48)], d.pelt if fur else d.sun)
    f.pipe([hood(0, a) for a in angles(108)], 0.0051, d.leather if fur else d.gold, True)
    if not fur:
        for a in angles(16):
            f.pipe([hood(t, a + 0.05 * t) for t in seq(32, 0.03, 0.933)], 0.0029, d.gold)
    put(f, "Pelt cowl" if fur else "Crown", "head", 0.004)


def jaguar(d):
    f = Forge()
    # Low, planar eyebrow ridges, wide cheekbones, ears laid back and a split
    # maxilla. Keep the lower jaw open so the eyes and forehead are not occluded.
    bows = [
        (-0.034, 0.072, 1.787, 0.042),
        (-0.087, 0.115, 1.771, 0.068),
        (-0.139, 0.123, 1.765, 0.071),
        (-0.17, 0.113, 1.769, 0.061),
        (-0.212, 0.078, 1.765, 0.045),
        (-0.246, 0.031, 1.759, 0.027),
    ]
    f.panel(
        [
            [V((w * sin(a), y, z + k * cos(a) + 0.005 * cos(a * 4))) for a in angles(64)]
            for y, w, z, k in bows
        ],
        d.pelt,
        True,
        True,
    )
    for s in (-1, 1):
        # The inner ear grows from the head, not a separate circular disc.
        p = V((0.10 * s, -0.08, 1.802))
        for j, mat in enumerate((d.pelt, d.bark, d.flax)):
            amp = (1, 0.77, 0.536)[j]
            at = p - V((0.004 * s * j, 0.016 if j == 1 else 0.021 if j else 0, 0.002 * j))
            f.panel(
                [
                    [
                        at
                        + V(
                            (
                                s * (0.036 * sin(a) * cos(b) + 0.021 * sin(b)),
                                0.014 * sin(a) * cos(b) - 0.018 * cos(a) * cos(b),
                                0.038 * sin(b),
                            )
                        )
                        * amp
                        for a in angles(36)
                    ]
                    for b in seq(24, -1.57, 1.57)
                ],
                mat,
                True,
                s < 0,
            )
        ell(f, V((0.075 * s, -0.161, 1.729)), (0.043, 0.048, 0.029), d.pelt)
        f.pipe(
            [
                V(
                    (
                        s * (0.016 + 0.075 * t),
                        -0.227 + 0.048 * t * t,
                        1.784 + 0.014 * t + 0.015 * t * (1 - t),
                    )
                )
                for t in seq(23)
            ],
            0.014,
            d.pelt,
            n=13,
        )
    put(f, "Pelt brow", "head")
    f = Forge()
    for s in (-1, 1):
        eye = V((0.067 * s, -0.207, 1.775))
        for j, mat in enumerate((d.ink, d.amber)):
            rad = 1.0 - j * 0.27
            f.panel(
                [
                    [
                        eye
                        + V(
                            (
                                s * 0.024 * u,
                                0.017 * u + 0.007 * u * u - 0.009 * (1 - abs(v)) - 0.002 * j,
                                0.007 * u + 0.012 * (1 - abs(u) ** 1.65) * v,
                            )
                        )
                        * rad
                        for u in seq(25, -1, 1)
                    ]
                    for v in seq(8, -1, 1)
                ],
                mat,
                False,
                s < 0,
            )
        ell(f, eye - 0.015 * Y, (0.005, 0.005, 0.011), d.ink, 16)
        ell(f, eye - 0.019 * Y + 0.004 * Z - 0.003 * X, (0.0025,) * 3, d.fang, 12, 7)
        f.pipe(
            [
                eye + V((s * 0.025 * u, 0.017 * u + 0.007 * u * u - 0.006, 0.007 * u + 0.01 * (1 - u * u)))
                for u in seq(24, -1.28, 1.13)
            ],
            0.0036,
            d.ink,
        )
        f.pipe(
            [
                V((s * (0.037 + 0.05 * t), -0.226 + 0.021 * t, 1.769 - 0.031 * sin(1.56 * t)))
                for t in seq(16)
            ],
            0.003,
            d.ink,
        )
        ell(f, V((0.032 * s, -0.219, 1.735)), (0.045, 0.037, 0.024), d.chalk, 38, 21)
        for j in range(3):
            for i in range(4):
                p = V(
                    (
                        s * (0.018 + i * 0.011 + j * 0.002),
                        -0.257 + 0.001 * (i - 1) ** 2 + 0.0013 * (j - 1) ** 2,
                        1.726 + j * 0.007,
                    )
                )
                ell(f, p, (0.0024,) * 3, d.ink, 10, 6)
        p = V((0.06 * s, -0.223, 1.717))
        f.panel(
            [
                [
                    p
                    + V(
                        (0.008 * s * t + 0.011 * k * cos(a), 0.019 * t * t + 0.013 * k * sin(a), -0.057 * t)
                    )
                    for a in angles(24)
                ]
                for t, k in [(0, 1), (0.17, 1.06), (0.38, 0.91), (0.69, 0.66), (0.88, 0.39), (1, 0.012)]
            ],
            d.fang,
            True,
            True,
        )
        f.pipe(
            [V((s * 0.071 * t, -0.24 - 0.014 * sin(pi * t), 1.717 - 0.004 * sin(pi * t))) for t in seq(12)],
            0.004,
            d.ink,
        )
        f.pipe([V((s * 0.042 * t, -0.244 + 0.035 * t, 1.768 + 0.039 * t)) for t in seq(14)], 0.0025, d.bark)
    f.panel(
        [
            [V((0.027 * k * sin(a), -0.251 - 0.014 * k * cos(a), z)) for a in angles(30)]
            for k, z in [
                (0.03, 1.742),
                (0.45, 1.747),
                (0.95, 1.756),
                (1, 1.765),
                (0.8, 1.769),
                (0.01, 1.771),
            ]
        ],
        d.ink,
    )
    f.pipe([V((0, -0.257, 1.75)), V((0, -0.25, 1.717))], 0.004, d.ink)
    put(f, "Feline", "head")


def eagle(d):
    f = Forge()
    # Hooked maxilla. The hook ends forward of the nose, above the pupils.
    sections = [
        (-0.118, 0.098, 1.769, 0.038),
        (-0.151, 0.101, 1.755, 0.048),
        (-0.186, 0.086, 1.747, 0.041),
        (-0.221, 0.053, 1.737, 0.035),
        (-0.247, 0.031, 1.721, 0.028),
        (-0.256, 0.017, 1.706, 0.025),
        (-0.252, 0.007, 1.691, 0.013),
        (-0.244, 0.001, 1.683, 0.001),
    ]
    f.panel([[V((w * cos(a), y, z + h * sin(a))) for a in angles(48)] for y, w, z, h in sections], d.gold)
    for s in (-1, 1):
        eye = V((0.078 * s, -0.171, 1.765))
        ell(f, eye, (0.023, 0.021, 0.016), d.ink)
        ell(f, eye + V((0.011 * s, -0.012, 0)), (0.011, 0.012, 0.01), d.jade)
        f.pipe(
            [eye + V((0.053 * s * (t - 0.3), -0.023 + 0.044 * t, 0.012 + 0.008 * t)) for t in seq(14)],
            0.0074,
            d.sun,
        )
        f.pipe([V((s * w * 0.98, y, z - 0.01)) for y, w, z, h in sections], 0.0021, d.bark)
    put(f, "Beak", "head")


def tiara(r, d):
    if r.crown == "发":
        return
    f = Forge()
    high = r.crown in ("阶", "日", "月")
    helmet = r.crown == "兜"

    def band(t, a):
        w = 0.109 + 0.005 * sin(t * pi) + 0.002 * sin(a * 10 + 5 * t)
        return V(
            (
                w * sin(a),
                -0.038 - w * 1.248 * cos(a),
                1.642 + 0.049 * cos(a) + t * (0.076 if high else 0.045),
            )
        )

    f.panel([[band(t, a) for a in angles(86)] for t in seq(17)], d.blue)
    for t in (0, 1):
        f.pipe([band(t, a) for a in angles(86)], 0.004, d.edge, True)
    if high:
        for j in range(-7, 8):
            h = (0.069 if r.crown == "日" else 0.046) * (1 - abs(j) / 9) + 0.007
            a = j * pi / 13
            f.panel(
                [
                    [
                        band(t, a + u) + Z * (h * t) - 0.007 * V((-sin(a), cos(a), 0))
                        for u in seq(7, -0.105, 0.105)
                    ]
                    for t in seq(8)
                ],
                d.sun if j % 2 else d.gold,
                False,
            )
            bead(f, band(0.51, a) + Z * h * 0.5, V((sin(a), -cos(a), 0)), 0.01, d)
    if high or r.plumes:
        bead(f, V((0, -0.18, 1.734 if high else 1.713)), -Y, 0.028 if high else 0.014, d)
    if helmet:

        def dome(t, a):
            phi = t * 1.568
            base = band(1, a)
            return V(
                (
                    base.x * cos(phi),
                    -0.035 + (base.y + 0.035) * cos(phi),
                    base.z + (1.818 - base.z) * sin(phi),
                )
            )

        f.panel([[dome(t, a) for a in angles(96)] for t in seq(25)], d.cloth)
        for a in angles(8):
            f.pipe([dome(t, a) for t in seq(21, 0.01, 0.99)], 0.0027, d.sun)
    if r.crown == "巾":
        for i in range(2):
            f.panel(
                [
                    [
                        V(
                            (
                                0.038 * i + 0.024 * t + 0.018 * cos(5 * t) + w,
                                0.09 + 0.052 * t,
                                1.704 - (0.245 - i * 0.04) * t,
                            )
                        )
                        for w in seq(6, -0.022, 0.022)
                    ]
                    for t in seq(20)
                ],
                d.blue if i else d.clay,
                False,
            )
    put(f, "Diadem", "head", 0.003)


def fan(r, d):
    if not r.plumes:
        return
    f = Forge()
    for j in range(r.plumes):
        t = (j - 0.5 * (r.plumes - 1)) / max(1, r.plumes - 1)
        if r.crown == "鹰":
            # Flight feathers sweep rearward like streamlines, not a vertical fan.
            start = V((0.14 * t, 0.004, 1.755 - 0.056 * abs(t)))
            tip = V((0.38 * t, 0.307 - 0.064 * abs(t), 1.865 - 0.381 * abs(t)))
            arch = Z * (0.091 + 0.016 * abs(t))
            w = 0.036
        else:
            crown = r.crown == "日"
            long = r.crown in ("月", "日")
            a = t * (2.65 if crown else 1.61)
            start = V((0.086 * sin(a), 0.011, 1.755))
            h = (0.323 if long else 0.209) + 0.013 * sin(j * 4.0)
            tip = V((h * sin(a), 0.076 if long else 0.135, 1.729 + h * cos(a)))
            arch = Z * 0.034 - Y * 0.047
            w = 0.036 if crown else 0.031
        c = (d.ink, d.amber, d.ink)[j % 3] if r.crown == "月" else (d.sea, d.quetzal, d.jade, d.mint)[j % 4]
        feather(f, start, tip, w, -Y + Z * 0.64, arch, c, d)
        feather(
            f,
            start - Y * 0.012,
            start.lerp(tip, 0.61) - Y * 0.012,
            w * 0.817,
            -Y + Z * 0.68,
            arch * 0.844,
            d.amber if j % 3 else d.clay,
            d,
        )
    put(f, "Fan", "head")


def crown(r, d):
    hair(r, d)
    if r.totem:
        cowl(r, d)
        (jaguar if r.crown == "豹" else eagle)(d)
    else:
        tiara(r, d)
    fan(r, d)

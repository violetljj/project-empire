"""The pectoral sits on an articulated torso; the apron starts behind the sash."""

from math import cos, sin, pi, tau, exp
from mathutils import Vector as V
from regalia import Y, Z, Forge, angles, seq
from qiang_kit import sweep
from inlay import put, cabochon, bead, feather


def torso(r, d):
    f = Forge()
    war = r.role in ("Warden", "Spear", "Arbalest")
    plain = r.role in ("Levy", "Civic", "Pioneer", "Archer")
    natural = r.totem
    eagle = r.crown == "鹰"

    def skin(a, t, h=0):
        x = sin(a)
        z = 1.005 + 0.463 * t
        wx = 0.166 + 0.033 * t + 0.023 * sin(pi * t) ** 2 - 0.013 * sin(tau * t)
        ry = 0.117 + 0.024 * sin(pi * t)
        # A curved rib cage, sternum, bilateral pectoral insertion, serratus, obliques.
        front = max(0, cos(a))
        if natural:
            sx = abs(sin(a))
            wx += 0.016 * (t - 0.55) if not eagle else -0.004
            ry -= 0.01
            pec = 0.026 * exp(-(((sx - 0.47) / 0.39) ** 4) - ((t - 0.742) / 0.142) ** 4)
            mid = 0.009 * exp(-((sx / 0.092) ** 2))
            ribs = (
                0.011
                * exp(-(((sx - 0.264) / 0.188) ** 2) - ((t - 0.314) / 0.32) ** 4)
                * (0.73 + 0.27 * cos(t * 39))
            )
            ry += front**2 * (pec - mid + ribs)
            wx += 0.009 * cos(t * 26) * exp(-(((t - 0.58) / 0.204) ** 2)) * front
        else:
            wx += 0.008 if war else 0.002
            ry += 0.01 + 0.0022 * cos(13 * a + 4 * t) + 0.002 * sin(38 * t - 3 * a)
            if war:
                ry += 0.0038 * sin(12 * a + 11 * t) ** 2 * sin(12 * a - 11 * t) ** 2
        return V(((wx + h) * x, -0.019 - t * 0.024 - (ry + h) * cos(a), z - 0.046 * t**4 * x * x))

    f.panel(
        [[skin(a, t) for a in angles(120)] for t in seq(74)],
        d.skin if natural else r.crown == "阶" and d.ink or d.cloth,
    )
    if war and not natural:
        for side in (1, -1):
            for j in angles(19):
                f.pipe([skin(j + side * t, t, 0.001) for t in seq(33, 0.02, 0.88)], 0.0016, d.bark, n=6)
        for j in range(4 if r.crown != "兜" else 2):
            start = 0.24 + j * 0.14
            for a in seq(10, -1.24, 1.24):
                f.panel(
                    [
                        [
                            skin(a + k * 0.111, start + t * 0.127, 0.009 + 0.004 * cos(k * pi / 2))
                            for k in seq(8, -1, 1)
                        ]
                        for t in seq(6)
                    ],
                    d.jade if j % 2 else d.sea,
                    False,
                )
                f.pipe([skin(a + k * 0.11, start, 0.013) for k in seq(6, -1, 1)], 0.0026, d.sun)
                f.stud(skin(a, start + 0.1, 0.014), 0.004, d.gold)
    put(f, "Torso", "spine_02")
    f = Forge()
    sweep(
        f,
        [
            (1.387, 0.198, 0.129, -0.033),
            (1.415, 0.223, 0.136, -0.036),
            (1.44, 0.208, 0.137, -0.036),
            (1.474, 0.164, 0.117, -0.038),
            (1.5, 0.114, 0.1, -0.038),
            (1.532, 0.081, 0.079, -0.045),
            (1.578, 0.072, 0.078, -0.04),
            (1.59, 0.057, 0.054, -0.04),
        ],
        d.skin if natural or plain else d.cloth,
    )
    put(f, "Nape", "neck_01" if r.role == "Warden" else "spine_03")
    f = Forge()

    # Exposed knotwork on the back; retain a block of player colour on both headings.
    def ribbon(k, t, u):
        a = k * (0.32 + 0.45 * t) + u
        return skin(a, 0.165 + 0.693 * t, 0.01)

    if r.crown not in ("发", "巾"):
        for k in (1, -1):
            f.panel([[ribbon(k, t, u) for u in seq(6, -0.095, 0.095)] for t in seq(33)], d.blue, False)
            for u in [-0.095, 0.095]:
                f.pipe([ribbon(k, t, u) for t in seq(42)], 0.0023, d.edge)
        put(f, "Harness", "spine_02")
    if r.crown == "发":
        # Tie off the open yoke with a folded, worn cotton collar. This
        # overlaps the shoulder seam even when both arms swing forward.
        f = Forge()

        def tunic(a, t):
            width = 0.083 + 0.139 * t
            dep = 0.087 + 0.078 * t
            return V(
                (
                    width * sin(a),
                    -0.035 - dep * cos(a),
                    1.544 - 0.12 * t * t - 0.036 * max(cos(a), 0) ** 7 - 0.008 * t * sin(a * 9),
                )
            )

        f.panel([[tunic(a, t) for a in angles(96)] for t in seq(21)], d.cloth, True, True)
        for t in (0.01, 0.117, 0.949):
            f.pipe([tunic(a, t) for a in angles(96)], 0.004, d.bark if t < 0.1 else d.flax, True)
        put(f, "Collar", "spine_03", 0.003)
        return
    f = Forge()

    def cape(a, u, offset=0):
        spread = 0.227 if r.totem else 0.196 if war or r.hem < 0.64 else 0.131
        width = 0.087 + spread * u
        depth = 0.112 + (0.087 if r.totem else 0.079) * u
        edge = 0.026 * u**4 * sin(a * 12) ** 2
        if r.crown == "豹":
            edge = 0.068 * u**3.5 * abs(sin(12 * a)) ** 2 + 0.058 * u * u * (1 - cos(a)) * 0.5
        return V(
            (
                (width + offset) * sin(a),
                -0.042 - (depth + offset) * cos(a),
                1.525 - 0.131 * u**1.48 - 0.021 * abs(cos(a)) * u - edge,
            )
        )

    f.panel(
        [[cape(a, u) for a in angles(144)] for u in seq(34)], d.cloth if not plain else d.blue, True, True
    )
    for x in (0.02,) if r.crown == "豹" else (0.02, 0.95):
        f.pipe([cape(a, x) for a in angles(156)], 0.005, d.edge, True)
    for j in angles(27):
        f.panel(
            [
                [cape(j + 0.106 * k, t, 0.004) + Z * 0.005 for k in seq(8, -1, 1)]
                for t in seq(7, 0.09, 0.489)
            ],
            d.gold if not plain else d.leather,
            False,
            True,
        )
        f.stud(cape(j, 0.29, 0.008) + Z * 0.009, 0.0055, d.jade)
    put(f, "Pelt collar" if r.crown == "豹" else "Collar", "spine_03", 0.004)
    f = Forge()
    p = V((0, -0.221 if natural else -0.218, 1.387))
    if r.role in ("Petard", "Pioneer", "Arbalest"):
        p.z += 0.046
    if plain:
        bead(f, p, -Y, 0.034, d)
    else:
        cabochon(f, d, p, 0.061 if r.crown == "日" or natural else 0.045)
    put(f, "Pendant", "spine_03")
    if eagle or r.crown in ("日", "月"):
        f = Forge()
        for j in range(21):
            a = (j - 10) * 0.204 + pi
            t = abs((j - 10) / 10)
            for row in (0, 1, 2):
                start = cape(a, 0.31 + row * 0.18, 0.001)
                reach = (0.366 - 0.095 * row) * (1 - 0.59 * t * t)
                end = cape(a, 1, 0.005 + 0.018 * row) - Z * reach + Y * (0.079 * (1 - t * t))
                col = d.amber if row == 0 else d.jade if row == 1 else d.quetzal if j % 2 else d.mint
                if r.crown == "月":
                    col = d.clay if not row else d.ink
                feather(
                    f,
                    start,
                    end,
                    0.042,
                    V((sin(a), -cos(a), 0.25)),
                    Z * 0.052 + V((sin(a), -cos(a), 0)) * 0.035,
                    col,
                    d,
                )
        put(f, "Flight mantle", "spine_03")


def apron(r, d):
    f = Forge()
    royal = r.hem < 0.65
    bare = r.crown == "发"

    def shape(a, t, h=0):
        drape = 1 - t
        flare = 0.069 + 0.108 * (0.682 - r.hem)
        # Tuck the textile inside the wrap. A short hem otherwise cuts
        # through its lower turn, particularly on kneeling torsos.
        tuck = max(0, min(1, (r.hem + (1.066 - r.hem) * t - 0.917) / 0.067))
        tuck = tuck * tuck * (3 - 2 * tuck)
        width = 0.191 + flare * drape + 0.022 * sin(t * pi) - tuck * 0.028
        depth = 0.162 + flare * drape * 0.825 - tuck * 0.014
        slit = 0.049 * abs(sin(a)) ** 3 if r.totem else 0.013 * cos(3 * a + 0.2)
        if r.crown == "豹":
            slit = 0.138 * abs(sin(a)) ** 3 - 0.075 + 0.036 * abs(cos(a * 10.0))
        fold = (0.007 * cos(12 * a + 0.64 * t) + 0.003 * cos(19 * a + 1.8 * t)) * (1 - 0.64 * t)
        return V(
            (
                (width + h + fold) * sin(a),
                -0.02 - (depth + h + fold) * cos(a),
                r.hem + (1.066 - r.hem) * t + slit * drape**2,
            )
        )

    f.panel([[shape(a, t) for a in angles(132)] for t in seq(47)], d.cloth)
    for t in () if r.crown == "豹" else (0, 0.06):
        f.pipe([shape(a, t, 0.002) for a in angles(160)], 0.005, d.edge, True)
    if not bare and r.crown != "豹":
        for i in angles(33):
            f.pipe(
                [shape(i + k * 0.077, 0.089 + 0.032 * (1 - abs(k)), 0.0028) for k in seq(10, -1, 1)],
                0.003,
                d.edge,
            )
    put(f, "Pelt mantle" if r.crown == "豹" else "Skirt", "pelvis", 0.005)
    f = Forge()
    for back in (0, pi):

        def fold(k, t):
            return (
                shape(back + 0.346 * k, t, 0.017)
                - Z
                * (
                    (0.126 - 0.036 * (1 - abs(cos(3.46 * k))) + 0.016 * abs(k) ** 3)
                    if r.crown == "豹"
                    else 0.048
                )
                * (1 - t) ** 2
            )

        f.panel(
            [[fold(k, t) for k in seq(22, -1, 1)] for t in seq(40)],
            d.blue if not bare else d.leather,
            False,
        )
        if r.crown in ("巾", "束", "发"):
            # The extraction pass omits Solidify. With short tunics both
            # sides of this overhang show between the legs during a stride.
            f.panel(
                [[fold(k, t) + Y * (0.0045 * cos(back)) for k in seq(16, -1, 1)] for t in seq(20, 0, 0.74)],
                d.leather if bare else d.cloth,
                False,
                True,
            )
        for s in (-1, 1):
            f.pipe([fold(0.943 * s, t) for t in seq(36)], 0.004, d.edge)
        for t in [0, 0.058, 0.698]:
            f.pipe([fold(k, t) for k in seq(18, -1, 1)], 0.004, d.edge)
        if not bare:
            for side in (-1, 1):
                line = [
                    (-0.87, 0.22),
                    (-0.44, 0.22),
                    (-0.44, 0.32),
                    (0, 0.32),
                    (0, 0.458),
                    (0.69, 0.458),
                    (0.69, 0.34),
                    (0.41, 0.34),
                ]
                f.pipe(
                    [
                        fold(side * k, t if side == 1 else 0.73 - t)
                        + V((0, (-0.005 if back == 0 else 0.005), 0))
                        for k, t in line
                    ],
                    0.006,
                    d.gold,
                )
        if royal or r.totem:
            for k in seq(21, -1, 1):
                f.pipe(
                    [fold(k, 0) - Z * (0.039 * t) + Y * 0.004 * sin(t * 5) for t in seq(7)], 0.003, d.sun
                )
    put(f, "Lappet", "pelvis", 0.003)
    f = Forge()

    def belt(a, t):
        w = 0.222 - 0.035 * t + 0.006 * sin(5 * pi * t) + 0.003 * cos(4 * a - 3 * t)
        return V(
            (
                w * sin(a),
                -0.02 - (w - 0.021) * cos(a),
                0.979 + (0.166 if r.crown == "豹" else 0.114) * t + 0.007 * sin(2 * a + 4 * t),
            )
        )

    f.panel([[belt(a, t) for a in angles(116)] for t in seq(46)], d.blue)
    for t in (0, 0.395, 0.8, 0.986):
        f.pipe([belt(a, t) for a in angles(100)], 0.0041, d.flax if bare else d.sun, True)
    if not bare:
        bead(f, V((0.02, -0.212, 1.026)), -Y, 0.039, d)
    put(f, "Sash", "pelvis")

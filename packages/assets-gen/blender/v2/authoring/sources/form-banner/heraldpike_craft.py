"""Metric silk, ferrules, fire-gilded foils. All cuts keep the true woven boundary."""

from math import cos, sin, tau

from mathutils import Vector as V
from sentinel_mail import Forge, paint

cuts = {}


def span(n, lo=0, hi=1):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def ring(n):
    return span(n, 0, tau)[:-1]


class Kit:
    def __init__(self):
        self.sun = paint("Aurum", (0.756, 0.426, 0.095), 0.77, 0.31, 328)
        self.silk = paint("Azure", (0.019, 0.065, 0.216), 0, 0.672, 637, 0.31)
        self.cloth = paint("Brocade", (0.68, 0.373, 0.087), 0.22, 0.50, 436)
        self.cream = paint("Saint ivory", (0.91, 0.837, 0.63), 0.03, 0.67, 466)
        self.wood = paint("Chestnut grain", (0.17, 0.063, 0.023), 0, 0.47, 212)
        self.steel = paint("Cold white steel", (0.481, 0.552, 0.638), 0.8, 0.31, 320)
        self.dark = paint("Gun blue", (0.077, 0.108, 0.147), 0.67, 0.42, 388)
        self.hide = paint("Baldric", (0.115, 0.038, 0.015), 0.04, 0.64, 381)
        self.edge = paint("White edge", (0.816, 0.878, 0.918), 0.81, 0.24, 398)
        self.hair = paint("Flax", (0.315, 0.186, 0.082), 0.05, 0.62, 415, 0.42)
        self.flax = paint("Silver flax", (0.517, 0.355, 0.189), 0.03, 0.65, 476, 0.39)
        self.bone = "spine_03"

    def save(self, geo, name, width, lod, loop, thick=0):
        o = geo.finish("Vigil / " + name, thick)
        o["joint"] = "spine_03" if self.bone in ("mast", "silk") else self.bone
        if lod:
            cuts[o.name] = (self.bone, width, lod, loop, False)
        return o

    def panel(self, name, mat, rows, lod, loop=False, flip=False, thick=0):
        return self.save(
            Forge().panel(rows, mat, loop, flip), name, len(rows[0]), lod, loop, thick
        )

    def rim(self, name, mat, path, radius, segments=None, loop=False):
        self.save(
            Forge().pipe(path, radius, mat, loop),
            name,
            8,
            (segments + 1, 5) if segments else None,
            True,
        )

    def stone(self, name, mat, p, radius, keep=False):
        self.save(
            Forge().stud(p, radius, mat), name, 12, (5, 7) if keep else None, True
        )

    def turned(self, name, mat, path, shape, count=12):
        self.panel(
            name,
            mat,
            [
                [path(z) + V((r * cos(a), r * sin(a), 0)) for a in ring(32)]
                for z, r in shape
            ],
            (len(shape), count) if count else None,
            True,
        )


def cross(k, name, centre, scale, face=1):
    # Tapered arms in the local parameter space of the curved ground.
    def point(x, z):
        return centre(x * scale, z * scale)

    k.panel(
        name,
        k.cream,
        [[point(x, z) for x in span(5, -0.166, 0.166)] for z in span(5, -0.166, 0.166)],
        (3, 3),
        flip=face < 0,
    )
    for a in ring(4):

        def flare(u, t, a=a):
            x = (0.166 + 0.297 * t**2.56) * u
            z = 0.166 + 0.808 * t + 0.066 * t**5 * u * u
            return point(x * cos(a) - z * sin(a), x * sin(a) + z * cos(a))

        k.panel(
            name,
            k.cream,
            [[flare(u, t) for u in span(12, -1, 1)] for t in span(24)],
            (6, 4),
            flip=face < 0,
        )


def mast(z):
    return V((0.024 + 0.113 * (z - 1), 0.166 + 0.09 * (z - 1), z))


def regalia(k):
    k.bone = "mast"
    k.turned(
        "Stave",
        k.wood,
        mast,
        [
            (1.041, 0.022),
            (1.231, 0.022),
            (1.438, 0.021),
            (2.489, 0.018),
            (2.554, 0.016),
        ],
    )
    k.turned(
        "Socket",
        k.dark,
        mast,
        [(1.038, 0.03), (1.058, 0.035), (1.248, 0.034), (1.275, 0.028), (1.412, 0.027)],
    )
    # Saddle rails and pairs of wraparound leather keepers tie the rod to the back plate.
    for z in (1.104, 1.280):
        k.rim(
            "Rack",
            k.hide,
            [
                mast(z)
                + V(
                    (
                        (0.042 if a > 0 else 0.087) * sin(a),
                        -0.105 + 0.105 * cos(a),
                        -0.021 * sin(a),
                    )
                )
                for a in span(40, -1.71, 1.71)
            ],
            0.018,
            14,
        )
        k.turned(
            "Clamp",
            k.sun,
            mast,
            [
                (z - 0.014, 0.034),
                (z - 0.011, 0.039),
                (z + 0.011, 0.039),
                (z + 0.014, 0.034),
            ],
        )
    for z in (1.421, 1.863, 1.906, 2.478, 2.511, 2.554):
        k.turned(
            "Knot", k.sun, mast, [(z - 0.008, 0.022), (z, 0.027), (z + 0.008, 0.022)], 9
        )
    k.turned(
        "Lozenge",
        k.sun,
        mast,
        [
            (2.542, 0.012),
            (2.569, 0.027),
            (2.574, 0.017),
            (2.632, 0.055),
            (2.717, 0.001),
        ],
        6,
    )
    hub = mast(2.515)
    rail = V((1, 0.32, 0))
    k.rim("Spar", k.wood, [hub + rail * x for x in span(52, -0.047, 0.616)], 0.014, 8)
    for x in (-0.045, 0.61):
        k.stone("Spar boss", k.sun, hub + rail * x, 0.026, True)
    for u in span(8, 0.042, 0.562):
        k.rim(
            "Binding",
            k.cloth,
            [
                hub
                + rail * u
                + V((0.012 * t, 0.019 * sin(19 * t), 0.020 * cos(19 * t)))
                for t in span(35, -0.5, 0.5)
            ],
            0.005,
        )

    k.bone = "silk"

    def weave(u, z, face=1, depth=0):
        t = (hub.z - z) / 0.643
        p = hub + rail * (0.022 + 0.553 * u) + V((0.093 * (z - hub.z), 0, z - hub.z))
        pleat = sin(10 * u + 2.3 * t) + 0.46 * sin(22 * u - 4.1 * t)
        p.y += 0.028 * pleat * t + 0.076 * t * t - depth * face
        p.x += 0.022 * t * sin(7 * u + 2 * t)
        return p

    def edge(u):
        return 1.885 + 0.17 * (1 - abs(2 * u - 1))

    for sign in (1, -1):

        def cloth(u, t, sign=sign):
            return weave(u, edge(u) + (2.511 - edge(u)) * t, sign, 0.0016)

        k.panel(
            "Standard",
            k.silk,
            [[cloth(u, t) for u in span(80)] for t in span(60)],
            (15, 21),
            flip=sign < 0,
        )
        for start, end in [(0, 0.037), (0.963, 1)]:
            k.panel(
                "Orphrey",
                k.cloth,
                [
                    [
                        cloth(u, t) + V((0, -0.004 * sign, 0))
                        for u in span(3, start, end)
                    ]
                    for t in span(36)
                ],
                (14, 2),
                flip=sign < 0,
            )
        k.panel(
            "Orphrey",
            k.cloth,
            [
                [cloth(u, t) + V((0, -0.0045 * sign, 0)) for u in span(64)]
                for t in span(4, 0, 0.046)
            ],
            (2, 27),
            flip=sign < 0,
        )
        for s in (-1, 1):
            k.panel(
                "Diamond",
                k.cloth,
                [
                    [
                        weave(
                            u, 2.283 + s * (1 - abs(2 * u - 1)) * 0.222 + h, sign, 0.008
                        )
                        for u in span(60, 0.062, 0.938)
                    ]
                    for h in span(4, -0.010, 0.010)
                ],
                (2, 21),
                flip=sign < 0,
            )
        cross(
            k,
            "Blazon",
            lambda x, y, sign=sign: weave(0.50 + x / 0.553, 2.283 + y, sign, 0.013),
            0.165,
            sign,
        )
        k.panel(
            "Centre",
            k.cloth,
            [
                [
                    weave(0.50 + x / 0.553, 2.283 + y * (0.043 - abs(x)), sign, 0.017)
                    for x in span(8, -0.042, 0.042)
                ]
                for y in [-1, 1]
            ],
            (2, 3),
            flip=sign < 0,
        )
    for u in (0, 1):
        k.rim(
            "Cord",
            k.sun,
            [weave(u, 1.885) + V((0, 0, -t)) for t in span(7, 0, 0.05)],
            0.006,
            2,
        )
        k.turned(
            "Tassel",
            k.cloth,
            lambda z, u=u: weave(u, 1.885) + V((0, 0, z)),
            [(-0.128, 0.021), (-0.047, 0.010), (-0.032, 0.016), (-0.022, 0.001)],
            7,
        )


def partisan(k):
    k.bone = "prop_r"

    def centre(z):
        return V((-0.3600, -0.3492, z))

    # Forged four-facet point, with an ash shoulder and a recurved pair of lugs.
    profile = [
        (2.068, 0.014, 0.012),
        (2.093, 0.033, 0.016),
        (2.143, 0.050, 0.018),
        (2.228, 0.044, 0.016),
        (2.365, 0.026, 0.012),
        (2.531, 0.0005, 0.0003),
    ]

    def point(h, w, d, u, s):
        return centre(h) + V(
            (w * u, -s * (0.0001 + d * (1 - abs(u)) * (1 - 0.32 * sin(6 * u) ** 2)), 0)
        )

    for s in (-1, 1):
        for a, b, m in [(-1, -0.73, k.edge), (-0.73, 0.73, k.steel), (0.73, 1, k.edge)]:
            k.panel(
                "Point",
                m,
                [[point(h, w, d, u, s) for u in span(16, a, b)] for h, w, d in profile],
                (6, 7 if a == -0.73 else 2),
                flip=s < 0,
            )
        k.rim(
            "Gold inlay",
            k.sun,
            [point(h, w, d, 0, s) for h, w, d in profile[:-1]],
            0.0026,
            4,
        )

        def wing(t, a, s=s):
            thick = 0.022 * (1 - 0.994 * t**3)
            return centre(2.039) + V(
                (
                    s * (0.01 + 0.095 * t),
                    s * 0.76 * thick * cos(a),
                    0.056 * t**3 + thick * sin(a),
                )
            )

        k.panel(
            "Wing",
            k.sun,
            [[wing(t, a) for a in ring(24)] for t in span(28)],
            (11, 8),
            True,
        )
    k.turned(
        "Ferrule",
        k.dark,
        centre,
        [(1.999, 0.023), (2.028, 0.028), (2.057, 0.028), (2.087, 0.018)],
    )
    for z in (2.001, 2.021, 2.063):
        k.turned(
            "Binding",
            k.sun,
            centre,
            [(z - 0.004, 0.024), (z, 0.03), (z + 0.006, 0.024)],
            10,
        )
    k.turned("Butt", k.dark, centre, [(0, 0.024), (0.009, 0.026), (0.11, 0.021)], 10)

"""Solaris materials, shell ornaments and bent feather vanes. Z up, metres."""

from math import sin, cos, pi
from mathutils import Vector as V
from regalia import paint, X, Y, Z, angles, seq, lathe


class Dyes:
    def __init__(self, r):
        def dye(label, rgb, metallic=0, rough=0.59, grain=320):
            return paint("Solar · " + label, rgb, metallic, rough, grain)

        self.ink = dye("Smoke", (0.015, 0.016, 0.022), 0, 0.72)
        self.hair = dye("Hair", (0.023, 0.011, 0.006), 0, 0.38, 740)
        self.sun = dye("Lost wax", (0.816, 0.366, 0.058), 0.77, 0.36)
        self.gold = dye("Repoussé", (0.931, 0.626, 0.195), 0.79, 0.28)
        self.clay = dye("Madder", (0.509, 0.056, 0.018), 0, 0.68, 525)
        self.jade = dye("Jade", (0.014, 0.339, 0.254), 0.16, 0.24)
        self.blue = dye("Team silk", (0.023, 0.078, 0.304), 0, 0.665, 637)
        self.amber = dye("Yellow ochre", (0.81, 0.353, 0.035), 0, 0.52)
        self.quetzal = dye("Barbs", (0.009, 0.21, 0.157), 0.08, 0.51)
        self.sea = dye("Cenote", (0.013, 0.123, 0.107), 0.08, 0.617)
        self.mint = dye("Coverts", (0.02, 0.444, 0.36), 0.09, 0.48)
        self.fang = dye("Fang", (0.958, 0.833, 0.587), 0.06, 0.325)
        self.chalk = dye("Cotton", (0.762, 0.614, 0.398), 0, 0.844, 612)
        self.flax = dye("Henequen", (0.45, 0.258, 0.105), 0, 0.848, 560)
        self.leather = dye("Rawhide", (0.186, 0.055, 0.02), 0, 0.66)
        self.bark = dye("Mahogany", (0.081, 0.022, 0.012), 0, 0.54)
        self.glass = dye("Obsidian", (0.013, 0.025, 0.032), 0.39, 0.178)
        self.flint = dye("Strike facet", (0.126, 0.186, 0.201), 0.48, 0.248)
        self.skin = dye("Copper tan", (0.355, 0.125, 0.053), 0, 0.605, 587)
        self.pelt = fur(dye("Jaguar", (0.615, 0.225, 0.029), 0, 0.874, 947))
        self.cloth = {
            "翡翠": self.sea,
            "豹纹": self.pelt,
            "赭红": self.clay,
            "白棉": self.chalk,
            "靛青": self.blue,
            "玉米": self.flax,
            "沙麻": self.flax,
            "玄黑": self.ink,
        }[r.ground]
        self.edge = self.gold if r.crown in ("豹", "鹰", "日", "月", "阶") else self.flax


def fur(m):
    # Object-space rosettes, no seam at the junction of the muzzle and hood.
    t = m.node_tree
    coord = next(k for k in t.nodes if k.type == "TEX_COORD")
    vor = t.nodes.new("ShaderNodeTexVoronoi")
    vor.location = -860, 630
    vor.inputs["Scale"].default_value = 21.65
    vor.inputs["Randomness"].default_value = 0.83
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 55.0
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.83
    distort = t.nodes.new("ShaderNodeVectorMath")
    distort.operation = "SCALE"
    distort.inputs["Scale"].default_value = 0.024
    blend = t.nodes.new("ShaderNodeVectorMath")
    blend.operation = "ADD"
    t.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    t.links.new(noise.outputs["Color"], distort.inputs[0])
    t.links.new(coord.outputs["Object"], blend.inputs[0])
    t.links.new(distort.outputs[0], blend.inputs[1])
    t.links.new(blend.outputs[0], vor.inputs["Vector"])
    ramp = t.nodes.new("ShaderNodeValToRGB")
    ramp.location = -430, 620
    c = ramp.color_ramp
    c.elements.remove(c.elements[1])
    for j, (x, rgb) in enumerate(
        [
            (0, (0.017, 0.007, 0.003)),
            (0.123, (0.393, 0.159, 0.009)),
            (0.201, (0.024, 0.009, 0.003)),
            (0.312, (0.013, 0.004, 0.002)),
            (0.353, (0.354, 0.108, 0.018)),
            (0.435, (0.645, 0.247, 0.044)),
            (0.66, (0.787, 0.378, 0.091)),
        ]
    ):
        e = c.elements[0] if not j else c.elements.new(x)
        e.color = (*rgb, 1)
    t.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    t.links.new(ramp.outputs["Color"], t.nodes.get("Principled BSDF").inputs["Base Color"])
    return m


def put(f, name, bone, thick=0):
    o = f.finish("Sun / " + name, thick)
    o["joint"] = bone
    return o


def ell(f, c, r, mat, n=34, m=18):
    f.panel(
        [
            [c + V((r[0] * sin(a) * cos(p), -r[1] * cos(a) * cos(p), r[2] * sin(p))) for a in angles(n)]
            for p in seq(m, -1.5699, 1.5699)
        ],
        mat,
    )


def bead(f, pos, axis, r, d):
    lathe(
        f, pos, axis, [(0, r * 0.94), (0.16 * r, r), (0.24 * r, 0.95 * r), (0.3 * r, 0.3 * r)], d.gold, 22
    )
    lathe(
        f,
        pos + axis * (0.22 * r),
        axis,
        [(0, 0.66 * r), (0.15 * r, 0.656 * r), (0.32 * r, 0.44 * r), (0.36 * r, 0.025 * r)],
        d.jade,
        16,
    )


def feather(f, a, b, width, front, arch, c, d, reverse=False):
    """Two convex vanes, split barbs and one curved rachis. Base a, tip b."""
    axis = (b - a).normalized()
    right = front.cross(axis).normalized()
    front = axis.cross(right).normalized()
    mid = lambda t: a.lerp(b, t) + arch * sin(pi * t)

    def point(t, s):
        curve = sin(pi * t) ** 0.61 * (0.816 + 0.35 * t)
        cuts = 0.975 + 0.022 * sin(t * 97 + s * 5) - (0.31 if t in (0.35, 0.65, 0.8) and t * s > 0 else 0)
        return (
            mid(t)
            + right * (width * s * (0.025 + curve) * cuts)
            + front * (width * (0.246 * (1 - abs(s)) - 0.123 * s * s) * sin(pi * t))
        )

    rows = [[point(t, s) for s in seq(6, -1, 1)] for t in seq(20)]
    f.panel(rows, c, False, not reverse)
    # Both faces, with the outline edge sewn, so the distal row also reads in backlight.
    back = [[v - front * 0.0021 for v in row] for row in rows]
    f.panel(back, c, False, reverse)
    for i in (0, -1):
        f.panel([[lo[i], hi[i]] for lo, hi in zip(rows, back)], c, False, reverse != (i == 0))
    f.pipe(
        [point(t, 0) + front * 0.0006 for t in seq(22, 0, 0.926)],
        min(0.00148, 0.047 * width),
        d.sun if c in (d.amber, d.ink) else d.mint,
        n=5,
    )
    for s in (-1, 1):
        for t in seq(10, 0.16, 0.739):
            f.pipe([point(t + k * 0.13, s * k * 0.91) for k in seq(4)], 0.00048, c, n=4)


def cabochon(f, d, c, r):
    # Eight stepped rays and eight jade studs; useful as either a pectoral or a shield centre.
    lathe(
        f,
        c,
        -Y,
        [
            (0, r * 0.89),
            (0.006, r),
            (0.013, r * 0.982),
            (0.018, 0.91 * r),
            (0.023, 0.63 * r),
            (0.024, 0.01 * r),
        ],
        d.sun,
        56,
    )
    for i, a in enumerate(angles(16)):
        arm = Z * cos(a) + X * sin(a)
        if i % 2:
            ell(f, c + arm * 0.75 * r - Y * 0.021, (0.091 * r, 0.0042, 0.091 * r), d.jade, 12, 7)
            continue
        tangent = X * cos(a) - Z * sin(a)
        f.panel(
            [
                [c + arm * (r * t) + tangent * (s * r * w) - Y * z for s in (-1, 1)]
                for t, w, z in [(0.39, 0.075, 0.026), (0.66, 0.16, 0.025), (0.938, 0.024, 0.02)]
            ],
            d.gold,
            False,
        )
    bead(f, c - Y * 0.021, -Y, r * 0.463, d)


def braid(f, points, r, d):
    f.pipe(points, r, d.hair, n=14)
    for s in (-1, 1):
        for j in range(2):
            f.pipe(
                [p + V((r * 0.71 * sin(i * 0.8 + j * pi), s * r * 0.588, 0)) for i, p in enumerate(points)],
                r * 0.36,
                d.hair,
                n=7,
            )

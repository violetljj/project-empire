"""Fjord robes, horn toggles, a pelt laid in overlapping staggered strips, punched bronze."""

from math import cos, pi, sin, tau
from random import Random

import workshop as w
from mathutils import Vector as V
from regalia import Forge, Z, angles, lathe, paint, seq
from roll import kits


def dyes(tag):
    global \
        hair, \
        amber, \
        iron, \
        fiber, \
        snow, \
        clay, \
        kelp, \
        ash, \
        blue, \
        cream, \
        old, \
        oak, \
        hide, \
        tuft, \
        tuft_mid, \
        bright, \
        coat
    iron = paint("Sea bloom", (0.103, 0.137, 0.142), 0.79, 0.36, 169, 0.11)
    bright = paint("Honed edge", (0.464, 0.569, 0.61), 0.8, 0.287)
    blue = paint("Fjord · Field blue", (0.019, 0.112, 0.218), 0, 0.73, 486)
    amber = paint("Nord amber", (0.542, 0.268, 0.073), 0.651, 0.388)
    snow = paint("Walrus ivory", (0.724, 0.653, 0.484), 0.07, 0.529, 271)
    clay = paint("Rust madder", (0.268, 0.059, 0.024), 0, 0.73, 493)
    kelp = paint("Dark kelp", (0.036, 0.121, 0.089), 0, 0.71, 401)
    ash = paint("Night seal", (0.033, 0.034, 0.026), 0.02, 0.775, 235)
    cream = paint("Weft", (0.58, 0.478, 0.342), 0, 0.809, 434)
    fiber = paint("Net twist", (0.382, 0.238, 0.129), 0, 0.76, 404)
    old = paint("Black timber", (0.074, 0.039, 0.018), 0, 0.457, 293)
    oak = paint("Tarred wood", (0.148, 0.067, 0.03), 0.06, 0.5, 177)
    hide = paint("Ale hide", (0.25, 0.105, 0.049), 0.0, 0.543, 238)
    hair = paint(
        "Hearth",
        (0.184, 0.044, 0.015) if tag in ("Ulf", "Keel", "Gull", "Adze") else (0.076, 0.037, 0.015),
        0.0,
        0.601,
        274,
    )
    contrast = tag in ("Skald", "Jarl", "Pine", "Gull")
    tuft = paint(
        "Silver pile", (0.543, 0.476, 0.36) if contrast else (0.122, 0.092, 0.067), 0, 0.858, 521
    )
    tuft_mid = paint(
        "Wolf tips", (0.73, 0.647, 0.482) if contrast else (0.224, 0.181, 0.119), 0, 0.814, 439
    )
    coat = {"mail": iron, "quilt": kelp, "green": kelp, "clay": clay, "cream": cream, "hide": hide}[
        kits[tag][4]
    ]
    w.under, w.tin, w.brass, w.bright, w.crimson, w.field = ash, iron, amber, bright, clay, blue
    w.ochre, w.wine, w.ivory, w.nut, w.leather, w.jet = fiber, clay, cream, old, hide, hair


def ring(name, bone, center, normal, r):
    n = normal.normalized()
    u = Z.cross(n).normalized()
    v = n.cross(u)
    f = Forge()
    lathe(
        f,
        center,
        n,
        [(-0.020, 0.001), (-0.013, r), (0.001, r), (0.013, 0.88 * r), (0.014, 0.004)],
        iron if r > 0.04 else old,
        32,
    )
    for scale, mat in ((0.862, amber), (0.352, bright)):
        f.pipe(
            [center + 0.013 * n + r * scale * (u * cos(a) + v * sin(a)) for a in angles(52)],
            0.055 * r,
            mat,
            True,
        )
    if r > 0.038:
        for j in range(3):
            pts = []
            for i in seq(41):
                a = tau * (j + i) / 3
                radius = r * (0.588 + 0.166 * sin(i * tau))
                pts.append(
                    center + n * (0.016 + 0.002 * sin(i * pi)) + radius * (cos(a) * u + sin(a) * v)
                )
            f.pipe(pts, 0.048 * r, snow)
    f.stud(center + n * 0.017, r * 0.186, amber)
    return w.done(f, name, bone)


def cape(tag, prefix, bone, z, wide, depth):
    # A biased crescent obscures the joining seam. No loose fur below elbow height.
    f = Forge()
    seed = Random(1703 + list(kits).index(tag))
    drop = 0.127 if tag == "Ulf" else 0.144 if tag == "Skald" else 0.106

    def at(a, t, d=0):
        bias = 1 - 0.32 * (1 + sin(a)) if tag == "Ulf" else 1 - 0.093 * sin(a)
        length = wide * (0.383 + 0.57 * t**0.63) * bias + d
        y = depth * (0.562 + 0.426 * t) + d
        return V(
            (
                sin(a) * length,
                -0.039 - y * cos(a),
                z
                + 0.036 * sin(pi * t)
                - drop * t
                + 0.017 * sin(a * 7 + 0.42 * t) * t
                + 0.014 * cos(11 * a) * t
                + d * (1 - t),
            )
        )

    f.panel([[at(a, t) for a in angles(104)] for t in seq(19)], tuft, True, True)
    # Actual locks: outer, middle, inner coats; roots are embedded in the mantle.
    for j, start in enumerate((0.612, 0.332, 0.082)):
        count = (57, 49, 38)[j]
        for i in range(count):
            a = (i + 0.5 * (j % 2) + seed.uniform(-0.16, 0.16)) * tau / count
            tip = start + seed.uniform(0.368, 0.557)
            slope = seed.uniform(-0.137, 0.188)
            scale = seed.uniform(0.902, 1.65) * pi / count
            rows = []
            for t in seq(7):
                v = start + (tip - start) * t
                w0 = scale * (1 - t**1.8) + 0.003
                row = []
                for u in seq(7, -1, 1):
                    h = (0.005 + 0.004 * j) * (t * 2 - 0.65) + 0.019 * sin(2.67 * t) * (1 - 0.95 * abs(u))
                    row.append(at(a + w0 * u + slope * t, v, h) - Z * max(0, v - 1) * 0.125)
                rows.append(row)
            f.panel(rows, tuft_mid if seed.random() < 0.43 else tuft, False, True)
    f.pipe([at(a, 0.03, 0.005) for a in angles(93)], 0.007, old, True)
    return w.done(f, prefix, bone, 0.0024)


def layers(tag, name, bone, at, cols, tiers, rev=False, loop=False):
    f = Forge()

    def arc(v, d):
        return [at(i / 88, v, d) for i in range(88 + int(not loop))]

    main = "Brigade" in name or "Ward" in name or "fish" in name
    thigh = "Skirt" in name
    wing = "Wing" in name or "wing" in name
    ground = coat if main else hide if wing or "shin" in name.lower() else old
    if thigh:
        ground = clay if tag in ("Skald", "Hook") else blue
    if tag in ("Skald", "Rim", "Hook") and wing:
        ground = iron
    f.panel([arc(v, 0) for v in seq(26)], ground, loop, rev)
    for v in (0.015, 0.976):
        f.pipe(arc(v, 0.002), 0.005, old if not thigh else amber, loop)
    if main:
        if tag in ("Skald", "Ash", "Hook", "Rim"):
            for j in range(8):
                v = 0.049 + 0.113 * j
                f.pipe(arc(v, 0.004), 0.0016, bright if j % 2 else ash, loop, n=5)
                for i in range(32):
                    a = (i + 0.514 * (j % 2)) / 32
                    f.pipe(
                        [
                            at(a, v + 0.015, 0.005),
                            at(a + 0.011, v + 0.044, 0.006),
                            at(a + 0.009, v + 0.091, 0.005),
                        ],
                        0.0021,
                        amber if j % 3 == 0 else bright,
                        n=4,
                    )
        elif tag == "Ulf":
            for i in range(17):
                f.pipe([at((i + t * 0.67) / 17, t, 0.002) for t in seq(31)], 0.003, old)
    if wing:
        for t in (0.2, 0.74):
            f.pipe(arc(t, 0.006), 0.008, amber if tag == "Skald" else old, loop)
    elif thigh:
        for t in (0.072, 0.107):
            f.pipe(arc(t, 0.003), 0.004, cream, loop)
    elif not main:
        for a in (-1, 1):
            f.pipe(
                [at((0.133 + a * t) % 1, t, 0.008) for t in seq(71)],
                0.009,
                fiber if tag != "Hook" else blue,
            )
    return w.done(f, name, bone, 0.004)

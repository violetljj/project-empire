"""The vane must cast a silhouette in either hemisphere, not just its quill."""

from math import cos, pi, sin

import shuo_kit as kit
from mathutils import Vector as V
from regalia import Forge, X, Z, angles, lathe, seq


def vane(f, material, spine, wide, thick, rolled):
    # XZ cross section, increasing Y. Reversing the view now exposes a true
    # reverse face rather than the disappearing edge of a single rectangle.
    rows = []
    for t in seq(35):
        wave = (0.001 + sin(pi * t)) ** 0.72
        w = wide * wave + 0.002 * (1 - t)
        angle = rolled * (0.65 + 0.35 * sin(2.5 * t))
        u = X * cos(angle) - Z * sin(angle)
        v = Z * cos(angle) + X * sin(angle)
        rows.append(
            [
                spine(t)
                + u * (thick * (0.025 + wave) * sin(a) + 0.002 * wave * cos(a) ** 2)
                + v * w * cos(a)
                for a in angles(12)
            ]
        )
    f.panel(rows, material)


def crest(tag, p, cloth, silk, copper):
    mount = tag == "Swift"
    f = Forge()
    lathe(
        f,
        p + V((0, 0.006, 0.148)),
        Z,
        [(0, 0.015), (0.028, 0.026), (0.046, 0.022), (0.057, 0.011)],
        copper,
        24,
    )
    # A narrow copper ferrule sinks into the crown itself. The rider's swept
    # side vanes and the halberdier's taller cockade have distinct silhouettes.
    for j in range(3 if mount else 5):

        def curve(t, j=j):
            x = (j - 1 if mount else j - 2) * (0.003 + 0.004 * t)
            y = 0.004 + (0.198 if mount else 0.247) * t**1.21
            height = (0.069 if mount else 0.096) * sin(pi * t * 0.86) + 0.015 * t
            return p + V((x, y, 0.193 + height - j * 0.021 * t**0.69))

        vane(f, silk if j == 0 else cloth, curve, 0.016 if mount else 0.018, 0.009, 0.188)
    kit.done(f, "Panache • Crown" if mount else "Q · Crane crest", "head")


def wings(silk, wool, brass):
    for side in (-1, 1):
        f = Forge()
        base = V((side * 0.095, 0.006, 2.538))
        for j in range(5):

            def stroke(t, j=j, side=side, base=base):
                along = (0.324 - 0.023 * j) * t
                flare = (0.094 + 0.015 * j) * t**0.82
                rise = (0.183 - 0.045 * j) * t + 0.038 * sin(pi * t)
                return base + V((side * flare, along, rise))

            vane(f, silk if j in (0, 2, 4) else wool, stroke, 0.031, 0.008, side * 0.257)
            f.pipe(
                [stroke(t) + X * side * (0.002 + 0.009 * sin(pi * t)) for t in seq(27, 0.043, 0.854)],
                0.0024,
                brass,
                n=6,
            )
        lathe(
            f,
            base,
            X * side,
            [(-0.018, 0.005), (-0.006, 0.028), (0.019, 0.028), (0.026, 0.023), (0.03, 0.003)],
            brass,
            28,
        )
        kit.done(f, "Panache • Eagles", "head")

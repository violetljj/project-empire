"""Guild specific cutting: leather work, horn grips, repoussé silver and bone inlay."""

from math import cos, pi, sin

import workshop as w
import zellij
from mathutils import Matrix
from mathutils import Vector as V
from regalia import Forge, angles, lathe, paint, seq


def install(replace):
    import min as tailor

    garment = tailor.jacket

    def new():
        garment()
        jerkin()
        buckler()

    replace(tailor, "jacket", new)


def jerkin():
    f = Forge()
    for s in [-1, 1]:
        panels = []
        for t in seq(33):
            row = []
            for u in seq(41):
                a = (
                    -0.199
                    + 0.022 * s
                    + (0.514 + 0.102 * s) * t
                    + (1.456 - 0.458 * t) * u
                )
                r = 0.192 + 0.048 * t + 0.027 * sin(pi * t) - 0.024 * t**11
                depth = (
                    0.169
                    + 0.046 * sin(pi * t)
                    - 0.012 * t**9
                    + (0.015 if s > 0 else 0.003)
                )
                row.append(
                    V(
                        (
                            s * r * sin(a),
                            -0.035 - depth * cos(a),
                            1.092 + 0.399 * t - 0.032 * t**5 * u**2,
                        )
                    )
                )
            panels.append(row)
        f.panel(panels, w.leather if s < 0 else w.nut, False, s < 0)
        for j in (0, 3, -1):
            f.pipe([row[j] for row in panels], 0.003, w.brass if j == 3 else w.wine)
        for line in panels[::4]:
            f.stud(line[2], 0.005, w.bright)
    w.done(f, "Lower | spine_02 | Cashmere jerkin", "spine_02", 0.004)


def buckler():
    from march_arms import POINTS

    _, elbow, wrist, _, _ = map(V, POINTS[False, 1])
    x = (wrist - elbow).normalized()
    n = V((0.937, -0.363, 0.02))
    n = (n - x * n.dot(x)).normalized()
    y = n.cross(x)
    c = elbow.lerp(wrist, 0.59)
    f = Forge()
    for s in (-1, 1):
        p = c + x * 0.059 * s
        rad = 0.040 if s > 0 else 0.061
        lathe(
            f,
            p,
            x,
            [
                (-0.016, rad + 0.001),
                (-0.014, rad + 0.004),
                (0.012, rad + 0.004),
                (0.016, rad - 0.003),
            ],
            w.nut,
            32,
        )
        f.pipe([p + n * rad, p + n * 0.108], 0.013, w.brass)

    def pt(t, a, d=0):
        return (
            c + n * (0.123 - 0.026 * t * t + d) + 0.133 * t * (x * cos(a) + y * sin(a))
        )

    for d, m, rev in [(0, w.leather, True), (-0.016, w.nut, False)]:
        f.panel(
            [[pt(t, a, d) for a in angles(88)] for t in seq(20, 0.01, 1)], m, True, rev
        )
    for t in [0.978, 0.78, 0.328]:
        f.pipe(
            [pt(t, a, -0.006 if t > 0.9 else 0.002) for a in angles(88)],
            0.013 if t > 0.9 else 0.005,
            w.brass,
            True,
        )
    for a in angles(16):
        f.stud(pt(0.876, a, 0.002), 0.006, w.bright)
    zellij.crescent(f, c + 0.136 * n, x, y, 0.051)
    w.done(f, "Forearm • Zellij buckler", "lowerarm_l")


def gunsmith(replace):
    import nu_bow
    from arbalest_stations import GRIP, REST

    make = nu_bow.make
    original = nu_bow.paint

    def stain(tag, rgb, *args):
        return original(
            tag, (0.034, 0.017, 0.012) if tag == "Cured mulberry" else rgb, *args
        )

    def lock():
        make()
        f = Forge()
        R = Matrix(REST.tolist())
        for s in (-1, 1):

            def pt(t, h, s=s):
                return V(GRIP) + R @ V((s * (0.035 - 0.008 * t), -t, 0.109 + h))

            for j in range(5):
                p = 0.146 + 0.045 * j
                line = [pt(p + 0.02 * sin(a), 0.016 * cos(a)) for a in angles(20)]
                f.pipe(line, 0.0024, w.brass, True)
                f.stud(pt(p, 0), 0.006, w.ochre)
            f.pipe([pt(0.127, 0.018), pt(0.364, 0.018)], 0.002, w.ivory)
            f.pipe([pt(0.127, -0.018), pt(0.364, -0.018)], 0.002, w.ivory)
        f.finish("Sword • inlays")

    replace(nu_bow, "paint", stain)
    replace(nu_bow, "make", lock)


def saddler(replace):
    import dart_arms

    old = dart_arms.buckler

    def moon():
        def cut(f, plate, radius, edge, material):
            for j, a in enumerate(angles(8)):

                def pt(r, t, a=a):
                    return plate(r * cos(a + t), r * sin(a + t))

                rows = [
                    [
                        pt(0.385 + 0.645 * t, u * (0.29 - 0.203 * t**3))
                        for u in seq(14, -1, 1)
                    ]
                    for t in seq(18)
                ]
                f.panel(rows, w.wine if j % 2 else w.ochre, False, True)
                for k in [-1, 0]:
                    f.pipe([row[k] for row in rows], 0.003, w.brass)
                f.pipe(
                    [rows[2][7], rows[8][11], rows[16][7], rows[8][3]],
                    0.0035,
                    w.ivory,
                    True,
                )
            f.pipe(
                [plate(0.941 * cos(a), 0.941 * sin(a)) for a in angles(96)],
                0.003,
                w.brass,
                True,
            )

        dart_arms.insignia = cut
        old()

    def leather(tag, rgb, *args):
        return paint(tag, (0.015, 0.139, 0.128) if tag == "Enamel" else rgb, *args)

    emit = dart_arms.emit

    def plate(f, name, bone, *args):
        return emit(
            f,
            "Escutcheon • Zellij fruit"
            if name == "Escutcheon • cross pattée"
            else name,
            bone,
            *args,
        )

    replace(dart_arms, "emit", plate)
    replace(dart_arms, "buckler", moon)
    replace(dart_arms, "paint", leather)

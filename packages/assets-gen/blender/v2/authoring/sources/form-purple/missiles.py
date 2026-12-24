"""The leather bow jack, the cap of the akontistes and the heavy district arbalest."""

from math import cos, pi, sin, tau
from unittest.mock import patch

import bpy
import fitting
import workshop as w
from catalog import atelier
from infantry import hides
from mathutils import Vector as V
from regalia import Forge, Y, angles, seq


def colours():
    return w.leather, w.brass, w.wine, w.field, w.nut


def toxon():
    import gong_bow
    import gong_kit

    body, rig, h = fitting.prepare(atelier.parent / "Form2", "F")
    hides(["F.Tailoring", "F.Finish", "Chestnut | cap", "Chestnut | flow"])
    gong_kit.portrait(body)
    fitting.glove(body, rig, True)
    lining = body.vertex_groups["Field uniform · concealed"]
    lining.add(
        [
            v.index
            for v in body.data.vertices
            if 1.365 < v.co.z < 1.417 and abs(v.co.x) > 0.072
        ],
        1,
        "REPLACE",
    )
    before = set(bpy.data.objects)
    w.dyes("Toxon")
    gong_kit.dyes = gong_bow.dyes = colours
    # Temple curls occupy the small shadow below a Phrygian cloth cap.
    f = Forge()
    for s in (-1, 1):
        for i in range(3):
            pts = []
            for t in seq(26):
                pts.append(
                    V(
                        (
                            s * (0.084 + 0.008 * sin(5 * t + i)),
                            -0.051 + 0.037 * i + 0.098 * t,
                            1.618 - 0.15 * t - 0.018 * sin(t * pi),
                        )
                    )
                )
            f.pipe(pts, 0.011, w.nut if i == 2 else w.jet, n=9)
    w.done(f, "Yan / temple", "head")
    f = Forge()
    for i in range(3):
        f.pipe(
            [
                V(
                    (
                        (0.064 + 0.008 * i) * sin(a),
                        -0.016 - (0.091 + 0.006 * i) * cos(a),
                        1.619 - 0.105 * sin(a / 2),
                    )
                )
                for a in seq(45, 1.478, tau - 1.478)
            ],
            0.025,
            w.jet,
        )
    w.done(f, "Yan / chignon", "head")
    w.crown("Toxon", (0, -0.052, 1.606), ("Yan / crown", "Yan / veil", "Yan / tuft"))
    f = Forge()

    def jack(a, v, d=0):
        m = sin(v * pi)
        return V(
            (
                (0.142 + 0.049 * m - 0.028 * v**9 + d) * sin(a),
                -0.027 - (0.106 + 0.048 * m - 0.004 * v**8 + d) * cos(a),
                0.94 + 0.484 * v + 0.021 * v**5 * (1 - cos(a)),
            )
        )

    rows = [[jack(a, t) for a in angles(96)] for t in seq(36)]
    f.panel(rows, w.leather)
    for i in range(22):
        for s in (-1, 1):
            f.pipe(
                [jack((i + s * 3 * v) * tau / 22, v, 0.001) for v in seq(26)],
                0.0019,
                w.nut,
                n=5,
            )
    w.done(f, "Yan / jacket", "spine_02")
    for s in (-1, 1):
        f = Forge()

        def inlay(u, t, s=s):
            return jack(
                s * (0.34 - 0.19 * t + 0.135 * u),
                0.04 + 0.925 * t,
                0.006 + 0.003 * cos(3 * u),
            )

        rows = [[inlay(u, v) for u in seq(12, -1, 1)] for v in seq(42)]
        f.panel(rows, w.wine, False, s < 0)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.003, w.bright)
        for t in seq(10, 0.08, 0.94):
            f.stud(inlay(0, t), 0.006, w.bright)
        w.done(f, "Yan / lapel", "spine_02")
    # Overlapping narrow guard along the rib cage, with a brass running key.
    for i in range(3):
        f = Forge()
        rows = [
            [
                jack(a, 0.067 + 0.101 * i + v * 0.112, 0.019 - 0.011 * v)
                for a in angles(112)
            ]
            for v in seq(9)
        ]
        f.panel(rows, w.nut)
        f.pipe(rows[0], 0.0043, w.brass, True)
        for p in rows[4][::4]:
            f.stud(p, 0.004, w.bright)
        w.done(f, "Yan / lacquer", "spine_02")
    gong_kit.sleeves(rig)
    gong_kit.skirts(rig)
    gong_bow.bow(h)
    gong_bow.case()
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    return "Archer"


def cheira(stage):
    import nu_bow
    import nu_kit
    import nu_model

    original = nu_kit.coat
    mechanism = nu_bow.make
    nu_kit.dyes = nu_bow.dyes = colours

    def helmet():
        w.dyes("Cheira")
        w.crown(
            "Cheira",
            (0, -0.063, 1.689),
            ("Head • iron peak", "Head • long cheek", "Head • tiger tail"),
        )
        f = Forge()

        def brim(a, v):
            return V(
                (
                    (0.104 + 0.051 * v) * sin(a),
                    -0.078 - (0.131 + 0.046 * v) * cos(a),
                    1.708 - 0.033 * v + 0.009 * cos(2 * a),
                )
            )

        rows = [[brim(a, t) for a in angles(88)] for t in seq(12)]
        f.panel(rows, w.tin, True, True)
        f.pipe(rows[-1], 0.006, w.brass, True)
        w.done(f, "Head • temple band", "head", 0.004)

        def lappet(u, v, d):
            a = 0.983 + u * (tau - 1.966)
            return V(
                (
                    (0.132 - 0.029 * v + d) * sin(a),
                    -0.064 - (0.135 - 0.018 * v + d) * cos(a),
                    1.54 + 0.16 * v,
                )
            )

        w.scales("Head • long cheek", "head", lappet, 13, 4)

    def coat():
        original()
        for obj in list(bpy.data.objects):
            if obj.name.startswith(("Chest | fish lamella", "Chest | tiger heart")):
                bpy.data.objects.remove(obj, do_unlink=True)

        def scales(u, v, d):
            t = 0.036 + 0.806 * v
            a = tau * u
            width = 0.188 + 0.045 * sin(t * 1.85) ** 2 + d
            depth = 0.132 + 0.047 * sin(2.5 * t) ** 2 - 0.019 * t**7 + d
            return V(
                (width * sin(a), -0.042 + 0.012 * t - depth * cos(a), 1.049 + 0.451 * t)
            )

        w.scales("Chest | fish lamella", "spine_03", scales, 24, 8, loop=True)
        w.medallion("Chest | tiger heart", "spine_03", scales(0, 0.7, 0.015), -Y, 0.064)

    def arbalest():
        from arbalest_stations import GRIP, REST
        from mathutils import Matrix

        mechanism()
        f = Forge()

        def point(t, delta=0):
            h = 0.09 + 0.005 * sin(15 * t)
            return V(GRIP) + Matrix(REST.tolist()) @ V((t, -delta, h))

        # Boxwood cheeks with two stepped bronze butt caps, below the boltway.
        for side in (-1, 1):
            p = [point(side * (0.041 - 0.01 * v), -0.211 + 0.112 * v) for v in seq(22)]
            f.pipe(p, 0.005, w.bright)
            for i in [0, 11, 22]:
                f.stud(p[i], 0.008, w.brass)
        f.finish("Sword • inlays")

    # Borrow the tuned two-palm rest and the release/reload mechanism.
    get = fitting.prepare
    with (
        patch.object(nu_model, "root", stage),
        patch.object(fitting, "prepare", lambda _, s: get(atelier.parent / "Form2", s)),
        patch.object(
            nu_kit,
            "groom",
            lambda b: setattr(b.data.shape_keys.key_blocks["veteran"], "value", 0.39),
        ),
        patch.object(nu_bow, "make", arbalest),
        patch.object(nu_kit, "portrait", lambda b: None),
        patch.object(nu_kit, "coat", coat),
        patch.object(nu_kit, "helm", helmet),
    ):
        nu_model.dress(stage)
    bpy.data.texts["00 · Nu"].clear()
    return "Arbalest"


def akontion(stage):
    import dart
    import dart_arms

    def cap():
        w.dyes("Akontion")
        w.crown(
            "Akontion",
            (0, -0.077, 1.681),
            ("Spangenhelm • summer brim", "Head • lining", "Head • tuft"),
        )
        f = Forge()
        for i in (0, 1, 2):
            rows = [
                [
                    V(
                        (
                            0.097 * sin(a),
                            -0.061 - 0.127 * cos(a),
                            1.546 + 0.146 * v + 0.052 * cos(a) * (1 - v),
                        )
                    )
                    for a in seq(47, 0.92, tau - 0.92)
                ]
                for v in seq(19)
            ]
            if i == 0:
                f.panel(rows, w.jet, False)
            for j in range(i, 48, 6):
                f.pipe([r[j] for r in rows], 0.0035, w.nut)
        w.done(f, "Spangenhelm • lining", "head")

    def shield(f, point, r, material, edge):
        for i, a in enumerate(angles(8)):
            rows = []
            for t in seq(22):
                d = (0.34 + 0.701 * t) * r
                arc = 0.19 * (1 - 0.86 * t**2)
                rows.append(
                    [
                        point(d * cos(a + u * arc), d * sin(a + u * arc))
                        for u in seq(8, -1, 1)
                    ]
                )
            f.panel(rows, w.ochre if i % 2 else w.ivory, False, True)
            for side in [0, -1]:
                f.pipe([row[side] for row in rows], 0.002, w.bright)

    dart.kettle = cap
    dart_arms.insignia = shield

    def cloaks():
        return w.wine, w.ivory, w.brass, w.leather

    dart.cloth = cloaks
    display = stage / "display"
    display.mkdir(exist_ok=True)
    dart.build(atelier.parent / "Oath", display, stage)
    bpy.ops.wm.open_mainfile(filepath=str(stage / "Dart.blend"))
    return "Skirmisher"


def dress(name, stage):
    if name == "Toxon":
        return toxon()
    if name == "Akontion":
        return akontion(stage)
    return cheira(stage)

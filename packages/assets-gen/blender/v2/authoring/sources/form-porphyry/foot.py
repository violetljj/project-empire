"""Themata: cloisonné borders, functional aprons and shaded infantry headwear."""

from math import cos, pi, sin

import bpy
import fitting
import shuo_kit as k
import watch
import workshop as w
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq
from taxis import AT


def clear(*prefix):
    for ob in list(bpy.data.objects):
        if ob.name.startswith(prefix):
            bpy.data.objects.remove(ob, do_unlink=True)


def vest(r):
    clear("Chest | Bright binding")

    def pt(t, u, d=0):
        a = t * 2 * pi
        fold = 0.005 * sin(13 * a + 3 * u) + 0.003 * sin(8 * a - 4 * u)
        tuck = max(0.0, (u - 0.802) / 0.198) ** 1.85
        return V(
            (
                (0.163 - 0.048 * tuck + 0.043 * u + 0.026 * sin(u * pi) + fold + d)
                * sin(a),
                -0.021
                - (0.126 - 0.042 * tuck + 0.025 * sin(u * pi) + fold + d) * cos(a),
                1.023 + 0.445 * u - 0.042 * tuck + 0.018 * u * abs(cos(a)),
            )
        )

    f = Forge()
    if r.tool in ["axe", "cask"]:
        wide = 0.143 if r.tool == "cask" else 0.079
        rows = [
            [pt(t * wide * (1 - 0.29 * u), u, 0.014) for t in seq(44, -1, 1)]
            for u in seq(39, 0.067, 0.802)
        ]
        f.panel(rows, w.nut if r.tool == "axe" else w.leather, False)
        for edge in [0, -1]:
            f.pipe([l[edge] for l in rows], 0.006, w.ochre)
            for row in rows[1::6]:
                f.stud(row[edge], 0.006, w.brass)
        for j in [3, -1]:
            f.pipe(rows[j], 0.008, w.leather)
        if r.tool == "cask":
            for i in range(7, 37, 5):
                f.pipe([row[i] for row in rows], 0.004, w.nut)
    else:
        for side in [-1, 1]:
            rows = [
                [
                    pt(side * (0.076 + 0.009 * cos(4 * u) + t * 0.023), u, 0.017)
                    for t in seq(9, -1, 1)
                ]
                for u in seq(36, 0.053, 0.874)
            ]
            f.panel(rows, w.wine if r.tool != "flag" else w.crimson, False, side < 0)
            for j in [0, -1]:
                f.pipe([l[j] for l in rows], 0.004, w.brass)
            for row in rows[::5]:
                f.stud(row[4], 0.007, w.bright)
    w.done(f, "Chest | Bright binding", "spine_03", 0.004)
    if r.tool == "flag":
        w.medallion("Chest | Daystar", "spine_03", V((0, -0.181, 1.344)), -Y, 0.053)
    if r.tool == "axe":
        # Split waist apron; the low hem follows the thigh, not the rigid chest.
        f = Forge()
        rows = [
            [
                V(
                    (
                        (0.17 - 0.036 * v) * u,
                        -0.254 + 0.047 * v + 0.069 * u * u,
                        0.69 + 0.378 * v + 0.044 * u * u,
                    )
                )
                for u in seq(29, -1, 1)
            ]
            for v in seq(25)
        ]
        f.panel(rows, w.leather, False)
        for i in [0, -1]:
            f.pipe([row[i] for row in rows], 0.007, w.nut)
        f.pipe(rows[0], 0.009, w.ochre)
        w.done(f, "Lower | pelvis | Clavi apron", "pelvis", 0.005)


def cross():
    from march_arms import POINTS

    clear("Sword • swallowtail Medicine")
    _, _, _, c, axis = POINTS[True, -1]
    g, z = V(c), -V(axis).normalized()
    x = z.cross(-Y).normalized()
    y = x.cross(z)

    def standard(u, v, d=0):
        notch = 0.152 * (1 - abs(2 * u - 1)) * (1 - v) ** 4
        return (
            g
            + z * (0.603 + 0.576 * v + notch)
            + x * (-0.043 - 0.367 * u)
            + y * (0.029 * sin(8 * u + 2 * v) + d)
        )

    f = Forge()
    rows = [[standard(u, v) for u in seq(62)] for v in seq(57)]
    f.panel(rows, w.ivory, False)
    for i in [0, 3, -4, -1]:
        f.pipe(rows[i], 0.005, w.brass if i in [3, -4] else w.crimson)
        f.pipe([row[i] for row in rows], 0.005, w.crimson)
    for i in [0.085, 0.49, 0.908]:
        f.pipe([standard(i, 1), standard(i, 1.043)], 0.009, w.leather)
    for side in [-1, 1]:
        for x0, x1, y0, y1 in [
            (0.412, 0.588, 0.254, 0.823),
            (0.152, 0.848, 0.474, 0.596),
        ]:
            f.panel(
                [
                    [standard(u, v, 0.009 * side) for u in seq(13, x0, x1)]
                    for v in seq(12, y0, y1)
                ],
                w.crimson,
                False,
                side > 0,
            )
    w.done(f, "Sword • swallowtail Medicine", "prop_r", 0.004)
    f = Forge()
    p = V((0.224, -0.084, 1.016))
    rows = [
        [p + V((0.057 * x * sin(a), -0.107 * x * cos(a), h)) for a in angles(34)]
        for h, x in [
            (-0.161, 0.4),
            (-0.139, 0.95),
            (-0.029, 1),
            (0.012, 0.86),
            (0.014, 0.04),
        ]
    ]
    f.panel(rows, w.leather)
    for i in [1, -2]:
        f.pipe(rows[i], 0.007, w.brass, True)
    f.pipe([p + 0.055 * X + Z * t for t in [-0.14, 0.021]], 0.011, w.nut)
    w.done(f, "Lower | pelvis | Reserve physic", "pelvis")


def tower():
    from march_arms import POINTS

    clear("Escutcheon • Gate")
    for obj in bpy.context.scene.objects:
        if obj.name.startswith("Escutcheon • vaulted"):
            obj.data.materials[0] = w.field
    h = V(POINTS[True, 1][3])

    def at(u, v, d=0):
        return V(
            (
                h.x + 0.338 * u,
                h.y
                - 0.165
                + 0.084 * u * u
                + 0.019 * u
                - 0.058 * (v - 1.04)
                - 0.029 * (1 - abs(u)) ** 9
                - d,
                v,
            )
        )

    f = Forge()
    for row in [0.326, 0.806, 1.197]:
        lines = [
            [at(u, row + v) for u in seq(38, -0.912, 0.912)]
            for v in seq(7, -0.047, 0.047)
        ]
        f.panel(lines, w.wine, False)
        for i in [0, -1]:
            f.pipe(lines[i], 0.008, w.bright)
        for p in lines[3][::3]:
            f.stud(p - Y * 0.011, 0.01, w.brass)
    for side in [-1, 1]:
        f.pipe([at(side * 0.81, h) for h in seq(38, 0.137, 1.318)], 0.007, w.brass)
    for u in [-0.434, 0.434]:
        for row in [0.556, 1.025]:
            c = at(u, row)
            for a in angles(4):
                axis = X * cos(a) + Z * sin(a)
                f.pipe([c + 0.011 * axis, c + 0.059 * axis], 0.013, w.ivory)
    w.done(f, "Escutcheon • Gate", "prop_l", 0.006)


def tools(r, role):
    import devices

    devices.tools(role, w.ivory, w.wine)
    if role == "Yao":
        cross()
    elif role == "Ping":
        tower()
    elif role == "Lei":
        from petard_relic import CENTRE

        f = Forge()
        for d in [-0.143, 0.143]:
            f.pipe(
                [CENTRE + V((0.197 * sin(a), -0.197 * cos(a), d)) for a in angles(57)],
                0.011,
                w.brass,
                True,
            )
            for a in angles(12):
                f.stud(CENTRE + V((0.206 * sin(a), -0.206 * cos(a), d)), 0.009, w.tin)
        for side in [-1, 1]:
            f.pipe(
                [
                    CENTRE + V((side * 0.112, -0.166 - 0.007 * cos(h * 23), h))
                    for h in seq(19, -0.14, 0.14)
                ],
                0.009,
                w.nut,
            )
        w.done(f, "Sword • Reserve lattice", "prop_r")
    elif role == "Yan":
        from gunner_stations import BORE, GRIP, REST

        x, y, z = map(V, REST.T)
        p = V(GRIP) + z * BORE
        f = Forge()
        for i in [-1, 1]:
            f.pipe(
                [
                    p - y * t + x * i * 0.029 + z * 0.004 * sin(t * 48)
                    for t in seq(34, 0.584, 0.742)
                ],
                0.003,
                w.brass,
            )
        for t in [0.619, 0.663, 0.708]:
            lathe(f, p - t * y, -y, [(-0.006, 0.03), (0.006, 0.03)], w.brass)
        w.done(f, "Sword • Reserve niello", "prop_r")
    elif role == "Gong":
        from pioneer_motion import REST

        p, d = V(REST[:3]), V(REST[3:6])
        f = Forge()
        for amount in [0.348, 0.37, 0.392]:
            lathe(f, p + amount * d, d, [(-0.009, 0.026), (0.007, 0.026)], w.brass)
        w.done(f, "Sword • Reserve nails", "prop_r")


def dress(r, stage, role):
    from crests import headpiece
    from forge import configure

    body, rig, grip = fitting.prepare(AT.parent / "Form2", "M")
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        o = bpy.data.objects[name]
        o.hide_render = True
        o.hide_set(True)
    watch.hands(body, rig, grip, role, stage)
    body.data.shape_keys.key_blocks["veteran"].value = {
        "Gong": 0.69,
        "Yao": 0.64,
        "Lei": 0.47,
        "Ping": 0.48,
        "Yan": 0.42,
    }[role]
    before = set(bpy.data.objects)
    k.palette()
    w.dyes("Skouton")
    watch.ivory, watch.straw, watch.jade = w.ivory, w.ochre, w.crimson
    k.team = w.ivory if role == "Yao" else w.leather if role == "Lei" else w.field
    k.hide, k.red, k.gilt = w.leather, w.wine, w.brass
    k.lacquer, k.slate = w.tin, w.brass
    k.sun, k.field = w.medallion, w.scales
    c = V((0, -0.084, 1.704 if role in ("Lei", "Yao") else 1.698))
    headpiece(
        r,
        c,
        (
            "Spangenhelm • Border crown",
            "Spangenhelm • Neck tiles",
            "Spangenhelm • Crown roots",
        ),
    )
    watch.dress(role, rig)
    vest(r)
    if role == "Yan":
        import fire_pad

        fire_pad.dress()
    tools(r, role)
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    configure(bpy.context.scene, r.title)

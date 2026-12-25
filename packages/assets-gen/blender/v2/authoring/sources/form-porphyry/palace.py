"""The purple chamber: dome and pendilia for the sovereign, cylindrical hat and black veil for the friar."""

import json
from math import cos, pi, sin

import bpy
import workshop as w
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, paint, seq
from taxis import AT


def dome():
    c = V((0, -0.093, 1.689))

    def at(a, t, d=0):
        r = 0.103 * (1 - t**2.3) ** 0.47 + 0.002 + d
        return c + V((r * sin(a), -1.197 * r * cos(a), 0.035 + 0.114 * t))

    f = Forge()
    rows = [[at(a, t) for a in angles(110)] for t in seq(42)]
    f.panel(rows, w.wine)
    w.done(f, "Regent | Cap of maintenance", "head")
    f = Forge()
    rows = [
        [V((r * sin(a), -0.093 - 1.196 * r * cos(a), 1.688 + z)) for a in angles(110)]
        for z, r in [(0, 0.104), (0.006, 0.11), (0.04, 0.11), (0.045, 0.104)]
    ]
    f.panel(rows, w.brass)
    for row in [rows[0], rows[-1]]:
        f.pipe(row, 0.004, w.bright, True)
    w.done(f, "Regent | Diadem", "head", 0.005)
    f = Forge()
    for a in angles(8):
        f.pipe([at(a, t, 0.003) for t in seq(22, 0.031, 1)], 0.006, w.bright)
    q = c + 0.158 * Z
    f.stud(q, 0.016, w.bright)
    for axis, tail, length in [(Z, 0.006, 0.084), (X, -0.029, 0.029)]:
        p = q + (0.054 * Z if axis == X else 0 * Z)
        lathe(
            f,
            p,
            axis,
            [
                (tail, 0.009),
                (tail + 0.012, 0.006),
                (length - 0.009, 0.005),
                (length, 0.009),
            ],
            w.bright,
        )
    w.done(f, "Regent | Lilies", "head")
    f = Forge()
    for a in angles(12):
        q = c + V((0.109 * sin(a), -0.131 * cos(a), 0.022))
        f.stud(q, 0.013, w.field if cos(a) < 0.77 else w.wine)
        f.stud(q + X * 0.017 * cos(a) + Y * 0.017 * sin(a), 0.006, w.ivory)
    for s in [-1, 1]:
        for k in (0, 1):
            p = c + V((0.117 * s, 0.014 + 0.046 * k, 0.014))
            f.pipe([p, p - Z * 0.147], 0.0037, w.bright)
            for t in range(7):
                f.stud(
                    p - Z * (0.017 + 0.02 * t),
                    0.009,
                    w.ivory if t % 2 == 0 else w.brass,
                )
            f.stud(p - Z * 0.152, 0.014, w.field)
    w.done(f, "Regent | Circlet jewels", "head")


def loros():
    def cape(a, t):
        u = 1 - t
        r = 0.11 + 0.229 * u**0.675
        return V(
            (
                r * sin(a),
                -0.034 - r * 0.702 * cos(a) + 0.011 * sin(11 * a) * u,
                1.296 + 0.202 * t + 0.084 * sin(a) ** 2 * u + 0.009 * cos(12 * a) * u,
            )
        )

    f = Forge()
    rows = [[cape(a, t) for a in angles(106)] for t in seq(47)]
    f.panel(rows, w.wine)
    w.done(f, "Regent | Ermine", "spine_03", 0.006)
    f = Forge()
    for j in [0, 8, 13, -1]:
        f.pipe(rows[j], 0.006, w.bright if j in [0, -1] else w.ochre, True)
    for a in angles(18):
        p = cape(a, 0.094)
        f.stud(p, 0.009, w.ivory)
    w.done(f, "Regent | Ermine welt", "spine_03")
    f = Forge()

    def stole(x, t):
        a = 0.39 - 1.12 * t + 0.306 * t * t
        return V(
            (
                x * 0.066 + 0.195 * sin(a),
                -0.224 + 0.053 * sin(a) ** 2 - 0.041 * t * t,
                1.071 + 0.314 * t + 0.012 * x,
            )
        )

    lines = [[stole(x, t) for x in seq(12, -1, 1)] for t in seq(28)]
    f.panel(lines, w.brass, False)
    for j in [0, 2, -3, -1]:
        f.pipe([row[j] for row in lines], 0.004, w.bright)
    for row in lines[::5]:
        f.stud(row[6] - 0.005 * Y, 0.013, w.field)
        for i in [2, 9]:
            f.stud(row[i], 0.006, w.ivory)
    w.done(f, "Regent | Clasps", "spine_03", 0.004)


def chlamys(m):
    """Single skin below the girdle. No second moving surface over the knees."""
    from king_head import done
    from ranger_kit import Maker, lin

    for side in (-1, 1):

        def shape(t, a, d=0, side=side):
            angle = side * (0.039 + 0.158 * t**2 + a * (pi - 0.093 - 0.227 * t**2))
            pleat = 0.011 * sin(16 * angle - t) + 0.006 * sin(8 * angle + 0.9 * t)
            x = (0.173 + 0.106 * t + (0.019 + pleat) * sin(t * 1.93) + d) * sin(angle)
            y = -0.046 - (0.134 + 0.084 * t + t * pleat + d) * cos(angle)
            z = (
                1.071
                - (0.539 - 0.058 * abs(sin(angle)) ** 2 + 0.008 * cos(12 * angle)) * t
            )
            return V((x, y, z))

        sign = str(side)
        robe = Maker(m)
        robe.grid([[shape(t, a) for a in lin(95)] for t in lin(47)[::-side]], "blue")
        # Linen selvedge, turned back by 2 cm, arch rather than another complete skirt.
        robe.grid(
            [
                [shape(1 - 0.026 * t, a, -0.026 * t) for a in lin(95)]
                for t in lin(5)[::-side]
            ],
            "blue",
        )
        done(robe, "Robe " + sign, "pelvis")
        hem = Maker(m)
        for x in (0.0, 0.23):
            hem.grid(
                [
                    [shape(t, a, 0.005) for a in lin(6, x, x + 0.028)]
                    for t in lin(38)[::-side]
                ],
                "brass",
            )
            for a in (x, x + 0.028):
                hem.tube([shape(t, a, 0.007) for t in lin(51)], 0.003, "gold")
        hem.grid(
            [
                [shape(t, a, 0.005) for a in lin(110)]
                for t in lin(7, 0.914, 0.991)[::-side]
            ],
            "brass",
        )
        for t in (0.922, 0.984):
            hem.tube([shape(t, a, 0.007) for a in lin(95)], 0.003, "gold")
        done(hem, "Braid " + sign, "pelvis")
        seal = Maker(m)
        seal.cross(
            lambda x, z, shape=shape, side=side: shape(
                0.727 - z, 0.108 + x * side, 0.009
            ),
            0.046,
            0.069,
        )
        done(seal, "Lapel " + sign, "pelvis")


def emperor():
    import fitting
    import forge
    import greaves
    import king_head
    import king_robes
    import sentinel

    body, rig, h = fitting.prepare(AT.parent / "Form2", "M")
    w.dyes("Dory")
    body.data.shape_keys.key_blocks["veteran"].value = 0.84
    body.data.shape_keys.key_blocks["power"].value = 0.492
    for name in ("M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"):
        model = bpy.data.objects[name]
        model.hide_render = True
        model.hide_set(True)
    m = king_head.palette()
    m["red"] = w.wine
    m["azure"] = paint("Imperial / purple velvet", (0.124, 0.011, 0.082), 0, 0.65, 482)
    m["steel"] = paint("Imperial / brocade", (0.233, 0.057, 0.021), 0.42, 0.512, 416)
    m["ruby"] = w.field
    forge.package("01 • Pendilia", rig, lambda: (king_head.groom(m), dome()))
    forge.package("02 • Loros", rig, lambda: (king_robes.cuirass(m), loros()))
    forge.package("03 • Chlamys", rig, lambda: (king_robes.train(m), chlamys(m)))
    forge.package("04 • Sceptre", rig, lambda: king_head.staff(m, h))
    mat = (m["steel"], w.brass, w.wine, w.bright)
    dyes = greaves.Dyes(False)
    dyes.hide = w.wine
    dyes.dark = w.nut
    for side, k in [(1, "l"), (-1, "r")]:
        forge.package(
            "05 • Cuff " + k,
            rig,
            lambda k=k: sentinel.sleeves(rig, k, mat, sentinel.finish),
        )
        forge.package(
            "06 • Boots " + k,
            rig,
            lambda side=side: greaves.leg(dyes, rig, side, False),
        )
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(
            ("Regent | Chain", "Regent | Order", "Regent | Train cross")
        ):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.name.startswith("Upper arm") and (
            "lames" in o.name or "caulking" in o.name
        ):
            for v in o.data.vertices:
                v.co.z -= 0.037
            o.data.update()
        elif o.parent_bone.startswith(("calf_", "thigh_", "foot_")):
            sign = 1 if o.parent_bone.endswith("_l") else -1
            for v in o.data.vertices:
                v.co.y -= 0.074 * sign * min(1, max(0, (0.93 - v.co.z) / 0.77))
            o.data.update()
    fitting.glove(body, rig, False, True)
    rig.pose.bones["head"].scale = (0.968,) * 3
    bpy.context.view_layer.update()


def kalimavkion():
    from halberd import panel, rim, stud

    def crown(a, t):
        r = 0.114 + 0.008 * sin(14 * a) * sin(pi * t) * 0.33 + 0.012 * t - 0.124 * t**28
        return V((r * sin(a), -0.067 - r * 1.13 * cos(a), 1.689 + 0.161 * t))

    lines = [[crown(a, t) for a in angles(82)] for t in seq(51)]
    panel("Hood", "head", w.jet, lines, (18, 42), True, thick=0.004)
    for i in (0, 4, 39):
        rim("Piping", "head", w.brass, lines[i], 0.0037, 42, True)
    for side in [-1, 1]:

        def veil(u, v, s=side):
            a = s * (1.041 + 2.157 * u)
            return V(
                (
                    (0.117 + 0.049 * v + 0.009 * sin(18 * u)) * sin(a),
                    -0.067 - (0.132 + 0.036 * v) * cos(a) + 0.046 * v,
                    1.721 - 0.293 * v + 0.054 * (1 - u) * v,
                )
            )

        rows = [[veil(u, v) for u in seq(47)] for v in seq(34)]
        panel("Shadow", "head", w.jet, rows, (17, 23), False, side > 0, thick=0.005)
        rim("Piping", "head", w.ochre, [q[0] for q in rows], 0.003, 18)

    def cape(a, t):
        r = 0.104 + 0.234 * (1 - t) ** 0.703 + 0.007 * sin(14 * a) * sin(pi * t)
        return V(
            (
                r * sin(a),
                -0.024 - 0.737 * r * cos(a),
                1.21 + 0.304 * t + 0.147 * sin(a) ** 2 * (1 - t),
            )
        )

    rows = [[cape(a, t) for a in angles(104)] for t in seq(40)]
    panel("Mantilla", "spine_03", w.field, rows, (17, 53), True, thick=0.006)
    for i in [0, 3, 7, -1]:
        rim(
            "Cape hem",
            "spine_03",
            w.brass if i != 3 else w.ivory,
            rows[i],
            0.004,
            47,
            True,
        )
    for a in [-0.52, 0, 0.52]:

        def mark(v, b, a=a):
            return cape(a + b, v) + V((sin(a), -cos(a), 0)) * 0.008

        rim(
            "Flory",
            "spine_03",
            w.bright,
            [mark(v, 0) for v in seq(15, 0.24, 0.568)],
            0.009,
            10,
        )
        rim(
            "Flory",
            "spine_03",
            w.bright,
            [mark(0.411, u) for u in seq(14, -0.134, 0.134)],
            0.009,
            9,
        )
        stud("Boss", "spine_03", mark(0.411, 0), 0.013, w.wine)


def priest(stage):
    import monk
    from halberd import cuts

    # Start on the Form II hand-closed source used by Friar; discard all inherited costume.
    bpy.ops.wm.open_mainfile(filepath=str(AT.parent / "Guard" / "Spear.blend"))
    scene = bpy.context.scene
    for o in list(scene.objects):
        if (
            o.type == "MESH"
            and not o.hide_render
            and not (
                o.name in ("M.Body", "Brow", "Iris", "Head | cropped beard")
                or any(
                    s in o.name for s in ("Leather shoe", "Breeches", "Campaign boot")
                )
            )
        ):
            bpy.data.objects.remove(o, do_unlink=True)
    w.dyes("Chora")
    cloth = paint("Athonite / wool", (0.069, 0.028, 0.029), 0, 0.82, 440)
    m = [cloth, w.ivory, w.field, w.brass, w.nut, w.wine, w.tin]
    body = bpy.data.objects["M.Body"]
    for face in body.data.polygons:
        face.material_index = 0
    rig = bpy.data.objects["M.Rig"]
    monk.posture(scene.objects)
    monk.package(
        "01 • Vespers", rig, lambda: (monk.habit(m), kalimavkion(), monk.relics(m))
    )
    monk.stride(scene.objects)
    monk.tilt(rig)
    monk.conceal(body)
    monk.configure(scene, "Monk")
    (stage / "cut.json").write_text(json.dumps(cuts))


def dress(r, stage):
    if r.node == "Regent":
        emperor()
    else:
        priest(stage)

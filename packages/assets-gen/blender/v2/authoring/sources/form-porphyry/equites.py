"""Mounted military themes. Refit to V2 six arm stations, two irons and shared bridle."""

from math import cos, pi, sin

import bpy
import deel as d
import shuo_kit as k
import workshop as w
from mathutils import Vector as V
from regalia import Forge, Y, angles, paint, seq


def pigments(r):
    w.dyes("Klibanos")
    k.palette()
    dye = paint(
        "Porphyra / " + r.emblem,
        tuple((int(r.color[i : i + 2], 16) / 255) ** 2.1 for i in [1, 3, 5]),
        0,
        0.68,
        450,
    )
    d.cream, d.wine, d.sable, d.roan, d.blue = (
        w.ivory,
        w.crimson,
        w.nut,
        w.leather,
        w.field,
    )
    d.jade, d.copper, d.accent = dye, w.brass, dye
    d.pewter = w.tin
    k.team, k.red, k.gilt = w.field, dye, w.brass
    k.hide, k.dark, k.iron = w.leather, w.nut, w.tin
    k.lacquer = w.leather if r.grade < 2 else w.tin
    k.slate = w.nut if r.grade < 3 else w.brass
    k.field, k.sun = w.scales, w.medallion

    def sunk_buckle(c, n, r, label, bone="spine_03"):
        # Belt front at z=1.792 is y=-.178, not the former coat's -.205.
        if label == "Lower | Latch":
            c = V((c.x, -0.178, c.z))
        if label == "Chest | Twin horn":
            c = V((c.x, -0.168, c.z))
        return w.medallion(label, bone, c, n, r)

    d.badge = sunk_buckle
    return [
        w.tin,
        w.tin,
        w.ivory,
        w.wine,
        w.field,
        w.brass,
        w.bright,
        w.nut,
        dye,
        w.leather,
    ]


def helm(r):
    from crests import headpiece

    headpiece(
        r,
        V((0, -0.002, 2.478)),
        ("Armet • Porphyry skull", "Armet • Cheek lames", "Panache • Porphyry tail"),
    )


def tunic(r):
    d.jacket(r)
    # Remove the imported diagonal seam and replace it with central Byzantine clavi.
    for ob in list(bpy.data.objects):
        if ob.name.startswith("Chest | Diagonal lapel"):
            bpy.data.objects.remove(ob, do_unlink=True)
    f = Forge()

    def point(x, t):
        rad = 0.172 + 0.024 * t + 0.033 * sin(pi * t) + 0.017
        return V((x, 0.019 - 0.82 * (rad * rad - x * x) ** 0.5, 1.74 + 0.514 * t))

    for side in [-1, 1]:
        rows = [
            [
                point(side * (0.082 + 0.046 * (1 - v) + u * 0.018), v)
                for u in seq(8, -1, 1)
            ]
            for v in seq(38, 0.21, 0.91)
        ]
        f.panel(rows, d.jade, False, side < 0)
        for i in [0, -1]:
            f.pipe([a[i] for a in rows], 0.004, w.bright)
        for row in rows[::5]:
            f.stud(row[4], 0.006, w.brass)
    w.done(f, "Chest | Porphyry clavi", "spine_03", 0.004)
    if r.grade < 2:
        w.medallion("Chest | Sun mirror", "spine_03", V((0, -0.162, 2.195)), -Y, 0.046)
    if r.code == "Dromas":
        f = Forge()
        rows = [
            [
                V(
                    (
                        0.192 * sin(a) * (1 - 0.35 * v),
                        0.025 - 0.204 * cos(a) * (1 - 0.37 * v),
                        2.109
                        + 0.232 * v
                        + 0.049 * sin(a) * cos(a)
                        + 0.009 * sin(6 * a + 5 * v),
                    )
                )
                for a in angles(71)
            ]
            for v in seq(25)
        ]
        f.panel(rows, w.ivory)
        for i in [0, 4, 9, 19, 24]:
            f.pipe(rows[i], 0.006, w.ochre if i in [0, 4] else w.ivory, True)
        w.done(f, "Chest | Porphyry scarf", "spine_03", 0.003)


def equip(r):
    from falchion import curved, spear

    if r.tool == "sabre":
        curved(r.grade >= 2)
    elif r.tool == "gun":
        from mounted_shot import gun

        gun(d.roan, w.brass, w.tin, w.nut, w.wine)
    elif r.tool == "bow":
        from mounted_draw import bow_model

        bow_model(w.leather, w.brass, w.tin, w.nut, d.jade)
    elif r.mount == "camel":
        from falchion import A, P

        spear(False)
        # Carry the forged blade clear of a long muzzle. Do not scale the hand socket.
        for obj in bpy.data.objects:
            if not obj.name.startswith(
                ("Lance • shaft of horn", "Lance • shaft spearhead")
            ):
                continue
            for v in obj.data.vertices:
                if (v.co - P).dot(A) > 1.1:
                    v.co += A * 0.324
            obj.data.update()
    else:
        from klibanos import kontarion

        kontarion()


def fit(r):
    import fitting
    import shuo
    from works import collect

    body, rig = shuo.pose()
    mats = pigments(r)
    body.data.shape_keys.key_blocks["veteran"].value = [
        0.14,
        0.27,
        0.42,
        0.39,
        0.16,
        0.55,
    ][["Brontes", "Toxotes", "Aetos", "Tagma", "Vigla", "Dromas"].index(r.code)]
    initial = set(bpy.data.objects)
    helm(r)
    tunic(r)
    feet = [k.limb(rig, s, side) for s, side in [(1, "_l"), (-1, "_r")]]
    if r.tool == "bow":
        # Behind a 40-degree draw elbow the upper sleeve faces the camera directly.
        # Close the narrow terminal stitches that are normally hidden by the bracer.
        import bmesh

        for obj in bpy.data.objects:
            if obj.name.startswith("Arm • Brocade"):
                mesh = bmesh.new()
                mesh.from_mesh(obj.data)
                rings = [edge for edge in mesh.edges if edge.is_boundary]
                caps = bmesh.ops.holes_fill(mesh, edges=rings, sides=0)["faces"]
                assert len(caps) == 2
                bmesh.ops.triangulate(mesh, faces=caps)
                mesh.to_mesh(obj.data)
                mesh.free()
                obj.data.update()
    if r.grade < 2:
        for obj in list(bpy.data.objects):
            if obj.name.startswith("Upper arm | Wing"):
                obj.hide_set(True)
                obj.hide_render = True
    # Raise the inside of the riding skirt at the loaded thigh, not the boot.
    # Retain the waist seam and nominal hem length.
    for ob in bpy.data.objects:
        if not ob.name.startswith(("Skirts • Split deel", "Skirts • Split plates")):
            continue
        for vertex in ob.data.vertices:
            q = vertex.co
            load = max(0, 1 - ((q.z - 1.566) / 0.176) ** 2) * min(
                1, max(0, (-q.y + 0.12) / 0.214)
            )
            q.y -= 0.019 * load
            q.x *= 1 + 0.035 * load
            q.z += 0.018 * load
            if r.tool == "bow":
                # The rider's trunk rotates nearly a radian while the thighs stay seated.
                # Let the split skirt float clear of the stationary pommel binding.
                lift = max(0, 1 - ((q.z - 1.655) / 0.112) ** 2)
                q.z += 0.032 * lift
                q.x *= 1 + 0.055 * lift
        ob.data.update()
    equip(r)
    if r.mount != "camel":
        import regiments

        regiments.accents(r)
    clothing = set(bpy.data.objects) - initial
    fitting.attach(list(clothing), rig)
    collect("01 · " + r.title, clothing)
    before = set(bpy.data.objects)
    if r.mount == "camel":
        import dromas

        dromas.dune()
        dromas.saddle(feet)
    else:
        regiments.horse(r, feet, mats)
    collect("02 · " + r.emblem, set(bpy.data.objects) - before)

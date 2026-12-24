"""The Grand Master • winged helm, shield of the order, ceremonial cloth.

In Blender run with -- <Knight.blend> <output dir>. Keep the V2 grip,
gauntlets, lance centreline, leg harness and seat; replace the outer kit.
"""

import sys
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
from regalia import Forge, X, Y, Z, angles, cloth, disk, dyes, insignia, lathe, seq
from sentinel_mail import mail, paint
from templar_harness import chamfron, crinet, standard


def colours():
    _steel, old, _dark, gold = dyes()
    blue, _, _, _ = cloth()
    silver = paint("Moonsteel", (0.49, 0.501, 0.544), 0.83, 0.29, 324, 0.22)
    white = paint("White enamel", (0.856, 0.779, 0.615), 0.125, 0.356, 360, 0.11)
    pearl = paint("Chasuble", (0.824, 0.761, 0.625), 0, 0.62, 482, 0.17)
    shadow = paint("Eye slit", (0.003, 0.004, 0.008), 0.23, 0.47)
    return silver, gold, old, white, blue, pearl, shadow


def greathelm(palette):
    silver, gold, old, white, _blue, _pearl, shadow = palette
    f = Forge()

    # Projecting nasal with a dark continuous line of sight under the brow.
    def skull(a, z, w, d):
        return V((w * sin(a), -0.026 - d * cos(a) - 0.031 * max(0, cos(a)) ** 17, z))

    def ring(h, w, d):
        return [skull(a, h, w, d) for a in angles(96)]

    f.panel(
        [
            ring(*q)
            for q in [
                (2.145, 0.097, 0.102),
                (2.235, 0.122, 0.114),
                (2.302, 0.126, 0.13),
                (2.456, 0.124, 0.14),
                (2.52, 0.041, 0.058),
            ]
        ],
        shadow,
    )
    f.panel(
        [
            ring(*q)
            for q in [
                (2.388, 0.14, 0.168),
                (2.412, 0.139, 0.164),
                (2.48, 0.137, 0.151),
                (2.506, 0.126, 0.136),
                (2.54, 0.086, 0.091),
                (2.562, 0.003, 0.005),
            ]
        ],
        silver,
    )
    for z, w, d, r in [
        (2.396, 0.141, 0.169, 0.008),
        (2.485, 0.138, 0.149, 0.004),
        (2.437, 0.139, 0.159, 0.002),
    ]:
        f.pipe(ring(z, w, d), r, gold, True)

    def mask(t, a):
        p = skull(a, 2.203 + 0.149 * t, 0.117 + 0.021 * t, 0.131 + 0.043 * t)
        p.z += 0.033 * (1 - t) * sin(a) ** 2 + 0.013 * t * sin(a) ** 2
        return p

    rows = [[mask(t, a) for a in angles(112)] for t in seq(25)]
    f.panel(rows, white)
    for row in [rows[0], rows[-1]]:
        f.pipe(row, 0.0066, old, True)
    for s in [-1, 1]:
        # Gilded swept temples bridge the visor and the skull cap.
        temple = [skull(s * a, 2.344, 0.141, 0.172) for a in seq(18, 0.926, pi)]
        f.panel([temple, [p + Z * 0.062 for p in temple]], silver, False, s < 0)
        f.pipe([p + Z * 0.012 for p in temple], 0.004, gold)
        for a in seq(10, 0.151, 1.241):
            f.stud(skull(s * a, 2.422, 0.14, 0.164), 0.004, old)
        for a in [0.29, 0.485, 0.68, 0.87]:
            for t in [0.38, 0.55, 0.72]:
                p = mask(t, s * a)
                n = X * sin(s * a) - Y * cos(a)
                lathe(
                    f, p, n, [(-0.003, 0.007), (0.003, 0.007), (0.004, 0.005), (0.004, 0.0001)], shadow, 12
                )
                lathe(f, p, n, [(0.001, 0.009), (0.004, 0.008), (0.004, 0.006)], old, 12)
    f.finish("Armet • Cathedral shell", 0.0035)
    # Chased vertical fin, pointed crossguard and collar of the order.
    f = Forge()
    profile = [
        (2.191, -0.188, 0.003),
        (2.31, -0.232, 0.014),
        (2.354, -0.24, 0.022),
        (2.392, -0.235, 0.02),
        (2.48, -0.221, 0.018),
        (2.541, -0.159, 0.014),
        (2.563, -0.036, 0.003),
    ]
    f.panel([[V((w * sin(a), y - 0.011 * cos(a), z)) for a in angles(18)] for z, y, w in profile], gold)
    for s in [-1, 1]:
        pts = [skull(s * a, 2.359, 0.14, 0.175) for a in seq(31, 0, 1.161)]
        f.panel(
            [[p + Z * (v * 0.024 * (1 - i / 32) ** 0.83) for i, p in enumerate(pts)] for v in [-0.6, 0.45]],
            gold,
            False,
            s < 0,
        )
        disk(f, V((s * 0.145, -0.029, 2.379)), s * X, 0.048)
    f.finish("Armet • Orison", 0.003)
    f = Forge()
    for i in range(3):
        z = 2.121 + 0.024 * i
        rows = [
            ring(z + t * 0.029, 0.19 - 0.021 * i - 0.031 * t, 0.169 - 0.017 * i - 0.025 * t) for t in seq(6)
        ]
        f.panel(rows, silver)
        f.pipe(rows[0], 0.006, gold, True)
    f.panel(
        [
            ring(*v)
            for v in [
                (2.129, 0.116, 0.128),
                (2.207, 0.101, 0.106),
                (2.264, 0.091, 0.092),
                (2.311, 0.09, 0.1),
            ]
        ],
        shadow,
    )
    links = mail(
        "Armet • Matins links",
        [
            [skull(a, 2.184 + 0.0075 * j, 0.111 - 0.0014 * j, 0.115 - 0.0015 * j) for a in angles(61)]
            for j in range(13)
        ],
    )
    # Combine links with their dark backing. Keep all rings on the master,
    # project onto the liner on lower levels.
    lining = f.finish("Armet • Matins", 0.004)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (lining, links):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = lining
    bpy.ops.object.modifier_apply(modifier=lining.modifiers[0].name)
    bpy.ops.object.join()
    wings(palette)


def wings(palette):
    _silver, gold, old, white, blue, _, _ = palette
    f = Forge()
    for s in [-1, 1]:
        c = V((s * 0.139, 0.002, 2.39))
        for j in range(6):
            # Fluted hollow feathers with separate rolled gold rails. The
            # feathers fan laterally and sweep back clear of the pennon.
            dx = 0.144 + 0.023 * j
            dy = 0.186 + 0.033 * j
            dz = 0.312 - 0.041 * j

            def feather(t, a, s=s, j=j, c=c, dx=dx, dy=dy, dz=dz):
                root = c + V((0.014 * s, -0.011 * j, -0.027))
                end = c + V((dx * s, dy, dz))
                q = root.lerp(end, t)
                q.z -= 0.074 * sin(t * pi)
                q.x += s * 0.029 * sin(t * pi)
                v = V(
                    (s * dx + 0.029 * s * pi * cos(t * pi), dy, dz - 0.074 * pi * cos(t * pi))
                ).normalized()
                w = V((0.56 * s, -0.74, 0.11))
                w = (w - v * w.dot(v)).normalized()
                h = v.cross(w)
                r = (0.024 + 0.026 * sin(t * pi) ** 0.45) * (1 - 0.972 * t**2.65)
                return q + r * (h * sin(a) + 0.266 * w * cos(a) * (1 + 0.73 * exp(-abs(sin(a)) * 9)))

            rows = [[feather(t, a) for a in angles(20)] for t in seq(30)]
            f.panel(rows, old if j == 0 else white)
            for a in [pi / 2, -pi / 2, 0]:
                f.pipe([feather(t, a) for t in seq(40, 0.06, 0.98)], 0.0031 if a else 0.0017, gold)
        axis = V((s, -0.60, 0.0)).normalized()
        disk(f, c + axis * 0.034, axis, 0.064)
        lathe(
            f,
            c + axis * 0.034,
            axis,
            [(0.01, 0.046), (0.02, 0.039), (0.027, 0.014), (0.026, 0.001)],
            blue,
            30,
        )
        f.stud(c + axis * 0.063, 0.016, gold)
    f.finish("Armet • Seraph")


def cuirass(palette):
    silver, gold, old, white, blue, _, _ = palette
    f = Forge()

    def bust(a, t, d=0):
        c = cos(a)
        w = 0.171 + 0.052 * sin(pi * t * 0.76) - 0.04 * t**7
        depth = 0.118 + 0.056 * sin(t * pi * 0.89) + 0.022 * t
        ridge = 0.013 * max(0, c) ** 12 + 0.004 * (0.45 + 0.55 * cos(a * 14)) * sin(pi * t)
        return V(
            ((w + d) * sin(a), 0.026 - (depth + d) * c - ridge, 1.773 + 0.403 * t + 0.019 * t**7 * (1 - c))
        )

    rows = [[bust(a, t) for a in angles(112)] for t in seq(34)]
    f.panel(rows, white)
    for i in range(3):
        t = 0.041 * i
        plates = [
            [bust(a, u, 0.016 - 0.014 * (u - t) / 0.08) for a in angles(92)] for u in seq(5, t, t + 0.08)
        ]
        f.panel(plates, silver)
        f.pipe(plates[0], 0.0035, gold, True)
    for s in [-1, 1]:
        f.pipe([bust(s * (1.16 - 0.665 * t * t), t, 0.008) for t in seq(51, 0.14, 1)], 0.005, old)
        f.pipe([bust(s * (1.067 - 0.665 * t * t), t, 0.008) for t in seq(51, 0.14, 1)], 0.002, gold)
        for t in seq(7, 0.18, 0.929):
            f.stud(bust(s * (1.067 - 0.665 * t * t), t, 0.008), 0.004, gold)
    f.finish("Chest | Sanctum", 0.006)
    f = Forge()
    insignia(f, lambda x, z: bust(x * 5.4, 0.559 + z * 2.44, 0.009), 0.139, blue, gold)
    f.finish("Chest | Cerulean", 0.003)
    f = Forge()
    for s in [-1, 1]:
        pos = V((s * 0.188, -0.132, 2.119))
        n = V((s * 0.32, -1, 0.23)).normalized()
        disk(f, pos, n, 0.046)
        f.stud(pos + n * 0.012, 0.019, blue)
    for i in range(2):
        f.pipe(
            [
                V((0.18 * u, -0.169 + 0.024 * u * u, 2.119 - (0.082 - 0.027 * i) * (1 - u * u)))
                for u in seq(41, -1, 1)
            ],
            0.0045,
            gold,
        )
    f.finish("Chest | Reliquary")


def cloak(palette):
    _silver, gold, _old, _white, blue, pearl, _shadow = palette
    f = Forge()

    def fall(u, t):
        a = abs(u)
        w = 0.239 + 0.233 * t + 0.101 * sin(pi * t)
        x = u * w + 0.032 * t * sin(10 * t) + 0.023 * t * sin(6 * u + 2 * t)
        y = (
            0.074
            + 0.89 * t**1.18
            + 0.139 * (1 - u * u)
            + 0.144 * t**4 * a
            + 0.044 * sin(pi * t) * cos(13 * u)
        )
        z = 2.197 - 0.395 * sin(t * pi * 0.70) - 0.137 * t + 0.053 * t * sin(7 * t + 4 * u)
        z -= 0.227 * a * a * (0.39 + 0.61 * sin(t * pi * 0.678)) + 0.065 * t**3 * cos(8 * u)
        z += 0.037 * sin(pi * t * 0.847) * sin(17 * u + 2 * t)
        return V((x, y, z))

    rows = [[fall(u, t) for u in seq(120, -1, 1)] for t in seq(80)]
    f.panel(rows, pearl, False)
    for s in [-1, 1]:
        f.pipe([fall(s, t) for t in seq(69)], 0.008, gold)
        f.pipe([fall(s * 0.948, t) + Z * 0.004 for t in seq(69)], 0.006, blue)
    for v in [1, 0.967]:
        f.pipe([fall(u, v) + Z * 0.003 for u in seq(94, -1, 1)], 0.009 if v == 1 else 0.004, gold)
    f.finish("Chest | Vesper", 0.007)
    f = Forge()
    insignia(f, lambda x, z: fall(x * 1.93, 0.63 + z) + Z * 0.016, 0.218, blue, gold)
    f.finish("Chest | Vesper cross", 0.005)


def build(master, out):
    import time

    start = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene = bpy.context.scene
    scene.name = "Crown • Grand Master"
    for o in list(scene.objects):
        if o.name.startswith(("Panache", "Armet", "Chest |", "Lance", "Breast collar")):
            bpy.data.objects.remove(o, do_unlink=True)
    before = set(scene.objects)
    palette = colours()
    for forge in (greathelm, cuirass, cloak, chamfron, crinet, standard):
        forge(palette)
    from templar_fit import fit

    fit(scene)
    order = bpy.data.collections.new("04 • Ordre du Temple")
    scene.collection.children.link(order)
    for ob in list(scene.objects):
        if ob in before:
            continue
        for group in list(ob.users_collection):
            group.objects.unlink(ob)
        order.objects.link(ob)
    scene.camera.data.ortho_scale = 4.238
    scene.camera.location = (4.5, -3.1, 2.483)
    scene.camera.rotation_euler = (
        (V((0, -0.069, 1.883)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 20
    scene.render.film_transparent = True
    graph = bpy.context.evaluated_depsgraph_get()
    source = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    count = sum(len(o.evaluated_get(graph).data.loop_triangles) for o in source)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Templar.blend"), compress=True)
    print("MASTER", len(source), count, time.perf_counter() - start, flush=True)


if __name__ == "__main__":
    build(*(Path(v).resolve() for v in sys.argv[sys.argv.index("--") + 1 :]))

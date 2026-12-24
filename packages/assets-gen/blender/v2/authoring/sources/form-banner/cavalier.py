"""Cavalier / Porte-enseigne. Build with Blender -P cavalier.py -- Oath/Knight.blend Banner."""

import sys
import time
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
from cavalier_guidon import seal, weapon
from cavalier_motion import RISE
from regalia import Forge, X, Z, angles, cloth, disk, dyes, lathe, seq
from sentinel_mail import mail, paint


def colours():
    _, bronze, dark, gold = dyes()
    team, _, silk, hide = cloth()
    return (
        paint("Midnight steel", (0.142, 0.195, 0.29), 0.78, 0.315, 400),
        paint("Satin plate", (0.45, 0.462, 0.49), 0.74, 0.363, 330),
        paint("Chalk twill", (0.92, 0.822, 0.63), 0, 0.58, 410),
        paint("Charcoal", (0.005, 0.006, 0.011), 0.22, 0.43),
        team,
        bronze,
        gold,
        dark,
        silk,
        hide,
    )


def helm(palette):
    iron, steel, white, black, team, bronze, gold, dark, _, _ = palette
    f = Forge()

    def skull(z, r, d, tail, a):
        front = max(0, cos(a))
        back = max(0, -cos(a))
        return V(
            (
                r * sin(a),
                -0.016 - d * cos(a) + tail * back**5 - 0.016 * front**14,
                z - 0.34 * tail * back**4 + 0.011 * sin(a) ** 2,
            )
        )

    def ring(*row):
        return [skull(*row, a) for a in angles(104)]

    f.panel(
        [
            ring(*row)
            for row in [
                (2.315, 0.082, 0.086, 0),
                (2.367, 0.098, 0.102, 0),
                (2.464, 0.111, 0.119, 0),
                (2.531, 0.077, 0.075, 0),
            ]
        ],
        black,
    )
    rows = [
        ring(*q)
        for q in [
            (2.469, 0.122, 0.15, 0.136),
            (2.486, 0.123, 0.144, 0.086),
            (2.536, 0.109, 0.122, 0.056),
            (2.579, 0.070, 0.086, 0.049),
            (2.603, 0.013, 0.021, 0.027),
            (2.606, 0.001, 0.002, 0.02),
        ]
    ]
    f.panel(rows, iron)
    for i in [0, 1]:
        f.pipe(rows[i], 0.006 if i == 0 else 0.003, gold, True)
    brim = [
        [skull(z, r, d, tail, a) for a in seq(84, 0.956, tau - 0.956)]
        for z, r, d, tail in [
            (2.352, 0.117, 0.144, 0.149),
            (2.417, 0.122, 0.144, 0.128),
            (2.473, 0.121, 0.146, 0.12),
        ]
    ]
    f.panel(brim, iron, False)
    f.pipe(brim[0], 0.005, bronze)

    def cheek(t, a):
        c = cos(a)
        return V(
            (
                (0.099 + 0.023 * t) * sin(a),
                -0.023 - (0.119 + 0.028 * t) * c - 0.06 * sin(1.88 * t) * c**10,
                2.321 + 0.122 * t + 0.046 * sin(a) ** 2 * (1 - 0.64 * t),
            )
        )

    visor = [[cheek(t, a) for a in seq(96, -1.528, 1.528)] for t in seq(38)]
    f.panel(visor, steel, False)
    for r in [visor[-1], visor[0]]:
        f.pipe(r, 0.005, bronze)
    f.pipe([cheek(t, 0) for t in seq(38)], 0.0046, gold)
    f.finish("Armet • Kestrel", 0.004)
    f = Forge()
    for s in [-1, 1]:
        c = V((s * 0.119, -0.032, 2.449))
        disk(f, c, s * X, 0.029)
        f.stud(c + s * 0.011 * X, 0.012, bronze)
        for a in seq(4, 0.24, 0.89):
            f.pipe(
                [
                    cheek(t, s * (a - 0.067 * t)) + V((s * sin(a), -cos(a), 0)) * 0.0025
                    for t in seq(10, 0.314, 0.712)
                ],
                0.0041,
                black,
            )
        f.pipe(
            [skull(2.479, 0.123, 0.147, 0.106, a * s) for a in seq(27, 0.19, 1.26)],
            0.004,
            gold,
        )
    lathe(
        f,
        V((0, 0.013, 2.585)),
        Z,
        [(0, 0.047), (0.021, 0.033), (0.039, 0.031), (0.051, 0.038), (0.062, 0.027)],
        bronze,
    )
    f.finish("Armet • Visor pins")
    f = Forge()
    for i in range(3):
        z = 2.204 + i * 0.029
        row = [
            ring(
                z + 0.043 * t,
                0.197 - 0.028 * i - 0.038 * t,
                0.182 - 0.023 * i - 0.031 * t,
                0,
            )
            for t in seq(9)
        ]
        f.panel(row, steel)
        f.pipe(row[0], 0.0047, gold, True)
    liner = [
        ring(2.241 + 0.143 * t, 0.117 - 0.027 * t, 0.124 - 0.029 * t, 0)
        for t in seq(20)
    ]
    f.panel(liner, dark)
    f.finish("Armet • Gorget", 0.003)
    mail("Armet • Close links", [row[::2] for row in liner[4:19]])
    f = Forge()
    for j in range(13):
        s = (j - 6) / 6

        def plume(t, a, s=s, j=j):
            width = sin(pi * (0.009 + 0.981 * t)) ** 0.61
            p = V(
                (
                    s * (0.022 + 0.091 * t) + 0.021 * t * sin(7 * t + j),
                    0.013 + (0.512 - 0.163 * s * s) * t**1.24,
                    2.621
                    + (0.148 - 0.075 * abs(s)) * sin(1.11 * t * pi)
                    + 0.038 * t * cos(4 * j),
                )
            )
            return p + width * (0.032 * X * cos(a) + Z * 0.052 * sin(a)) * (
                1 + 0.054 * cos(83 * t)
            )

        f.panel(
            [[plume(t, a) for a in angles(18)] for t in seq(67)],
            white if j % 4 else team,
            True,
            True,
        )
        f.pipe([plume(t, 0) for t in seq(48)], 0.0018, bronze)
    f.finish("Panache • Tern")


def torso(palette):
    iron, steel, _white, _black, _team, bronze, gold, _dark, _, _ = palette

    def bust(t, a, d=0):
        c = cos(a)
        w = 0.164 + 0.057 * sin(pi * t * 0.84) - 0.031 * t**7
        rib = (0.0038 * cos(18 * a) + 0.024 * max(0, c) ** 15) * sin(t * pi)
        return V(
            (
                (w + rib + d) * sin(a),
                0.023 - (0.128 + 0.053 * sin(t * pi * 0.845) + rib + d) * c,
                1.753 + 0.493 * t + 0.022 * t**6 * (1 - c),
            )
        )

    f = Forge()
    f.panel([[bust(t, a) for a in angles(120)] for t in seq(64)], iron)
    for j in range(3):
        rows = [
            [bust(0.065 * j + t * 0.089, a, 0.019 - 0.016 * t) for a in angles(84)]
            for t in seq(9)
        ]
        f.panel(rows, steel)
        f.pipe(rows[0], 0.004, gold, True)
    for s in [-1, 1]:
        for i in [0, 1]:
            f.pipe(
                [
                    bust(t, s * (0.53 + 0.477 * sin(pi * t) + 0.11 * i), 0.004)
                    for t in seq(48, 0.21, 0.981)
                ],
                0.005 if i == 0 else 0.002,
                bronze,
            )
        for t in seq(9, 0.215, 0.955):
            f.stud(bust(t, s * (0.63 + 0.48 * sin(pi * t)), 0.007), 0.0045, gold)
    f.finish("Chest | Fluted", 0.005)
    for s in [-1, 1]:
        seal(
            lambda x, z, d, s=s: bust(
                0.585 + z * 1.986, x * 5 + (pi if s < 0 else 0), 0.007 + d
            ),
            0.128,
            1,
            palette,
            "Chest | Solar device",
        )


def build(master, out):
    start = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene = bpy.context.scene
    scene.name = "Porte-enseigne • Sun Cross"
    for o in list(scene.objects):
        if o.name.startswith(
            ("Armet", "Panache", "Chest", "Lance", "Barding", "Breast collar", "Bridle")
        ):
            bpy.data.objects.remove(o, do_unlink=True)
    rig = bpy.data.objects["M.Rig"]
    spine = rig.pose.bones["spine_03"]
    spine.matrix = Matrix.Translation((0, 0, RISE)) @ spine.matrix
    bpy.context.view_layer.update()
    before = set(scene.objects)
    palette = colours()
    for o in before:
        if o.name.startswith(
            ("Cuisse", "Upper arm", "Greave", "Arm •", "Forearm", "Poleyn", "Sabatons")
        ):
            for slot in o.material_slots:
                if slot.material and slot.material.name.endswith("Watered plate"):
                    slot.material = palette[
                        int(o.name.startswith(("Upper arm", "Sabatons", "Poleyn")))
                    ]
    from cavalier_horse import bard

    for name, make in [
        ("04 • Sun steel", torso),
        ("05 • Kestrel", helm),
        ("06 • Grey charger", bard),
        ("07 • The guidon", weapon),
    ]:
        group = bpy.data.collections.new(name)
        scene.collection.children.link(group)
        make(palette)
        for o in set(scene.objects) - before:
            for coll in list(o.users_collection):
                coll.objects.unlink(o)
            group.objects.link(o)
        before = set(scene.objects)
    scene.camera.data.ortho_scale = 4.58
    scene.camera.location = (4.85, -2.92, 2.703)
    scene.camera.rotation_euler = (
        (V((0, -0.079, 2.077)) - scene.camera.location)
        .to_track_quat("-Z", "Y")
        .to_euler()
    )
    scene.render.resolution_x = 1680
    scene.render.resolution_y = 2020
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 20
    scene.render.film_transparent = True
    graph = bpy.context.evaluated_depsgraph_get()
    source = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    count = sum(len(o.evaluated_get(graph).data.loop_triangles) for o in source)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Cavalier.blend"), compress=True)
    print("MASTER", len(source), count, time.perf_counter() - start, flush=True)


if __name__ == "__main__":
    build(*(Path(v).resolve() for v in sys.argv[sys.argv.index("--") + 1 :]))

"""Court / Nocturne. Build from the Crown seat fitted to the V2 male.
Use hussar_seat.py to produce the V2 block first.
Blender -b -t 3 --factory-startup --python-exit-code 1 -P hussar.py -- <stage>
Then hussar_stage.py atlas and bake, using the Oath issue.ps1 Python pins.
"""

import os
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + key)) for key in ("crown", "oath", "guard", "study")
]
import hussar_hand
import hussar_reins
from hussar_stage import extract_one
from hussar_wing import flight, honours, pinion
from regalia import Forge, Y, angles, cloth, disk, dyes, paint, seq

OUT = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Court"


def busby():
    """Close cap over the forehead. Offset white hackles on the rein side."""
    blue, ivory, braid, _ = cloth()
    _, _gold, _, bright = dyes()
    fur = paint("Sable", (0.042, 0.025, 0.022), 0.02, 0.82, 640, 0.56)
    f = Forge()

    def crown(a, t, d=0):
        h = t * 0.151
        wool = 0.0022 * sin(59 * a + 3 * t) + 0.0019 * sin(87 * a - 2 * t) + 0.0011 * cos(26 * a + 18 * t)
        r = 0.092 + 0.014 * t + wool + d + 0.006 * sin(pi * t)
        return V(
            (
                r * sin(a),
                -0.063 - (r + 0.023) * cos(a) + 0.022 * t,
                2.482 + 0.013 * cos(a) + h - 0.017 * t * sin(a) + wool,
            )
        )

    rows = [[crown(a, t) for a in angles(192)] for t in seq(32)]
    f.panel(rows, fur)
    apex = V((0, -0.041, 2.661))
    f.panel([[pt.lerp(apex, t) for pt in rows[-1]] for t in seq(9, 0, 0.999)], blue)
    for t in (0.025, 0.97):
        f.pipe([crown(a, t, 0.003) for a in angles(99)], 0.0038, braid, True)
    f.finish("Armet • Busby", 0.003)
    f = Forge()
    for j in range(2):
        f.pipe(
            [crown(a, 0.114 + 0.079 * j + 0.52 * (a + 1.6) / 2.48, 0.005) for a in seq(49, -1.60, 0.88)],
            0.0045,
            bright,
        )
    pin = crown(0.88, 0.616, 0.01)
    normal = V((0.751, -0.66, 0))
    disk(f, pin, normal, 0.029)
    f.stud(pin + 0.011 * normal, 0.016, blue)
    for j in range(3):
        pinion(f, pin, V((0.038 + 0.036 * j, 0.207 + 0.021 * j, 0.223 - 0.052 * j)), 0.027, ivory, braid)
    f.finish("Armet • Aigrette")
    f = Forge()
    # Looped cheek whiskers, backed into the cheeks at both roots.
    hair = paint("Sable moustache", (0.045, 0.013, 0.006), 0, 0.87, 440)
    for s in (-1, 1):

        def point(t, a, s=s):
            r = 0.010 * (1 - t**1.33) + 0.0009
            return V(
                (
                    s * (0.0003 + t * 0.054),
                    -0.173 + 0.029 * t**1.65 - r * cos(a),
                    2.398 - 0.013 * t + 0.019 * t**6 + r * sin(a),
                )
            )

        f.panel([[point(t, a) for a in angles(18)] for t in seq(45)], hair, True, s > 0)
        for j in range(7):
            f.pipe([point(t, j * 0.37 - 0.87) for t in seq(23)], 0.00075, hair)
    f.finish("Armet • Whisker")


def dolman():
    steel, gold, dark, bright = dyes()
    blue, _, braid, _ = cloth()
    f = Forge()

    def coat(a, z, d=0):
        t = max(0, min(1, (z - 1.75) / 0.573))
        width = 0.171 + 0.064 * sin(pi * t * 0.843) ** 2 - 0.104 * t**14
        deep = 0.127 + 0.054 * sin(t * pi * 0.88) ** 2 - 0.046 * t**9
        ripple = 0.004 * sin(13 * a + 3 * t) * sin(5 * pi * t) * (1 - t)
        return V(((width + d + ripple) * sin(a), -0.014 - 0.018 * t * t - (deep + d + ripple) * cos(a), z))

    rows = [[coat(a, z) for a in angles(116)] for z in seq(45, 1.747, 2.323)]
    f.panel(rows, blue)
    f.panel([[pt.lerp(V((0, -0.041, 2.32)), t) for pt in rows[-1]] for t in seq(7, 0, 0.999)], blue)
    f.finish("Chest | Dolman", 0.004)
    # Custom belt overlaps both the seat attached at the hip and the
    # independently pitched upper torso during a lunge.
    f = Forge()
    rows = [[coat(a, z, 0.017) for a in angles(96)] for z in seq(7, 1.752, 1.813)]
    f.panel(rows, dark)
    for row in (rows[0], rows[-1]):
        f.pipe(row, 0.0035, braid, True)
    for s in [-1, 1]:
        for a in (0.4, 0.8, 1.15, 1.54, 1.98, 2.43, 2.88):
            f.stud(coat(s * a, 1.783, 0.019), 0.006, gold)
    disk(f, coat(0, 1.785, 0.021), -Y, 0.039)
    f.finish("Lower • Waist guard", 0.007)
    # Close the neck with a stand collar. Underlap the coat and chin as
    # they pivot independently without extending over the jaw.
    f = Forge()

    def collar(a, t):
        r = 0.132 - 0.054 * t
        return V((r * sin(a), -0.034 - (r + 0.017) * cos(a), 2.241 + 0.089 * t - 0.009 * cos(a)))

    rows = [[collar(a, t) for a in angles(82)] for t in seq(14)]
    f.panel(rows, blue)
    for j in (9, 13, 14):
        f.pipe(rows[j], 0.003, braid, True)
    f.finish("Chest | Stock", 0.004)
    f = Forge()

    def mirror(u, t, d=0):
        a = u * (1.02 + 0.132 * t - 0.165 * t**5)
        z = 1.928 + 0.314 * t + 0.041 * abs(u) * (1 - t) + t**6 * (0.028 * abs(u) - 0.022 * cos(3 * u))
        return coat(a, z, 0.014 + d + 0.011 * (1 - abs(u)) ** 7)

    rows = [[mirror(u, t) for u in seq(92, -1, 1)] for t in seq(54)]
    f.panel(rows, steel, False)
    for row in (rows[0], rows[-1], [r[0] for r in rows], [r[-1] for r in rows]):
        f.pipe(row, 0.006, gold)
    for s in (-1, 1):
        f.pipe([mirror(s * 0.947, t, 0.0025) for t in seq(45)], 0.0022, bright)
    f.finish("Chest | Mirror", 0.006)
    # Passementerie: stitched cords and chased toggles sit on the armour
    # above the waist and the wool below it, with two-column closures.
    f = Forge()
    for j in range(7):

        def cord(t, j=j):
            if j < 2:
                return coat(t * 0.736, 1.835 + j * 0.055 + 0.022 * t * t, 0.011)
            return mirror(t * 0.807, 0.107 + (j - 2) * 0.17 + 0.033 * t * t, 0.012)

        line = [cord(t) for t in seq(61, -1, 1)]
        f.pipe(line, 0.0065, bright, False, 12)
        for s in [-1, 1]:
            u = cord(s)
            n = V((s * 0.66, -0.75, 0))
            disk(f, u, n, 0.013)
            f.stud(u + 0.004 * n, 0.009, gold)
    f.pipe([mirror(0, t, 0.009) for t in seq(49)], 0.005, bright)
    f.finish("Chest | Hussar knots")
    f = Forge()
    for s in [-1, 1]:
        for j in range(2):
            f.pipe(
                [
                    coat(s * (1.313 + j * 0.064 + 0.27 * sin(t * pi)), 1.81 + t * 0.397, 0.004)
                    for t in seq(56)
                ],
                0.0032,
                braid,
            )
    f.finish("Chest | Flank seam")


def retinue(sc):
    blue, _, _, _ = cloth()
    for ob in list(sc.objects):
        if ob.type != "MESH" or ob.hide_render:
            continue
        name = ob.name
        if name.startswith(
            (
                "Panache",
                "Lance •",
                "Lower |",
                "Chest ",
                "Saddle • bivouac",
                "Armet • road",
                "Armet • circlet",
                "Armet • chinstrap",
            )
        ):
            bpy.data.objects.remove(ob, do_unlink=True)
        elif name.startswith(("Arm •", "Forearm")):
            for i, m in enumerate(ob.data.materials):
                if "Buff linen" in m.name:
                    ob.data.materials[i] = blue
    hussar_hand.refit(sc)
    hussar_reins.replace(sc)
    hussar_hand.saber()
    hussar_hand.glove(-1)
    hussar_hand.glove(1)


def build(stage, court=OUT):
    stage.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(court / "HussarSeat.blend"))
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.name = "Aegis • Nocturne"
    sc["pattern"] = "Aegis / Hussar. V2 Crown seat, falcon wing, sabre and pelisse."
    retinue(sc)
    busby()
    dolman()
    flight()
    honours()
    sc.cycles.device = "CPU"
    sc.cycles.samples = 14
    sc.cycles.max_bounces = 4
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 1460
    sc.render.resolution_percentage = 100
    cam = sc.camera
    cam.location = (4, -3.22, 2.352)
    cam.rotation_euler = (V((0, -0.044, 1.64)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = 3.64
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    active = [ob for ob in sc.objects if ob.type == "MESH" and not ob.hide_render]
    print(
        "MASTER",
        len(active),
        sum(len(ob.evaluated_get(graph).data.loop_triangles) for ob in active),
        flush=True,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(court / "Hussar.blend"), compress=True)
    extract_one(court, stage)


if __name__ == "__main__":
    build(*(Path(x).resolve() for x in sys.argv[sys.argv.index("--") + 1 :]))

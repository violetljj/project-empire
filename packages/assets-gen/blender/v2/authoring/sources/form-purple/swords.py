"""District swordsmen and town watch. The +Y local bevel is the leading edge."""

from math import cos, pi, sin

import bpy
import dun
import fitting
import foregrip
import grasp
import levy
import min as watch
import workshop as w
from catalog import atelier
from infantry import fittings, hides
from march_arms import POINTS, forward, frame
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq


def shield():
    palm = V(POINTS[True, 1][3])

    # The hand is above the geometric centre. Radial darkening is geometry in the rolled lip.
    def pt(a, r, d=0):
        return palm + V(
            (
                0.242 * r * cos(a),
                -0.169 + 0.067 * r * r - d,
                -0.088 + 0.367 * r * sin(a),
            )
        )

    f = Forge()
    for offset, mat, inside in [(0, w.field, False), (-0.027, w.leather, True)]:
        f.panel(
            [[pt(a, r, offset) for a in angles(96)] for r in seq(24, 1, 0.005)],
            mat,
            True,
            inside,
        )
    # Four fabric bands flare toward the edge. Gilt laths trace both sides.
    for a in angles(4):
        rows = [
            [
                pt(a + u * (0.123 + 0.092 * (1 - t) ** 2), 0.214 + 0.779 * t, 0.002)
                for u in seq(12, -1, 1)
            ]
            for t in seq(26)
        ]
        f.panel(rows, w.wine, False, True)
        for j in [0, -1]:
            f.pipe([row[j] for row in rows], 0.005, w.bright)
        for r in seq(5, 0.33, 0.91):
            f.stud(pt(a, r, 0.002), 0.011, w.brass)
    for a in angles(24):
        f.stud(pt(a, 0.92, 0.007), 0.008, w.bright)
    w.done(f, "Escutcheon • Beast", "prop_l")
    f = Forge()
    for r, d, rad, m in [
        (1, -0.013, 0.019, w.brass),
        (0.985, 0.003, 0.006, w.bright),
        (0.87, 0.002, 0.008, w.bright),
        (0.813, 0.003, 0.004, w.brass),
    ]:
        f.pipe([pt(a, r, d) for a in angles(112)], rad, m, True, 12)
    w.done(f, "Escutcheon • vermilion rim", "prop_l")
    w.medallion("Escutcheon • knocker", "prop_l", pt(0, 0, 0.015), -Y, 0.107)
    f = Forge()
    for s in [-1, 1]:
        root = palm + Z * (s * 0.109)
        f.pipe(
            [root, root - 0.074 * Y, root - (0.147 if s < 0 else 0.129) * Y],
            0.014,
            w.brass,
            n=16,
        )
        f.stud(root - 0.124 * Y, 0.024, w.nut)
    f.pipe([palm + t * Z for t in seq(22, -0.116, 0.116)], 0.0146, w.nut, n=24)
    f.pipe(
        [
            palm + t * Z + 0.0147 * (X * cos(630 * t) + Y * sin(630 * t))
            for t in seq(380, -0.105, 0.105)
        ],
        0.001,
        w.brass,
    )
    w.done(f, "Escutcheon • grip", "prop_l")


def spathion(heavy):
    _, _, wrist, grip, axis = forward(heavy)
    x, y, z = map(V, frame(axis, grip - wrist).T)
    c = V(grip)

    def pt(a, b, d):
        return c + x * a + y * b + z * d

    g = "Sword • " if heavy else "Lower | prop_r | "
    radius = 0.0138 if heavy else 0.01235
    f = Forge()
    lathe(
        f,
        c,
        z,
        [
            (-0.116, 0.013),
            (-0.092, 0.018),
            (-0.06, radius),
            (0.052, radius),
            (0.077, 0.016),
            (0.089, 0.009),
        ],
        w.nut,
    )
    f.pipe(
        [
            pt(radius * cos(a), radius * sin(a), -0.087 + a * 0.00137)
            for a in seq(424, 0, 108)
        ],
        0.0013,
        w.leather,
    )
    w.done(f, g + ("braided hilt" if heavy else "pear haft"), "prop_r")
    f = Forge()
    lathe(
        f,
        c,
        z,
        [(-0.145, 0.005), (-0.141, 0.024), (-0.125, 0.03), (-0.102, 0.019)],
        w.brass,
    )
    guard = 0.108 if heavy else 0.076
    f.panel(
        [
            [
                pt(0.019 * cos(a), u * guard, 0.086 + 0.016 * u * u + 0.011 * sin(a))
                for a in angles(30)
            ]
            for u in seq(44, -1, 1)
        ],
        w.brass,
        True,
        True,
    )
    for s in [-1, 1]:
        f.stud(pt(0, s * guard, 0.1), 0.016, w.bright)
    w.done(f, g + ("annular pommel" if heavy else "twine"), "prop_r")
    reach = 0.926 if heavy else 0.538
    profile = [
        (0, 0.033),
        (0.07, 0.034),
        (0.21, 0.032),
        (0.74, 0.026),
        (0.86, 0.02),
        (1.0, 0.0004),
    ]
    f = Forge()
    f.panel(
        [
            [
                pt(0.006 * (1 - 0.82 * t) * u, r * v, 0.089 + (reach - 0.089) * t)
                for u, v in [
                    (1, 0),
                    (0.84, 0.65),
                    (0, 1),
                    (-0.84, 0.65),
                    (-1, 0),
                    (-0.84, -0.65),
                    (0, -1),
                    (0.84, -0.65),
                ]
            ]
            for t, r in profile
        ],
        w.tin,
    )
    f.m.append(w.bright)
    f.indices = [int(i % 8 in (0, 3, 4, 7)) for i in range(len(f.indices))]
    blade = w.done(f, g + ("hollow bevel" if heavy else "Hewing hook"), "prop_r")
    for p in blade.data.polygons:
        p.use_smooth = False


def skouton():
    body, rig, palm = fitting.prepare(atelier.parent / "Form2", "M")
    hides(["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"])
    dun.hands(body, rig, palm)
    body.data.shape_keys.key_blocks["veteran"].value = 0.61
    before = set(bpy.data.objects)
    fittings("Skouton")
    w.crown(
        "Skouton",
        (0, -0.049, 1.687),
        ("Spangenhelm • open crown", "Head • nape", "Head • tie"),
    )
    dun.body_armor()
    for side in [1, -1]:
        dun.limb(side)
    shield()
    spathion(True)
    parts = set(bpy.data.objects) - before
    for obj in parts:
        if not obj.name.startswith("Q · "):
            continue
        key, joint = obj.name[4:], obj["joint"]
        end = ".001" if joint.endswith("_r") else ""
        if key.startswith("Ward wing"):
            obj.name = "Upper arm • fan" + end
        elif key == "Ward":
            obj.name = "Chest | lacquer coat"
        elif key.startswith("Shank"):
            obj.name = "Field • ridged shin" + end
        else:
            obj.name = "Lower | " + joint + " | " + key
    fitting.attach(list(parts), rig)
    return "Warden"


def chora():
    body, rig, h, axis = levy.pose(atelier.parent / "Form2")
    hides(["Chestnut | cap"])
    h += axis.cross(V((1, 0.21, 0))).normalized() * 0.00187
    grasp.close("Levy", rig, "r", h, axis)
    foregrip.fit("Levy")
    before = set(bpy.data.objects)
    fittings("Chora")
    watch.hemp, watch.straw = w.ivory, w.ochre
    body.data.shape_keys.key_blocks["veteran"].value = 0.48
    w.crown(
        "Chora", (0, -0.043, 1.695), ("Head • kerchief", "Head • nape", "Head • tie")
    )
    f = Forge()
    rows = [
        [
            V(
                (
                    0.096 * sin(a),
                    -0.071 - 0.116 * cos(a),
                    1.608 + 0.055 * cos(a) + v * 0.097,
                )
            )
            for a in seq(56, 0.82, 2 * pi - 0.82)
        ]
        for v in seq(10)
    ]
    f.panel(rows, w.jet, False)
    for i in range(0, 57, 2):
        f.pipe([row[i] for row in rows], 0.004, w.nut)
    w.done(f, "Head • bound hair", "head")
    watch.jacket()
    # Replace cross-lapels with an embroidered U-shaped woven clavus.
    for o in set(bpy.data.objects) - before:
        if o.name.endswith(("folded lapels", "loose ends")):
            bpy.data.objects.remove(o, do_unlink=True)
    f = Forge()
    for s in [-1, 1]:
        rows = []
        for t in seq(36):
            row = []
            for b in seq(7, -1, 1):
                a = 0.397 + 0.212 * b
                v = V(
                    (
                        s * 0.22 * sin(a),
                        -0.037 - (0.165 + 0.025 * sin(t * pi)) * cos(a),
                        1.09 + 0.414 * t,
                    )
                )
                row.append(v)
            rows.append(row)
        f.panel(rows, w.wine, False, s < 0)
        for j in [0, -1]:
            f.pipe([r[j] for r in rows], 0.003, w.bright)
    w.done(f, "Lower | spine_02 | folded lapels", "spine_02", 0.004)
    for s, side in [(1, "_l"), (-1, "_r")]:
        watch.sleeves(s, side)
        watch.legs(s, side)
    spathion(False)
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    return "Levy"


def dress(name):
    return skouton() if name == "Skouton" else chora()

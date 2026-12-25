"""Survey axe, medical swallowtail, plank targe and pitch barrel for the landing party."""

from math import cos, pi, sin

import bpy
import devices
import finery
import locks
import nap as n
import shuo_kit as q
import watch
from mathutils import Vector as V
from regalia import Forge, Y, seq


def fit(tag, role, stage):
    def palette():
        n.dyes(tag)
        q.lacquer, q.slate, q.red, q.vermilion, q.team, q.gilt, q.iron, q.hide, q.dark, q.hair = (
            n.iron,
            n.ash,
            n.clay,
            n.kelp,
            n.blue,
            n.amber,
            n.bright,
            n.hide,
            n.old,
            n.hair,
        )

    def head(_):
        locks.head(
            tag,
            V((0, -0.071, 1.705)),
            ("Spangenhelm • Border crown", "Head • Crown roots", "Head • Sable whiskers"),
        )

    def apron(_, hem):
        f = Forge()
        width = {"Tar": 1.06, "Adze": 0.887, "Spray": 0.497, "Gull": 0.601}[tag]
        rows = []
        for v in seq(26, 0.144, 0.912):
            row = []
            for a in seq(42, -width, width):
                end = 0.088 * (1 - v) * cos(2 * a)
                p = hem(v - end, a) + V((0.012 * sin(a), -0.025 * cos(a), 0.01 * sin(a * 3)))
                row.append(p)
            rows.append(row)
        f.panel(
            rows,
            n.hide if tag == "Adze" else n.cream if tag == "Gull" else n.old if tag == "Tar" else n.blue,
            False,
        )
        for i in (0, -1):
            f.pipe([r[i] for r in rows], 0.004, n.fiber)
        f.pipe(rows[0], 0.006, n.amber)
        if tag in ("Adze", "Tar"):
            for j in [8, 17, 27, 33]:
                f.pipe([row[j] - Y * 0.007 for row in rows], 0.005, n.old)
            for v in rows[20][4::5]:
                f.stud(v - Y * 0.007, 0.008, n.bright)
        q.done(f, "Lower | pelvis | Apron tie", "pelvis", 0.005)

    basic = watch.dress

    def dress(_, rig):
        basic(role, rig)
        for o in bpy.context.scene.objects:
            if o.name.startswith("Chest | East"):
                o.data.materials[0] = n.coat
            elif o.name.startswith("Arm • Silk sleeve"):
                o.data.materials[0] = n.blue
            elif o.name.startswith("Head | Envoy"):
                o.data.materials[0] = n.old
            elif o.name.startswith("Upper arm"):
                o.data.materials[0] = n.hide if tag != "Gull" else n.cream
            elif o.name.startswith("Field • winged"):
                for v in o.data.vertices:
                    v.co.y += 0.009
            elif o.name.startswith("Lower | pelvis | Frontier") and tag in ("Tar", "Adze"):
                for v in o.data.vertices:
                    v.co.z += 0.105 * max(0, min(1, (1.038 - v.co.z) / 0.42))
        n.cape(tag, "Head | Envoy fur", "spine_03", 1.557, 0.319 if tag != "Spray" else 0.275, 0.214)

    base = devices.tools

    def tools(_, ivory, jade):
        before = set(bpy.data.objects)
        base(role, n.cream, n.old)
        added = set(bpy.data.objects) - before
        if tag == "Gull":
            from march_arms import POINTS

            _, _, _, g, d = POINTS[True, -1]
            z = -V(d).normalized()
            side = z.cross(-Y).normalized()
            front = side.cross(z)

            def flag(u, v, s):
                end = 0.135 * max(0, 1 - abs(u - 0.5) * 2) * (1 - v) ** 2
                return (
                    V(g)
                    + z * (0.579 + v * 0.602 + end)
                    + side * (-0.031 - 0.384 * u)
                    + front * (0.026 * sin(8 * u + v * 3) + s)
                )

            for o in added:
                if "swallowtail" in o.name:
                    bpy.data.objects.remove(o, do_unlink=True)
            f = Forge()
            rows = [[flag(u, t, 0) for u in seq(53)] for t in seq(39)]
            f.panel(rows, n.blue, False)
            for i in [0, -1]:
                f.pipe(rows[i], 0.007, n.snow)
                f.pipe([r[i] for r in rows], 0.006, n.amber)
            for s in (-1, 1):
                for a in (-1, 1):
                    f.panel(
                        [
                            [
                                flag(0.5 + u, 0.53 + a * 0.61 * u + v, s * (0.009 + 0.0012 * a))
                                for u in seq(37, -0.326, 0.326)
                            ]
                            for v in seq(7, -0.056, 0.056)
                        ],
                        n.cream,
                        False,
                        s > 0,
                    )
            for u in [0.07, 0.86]:
                f.pipe([flag(u, 0.98, 0), flag(u, 1.027, 0)], 0.013, n.old)
            q.done(f, "Sword • swallowtail Medicine", "prop_r", 0.004)
        elif tag == "Tar":
            from petard_relic import CENTRE

            f = Forge()
            for j in range(6):
                for s in (-1, 1):
                    pts = []
                    for t in seq(20, -1, 1):
                        a = j * pi / 3 + s * t * 0.504
                        r = 0.228 - 0.021 * t * t
                        pts.append(CENTRE + V((r * sin(a), -r * cos(a), 0.182 * t)))
                    f.pipe(pts, 0.008, n.fiber)
            q.done(f, "Sword • Assay", "prop_r")
        elif tag == "Spray":
            from dart_socket import LEFT

            f = Forge()
            for j in range(8):
                a = j * pi / 4
                f.stud(
                    V(LEFT) + V((0.199 * cos(a), -0.144 + 0.016 * cos(a), 0.199 * sin(a))), 0.012, n.snow
                )
            q.done(f, "Escutcheon • Studs", "prop_l")
            n.ring("Escutcheon • Daystar", "prop_l", V(LEFT) - Y * 0.193, -Y, 0.061)
            for o in added:
                if "Wicker" in o.name:
                    o.data.materials[0] = n.blue
                if "throwing" in o.name:
                    o.data.materials[0] = n.old
        elif tag == "Adze":
            for o in added:
                if "mattock" in o.name.lower() and "shaft" not in o.name.lower():
                    o.data.materials[0] = n.iron

    q.palette = palette
    q.field = lambda *args, **kw: n.layers(tag, *args, **kw)
    q.sun = n.ring
    watch.crown = head
    watch.dress = dress
    finery.tassets = apron
    devices.tools = tools
    watch.build(role, stage)

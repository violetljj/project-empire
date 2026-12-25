"""Two witnesses of the guild charter: the hammer king and keeper of the light."""

from math import cos, sin

import bpy
import harness as h
from ledger import out
from mathutils import Vector as V
from regalia import X, Y, Z, angles, seq


def master(stage):
    import king
    import king_head
    from ranger_kit import Maker

    source = king_head.palette

    def palette():
        h.dyes()
        m = source()
        m.update(
            azure=h.wool,
            red=h.ox,
            steel=h.steel,
            brass=h.copper,
            gold=h.brass,
            fur=h.russet,
            grey=h.edge,
            lock=h.black,
        )
        return m

    def sign(self, center, w, d):
        # Sweep intersecting hammer handles over the actual panel surface.
        for side in (-1, 1):

            def at(u, t, side=side):
                return center((u + t * side) * w * 0.725, (t - u * side) * d * 0.725)

            self.grid([[at(u, t) for u in seq(8, -0.086, 0.086)] for t in seq(21, -0.86, 0.59)], "ivory")
            self.grid([[at(u, t) for u in seq(12, -0.41, 0.41)] for t in seq(9, 0.534, 0.856)], "gold")

    def staff(m, grip):
        q = Maker(m)
        p = V((grip.x, grip.y, 0))
        q.spin(
            p,
            Z,
            [
                (0, 0.021),
                (0.062, 0.023),
                (0.078, 0.015),
                (0.91, 0.016),
                (1.05, 0.018),
                (1.256, 0.018),
                (1.472, 0.02),
                (1.57, 0.046),
            ],
            "root",
            32,
        )
        king_head.done(q, "Baton", "prop_r")
        q = Maker(m)
        for j in [0.03, 0.106, 0.623, 1.043, 1.259, 1.442, 1.484, 1.514]:
            q.spin(
                p,
                Z,
                [(j - 0.014, 0.018), (j - 0.009, 0.028), (j + 0.009, 0.028), (j + 0.014, 0.018)],
                "gold",
                16,
            )
        for a in angles(10):
            q.tube(
                [p + V((0.016 * sin(a + v), 0.016 * cos(a + v), v)) for v in seq(47, 0.073, 0.991)],
                0.0021,
                "brass",
            )
        king_head.done(q, "Ferrules", "prop_r")
        q = Maker(m)
        q.spin(
            p + Z * 1.602,
            X,
            [
                (-0.142, 0.002),
                (-0.14, 0.066),
                (-0.119, 0.066),
                (-0.095, 0.051),
                (-0.052, 0.065),
                (0.051, 0.065),
                (0.078, 0.044),
                (0.145, 0.019),
                (0.146, 0.003),
            ],
            "steel",
            8,
        )
        q.spin(p + Z * 1.602, X, [(-0.138, 0.067), (-0.126, 0.067), (-0.122, 0.061)], "gold", 8)
        king_head.done(q, "Orb", "prop_r")
        q = Maker(m)
        q.spin(p, Z, [(1.648, 0.031), (1.677, 0.031), (1.713, 0.01), (1.718, 0.001)], "brass", 12)
        q.spin(
            p + Z * 1.601,
            Y,
            [(-0.074, 0.009), (-0.071, 0.034), (-0.061, 0.039), (0.063, 0.039), (0.072, 0.033)],
            "gold",
            16,
        )
        q.button(p + Z * 1.60 - Y * 0.074, -Y, 0.024, "ruby")
        king_head.done(q, "Cross of office", "prop_r")

    Maker.cross = sign
    king_head.palette = palette
    king_head.staff = staff
    king.build(out.parent / "Form2", stage, stage)
    for o in bpy.context.scene.objects:
        if o.name.endswith("Lilies") or "Circlet jewels" in o.name:
            for v in o.data.vertices:
                if v.co.z > 1.733:
                    v.co.z += (v.co.z - 1.733) * (
                        0.31 if abs(v.co.x) < 0.019 or abs(v.co.y + 0.097) < 0.028 else -0.614
                    )
        if o.name.startswith(("Regent | Ermine", "Regent | Sable", "Regent | Miniver")):
            for v in o.data.vertices:
                v.co.z += max(0, 1.458 - v.co.z) * 0.366
                v.co.x *= 0.942
        if o.name.startswith("Regent | Cuirass"):
            for v in o.data.vertices:
                c = max(0, 1 - abs(v.co.z - 1.292) / 0.221)
                if v.co.y < -0.073:
                    v.co.y -= 0.009 * c * (1 + cos(v.co.x * 127))
        if o.name.startswith("Regent | Train"):
            for v in o.data.vertices:
                v.co.z += max(0, 1.187 - v.co.z) * 0.183
                v.co.x *= 0.938


def vigil(stage):
    import monk
    from halberd import panel, rim, stud

    cloth = monk.habit

    def mantle(m):
        h.dyes()
        m[0], m[1], m[3], m[4], m[5], m[6] = h.linen, h.ox, h.copper, h.russet, h.black, h.brass
        cloth(m)
        # Girdle book, belted to the left hip, hand still free for the votive chain.
        center = V((0.174, -0.165, 0.963))
        for offset, size, mat in [
            (0, 0.028, h.linen),
            (-0.028, 0.0065, h.russet),
            (0.028, 0.0065, h.russet),
        ]:
            rows = [
                [
                    center + V((x * 0.093, offset + v * size, z * 0.113))
                    for x, v in [(1, -1), (1, 1), (-1, 1), (-1, -1)]
                ]
                for z in (-1, 1)
            ]
            panel("Ledger", "pelvis", mat, rows, (2, 4), True, thick=0.004)
        for x in [-0.054, 0.048]:
            rim(
                "Book straps",
                "pelvis",
                h.ox,
                [center + V((x, -0.04, z)) for z in [-0.107, 0.11]],
                0.009,
                2,
            )
            stud("Buckle", "pelvis", center + V((x, -0.05, 0.042)), 0.012, h.brass)
        rim("Hanger", "pelvis", h.ox, [center + V((0, 0, 0.103)), V((0.12, -0.15, 1.12))], 0.015, 2)

    old = monk.relics

    def light(m):
        old(m)
        o = V((-0.36, -0.3492, 1.889))
        for z1, z2, r1, r2, mat in [
            (-0.092, -0.063, 0.053, 0.083, h.copper),
            (-0.064, 0.052, 0.067, 0.067, h.linen),
            (0.052, 0.081, 0.086, 0.042, h.copper),
            (0.081, 0.121, 0.042, 0.005, h.brass),
        ]:
            rows = [
                [o + V((r * cos(a), r * sin(a), z)) for a in angles(8)] for z, r in [(z1, r1), (z2, r2)]
            ]
            panel("Lamp", "prop_r", mat, rows, (2, 8), True, thick=0.003)
        for a in angles(8):
            rim(
                "Bail",
                "prop_r",
                h.steel,
                [o + V((0.069 * cos(a), 0.069 * sin(a), z)) for z in [-0.063, 0.066]],
                0.005,
                2,
                trim=False,
            )

    monk.habit = mantle
    monk.relics = light
    monk.main(out.parent / "Guard", stage)
    for o in bpy.context.scene.objects:
        if o.name.startswith(
            ("Watch / Halo", "Watch / Reliquary", "Watch / Jewel", "Watch / Pearl", "Watch / Boss")
        ):
            o.hide_render = True
        if o.name.startswith(("Watch / Hood", "Watch / Shadow", "Watch / Piping")):
            for v in o.data.vertices:
                t = max(0, (v.co.z - 1.64) / 0.207)
                v.co.y += 0.125 * t * max(0, min(1, (v.co.y + 0.081) * 7))
                v.co.z += 0.036 * t * t


def build(tag, stage):
    if tag == "Master":
        master(stage)
    else:
        vigil(stage)

"""Shore muster's workshop: build entirely around the glove, shoulder and ankle stations."""

from math import cos

import bpy
import locks
import nap as n
import workshop as w
from fjord import crew, guard
from mathutils import Vector as V
from regalia import Forge, seq


def build(tag, stage):
    if tag in crew:
        from crew_gear import fit

        return fit(tag, crew[tag], stage)
    if tag not in guard:
        from household import court

        return court(tag, stage)

    import infantry

    role = guard[tag]
    w.dyes = lambda _: n.dyes(tag)
    w.scales = lambda *args, **kw: n.layers(tag, *args, **kw)
    w.medallion = n.ring

    def helm(role, p, names):
        if role == "Toxon":
            names = (names[0], "Yan / temple")
        locks.head(tag, locks.station(p, role), names, role == "Toxon")

    w.crown = helm
    if role in ("Pelekys", "Dory"):
        return huscarl(tag, role, infantry, stage)
    from beach import campaign

    return campaign(tag, role, stage)


def huscarl(tag, role, infantry, stage):
    import ji_blades
    import qiang
    from axe import make
    from motion_arms import STAFF

    base = infantry.harness

    def dress(heavy):
        base(heavy)
        for obj in list(bpy.context.scene.objects):
            if obj.name.startswith("Q · Cross collar"):
                bpy.data.objects.remove(obj, do_unlink=True)
            elif obj.name.startswith(("Q · Tunic", "Q · Split Skirt")):
                for v in obj.data.vertices:
                    t = max(0, min(1, (1.023 - v.co.z) / 0.43))
                    v.co.z += t * (0.103 if tag == "Ulf" else 0.071 if heavy else 0.057)
        n.cape(
            tag,
            "Q · Cross collar",
            "spine_03",
            1.535,
            0.376 if tag == "Ulf" else 0.364 if tag == "Skald" else 0.308,
            0.214,
        )
        f = Forge()
        for s in [-1, 1]:
            p = V((0.136 * s, -0.181, 1.46))
            for j in range(3):
                tip = p + V((s * (0.038 - j * 0.019), -0.018, -0.037 - 0.017 * j))
                f.pipe([p, tip], 0.011 if tag == "Skald" else 0.008, n.snow)
                f.stud(p, 0.016, n.amber)
        w.done(f, "Q · Cross collar", "spine_03")
        if tag == "Skald":
            # Split shoulder train. Starts under the white pelt and clears the rear leg.
            f = Forge()
            rows = []
            for t in seq(25):
                row = []
                for u in seq(44, -1, 1):
                    row.append(
                        V(
                            (
                                u * (0.206 + 0.045 * t),
                                0.112 + 0.208 * t + 0.026 * cos(12 * u + t),
                                1.474 - 0.684 * t + 0.032 * cos(6 * u) * t,
                            )
                        )
                    )
                rows.append(row)
            from broadcloth import line

            line(f, rows, n.blue, V((0, 1, 0)))
            f.pipe(rows[-1], 0.006, n.amber)
            for j in [0, -1]:
                f.pipe([r[j] for r in rows], 0.004, n.amber)
            w.done(f, "Q · Cloak", "spine_03")

    infantry.harness = dress
    if tag == "Ash":
        source = qiang.weapon
        qiang.weapon = lambda: make(tag, source, STAFF)
    else:
        # Mount on the held bone after fitting. The stock pelta shaping pass
        # moves asymmetric wings off the eye of the shorter axe.
        ji_blades.pole = lambda: None
    infantry.make(role, stage)
    if tag != "Ash":
        import fitting

        before = set(bpy.data.objects)
        make(tag, None, STAFF)
        fitting.attach(list(set(bpy.data.objects) - before), bpy.data.objects["M.Rig"])
    for ob in bpy.context.scene.objects:
        if ob.name.startswith("Q · Wing") and tag == "Ulf":
            for v in ob.data.vertices:
                if v.co.x < 0:
                    v.co.x = 0.82 * v.co.x - 0.035
                    v.co.z = 1.427 + 0.66 * (v.co.z - 1.427)
        if ob.name.startswith("Q · Tunic") and tag in ("Skald", "Hook", "Ulf", "Ash"):
            for v in ob.data.vertices:
                v.co.x *= 0.922
                v.co.y = -0.028 + 0.924 * (v.co.y + 0.028)
        if ob.name.startswith("Q · Tunic") and tag in ("Ulf", "Ash"):
            for v in ob.data.vertices:
                v.co.z += 0.071 * max(0, min(1, (0.92 - v.co.z) / 0.27))

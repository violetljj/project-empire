"""District equipment around the V2 hand and foot stations."""

from math import cos, pi, sin, tau

import bpy
import fitting
import qiang_kit as q
import workshop as w
from catalog import atelier
from mathutils import Vector as V
from regalia import Forge, Y, seq


def hides(names):
    for name in names:
        item = bpy.data.objects.get(name)
        if item is not None:
            item.hide_set(True)
            item.hide_render = True


def lamella(name, bone, surface, cols, tiers, start=0, end=tau, reverse=False):
    def point(u, v, d):
        return surface(start + (end - start) * u, v, d)

    return w.scales(
        "Q · " + name, bone, point, cols, tiers, reverse, end - start > tau - 0.01
    )


def brooch(center, size, bone, name, sign=-1):
    return w.medallion("Q · " + name, bone, V(center), sign * Y, size)


def fittings(role):
    w.dyes(role)
    q.ink, q.lapis, q.red, q.vermilion = w.under, w.tin, w.wine, w.crimson
    q.silk, q.gilt, q.steel, q.hide = w.field, w.brass, w.tin, w.leather
    q.linen, q.hair = w.nut, w.jet
    q.lamellar = lamella
    q.star = brooch


def harness(heavy):
    def rib(u, v, d):
        a = u * tau
        m = sin(pi * v)
        return V(
            (
                (0.173 + 0.039 * v + 0.024 * m + d) * sin(a),
                -0.031 - (0.142 - 0.041 * v + 0.044 * m + d) * cos(a),
                1.032 + v * (0.451 + 0.012 * cos(2 * a)),
            )
        )

    w.scales(
        "Q · Brigade shell",
        "spine_03",
        rib,
        28 if heavy else 24,
        10 if heavy else 7,
        loop=True,
    )
    f = Forge()
    for s in (1, -1) if heavy else (-1,):

        def band(t, b, s=s):
            return rib(
                s * (0.133 - 0.251 * t + 0.019 * b), 0.921 - 0.75 * t, 0.016 + 0.003 * s
            )

        rows = [[band(t, u) for u in seq(7, -1, 1)] for t in seq(32)]
        f.panel(rows, w.nut, False, s < 0)
        for i in [0, -1]:
            f.pipe([r[i] for r in rows], 0.0025, w.bright)
        for t in seq(12):
            f.stud(band(t, 0), 0.005, w.brass)
    w.done(f, "Q · Banded", "spine_03", 0.004)
    f = Forge()
    tiers = q.sweep(
        f,
        [
            (1.405, 0.225, 0.157, -0.032),
            (1.459, 0.224, 0.132, -0.031),
            (1.508, 0.147, 0.127, -0.03),
            (1.537, 0.098, 0.104, -0.038),
        ],
        w.field,
        0.02,
    )
    for j in (0, 1, 3):
        f.pipe(tiers[j], 0.004, w.bright, True)
    w.done(f, "Q · Cross collar", "neck_01", 0.003)
    w.medallion(
        "Q · Moon mirror",
        "spine_03",
        V((0, -0.22, 1.278)),
        -Y,
        0.067 if heavy else 0.046,
    )
    f = Forge()
    waist = q.sweep(
        f,
        [
            (1.016, 0.2, 0.178, -0.036),
            (1.042, 0.211, 0.18, -0.034),
            (1.077, 0.204, 0.177, -0.03),
            (1.097, 0.199, 0.169, -0.032),
        ],
        w.nut,
    )
    for i in (0, 3):
        f.pipe(waist[i], 0.004, w.brass, True)
    for p in waist[2][::3]:
        f.stud(p, 0.005, w.bright)
    w.done(f, "Q · Waist", "pelvis")
    w.medallion("Q · Buckle", "pelvis", V((0, -0.219, 1.058)), -Y, 0.049)
    f = Forge()
    low = 0.557 if heavy else 0.646
    hem = q.sweep(
        f,
        [
            (low, 0.264, 0.209, -0.028),
            (low + 0.051, 0.255, 0.199, -0.028),
            (0.833, 0.229, 0.181, -0.032),
            (0.963, 0.188, 0.158, -0.035),
        ],
        w.field,
        0.04,
    )
    for i in (0, 1):
        f.pipe(hem[i], 0.007, w.brass if i == 0 else w.wine, True)
    w.done(f, "Q · Tunic", "pelvis", 0.003)
    for s in [-1, 1]:

        def lappet(u, v, d, s=s):
            a = 0.093 + (pi - 0.186) * u
            return V(
                (
                    s * (0.272 - 0.083 * v + d) * sin(a),
                    -0.029 - (0.217 - 0.052 * v + d) * cos(a),
                    1.045
                    - (0.391 if heavy else 0.315) * (1 - v)
                    + 0.024 * cos(3 * a) * (1 - v),
                )
            )

        w.scales("Q · Split Skirt", "pelvis", lappet, 12 if heavy else 9, 5, s < 0)


def polearm(role):
    from ji_blades import pole
    from motion_arms import STAFF
    from qiang import weapon

    body, rig, center = fitting.prepare(atelier.parent / "Form2", "M")
    assert (center - V(STAFF)).length < 0.001
    hides(["M.Tailoring", "M.Finish", "Chestnut | cap", "Chestnut | flow"])
    fitting.glove(body, rig, False)
    heavy = role == "Pelekys"
    body.data.shape_keys.key_blocks["veteran"].value = 0.79 if heavy else 0.33
    before = set(bpy.data.objects)
    fittings(role)
    w.crown(
        role, (0, -0.049, 1.688), ("Q · Peak helm", "Q · Cheek curtains", "Q · Crest")
    )
    harness(heavy)
    if not heavy:
        # Shorter shoulder fan and segmented leather gaiters for the rank and file.
        def light(tag, bone, surface, cols, tiers, start=0, end=tau, reverse=False):
            if tag == "Wing":

                def cup(a, v, d):
                    return surface(a, 0.298 + 0.702 * v, d)

                return lamella(tag, bone, cup, cols, 3, start, end, reverse)
            return lamella(tag, bone, surface, cols, tiers, start, end, reverse)

        q.lamellar = light
    for s in [-1, 1]:
        q.limbwear(s)
    if not heavy:
        weapon()
        for obj in set(bpy.data.objects) - before:
            if "Tassel" in obj.name:
                for v in obj.data.vertices:
                    v.co.z = 2.151 + 0.61 * (v.co.z - 2.151)
    else:
        pole()
        # Deep pelta edge on the striking side, short reverse hook.
        for obj in set(bpy.data.objects) - before:
            if "crescent" in obj.name:
                for v in obj.data.vertices:
                    a = pi * (v.co.z - 2.157) / 0.427
                    if "East" in obj.name:
                        v.co.x += 0.031 * sin(a)
                    else:
                        v.co.x += 0.021 * (1 - sin(a))
                        v.co.z = 2.362 + (v.co.z - 2.362) * 0.71
    fitting.attach(list(set(bpy.data.objects) - before), rig)
    return "Spear"


def make(role, stage):
    if role in ["Dory", "Pelekys"]:
        return polearm(role)
    if role in ["Chora", "Skouton"]:
        import swords

        return swords.dress(role)
    import missiles

    return missiles.dress(role, stage)

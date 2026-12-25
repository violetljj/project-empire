"""Three saddler shops & the estate's armored lancer; all share the Form II seat."""

from math import cos, pi, sin

import bpy
import courser
import harness as h
import shuo_kit as q
from ledger import kits
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, lathe, seq


def lance(*_):
    from cavalier_motion import GRIP, SHAFT
    from shuo_spear import spear

    spear()
    hand, axis = V(GRIP), V(SHAFT)
    f = Forge()
    # Bell vamplate opens toward the knuckles, never over the glove.
    lathe(
        f,
        hand,
        axis,
        [(0.127, 0.096), (0.131, 0.101), (0.15, 0.099), (0.206, 0.061), (0.334, 0.031), (0.398, 0.019)],
        h.steel,
        20,
    )
    for t, r in [(0.138, 0.103), (0.205, 0.066), (0.283, 0.048), (0.384, 0.026)]:
        lathe(
            f,
            hand + axis * t,
            axis,
            [(-0.009, 0.91 * r), (-0.006, r), (0.006, r), (0.008, 0.91 * r)],
            h.copper,
        )
    q.done(f, "Lance • shaft Bell", "prop_r", 0.003)
    pole = bpy.data.objects["Lance • shaft of ash"]
    for v in pole.data.vertices:
        d = v.co - hand
        t = d.dot(axis)
        v.co += max(0, min(1, (t - 0.32) / 0.11)) * max(0, 1 - (t - 0.32) / 1.13) * (d - axis * t) * 0.815
    f = Forge()
    rows = [
        [
            hand
            + axis * (1.432 - 0.229 * v - 0.029 * t)
            + Y * (0.476 * t + 0.091 * (v - 0.5) * t**6)
            + X * 0.058 * sin(7 * t - 1.1 * v)
            for t in seq(61)
        ]
        for v in seq(21)
    ]
    from broadcloth import line

    line(f, rows, h.field, -X)
    for i in [0, -1]:
        f.pipe(rows[i], 0.006, h.copper)
    q.done(f, "Lance • shaft Pennon", "prop_r")


def helm(tag):
    p = V((0, -0.028 if tag in ("Gable", "Breech") else -0.022, 2.508 if tag != "Porter" else 2.504))
    h.head(tag, p, "Armet • Kettle", "Armet • Groom")
    for v in bpy.data.objects["Armet • Groom"].data.vertices:
        d = v.co - p
        v.co.y -= 0.019
        v.co.x *= 0.926
        v.co.z -= 0.019 * max(0, d.z / 0.076)
    if tag in ("Swift", "Breech", "Gable"):
        for v in bpy.data.objects["Armet • Kettle"].data.vertices:
            d = v.co - p
            w = max(0, min(1, d.z / 0.031))
            v.co.y -= 0.009 * w
    if tag == "Swift":
        from plumage import wings

        wings(h.linen, h.wool, h.brass)
        undercoat()


def undercoat():
    # A continuous leather seat under the ten sliding leaves. This fills both
    # side cuts and the two central gaps without extending onto the horse.
    f = Forge()

    def shell(a, t):
        r = sin(t * pi * 0.5)
        front = cos(a)
        across = sin(a)
        return V(
            (
                (0.175 + (0.282 + 0.016 * front) * r) * across,
                0.016 - (0.153 + 0.162 * r) * front - 0.126 * across**2 * r,
                1.779 - 0.351 * t + 0.109 * t * front**2,
            )
        )

    # bottom to top, same winding as the outward-facing girdle.
    rows = [[shell(a, t) for a in angles(112)] for t in seq(16, 1, 0)]
    f.panel(rows, h.ox, True)
    f.pipe(rows[0], 0.006, h.russet, True)
    q.done(f, "Skirts • Seat lining", "pelvis")


def tack(tag, feet, role):
    if tag == "Gable":
        import shuo_barding

        shuo_barding.tack(feet)
        return
    oldtack(feet, role)
    # The aft panel falls outside the tack. The panel seams and tassels
    # use the same surface transform as the ground cloth.
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(("Barding • Reed", "Barding • Knots", "Barding • Daystar")):
            for v in ob.data.vertices:
                u = (v.co.y - 0.107) / 0.707
                blend = max(0, min(1, (1.321 - v.co.z) / 0.443))
                if "Daystar" in ob.name:
                    # A rigid brooch hangs at a single point. Never bend it into the blanket's scallop.
                    u, blend = 0.543, 0.503
                if tag == "Swift":
                    v.co.z -= (0.076 * sin(3 * pi * u) + 0.129 * u) * blend
                elif tag == "Porter":
                    v.co.z += 0.186 * (u - 0.35) * blend
                else:
                    v.co.z += 0.174 * max(0, 1 - abs(u - 0.5) * 3) * blend
    for side in [-1, 1]:
        if tag == "Porter":
            f = Forge()
            p = V((side * 0.413, 0.346, 1.23))
            h.capsule(f, p, (0.069, 0.108, 0.119), h.ox)
            for j in (-1, 1):
                h.capsule(f, p + Y * j * 0.059, (0.075, 0.012, 0.122), h.russet)
                f.stud(p + Y * j * 0.059 + X * side * 0.076, 0.013, h.brass)
            f.finish("Saddle • Courier")
        elif tag == "Breech":
            f = Forge()
            f.pipe([V((side * 0.41, y, 1.335)) for y in [0.311, 0.44, 0.686, 0.737]], 0.024, h.ox)
            for i in range(4):
                p = V((side * 0.443, 0.466 + i * 0.077, 1.368))
                lathe(f, p, -Z, [(-0.017, 0.004), (0.008, 0.029), (0.146, 0.033), (0.186, 0.009)], h.ox)
                lathe(
                    f, p, -Z, [(-0.023, 0.006), (-0.017, 0.031), (0.015, 0.031), (0.019, 0.028)], h.copper
                )
            f.finish("Saddle • Charge")
        else:
            f = Forge()
            for j in range(3):
                v = 0.822 + 0.053 * j
                pts = []
                for u in seq(44, 0.189, 0.984):
                    x = 0.457 - 0.058 * v + 0.019 * sin(6 * u) + 0.008 * sin(11 * u + 3 * v)
                    y = 0.065 + 0.706 * u + 0.11 * (1 - v)
                    z = (
                        1.368
                        - 0.07 * u
                        + 0.57 * (v - 1)
                        - 0.103 * (1 - v) * sin(pi * u) ** 1.8
                        + 0.067 * sin(pi * u) * v
                    )
                    a = (y - 0.107) / 0.707
                    blend = max(0, min(1, (1.321 - z) / 0.443))
                    z -= (0.076 * sin(3 * pi * a) + 0.129 * a) * blend
                    pts.append(V((side * (x + 0.006), y, z)))
                f.pipe(pts, 0.011, h.wool if j != 1 else h.linen)
            f.finish("Saddle • Braid")


def build(tag, role):
    import guild
    import mounted_shot

    global oldtack
    oldtack = courser.tack
    q.sun = h.stamp

    def dye():
        h.dyes()
        guild.stamp = tag
        guild.w.under, guild.w.tin, guild.w.leather = h.steel, h.edge, h.russet

    def metal(name, bone, at, cols, tiers, rev=False, loop=False):
        if name == "Chest | Lamellar":
            return h.cuirass(name, bone, at, kits[tag][4], loop, rev)
        return guild.layers(name, bone, at, cols, tiers, rev, loop)

    q.palette = dye
    q.model = lambda _: None
    q.field = metal
    courser.cap = lambda _: helm(tag)
    courser.tack = lambda feet, role: tack(tag, feet, role)
    if tag == "Gable":
        mounted_shot.gun = lance
        role = "Long"
    if tag == "Swift":
        base = courser.saber

        def guard(role):
            from cavalier_motion import GRIP, SHAFT

            base(role)
            g, axis = V(GRIP), V(SHAFT)
            front = axis.cross(-Y).normalized().cross(axis)
            f = Forge()
            f.pipe(
                [
                    g
                    + axis * (0.077 - 0.188 * t)
                    + front * (0.054 * (1 - t) + 0.062 * sin(pi * t) ** 0.61)
                    for t in seq(32)
                ],
                0.009,
                h.copper,
            )
            f.stud(g - axis * 0.108, 0.023, h.brass)
            q.done(f, "Lance • shaft Guard", "hand_r")

        courser.saber = guard
    courser.build(role)
    for ob in bpy.context.scene.objects:
        if ob.name.startswith("Chest | Cross collar"):
            ob.data.materials[0] = h.steel if tag == "Gable" else h.ox
        if ob.name.startswith("Arm • Brocade"):
            ob.data.materials[0] = h.field
        if ob.name.startswith("Saddle • Cartridge") and tag == "Breech":
            ob.hide_render = True
        if ob.name.startswith("Lance • shaft Dragon"):
            from cavalier_motion import GRIP, SHAFT

            origin = V(GRIP)
            axis, up = V(mounted_shot.AXIS), V(SHAFT)
            for v in ob.data.vertices:
                d = v.co - origin
                a = d.dot(axis)
                if a > 0.197:
                    v.co += axis * (a - 0.197) * 0.177
                    # Flared octagonal muzzle.
                    v.co += (d - axis * a - up * 0.095) * 0.264 * max(0, min(1, (a - 0.385) / 0.069))
                if d.dot(up) < -0.056:
                    w = max(0, min(1, (-d.dot(up) - 0.056) / 0.04))
                    v.co -= w * (axis * 0.035 + up * 0.021)
        if ob.name.startswith("Lance • shaft Swallow"):
            from cavalier_motion import GRIP, SHAFT

            origin = V(GRIP)
            axis = V(SHAFT)
            for v in ob.data.vertices:
                d = v.co - origin
                a = d.dot(axis)
                f = max(0, min(1, (a - 0.09) / 0.36))
                v.co += (d - axis * a) * f * (0.291 if tag == "Swift" else -0.165)

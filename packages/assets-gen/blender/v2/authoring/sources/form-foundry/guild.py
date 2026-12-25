"""Foundry watch: full-plate ribs and hinged pauldrons on the shared projectile clocks."""

from math import atan2, cos, pi, sin

import bpy
import harness as h
import workshop as w
from ledger import kits
from mathutils import Vector as V
from regalia import Forge, Z, seq


def dyes(_):
    h.dyes()
    w.under, w.tin, w.brass, w.bright, w.crimson, w.field = (
        h.steel,
        h.edge,
        h.copper,
        h.brass,
        h.wool,
        h.field,
    )
    w.ochre, w.wine, w.ivory, w.nut, w.leather, w.jet = h.russet, h.wool, h.linen, h.ox, h.russet, h.black


def layers(name, bone, at, cols, tiers, rev=False, loop=False):
    if loop and ("Brigade" in name or "Ward" in name or "fish" in name):
        return h.cuirass(name, bone, at, kits[stamp][4], loop, rev)
    # Laminar rolled plates, with overlapping flanges and a continuous backing.
    f = Forge()
    count = 80 if loop else 70

    def arc(t, d):
        return [at(i / count, t, d) for i in range(count + (not loop))]

    f.panel([arc(v, 0) for v in seq(27)], h.ox if "Skirt" in name else h.steel, loop, rev)
    skirt = "Skirt" in name
    n = 3 if skirt or "Wing" in name or "wing" in name else 4
    for j in range(n):
        rows = [arc((j + 0.011 + t * 0.976) / n, 0.004 + 0.011 * (1 - t)) for t in seq(9)]
        f.panel(
            rows,
            h.edge if j % 2 == 1 and not skirt else h.steel if stamp != "Spindle" else h.russet,
            loop,
            rev,
        )
        f.pipe(rows[0], 0.004, h.copper, loop)
        for p in rows[2][3::14]:
            f.stud(p, 0.0047, h.brass)
    w.done(f, name, bone, 0.003)


def helm(role, center, names):
    p = V(center)
    body = bpy.data.objects.get("M.Body") or bpy.data.objects.get("F.Body")
    z = p.z
    bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    brow = [v.co.y for v in ev.data.vertices if abs(v.co.z - z) < 0.007 and abs(v.co.x) < 0.08]
    if brow:
        p.y = (min(brow) + max(brow)) * 0.5
    p.z += 0.023 if role != "Toxon" else 0.012
    root = "Yan / temple" if role == "Toxon" else names[1]
    before = set(bpy.data.objects)
    h.head(stamp, p, names[0], root)
    if role == "Toxon":
        for o in set(bpy.data.objects) - before:
            for v in o.data.vertices:
                v.co = p + (v.co - p) * 0.872
                if o.name.startswith("Yan / crown"):
                    # Turn the draw-side brim up, following forehead clearance in
                    # the bind frame. A flat brim fouls the last five draw samples.
                    x, y, z = v.co
                    a = max(0, min(1, (0.06 - x) / 0.078)) * max(0, min(1, (-y - 0.06) / 0.079))
                    v.co.z += a * (0.033 + 0.012 * max(0, min(1, (-y - 0.151) / 0.038)))
                    front = -0.148 + min(0.056, 7.4 * x * x) + 0.65 * max(0, v.co.z - 1.636)
                    v.co.y += a * max(0, front - y) * 0.951
    if role in ("Dory", "Pelekys"):
        f = Forge()
        # A rolled nape extends under the rim rather than floating outboard of the cheek.
        for j in range(3):
            rows = []
            for v in seq(11):
                row = []
                for t in seq(54, 1.183, 2 * pi - 1.183):
                    r = 0.11 + 0.006 * j + 0.012 * v
                    rise = 0.037 * max(0, cos(t) + 0.5) * (1 if j else 0.46)
                    row.append(
                        p + V((r * sin(t), -0.004 - r * 1.10 * cos(t), -0.046 * j - 0.059 * v + rise))
                    )
                rows.append(row)
            f.panel(rows, h.steel, False, True)
            f.pipe(rows[-1], 0.003, h.copper)
        for s in [-1, 1]:
            f.stud(p + V((0.114 * s, -0.013, -0.063)), 0.012, h.brass)
        w.done(f, names[2], "head", 0.004)


def shield():
    from march_arms import POINTS

    before = set(bpy.data.objects)
    oldshield()
    pivot = V(POINTS[True, 1][3]) - Z * 0.088
    for obj in set(bpy.data.objects) - before:
        if "grip" in obj.name or "knocker" in obj.name:
            continue
        for v in obj.data.vertices:
            co = v.co - pivot
            a = atan2(co.z / 0.367, co.x / 0.242)
            c, s = cos(a), sin(a)
            r = 1 / max(abs(c), abs(s), 0.813 * (abs(c) + abs(s)))
            q = V(
                (
                    co.x * r * (0.875 + 0.108 * s),
                    co.y + 0.038 * (co.x / 0.245) ** 2,
                    co.z * r * (1 - 0.049 * s),
                )
            )
            v.co = pivot + q


def touch(tag):
    if tag in ("Bastion", "Wedge"):
        from march_arms import forward, frame

        heavy = tag == "Bastion"
        _, _, wrist, c, v = forward(heavy)
        basis = frame(v, c - wrist)
        origin = V(c)
        along, edge = V(v), V(basis[:, 1])
        for o in bpy.context.scene.objects:
            if o.name.endswith(("Hewing hook", "hollow bevel")):
                for vert in o.data.vertices:
                    d = vert.co - origin
                    a, b = d.dot(along), d.dot(edge)
                    if heavy:
                        vert.co += edge * b * 0.23 * max(0, 1 - a / 0.83)
                    else:
                        vert.co += along * min(0.049, max(0, b) * 2.1) * max(0, (a - 0.298) / 0.213)
                        vert.co += edge * (0.009 * (a / 0.53) ** 3 + b * 0.16)
    if tag == "Windlass":
        # nu_model reloads its working blend during extraction: reacquire material handles.
        h.dyes()
        for o in list(bpy.context.scene.objects):
            if o.name.startswith(("Head • temple band", "Upper arm | wing", "Upper arm | rain guards 3")):
                bpy.data.objects.remove(o, do_unlink=True)
            elif o.name.startswith(
                ("Sword • swallow", "Upper arm | rain guards", "Upper arm | daystar", "Forearm | bamboo")
            ):
                o.data.materials[0] = h.steel
            elif o.name.startswith("Head • long cheek."):
                for v in o.data.vertices:
                    v.co.z += (
                        0.084
                        * max(0, min(1, (1.70 - v.co.z) / 0.16))
                        * max(0, min(1, (-v.co.y + 0.065) / 0.177))
                    )
            elif o.name.startswith("Head | sea collar"):
                o.data.materials[0] = h.wool
    if tag == "Tiller":
        for o in bpy.context.scene.objects:
            if o.name.startswith("Yan / lacquer"):
                o.data.materials[0] = h.steel
            if o.name.startswith("Yan / case"):
                for v in o.data.vertices:
                    v.co.x += 0.013 * (v.co.z - 1.38)


def build(tag, role, stage):
    import infantry

    global oldshield, stamp
    stamp = tag
    w.dyes = dyes
    w.crown = helm
    w.scales = layers
    w.medallion = h.stamp
    if tag == "Bastion":
        import swords

        oldshield = swords.shield
        swords.shield = shield
    if tag in ("Spindle", "Cleaver"):
        import ji_blades
        import poles
        import qiang

        base = qiang.weapon if tag == "Spindle" else ji_blades.pole
        if tag == "Spindle":
            qiang.weapon = lambda: poles.forge(tag, base)
        else:
            ji_blades.pole = lambda: poles.forge(tag, base)
    infantry.make(role, stage)
    if tag == "Wedge":
        from militia_kit import tailor

        tailor()
    touch(tag)

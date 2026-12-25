"""Working ends move with their named handle. Dimensions in palm coordinates."""

from math import cos, exp, pi, sin

import bpy
import harness as h
import shuo_kit as q
from march_arms import POINTS
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, lathe, seq


def banner():
    bpy.data.objects.remove(bpy.data.objects["Sword • swallowtail Medicine"], do_unlink=True)
    _, _, _, g, d = POINTS[True, -1]
    g = V(g)
    z = -V(d).normalized()
    side = z.cross(-Y).normalized()
    front = side.cross(z)

    def flag(u, v, d=0):
        notch = 0.162 * (1 - abs(2 * u - 1)) ** 1.7
        return (
            g
            + z * (0.604 + 0.588 * v + notch * (1 - v) ** 2)
            + side * (-0.043 - 0.357 * u)
            + front * (0.028 * sin(8 * u + 3 * v) + d)
        )

    f = Forge()
    rows = [[flag(u, v) for u in seq(62)] for v in seq(36)]
    f.panel(rows, h.linen, False)
    f.pipe(rows[0], 0.009, h.copper)
    for u in [0.035, 0.965]:
        f.pipe([flag(u, v, 0.003) for v in seq(34)], 0.011, h.wool)
        f.pipe([flag(u, 0.96), flag(u, 1.02)], 0.014, h.ox)
    for k, (a, b, c, d) in enumerate([(0.421, 0.579, 0.341, 0.821), (0.172, 0.828, 0.53, 0.648)]):
        for s in (-1, 1):
            f.panel(
                [
                    [flag(a + (b - a) * u, c + (d - c) * v, s * (0.008 + 0.002 * k)) for u in seq(24)]
                    for v in seq(18)
                ],
                h.wool,
                False,
                s > 0,
            )
    for k in (-1, 1):
        f.pipe([flag(0.5 + k * u * 0.351, 0.244 + 0.167 * u, 0.007) for u in seq(32)], 0.008, h.copper)
    q.done(f, "Sword • swallowtail Medicine", "prop_r", 0.004)
    flask = bpy.data.objects["Escutcheon • Seal"]
    flask.data.materials[0] = h.steel
    p = V(POINTS[True, 1][3])
    for v in flask.data.vertices:
        w = max(0, min(1, -(v.co.z - p.z + 0.068) * 20))
        v.co.y -= 0.39 * (v.co.y - p.y) * w
    h.stamp("Escutcheon • Assay", "prop_l", p - Y * 0.071 - Z * 0.208, -Y, 0.048)


def tools(tag):
    if tag == "Nettle":
        from dart_socket import LEFT

        bpy.data.objects.remove(bpy.data.objects["Escutcheon • Wicker"], do_unlink=True)
        f = Forge()

        def spot(a, r, d=0):
            return V(LEFT) + V((r * cos(a), -0.172 + 0.87 * r * r + 0.082 * r * cos(a) - d, r * sin(a)))

        for a in angles(3):
            a += pi / 2
            f.pipe([spot(a, r) for r in seq(18, 0.045, 0.233)], 0.012, h.steel)
            f.pipe([spot(a, r, 0.01) for r in seq(18, 0.045, 0.233)], 0.005, h.copper)
            f.stud(spot(a, 0.19, 0.014), 0.021, h.brass)
        f.pipe([spot(a, 0.216) for a in angles(96)], 0.008, h.copper, True)
        q.done(f, "Escutcheon • Wicker studs", "prop_l")
        h.stamp("Escutcheon • Assay", "prop_l", spot(0, 0, 0.047), -Y, 0.072)
    if tag == "Mallet":
        from pioneer_motion import REST, frame

        p = V(REST[:3])
        w, _d, z = map(V, frame(REST[3:6], -Y - 1.43 * Z).T)
        f = Forge()
        for t in [0.357, 0.486, 0.546]:
            lathe(
                f,
                p + z * t,
                z,
                [(-0.012, 0.021), (-0.011, 0.029), (0.011, 0.029), (0.013, 0.023)],
                h.copper,
                10,
            )
        for a in [-1, 1]:
            f.pipe([p + w * (a * 0.025) + t * z for t in [0.37, 0.627]], 0.007, h.steel)
            f.stud(p + w * (a * 0.034) + z * 0.635, 0.026, h.brass)
        q.done(f, "Sword • Assay", "prop_r")
    if tag == "Kiln":
        from petard_relic import CENTRE

        f = Forge()
        for a in [-0.93, -0.69, 0.69, 0.93]:

            def rib(v, r=0, a=a):
                k = 0.196 - 0.019 * v * v + r
                return CENTRE + V((k * sin(a), -k * cos(a), 0.212 * v))

            f.pipe([rib(v) for v in seq(26, -1, 1)], 0.013, h.steel)
            for v in seq(6, -0.898, 0.898):
                f.stud(rib(v, 0.014), 0.009, h.brass)
        q.done(f, "Sword • Assay", "prop_r")
    if tag == "Bulwark":
        p = V(POINTS[True, 1][3])
        for ob in bpy.context.scene.objects:
            if not ob.name.startswith("Escutcheon") or ob.hide_render:
                continue
            for v in ob.data.vertices:
                a = v.co.x - p.x
                # The center boss has thickness. Seat it back on the enamel, not
                # in front of the central rib; bend the Copper channels to the same vault.
                u = a / 0.338
                if ob.name.startswith("Escutcheon • Daystar"):
                    v.co.y += (
                        0.063
                        + 0.019 * u
                        + 0.084 * u * u
                        - 0.058 * (v.co.z - 0.81)
                        - 0.025 * exp(-((u / 0.135) ** 2))
                    )
                if ob.name.startswith("Escutcheon • Gate"):
                    v.co.y += 0.021 + 0.029 * max(0, 1 - abs(u)) ** 9 - 0.032 * exp(-((u / 0.107) ** 2))
                shoulder = max(0, min(1, (v.co.z - 1.08) * 3))
                foot = max(0, min(1, (0.33 - v.co.z) * 3))
                v.co.x -= a * (shoulder * 0.16 + foot * 0.24)
                v.co.z -= max(0, abs(a) - 0.244) * shoulder * 0.34
                v.co.y -= max(0, 1 - abs(a) * 5) * 0.019 * (shoulder + foot)
    if tag == "Salve":
        banner()

"""Functional tools and rigid weapon furniture. Keep stock/grip origins in palm frames."""

from math import cos, pi, sin

import bpy
import shuo_kit as k
from march_arms import POINTS
from mathutils import Vector as V
from regalia import Forge, X, Y, Z, angles, finish, lathe, seq


def civic(role, ivory, jade):
    # Left palm carries a bound ledger or drug flask. Right palm carries tablet or staff.
    _, _, _, g, d = POINTS[True, -1]
    g = V(g)
    z = -V(d).normalized()
    side = z.cross(-Y).normalized()
    front = side.cross(z)
    f = Forge()
    if role == "Li":
        profiles = [
            (-0.126, 0.015),
            (-0.092, 0.016),
            (0.06, 0.016),
            (0.156, 0.036),
            (0.34, 0.041),
            (0.361, 0.023),
            (0.364, 0.001),
        ]
        f.panel(
            [
                [g + z * t + r * (cos(a) * side + 0.72 * sin(a) * front) for a in angles(22)]
                for t, r in profiles
            ],
            ivory,
            True,
            True,
        )
        for t in [0.098, 0.292]:
            f.pipe([g + z * t + front * 0.026 + side * q for q in [-0.026, 0.026]], 0.003, k.red)
        for t in seq(8, 0.131, 0.272):
            f.pipe([g + z * t + front * 0.028 + side * q for q in [-0.012, 0.013]], 0.0017, k.dark)
        k.done(f, "Sword • Jade tablet", "prop_r")
    else:
        lathe(
            f,
            g,
            z,
            [
                (-0.77, 0.001),
                (-0.76, 0.022),
                (-0.16, 0.019),
                (0.16, 0.014),
                (0.74, 0.019),
                (1.253, 0.026),
                (1.257, 0.001),
            ],
            k.hide,
        )
        for v in [-0.735, -0.079, 0.072, 0.714, 1.179, 1.241]:
            lathe(
                f,
                g + z * v,
                z,
                [(-0.019, 0.017), (-0.01, 0.026), (0.009, 0.027), (0.012, 0.018)],
                k.gilt,
            )
        k.done(f, "Sword • Lacquer staff", "prop_r")
        f = Forge()
        for t, r in [(1.278, 0.021), (1.298, 0.045), (1.313, 0.033)]:
            f.stud(g + z * t, r, k.gilt if r < 0.045 else jade)
        f.pipe([g + z * 1.193 + x * side for x in [-0.446, 0.067]], 0.013, k.gilt)
        k.done(f, "Sword • Sun ring", "prop_r")

        def flag(u, v, d=0):
            return (
                g
                + z * (0.627 + 0.556 * v - 0.048 * cos(u * 4 * pi) * (1 - v) ** 3)
                + side * (-0.043 - 0.357 * u)
                + front * (0.031 * sin(8 * u + 3 * v) + d)
            )

        f = Forge()
        rows = [[flag(u, v) for u in seq(42)] for v in seq(34)]
        f.panel(rows, k.team, False)
        for j in [0, -1]:
            f.pipe(rows[j], 0.008, k.red)
            f.pipe([r[j] for r in rows], 0.006, k.gilt)
        for u in [0.082, 0.924]:
            f.pipe([flag(u, v, 0.004) for v in seq(36)], 0.004, ivory)
            f.pipe([flag(u, 0.99), flag(u, 1.024)], 0.012, k.hide)
        for a in angles(12):
            f.pipe(
                [flag(0.5 + 0.34 * m * cos(a), 0.5 + 0.218 * m * sin(a), 0.006) for m in [0.38, 1]],
                0.008,
                k.gilt,
            )
        f.pipe(
            [flag(0.5 + 0.158 * cos(a), 0.5 + 0.1 * sin(a), 0.009) for a in angles(60)],
            0.018,
            k.red,
            True,
        )
        k.done(f, "Sword • swallowtail Medicine", "prop_r", 0.004)
    h = V(POINTS[True, 1][3])
    f = Forge()
    if role == "Li":
        lathe(
            f,
            h,
            Z,
            [
                (-0.188, 0.004),
                (-0.176, 0.029),
                (-0.085, 0.027),
                (-0.068, 0.015),
                (0.057, 0.015),
                (0.07, 0.026),
                (0.173, 0.026),
                (0.178, 0.001),
            ],
            ivory,
        )
        for t in [-0.158, -0.097, 0.102, 0.162]:
            lathe(
                f,
                h + t * Z,
                Z,
                [(-0.008, 0.026), (-0.006, 0.03), (0.008, 0.03), (0.009, 0.027)],
                k.red,
            )
        f.pipe([h + 0.076 * Z, h - 0.051 * Y - 0.033 * Z, h - 0.045 * Y - 0.13 * Z], 0.004, k.red)
        lathe(
            f,
            h - 0.045 * Y - 0.147 * Z,
            Z,
            [(-0.02, 0.001), (-0.018, 0.023), (0.017, 0.023), (0.021, 0.001)],
            jade,
            4,
        )
    else:
        lathe(
            f,
            h,
            Z,
            [
                (-0.29, 0.001),
                (-0.28, 0.083),
                (-0.247, 0.102),
                (-0.157, 0.107),
                (-0.114, 0.053),
                (-0.088, 0.019),
                (-0.077, 0.016),
                (0.054, 0.014),
                (0.061, 0.029),
                (0.076, 0.036),
                (0.095, 0.005),
            ],
            jade,
        )
        for t, r in [(-0.254, 0.106), (-0.183, 0.111), (0.062, 0.039)]:
            lathe(
                f,
                h + t * Z,
                Z,
                [(-0.008, r - 0.01), (-0.006, r), (0.009, r), (0.011, r - 0.01)],
                k.gilt,
            )
        f.pipe(
            [
                h + Z * 0.067,
                h + 0.091 * X + Z * 0.072,
                h + 0.068 * X - 0.127 * Z,
                h + 0.035 * X - 0.174 * Z,
            ],
            0.006,
            k.red,
        )
    k.done(f, "Escutcheon • Seal", "prop_l")


def tower():
    from pavise_arms import mace, pavise

    pavise()
    mace()
    for o in bpy.context.scene.objects:
        if o.name.startswith("Escutcheon • vaulted"):
            o.data.materials[0] = k.lacquer
        if o.name.startswith(("Escutcheon • sunrise", "Escutcheon • flecks")):
            o.hide_render = True
    f = Forge()
    h = V(POINTS[True, 1][3])

    def panel(u, v):
        return V(
            (
                h.x + 0.338 * u,
                h.y
                - 0.165
                + 0.084 * u * u
                + 0.019 * u
                - 0.058 * (v - 1.04)
                - 0.029 * (1 - abs(u)) ** 9,
                v,
            )
        )

    for side in [-1, 1]:
        for u in [0.62, 0.75]:
            f.pipe([panel(side * u, v) for v in seq(35, 0.115, 1.341)], 0.009, k.gilt)
        for v in seq(9, 0.145, 1.297):
            f.stud(panel(side * 0.69, v), 0.016, k.red)
        for v in [0.245, 1.287]:
            f.pipe([panel(side * u, v) for u in seq(27, 0, 0.69)], 0.009, k.gilt)
    k.done(f, "Escutcheon • Gate", "prop_l")
    k.sun("Escutcheon • Daystar", "prop_l", panel(0, 0.81) - Y * 0.036, -Y, 0.167)


def tools(role, ivory, jade):
    before = set(bpy.context.scene.objects)
    if role == "Yan":
        import gunner_dress
        import gunner_lock

        finish("prop_r", gunner_lock.make)
        finish("spine_03", gunner_dress.powder)
        from gunner_stations import BORE, GRIP, REST

        _u, w, z = map(V, REST.T)
        p = V(GRIP) + z * BORE
        f = Forge()
        for amount in [0.56, 0.743, 0.804]:
            lathe(
                f,
                p - w * amount,
                -w,
                [(-0.016, 0.024), (-0.008, 0.036), (0.008, 0.036), (0.014, 0.027)],
                k.gilt,
            )
        k.done(f, "Sword • Fire muzzle", "prop_r")
    elif role == "Lei":
        import petard_relic

        finish("prop_r", petard_relic.make)
        q = petard_relic.CENTRE - Y * 0.221
        k.sun("Sword • Daystar", "prop_r", q, -Y, 0.103)
    elif role == "Gong":
        import pioneer_tools

        pioneer_tools.mattock()
        pioneer_tools.rack()
        # Replace the generic heraldic inlay with Xuanyao's raised daystar.
        foreign = bpy.data.objects["Chest | pack cross pattée"]
        bpy.data.objects.remove(foreign, do_unlink=True)
        k.sun("Chest | pack Daystar", "spine_03", V((-0.02, 0.329, 1.223)), Y, 0.102)
    elif role == "Ping":
        tower()
    elif role == "Biao":
        import dart_arms

        dart_arms.weapons()
        from dart_socket import LEFT

        f = Forge()
        for r in seq(17, 0.059, 0.232):
            f.pipe(
                [
                    V(LEFT) + V((r * cos(a), -0.171 + 0.87 * r * r + 0.082 * r * cos(a), r * sin(a)))
                    for a in angles(66)
                ],
                0.005,
                k.red if r < 0.08 or r > 0.204 else k.hide,
                True,
            )
        k.done(f, "Escutcheon • Wicker", "prop_l")
    else:
        civic(role, ivory, jade)
    for o in set(bpy.context.scene.objects) - before:
        if "cross pattée" in o.name:
            bpy.data.objects.remove(o, do_unlink=True)

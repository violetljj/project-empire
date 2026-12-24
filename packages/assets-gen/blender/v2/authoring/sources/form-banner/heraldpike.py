"""Blender: -- <Guard directory> <work> <Banner directory> [draft|render].
Use heraldpike_issue.py for the low, animation and contact pass.
"""

import json
import sys
from math import cos, exp, sin
from pathlib import Path

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
sys.path[:0] = [
    str(root),
    str(root.parent / "form-guard"),
    str(root.parent / "form-crown"),
]
from extract import extract
from forge import configure, package, view
from halberd_grip import fitted
from heraldpike_craft import Kit, cross, cuts, partisan, regalia, ring, span
from inspect_guard import fingerprint


def portrait(k, body):
    # Repose the original V2 veteran key, then layer a suntan and a healed cheek scar.
    k.bone = "head"
    body.data.shape_keys.key_blocks["veteran"].value = 0.88
    glaze = body.data.color_attributes["Glaze"].data
    for v in body.data.vertices:
        x, y, z = v.co
        if z < 1.526 or y > -0.063:
            continue
        scar = exp(
            -(((x - 0.042 + (z - 1.63) * 0.48) / 0.004) ** 2)
            - ((z - 1.628) / 0.026) ** 2
        )
        flush = exp(-(((abs(x) - 0.046) / 0.026) ** 2) - ((z - 1.62) / 0.027) ** 2)
        r, g, b, a = glaze[v.index].color
        glaze[v.index].color = (
            r * (0.89 + 0.135 * flush + 0.285 * scar),
            g * (0.82 - 0.14 * flush + 0.24 * scar),
            b * (0.77 - 0.09 * flush),
            a,
        )
    for v in bpy.data.objects["Brow"].data.vertices:
        v.co.z += 0.005 * (abs(v.co.x) / 0.049 - 0.48) + 0.002 * sin(70 * v.co.x)
    bpy.context.view_layer.update()
    surface = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())

    def root(x, z):
        v = surface.ray_cast(V((x, -0.32, z)), V((0, 1, 0)), 0.266)[0]
        assert v is not None, (x, z)
        return v

    for s in (-1, 1):
        for beard in (False, True):

            def lock(t, a, s=s, beard=beard):
                r = 1 - 0.994 * t**2
                if beard:
                    p = root(0.018 * s, 1.568)
                    return p + V(
                        (
                            s * (0.005 * t + 0.025 * r * cos(a)),
                            -0.018 * t + 0.017 * r * sin(a),
                            0.009 - 0.084 * t + 0.005 * cos(a),
                        )
                    )
                p = root(0.001 * s, 1.595)
                return p + V(
                    (
                        s * 0.061 * t,
                        -0.002
                        - 0.009 * sin(3 * t)
                        + 0.009 * r * cos(a)
                        + 0.014 * t * t,
                        0.003 - 0.021 * t + 0.019 * t**4 + 0.010 * r * sin(a),
                    )
                )

            k.panel(
                "Fork" if beard else "Whisker",
                k.hair,
                [[lock(t, a) for a in ring(28)] for t in span(21)],
                (9, 8),
                True,
                flip=s > 0 if beard else s < 0,
            )
            for i, a in enumerate(ring(31)):
                k.rim(
                    "Fibre",
                    k.flax if i % 3 else k.hair,
                    [
                        lock(t, a + 0.3 * t + 0.06 * sin(t * 8 + i))
                        for t in span(21, 0.018, 0.978)
                    ],
                    0.00084,
                )


def helm(k):
    k.bone = "head"

    def skull(a, t):
        d = (1 - 0.998 * t**2) ** 0.80
        f = cos(a)
        ridge = 0.0025 * cos(8 * a)
        return V(
            (
                (0.114 + ridge) * sin(a) * d,
                -0.048 - (0.142 + ridge) * f * d,
                1.652
                + 0.237 * t
                + (0.039 * f + 0.014 * max(0, f) ** 3) * (1 - t) ** 1.7,
            )
        )

    k.panel(
        "Helm",
        k.steel,
        [[skull(a, t) for a in ring(112)] for t in span(50)],
        (15, 36),
        True,
        thick=0.004,
    )
    for a in ring(8):
        k.rim("Ridge", k.sun, [skull(a, t) for t in span(44, 0.075, 0.979)], 0.0058, 12)
    for lo, hi, m in [(0, 0.104, k.dark), (0.047, 0.068, k.sun)]:
        k.panel(
            "Circlet",
            m,
            [
                [
                    skull(a, t) + (0.004 if lo else 0.002) * V((sin(a), -cos(a), 0))
                    for a in ring(112)
                ]
                for t in span(6, lo, hi)
            ],
            (3, 34),
            True,
        )
    for t in (0, 0.11):
        k.rim("Welt", k.sun, [skull(a, t) for a in ring(96)], 0.0046, 34, True)
    for a in ring(24):
        k.stone(
            "Boss", k.sun, skull(a, 0.056) + V((sin(a), -cos(a), 0)) * 0.004, 0.0057
        )
    k.stone("Boss", k.sun, skull(0, 0.061) + V((0, -0.006, 0)), 0.015, True)
    k.turned(
        "Dome",
        k.sun,
        lambda z: V((0, -0.048, z)),
        [(1.864, 0.039), (1.876, 0.037), (1.895, 0.015), (1.921, 0.001)],
    )
    for s in (-1, 1):

        def cheek(t, u, s=s):
            a = s * (0.877 + 0.181 * t + u * (0.65 + 0.62 * t))
            return V(
                (
                    (0.102 + 0.014 * t) * sin(a),
                    -0.055 - (0.115 + 0.019 * t) * cos(a),
                    1.544 + 0.039 * u + 0.136 * t - 0.041 * u * t,
                )
            )

        k.panel(
            "Cheek",
            k.dark,
            [[cheek(t, u) for u in span(24)] for t in span(23)],
            (7, 10),
            flip=s < 0,
            thick=0.005,
        )
        for u in (0, 1):
            k.rim("Welt", k.sun, [cheek(t, u) for t in span(30)], 0.004, 9)
        k.stone("Boss", k.sun, cheek(0.61, 0.31), 0.012, True)


def mantle(k):
    k.bone = "spine_03"

    def garment(a, z, h=0):
        s, c = sin(a), cos(a)
        p = max(0, min(1, (z - 1.087) / 0.238))
        q = max(0, (z - 1.325) / 0.17)
        w = 0.175 + 0.053 * p - 0.047 * q * q
        d = 0.125 + 0.045 * p - 0.059 * q * q
        wave = (
            0.004 * sin(14 * a + z * 24)
            + 0.003 * sin(19 * a - 42 * z)
            + 0.0035 * sin(z * 124 + 3 * a) * exp(-(((z - 1.117) / 0.05) ** 2))
        )
        return V(((w + h + wave) * s, -0.043 + 0.016 * p - (d + h + wave) * c, z))

    k.panel(
        "Doublet",
        k.silk,
        [[garment(a, z) for a in ring(126)] for z in span(74, 1.053, 1.494)],
        (17, 39),
        True,
        thick=0.006,
    )
    for s in (-1, 1):

        def strap(t, u, s=s):
            return garment(s * (0.428 + 0.319 * t + 0.11 * u), 1.123 + 0.327 * t, 0.008)

        k.panel(
            "Harness",
            k.hide,
            [[strap(t, u) for u in span(8, -1, 1)] for t in span(36)],
            (14, 4),
            flip=s < 0,
        )
        for u in (-0.83, 0.83):
            k.rim("Stitch", k.cloth, [strap(t, u) for t in span(32)], 0.00165)
        for z in (0.078, 0.13, 0.61, 0.66):
            k.stone("Rivet", k.sun, strap(z, 0), 0.0063)
        for z, m in [(1.158, k.cream), (1.128, k.cloth)]:
            k.panel(
                "Chevron",
                m,
                [
                    [
                        garment(s * a, z + 0.105 * a + u, 0.014)
                        for a in span(48, 0, 1.041)
                    ]
                    for u in span(4, 0, 0.033 if m == k.cream else 0.011)
                ],
                (2, 16),
                flip=s < 0,
            )
    cross(k, "Pectoral", lambda x, z: garment(x / 0.216, 1.285 + z, 0.0115), 0.069)
    k.bone = "neck_01"

    def gorget(a, t):
        s, c = sin(a), cos(a)
        r = 0.099 + 0.14 * (1 - t) ** 1.36
        return V(
            (
                r * s,
                -0.039 - (r - 0.005 * (1 - t)) * c + 0.012 * max(-c, 0) * (1 - t),
                1.351 + 0.175 * t + 0.09 * s * s * (1 - t),
            )
        )

    k.panel(
        "Gorget",
        k.dark,
        [[gorget(a, t) for a in ring(96)] for t in span(38)],
        (11, 36),
        True,
        thick=0.006,
    )
    for lo in (0, 0.28, 0.56):

        def plate(a, t, lo=lo):
            return gorget(a, lo + 0.286 * t) + V((sin(a), -cos(a), 0.76)) * (
                0.003 + 0.012 * (1 - t)
            )

        k.panel(
            "Lunette",
            k.steel,
            [[plate(a, t) for a in ring(96)] for t in span(11)],
            (4, 32),
            True,
            thick=0.003,
        )
        k.rim("Welt", k.sun, [plate(a, 0) for a in ring(96)], 0.0047, 32, True)
        for a in ring(20):
            k.stone("Rivet", k.sun, plate(a, 0.236), 0.0046)
    k.stone("Pectoral boss", k.sun, gorget(0, 0.227), 0.027, True)


def build(source, work, out):
    bpy.ops.wm.open_mainfile(filepath=str(source / "Spear.blend"))
    cage = fingerprint("M")
    scene = bpy.context.scene
    rig = bpy.data.objects["M.Rig"]
    body = bpy.data.objects["M.Body"]
    for item in list(scene.objects):
        if item.name.startswith(("Chest |", "Head |", "Spear •")) and not any(
            word in item.name for word in ("arming", "mail coif", "ash & ferrules")
        ):
            bpy.data.objects.remove(item, do_unlink=True)
    k = Kit()
    package(
        "04 • Vigil",
        rig,
        lambda: (portrait(k, body), helm(k), mantle(k), regalia(k), partisan(k)),
    )
    configure(scene, "HeraldPike")
    view(scene, (0.135, 0.041, 1.367), 6, 5, 2.962, 1190, 1760)
    scene.cycles.device = "CPU"
    bpy.context.preferences.filepaths.save_version = 0
    deps = bpy.context.evaluated_depsgraph_get()
    objs = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    stats = {
        "cage": cage,
        "parts": len(objs),
        "faces": sum(len(o.evaluated_get(deps).data.loop_triangles) for o in objs),
    }
    print(stats, flush=True)
    (work / "high.json").write_text(json.dumps(stats))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "HeraldPike.blend"), compress=True)
    extract(out, work, "HeraldPike")
    assert fingerprint("M") == cage
    fitted(work)
    for ext in [".npz", ".json"]:
        (work / ("HeraldPikeSource" + ext)).replace(work / ("SpearSource" + ext))
    (work / "cut.json").write_text(json.dumps(cuts))


def render(out, dest, draft=False):
    bpy.ops.wm.open_mainfile(filepath=str(out / "HeraldPike.blend"))
    scene = bpy.context.scene
    scene.cycles.samples = 3 if draft else 11
    for label, focus, a, h, scale, w, y in [
        ("", (0.135, 0.041, 1.367), 6, 5, 2.962, 1190, 1760),
        ("Face", (0, -0.06, 1.622), -17, 5, 0.714, 950, 1024),
        ("Rear", (0.142, 0.042, 1.383), 154, 9, 3.006, 1190, 1670),
    ]:
        view(scene, focus, a, h, scale, w, y)
        scene.render.resolution_percentage = 43 if draft else 100
        scene.render.filepath = str(dest / ("HeraldPike" + label + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    source, work, out = map(Path, args[:3])
    if "render" not in args:
        build(source, work, out)
    if "draft" in args or "render" in args:
        render(out, work if "draft" in args else out, "draft" in args)

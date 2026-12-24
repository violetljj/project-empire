"""Blender/Uv entry point. Run through commission.py."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + k))
    for k in ["jade", "banner", "oath", "guard", "court", "crown", "steeds"]
]
import numpy as np
from patterns import CATALOG, out, uid


def model(stage, role):
    import bpy
    import extract
    from forge import view

    if CATALOG[role][-1] == "mount":
        import courser

        courser.build(role)
        focus, zoom, angle = (0, -0.15, 1.44), 3.68, -53
    else:
        import watch

        watch.build(role, stage)
        focus, zoom, angle = (0, 0, 0.98), 2.39, -27
        if role == "Biao":
            focus, zoom, angle = (0, 0, 1.025), 2.48, -5
        elif role == "Yao":
            focus, zoom, angle = (-0.106, 0, 1.235), 2.713, -15
        elif role == "Ping":
            focus, zoom, angle = (0.081, 0, 0.982), 2.269, -24
    sc = bpy.context.scene
    sc.name = "玄曜皇朝 · " + CATALOG[role][1]
    sc.cycles.samples = 8
    sc.cycles.max_bounces = 3
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.film_transparent = True
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    view(sc, focus, angle, 6, zoom, 1050, 1280)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            x = area.spaces.active.region_3d
            x.view_location = focus
            x.view_distance = zoom
            x.view_rotation = sc.camera.rotation_euler.to_quaternion()
            area.spaces.active.overlay.show_overlays = False
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / (role + ".blend")), compress=True)
    extract.extract(out, stage, role)
    if CATALOG[role][-1] == "mount":
        for suffix in ["Source.json", "Source.npz"]:
            (stage / (role + suffix)).replace(stage / ("Shuo" + suffix))


def proof(stage, role):
    import bpy

    bpy.ops.wm.open_mainfile(filepath=str(out / (role + ".blend")))
    sc = bpy.context.scene
    if role in ["Yao", "Li", "Biao", "Gong"]:
        import watch_stage
        from mounted_proof import strike

        motion, _ = watch_stage.setup(stage, role)

        def stance(p, n, g, name, clip, t):
            g[g == "Armet • Face"] = "Iris"
            # Unlike the cropped runtime body, high contains covered thighs.
            # Do not feed the outer thigh into the glove's palm mask.
            g[(g == "M.Body") & (p[:, 2] < 0.816)] = "Lower | pelvis | lining"
            return motion.pose(p, n, g, watch_stage.names[role], clip, t)

        strike(stance, "idle", 0)
    if role == "Yu":
        from forge import view
        from mounted_draw import pose
        from mounted_proof import strike

        strike(pose, "attack", 0.5)
        view(sc, (0, -0.15, 1.44), 49, 5, 3.5, 1050, 1280)
    sc.render.filepath = str(out / (role + "Front.png"))
    sc.render.resolution_percentage = 83
    sc.cycles.samples = 5
    bpy.ops.render.render(write_still=True)


def atlas(stage, role):
    if CATALOG[role][-1] == "mount":
        import cage
        import shuo_stage

        cage.CUTS = {
            "Dragon": [650, 295, 180, 100, 90, 82] + [53] * 10,
            "Lock": [174, 143, 110, 92, 58, 55, 55],
            "Reed": [617, 110, 82, 82, 66, 66],
            "Fuse knot": [95] + [44] * 16,
            "Courier straps": [119, 108, 74, 74],
            "Cartridge": [104, 46, 41, 36],
            "Groom": [431, 217, 185, 124, 113, 109],
            "Felt": [311, 102, 81, 81],
            "Quiver": [311, 81, 81, 65],
            "Arrows": [74] * 12,
            "Knots": [58] * 6,
            "Swallow": [243, 139, 117, 76, 64],
            "Crane": [87] * 10,
            "Baggage": [227, 78, 66, 66],
            "Blanket": [236, 84, 76, 72],
            "Pilgrim": [193, 88, 88, 56],
            "shaft Horn": [860, 860, 212] + [44] * 10,
            "shaft Cord": [82] * 2,
            "shaft Dart": [256, 80] + [44] * 3,
            **cage.CUTS,
        }
        shuo_stage.atlas(stage)
    else:
        from watch_stage import atlas

        atlas(stage, role)


def bake(stage, role):
    if CATALOG[role][-1] == "mount":
        import issue
        import mounted_shot
        import shuo_stage

        if role == "Long":
            anim = mounted_shot
        elif role == "Yu":
            import mounted_draw as anim
        else:
            import edge as anim
        old = issue.joints

        def contacts(mesh, node):
            links = old(mesh, node)
            if role == "Yu":
                for name in np.unique(mesh["groups"]):
                    if name.startswith(("Lance", "Bridle", "M.Body", "Forearm")):
                        links[mesh["groups"] == name] = [34, 0]
            return links

        issue.joints = contacts
        shuo_stage.ID = uid(role)
        shuo_stage.pose = anim.pose
        shuo_stage.bake(stage)
    else:
        import watch_stage

        watch_stage.bake(stage, role)


if __name__ == "__main__":
    path, role, op = sys.argv[-3:]
    {"model": model, "proof": proof, "atlas": atlas, "bake": bake}[op](Path(path), role)

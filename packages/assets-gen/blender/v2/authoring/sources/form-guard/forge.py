"""Blender -b -t 6 --factory-startup --python-exit-code 1 -P forge.py -- <V2> <output>"""

import argparse
import json
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import armory
import fitting


def package(label, rig, make):
    before = set(bpy.data.objects)
    make()
    bpy.context.view_layer.update()
    objects = [o for o in bpy.data.objects if o not in before]
    if not objects:
        raise ValueError(label)
    group = bpy.data.collections.new(label)
    bpy.context.scene.collection.children.link(group)
    for o in objects:
        for old in list(o.users_collection):
            old.objects.unlink(o)
        group.objects.link(o)
    fitting.attach(objects, rig)


def view(scene, focus, a, tilt, scale, width, height):
    from math import cos, radians, sin, tan

    a = radians(a)
    cam = scene.camera
    cam.data.ortho_scale = scale
    cam.location = Vector(focus) + 5 * Vector((sin(a), -cos(a), tan(radians(tilt))))
    cam.rotation_euler = (Vector(focus) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = True


def configure(scene, role):
    archer = role == "Archer"
    scene.name = "Aegis • " + role
    focus = (0.04, -0.12, 0.97) if archer else (-0.09, -0.14, 1.199)
    view(scene, focus, -21 if archer else 21, 4, 2.1 if archer else 2.64, 1024, 1820)
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 18
    scene.cycles.max_bounces = 4
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            r = area.spaces.active.region_3d
            r.view_location = focus
            r.view_distance = 3.01 if archer else 3.64
            r.view_rotation = scene.camera.rotation_euler.to_quaternion()
    guide = bpy.data.texts.new("00 · " + role)
    guide.write(
        "圣盾王国 · V2 派生定姿原型。源人体保留原骨架、拓扑和形态键。衣甲按此体型量裁，装备以对应骨骼为父级；不是连续形变蒙皮。\n"
        "武器挂在 prop 骨。更换身形、姿态或重新启用底衣需要重新适配外套、遮罩和握持。01 说明仅适用于原始母模。"
    )


def build(opts, role):
    start = time.perf_counter()
    female = role == "Archer"
    sex = "F" if female else "M"
    body, rig, h = fitting.prepare(opts.base, sex)
    scene = bpy.context.scene
    fitted = time.perf_counter()
    if not opts.hands:
        import greaves
        import ranger
        import sentinel

        for key in [sex + ".Tailoring", sex + ".Finish"] + (
            [] if female else ["Chestnut | cap", "Chestnut | flow"]
        ):
            o = bpy.data.objects[key]
            o.hide_set(True)
            o.hide_render = True
        package("01 • Gambeson & insignia", rig, lambda: (ranger if female else sentinel).outfit(body, rig))
        package("02 • Skirts, belt & boots", rig, lambda: greaves.outfit(body, rig, female))
    fitting.glove(body, rig, female, not opts.hands)
    package("03 • Armory", rig, lambda: (armory.bow if female else armory.spear)(h))
    configure(scene, role)
    built = time.perf_counter()
    if opts.hands:
        for a in [-57, 28, 135]:
            view(scene, h, a, 14, 0.245, 448, 448)
            scene.cycles.samples = 5
            scene.render.filepath = str(opts.out / f"{role}_hand_{a}.png")
            bpy.ops.render.render(write_still=True)
        return
    bpy.ops.wm.save_as_mainfile(filepath=str(opts.out / (role + ".blend")), compress=True)
    elapsed = time.perf_counter()
    stats = {
        "load_pose": fitted - start,
        "tailor": built - fitted,
        "save": elapsed - built,
        "total": elapsed - start,
    }
    print("ASSEMBLY", role, stats, flush=True)
    (opts.out / (role + "_time.json")).write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--roles", nargs="+", choices=["Spear", "Archer"], default=["Spear", "Archer"])
    p.add_argument("--hands", action="store_true")
    opts = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    opts.out.mkdir(exist_ok=True, parents=True)
    for role in opts.roles:
        build(opts, role)

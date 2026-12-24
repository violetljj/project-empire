"""Build timed, editable, posed sculpture masters. Inspection reads only saved scenes."""

import argparse
import importlib
import json
import sys
from pathlib import Path
from time import perf_counter as clock

import bpy
from mathutils import Vector as V

root = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(p) for p in [root, root.parent / "form-guard", root.parent / "form-study"]]
from fitting import attach
from forge import view


def collect(label, objects):
    group = bpy.data.collections.new(label)
    bpy.context.scene.collection.children.link(group)
    for ob in objects:
        for other in list(ob.users_collection):
            other.objects.unlink(ob)
        group.objects.link(ob)
    return group


def camera(role, yaw, height, mode):
    mounted = role in ("Knight", "Tack", "Bay")
    side = role == "Warden"
    focus = (0, -0.18, 1.49) if mounted else (-0.025, -0.14, 0.93)
    scale = 3.43 if mounted else 2.03
    aspect = 1 if mounted else (0.79 if side else 0.65)
    tilt = 3
    if role == "Bay":
        focus = (0, -0.185, 1.14)
        scale = 3.26
        aspect = 1
    if mode == "head":
        scale = 1.42 if mounted else 0.83
        aspect = 1
        focus = (0, -0.27, 2.17) if mounted else (0, -0.124, 1.475)
        tilt = 5
    if mode == "field":
        scale = 3.87 if mounted else 2.24
        aspect = 1 if mounted else 0.77
        tilt = 39
    if mode == "plan":
        scale = 3.4
        focus = (0, -0.21, 1.38)
        aspect = 1
        tilt = 89.999
    view(bpy.context.scene, focus, yaw, tilt, scale, round(height * aspect), height)
    if mode == "plan":
        cam = bpy.context.scene.camera
        cam.location = V(focus) + (cam.location - V(focus)).normalized() * 6
    return focus


def make(role, opt):
    start = clock()
    source = importlib.import_module(role.lower())
    _body, rig = source.build(opt.base)
    sc = bpy.context.scene
    if role == "Warden":
        parts = [
            o
            for o in sc.objects
            if o.type == "MESH" and not o.hide_render and o.name not in ["M.Body", "Iris", "Brow"]
        ]
        attach(parts, rig)
        collect("01 • Gate watch", parts)
    sc.name = "Aegis • " + role
    sc.render.image_settings.color_mode = "RGBA"
    sc.cycles.max_bounces = 5
    sc.cycles.samples = 24
    focus = camera(role, {"Knight": 59, "Warden": -12, "Levy": -8}[role], 1640, "hero")
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.overlay.show_overlays = False
            r = space.region_3d
            r.view_location = focus
            r.view_distance = 4.28 if role == "Knight" else 2.92
            r.view_rotation = sc.camera.rotation_euler.to_quaternion()
    guide = bpy.data.texts.new("00 • " + role)
    guide.write(
        "圣盾王国 / FORM II · 定姿高模。人体保留绑定与形态键。衣甲为定姿裁制，非动画蒙皮。摄影机与柔光箱已设置。"
    )
    built = clock()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(opt.out / (role + ".blend")), compress=True)
    end = clock()
    report = {"assemble": built - start, "save": end - built, "total": end - start}
    (opt.out / (role + "_time.json")).write_text(json.dumps(report, indent=2))
    print("MADE", role, report, flush=True)


def render(role, angles, opt):
    path = opt.out / "proofs"
    path.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(opt.out / (("Knight" if role == "Bay" else role) + ".blend")))
    sc = bpy.context.scene
    if role == "Bay":
        for o in sc.objects:
            if o.type == "MESH" and o not in bpy.data.collections["02 • Courser"].objects.values():
                o.hide_render = True
    if not opt.cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == "OPTIX"
        assert any(d.use for d in prefs.devices)
        sc.cycles.device = "GPU"
    sc.cycles.use_denoising = True
    sc.cycles.samples = opt.samples
    sc.render.use_persistent_data = True
    for key in angles:
        before = clock()
        mode = {"h": "head", "p": "field", "t": "plan"}.get(key[0], "hero")
        camera(role, float(key.lstrip("hptrlfb")), opt.height, mode)
        if key[0] == "b":
            view(sc, (0, -1.135, 1.88), float(key[1:]), 4, 0.94, opt.height, opt.height)
        if key[0] in "rlf":
            rig = bpy.data.objects["M.Rig"]
            target = "foot_l" if key[0] == "f" else "middle_01_" + key[0]
            center = rig.matrix_world @ rig.pose.bones[target].head
            view(
                sc, center, float(key[1:]), 12, 0.395 if key[0] == "f" else 0.235, opt.height, opt.height
            )
        dest = path / (role + "_" + key + ".png")
        sc.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        print("SHOT", role, key, round(clock() - before, 3), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--make", nargs="+", default=[])
    p.add_argument("--poses", nargs="+", default=[])
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--samples", type=int, default=6)
    p.add_argument("--cpu", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out.mkdir(exist_ok=True, parents=True)
    for role in args.make:
        make(role, args)
    for spec in args.poses:
        name, *keys = spec.split(":")
        render(name, keys, args)

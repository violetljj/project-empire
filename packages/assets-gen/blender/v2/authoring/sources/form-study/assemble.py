"""Assemble standalone, editable character documents and their review meshes."""

import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import complexion
import display
import garment
import posture
import visage
from scaffold import OUT, build, carry_head


def rig_studio(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1120
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Limestone")
    scene.world.color = (0.265, 0.26, 0.27)
    scene.render.film_transparent = True
    target = Vector((0, -0.04, 1.00))

    def place(ob, p):
        scene.collection.objects.link(ob)
        ob.location = Vector(p)
        ob.rotation_euler = (target - ob.location).to_track_quat("-Z", "Y").to_euler()
        ob.hide_set(True)

    for name, p, w, tone, size in [
        ("Day", (-2.1, -3, 3.65), 245, (1, 0.862, 0.71), 2.4),
        ("Fill", (2, -2, 1.8), 85, (0.74, 0.838, 1.0), 2.3),
        ("Bounce", (0.8, 1.45, 2.9), 198, (1, 0.882, 0.712), 1.8),
    ]:
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.energy = w
        lamp.shape = "DISK"
        lamp.color = tone
        lamp.size = size
        place(bpy.data.objects.new(name, lamp), p)
    lens = bpy.data.cameras.new("Study")
    lens.type = "ORTHO"
    lens.ortho_scale = 2.26
    scene.camera = bpy.data.objects.new("Study", lens)
    place(scene.camera, (1.65, -5, 1.24))


def assemble(sex):
    edition = int(os.environ.get("FORM_EDITION", "2"))
    if edition not in (1, 2):
        raise ValueError("Expected FORM_EDITION 1 or 2")
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = "Empire / " + sex
    body, rig = build(sex, edition=edition)
    complexion.paint(body, sex == "F")
    posture.mount(rig, sex)
    if edition == 2:
        import drape
        import patina
        import portrait

        patina.shade(body, sex == "F")
        clothes = drape.dress(body, rig)
        face = portrait.finish(body, rig, sex == "F")
    else:
        clothes = garment.dress(body, rig)
        face = visage.finish(body, rig, sex == "F")
    carry_head(body, face)
    detail = body.modifiers.new("Sculpt | smooth surface", "SUBSURF")
    detail.levels = 1
    detail.render_levels = 2
    posture.animate(rig, body, edition=edition)
    rig["Height_cm"] = 178.0 if sex == "M" else 167.0
    rig.id_properties_ui("Height_cm").update(
        min=148.0, max=207.0, description="Barefoot height, centimetres"
    )
    for axis in range(3):
        drive = rig.driver_add("scale", axis).driver
        var = drive.variables.new()
        var.name = "stature"
        var.targets[0].id = rig
        var.targets[0].data_path = '["Height_cm"]'
        drive.expression = "stature / " + str(rig["Height_cm"])
    rig_studio(scene)
    print("Author", sex, round(time.monotonic() - start, 2), flush=True)
    if not os.environ.get("FORM_NO_WEB"):
        display.export(body, rig, clothes + face, sex)
    scene.frame_set(1)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "CENTIMETERS"
    guide = bpy.data.texts.new("01 · 使用说明")
    guide.write(
        "选择 "
        + sex
        + ".Body → 数据属性 → 形态键。power 精壮，lean 清瘦，stout 厚实，veteran 年长体态。单键 0 到 1。衣样自动跟随。\n"
        "选择 "
        + sex
        + ".Rig → 物体属性 → 自定义属性 Height_cm 设定基准身高。Alt+Z 透视；Shift+Alt+Z 切换叠加层。\n"
        "帧 1 站立，31 提步，61 负重手势，91 上举。仅试姿，不是走路循环。切到骨架 Rest Position 可查看绑定姿势。\n"
        "换装时一起处理 Tailoring · lining 遮罩。请勿破坏身体顶点顺序。挂点 prop_l / prop_r / pack / belt / crown。"
    )
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    body.active_shape_key_index = 1
    for area in bpy.context.screen.areas:
        space = area.spaces.active
        if area.type == "VIEW_3D":
            space.region_3d.view_location = Vector((0, -0.05, 0.90))
            space.region_3d.view_distance = 2.85
            space.region_3d.view_rotation = Vector((-0.3, 1, -0.08)).to_track_quat("-Z", "Y")
            space.region_3d.view_perspective = "ORTHO"
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
        elif area.type == "PROPERTIES":
            space.context = "DATA"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (sex + ".blend")), compress=True)
    print("Built", sex, round(time.monotonic() - start, 2), flush=True)


for sex in os.environ.get("FORM_SEX", "MF"):
    assemble(sex)

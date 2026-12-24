"""One named V2 high master per order. Quantization stays in the staging pass."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ordos import ART, HERD, HERE

sys.path[:0] = [
    str(HERE.parent / ("form-" + d))
    for d in ("jade", "banner", "oath", "guard", "frontier", "court")
]
import bpy
from extract import extract
from forge import view
from works import collect


def dress(unit, stage):
    import cavalier_horse
    import deel
    import destrier
    import fitting
    import shuo
    import tack
    import trappings

    body, rig = shuo.pose()
    before = set(bpy.data.objects)
    feet, mats = deel.clothe(unit, rig, body)
    k = deel.k
    if unit.tool == "bow":
        from mounted_draw import bow_model

        bow_model(deel.roan, k.gilt, k.iron, k.dark, deel.accent)
    elif unit.tool == "gun":
        from mounted_shot import gun

        gun(deel.roan, k.gilt, k.iron, k.dark, deel.wine)
    else:
        from falchion import equip

        equip(unit)
    costume = set(bpy.data.objects) - before
    fitting.attach(list(costume), rig)
    collect("01 · " + unit.title, costume)
    before = set(bpy.data.objects)
    if unit.mount == "camel":
        import bactrian

        bactrian.build(feet)
    else:
        destrier.build()
        trappings.groom(unit)
        cavalier_horse.bridle(mats)
        tack.saddle(feet)
        trappings.trim(unit)
        trappings.extras(unit)
    collect("02 · " + unit.emblem, set(bpy.data.objects) - before)
    scene = bpy.context.scene
    scene.name = "苍穹汗国 · " + unit.title
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 4
    scene.render.image_settings.color_mode = "RGBA"
    height = 4.24 if unit.tool in ("spear", "banner") else 3.45
    view(scene, (0, -0.143, 0.48 * height), -56, 6, height, 1600, 1700)
    bpy.context.preferences.filepaths.save_version = 0
    n = sum(
        len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.loop_triangles)
        for o in scene.objects
        if o.type == "MESH" and not o.hide_render
    )
    print("MASTER", unit.asset, n, flush=True)
    bpy.ops.wm.save_as_mainfile(
        filepath=str(ART / (unit.code + ".blend")), compress=True
    )
    extract(ART, stage, unit.code)


def proof(unit, stage):
    import mounted_proof
    from stage_ordos import motion

    bpy.ops.wm.open_mainfile(filepath=str(ART / (unit.code + ".blend")))
    if unit.tool == "bow":
        mounted_proof.strike(motion(unit).pose, "attack", 0.476)
    elif unit.tool in ("gun", "sabre"):
        mounted_proof.strike(motion(unit).pose, "idle", 0.0)
    scene = bpy.context.scene
    height = 4.83 if unit.tool in ("spear", "banner") else 3.62
    angle = (36 if unit.code == "Falcon" else -51) if unit.tool == "bow" else -54
    if unit.mount == "camel":
        angle = 52
    elif unit.code == "Wolf":
        angle = -81
    view(scene, (0, -0.18, height * 0.445), angle, 6, height, 854, 898)
    scene.cycles.samples = 4
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.filepath = str(ART / (unit.code + "Front.png"))
    bpy.ops.render.render(write_still=True)


stage, action, code = sys.argv[-3:]
globals()[action](next(u for u in HERD if u.code == code), Path(stage))

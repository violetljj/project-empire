"""Render the editable docs without touching the saved light setup."""

import math
import os
from pathlib import Path

import bpy
from mathutils import Vector

out = Path(os.environ["FORM_OUT"])
dest = out / os.environ.get("FORM_DIR", "proof")
dest.mkdir(exist_ok=True)
for job in os.environ.get("FORM_JOBS", "M,0,1 F,0,1").split():
    sex, view, frame, *rest = job.split(",")
    bpy.ops.wm.open_mainfile(filepath=str(out / (sex + ".blend")))
    scene = bpy.context.scene
    body = bpy.data.objects[sex + ".Body"]
    assert bpy.data.objects[sex + ".Tailoring"].visible_get()
    if rest and rest[0] != "base":
        body.data.shape_keys.key_blocks[rest[0]].value = 1
    scene.frame_set(int(frame))
    cam = scene.camera
    size = int(os.environ.get("FORM_RES", "660"))
    scene.cycles.samples = int(os.environ.get("FORM_SAMPLES", "4"))
    scene.render.resolution_y = size
    scene.render.resolution_x = round(size * 0.64)
    focus = Vector((0, -0.04, 0.917))
    cam.data.ortho_scale = 1.93
    if view.startswith("h"):
        focus = Vector((0, -0.050, 1.635 if sex == "M" else 1.53))
        scene.render.resolution_x = size
        cam.data.ortho_scale = 0.375
        view = view[1:]
    if view.startswith("w"):
        rig = bpy.data.objects[sex + ".Rig"]
        focus = (rig.pose.bones["hand_l"].head + rig.pose.bones["middle_03_l"].tail) * 0.5
        scene.render.resolution_x = size
        cam.data.ortho_scale = 0.294
        view = view[1:]
    a = math.radians(float(view))
    pitch = math.radians(float(os.environ.get("FORM_PITCH", "0")))
    cam.location = focus + Vector(
        (math.sin(a) * 5, -math.cos(a) * 5, 5.0 * math.tan(pitch) if pitch else 0.035)
    )
    cam.rotation_euler = (focus - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(dest / (job.replace(",", "_") + ".png"))
    bpy.ops.render.render(write_still=True)

"""Three line infantry on the original anatomical rig, with their issued equipment and clips."""

from pathlib import Path
import sys

import bmesh
import bpy

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_core_spearman_motion import march as pike_march, retain_other_actions
from task269_militia import march as sword_march, resample_walk
from task269_sources import _read_blob, motion_source
from villagers import aegis_infantry
from villagers.body import select
from villagers.build import fit_rig, mark_aegis_grips, verify
from villagers.motion import MOTION_FPS, _read_clips, retarget_villager


REFERENCE = "f379b9d71926493e2a12290e8bbcd6cb44c0c9c2"
COMMON = ("idle", "walk", "run", "attack", "death")


def dress_west(base, rig, identity, scratch):
    mark_aegis_grips(rig, identity)
    model = aegis_infantry.dress(base, rig, identity, scratch)
    team = model.data.materials.find("MAT_TEAM_COLOR")
    # Preserve the dark side gores, mail sleeves and cross. Give the two broad
    # front/back panels of the tabard the same livery as the imported shield.
    for face in model.data.polygons:
        x, y, z = face.center
        if (model.data.materials[face.material_index].name.startswith("Slate campaign wool")
                and abs(x) < .165 and abs(y-.025) > .08 and .66 < z < 1.49):
            face.material_index = team
    return model


def finish_skin(model, rig):
    rig.data.pose_position = "REST"
    edit = bmesh.new()
    edit.from_mesh(model.data)
    # The belt's horizontal inner returns are sandwiched in the waisted tunic.
    tucked = []
    for f in edit.faces:
        mat = model.data.materials[f.material_index].name
        point = f.calc_center_median()
        if (mat == "Soldier fitted cloth and iron" and abs(point.x) < .26
                and all(.995 < v.co.z < 1.088 for v in f.verts) and abs(f.normal.z) > .68):
            tucked.append(f)
    bmesh.ops.delete(edit, geom=tucked, context="FACES")
    bmesh.ops.triangulate(edit, faces=[f for f in edit.faces if len(f.verts) > 3])
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()
    for mat in model.data.materials:
        mat.use_backface_culling = True


def build_unit(identity, raw_dir, threads):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    donor = motion_source(identity, raw_dir)
    reference = raw_dir / (identity + "-released.glb")
    reference.write_bytes(_read_blob(REFERENCE, f"packages/assets-gen/blender/v2/authoring/desktop/{identity}.glb"))
    bpy.ops.wm.open_mainfile(filepath=str(HERE / "authoring/human-base-male.blend"), load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode, scene.render.threads, scene.render.fps = "FIXED", threads, MOTION_FPS
    base = bpy.data.objects["Human base surface"]
    rig = base.parent
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    motions, hips = _read_clips(donor, scene, names=("walk",), feet_only=True)
    motions["walk"] = resample_walk(motions["walk"])
    scene.frame_set(1)
    east = identity.endswith("steppe_nomad")
    pike = identity.startswith("v2_spearman_")
    if east:
        from task269_line_steppe import dress
        model = dress(base, rig, pike, raw_dir)
    else:
        model = dress_west(base, rig, identity, raw_dir)
    model.name = identity
    finish_skin(model, rig)
    fit_rig(model, rig)
    mask = raw_dir / (identity + "-ao.png")
    bake_scene_geometry(model, mask, resolution=512, ao_strength=.65)
    attach_geometry_ao(model, mask)
    rig.data.pose_position = "POSE"
    retarget_villager(rig, model, donor, clips=(motions, hips), names=("walk",), feet_only=True)
    if pike:
        pike_march(rig, model)  # 2.00 tiles/s
    else:
        sword_march(rig)  # 1.84 tiles/s
    select(model, rig)
    pack_png_textures(768)
    path = raw_dir / (identity + ".glb")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
        export_vertex_color="NONE", export_tangents=True, export_yup=True, export_skins=True,
        export_force_sampling=True, export_animation_mode="ACTIONS", export_anim_slide_to_zero=True)
    retain_other_actions(path, reference)
    clips = (*COMMON, "brace") if pike else COMMON
    print("[line infantry]", verify(path, identity, clips, "CoatBinding" if east else "ShieldFace"), flush=True)
    return path

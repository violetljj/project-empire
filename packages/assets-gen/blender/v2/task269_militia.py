"""Aegis levy: an open linen hood, a quilted jack and fitted short sword and shield."""

import argparse
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector


V2 = Path(__file__).resolve().parent
sys.path[:0] = [str(V2), str(V2.parent)]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_sources import motion_source
from villagers import aegis_infantry as clothes
from villagers.aegis_infantry_gear import fitted_arms
from villagers.body import head_proportions, merge, select
from villagers.build import fit_rig, verify
from villagers.motion import (
    MOTION_FPS, SIDES, UP, _curve_interpolation, _place_end, _read_clips,
    retarget_villager,
)
from villagers.workwear_parts import surface_tree


ID = "v2_militia_west_europe"
CLIPS = ("idle", "walk", "run", "attack", "death")
THIN_MATERIALS = set()
# 92 millitiles/tick at 20 Hz, unmodified Move. One same-foot cycle, sampled at 30 Hz.
SPEED = 1.84
WALK_INTERVALS = 12
STANCE = .50


def compact_arms(arms):
    """Keep the common grips; scale all four shield layers in the same hand-space frame."""
    grips = {part["grip_side"]: Vector(part["grip_point"]) for part in arms if "grip_side" in part}
    for part in arms:
        sword = part.vertex_groups.get("Hand.R") is not None
        pivot = grips["R" if sword else "L"]
        scale = .87 if sword else .84
        for vertex in part.data.vertices:
            vertex.co = pivot + scale * (vertex.co - pivot)
        if "grip_radius" in part:
            part["grip_radius"] *= scale
        part.data.update()


def shoulder_yoke(coat, canvas):
    """The short wool shoulder facing covers the sleeve heads; no heavy surcoat skirt."""
    edit = bmesh.new()
    edit.from_mesh(coat.data)
    bmesh.ops.delete(edit, geom=[f for f in edit.faces if f.calc_center_median().z < 1.341], context="FACES")
    edit.to_mesh(coat.data)
    edit.free()
    coat.data.update()
    coat.data.materials[1] = canvas
    for face in coat.data.polygons:
        face.material_index = int(face.center.z < 1.365)


def dress(base, rig):
    rig.data.pose_position = "REST"
    for vertex in base.data.vertices:
        vertex.co = head_proportions(vertex.co)
    base.data.update()
    soldier = clothes.wardrobe("soldier-workwear.blend", ("01 Gambeson", "03 Surcoat", "04 Trousers"), rig)
    village = clothes.wardrobe("aegis-villager-workwear.blend", ("01 Hood", "06 Boots"), rig)
    pads = soldier["01 Gambeson"]
    jacket = next(p for p in pads if "padded body" in p.name)
    coat, belt, crest = (next(p for p in soldier["03 Surcoat"] if kind in p.name)
                         for kind in ("slit dyed", "waist strap", "cross decal"))
    donor, chest, neck, rib = clothes.donor_stations(base, rig)
    clothes.seat_sleeves(rig, donor, rib, [p for p in pads if p != jacket], [])
    clothes.cinch_belt(belt, surface_tree(coat), surface_tree(jacket))
    clothes.pad_tone("spearman", pads)
    cowl = village["01 Hood"][0]
    cowl.data.materials[0] = clothes.dyed_fabric(cowl.data.materials[0], "Levy hood · smoked russet", (.63,.50,.43))
    skin = clothes.visible_skin(base, "archer")
    arms = fitted_arms(crest.data.materials[0])
    compact_arms(arms)
    clothes.seat_coat(coat, donor, chest, neck, pads)
    canvas = next(p for p in arms if "continuous dyed canvas" in p.name)
    shoulder_yoke(coat, canvas.data.materials[0])
    clothes.seat_gear_grips(skin, rig, arms)
    # The levy has no mail or long dyed military surcoat. Keep its own leather belt and
    # prune the trousers enclosed by the longer quilt; the exposed cuffs remain modelled.
    hose = soldier["04 Trousers"]
    hip = next(p for p in hose if "waist and seat" in p.name)
    clothes.prune_lining(hip, [jacket], 1.05)
    for obj in (base, crest):
        bpy.data.objects.remove(obj, do_unlink=True)
    objects = [*pads, coat, belt, *hose, cowl, *village["06 Boots"], *arms, skin]
    for obj in objects:
        obj.parent = rig
    joined = merge(objects)
    joined.name = ID
    clothes.use_team_material(joined)
    edit = bmesh.new()
    edit.from_mesh(joined.data)
    bmesh.ops.triangulate(edit, faces=[face for face in edit.faces if len(face.verts) > 3])
    edit.to_mesh(joined.data)
    edit.free()
    joined.data.update()
    for material in joined.data.materials:
        material.use_backface_culling = True
    return joined


def resample_walk(frames):
    """Retain the historic walk's torso, arms and facing while changing its cadence."""
    result = []
    # The importer can produce an extra held frame at either end of the donor clip.
    for tick in range(WALK_INTERVALS + 1):
        at = (len(frames) - 1) * tick / WALK_INTERVALS
        left = int(at)
        a, b = frames[left], frames[min(left + 1, len(frames) - 1)]
        t = at - left
        pose = {}
        for name, (rot, loc, scale) in a[1].items():
            other_rot, other_loc, other_scale = b[1][name]
            pose[name] = (rot.slerp(other_rot,t), loc.lerp(other_loc,t), scale.lerp(other_scale,t))
        contact = {side: a[2][side] * (1-t) + b[2][side] * t for side in SIDES}
        result.append((tick + 1, pose, contact))
    return result


def ankle_offset(phase):
    travel = SPEED * WALK_INTERVALS / MOTION_FPS
    reach = .5 * travel * STANCE
    if phase <= STANCE:
        return -reach + travel * phase, 0.
    swing = (phase - STANCE) / (1 - STANCE)
    # A cycloidal return starts and finishes with stance velocity (no pop at foot-off).
    y = reach + travel * (1-STANCE) * swing - travel * (swing - sin(tau*swing)/tau)
    return y, .058 * sin(pi*swing)**2


def march(rig):
    scene = bpy.context.scene
    anim = rig.animation_data
    strip = anim.nla_tracks["walk"].strips[0]
    anim.action, anim.action_slot = strip.action, strip.action_slot
    root = rig.pose.bones["Root"]
    local_up = root.bone.matrix_local.to_quaternion().inverted() @ UP
    legs = {side: tuple(rig.pose.bones[f"{k}.{side}"] for k in ("Thigh","Shin","Foot")) for side in SIDES}
    rest = {side: leg[-1].bone.head_local.copy() for side,leg in legs.items()}
    contacts = []
    for tick in range(WALK_INTERVALS + 1):
        frame = tick + 1
        scene.frame_set(frame)
        targets, hip_limits = {}, []
        for side, (thigh, shin, foot) in legs.items():
            phase = (tick / WALK_INTERVALS + (.5 if side == "L" else 0.)) % 1
            back, lift = ankle_offset(phase)
            ankle = rest[side] + Vector((0, back, lift))
            targets[side] = ankle
            reach = (shin.head - thigh.head).length + (foot.head - shin.head).length - .003
            d = thigh.head - ankle
            available_z = sqrt(max(0., reach*reach - d.x*d.x - d.y*d.y))
            hip_limits.append(root.head.z + available_z - d.z)
        bob = .007 * (1 - cos(2*tau*tick/WALK_INTERVALS))
        contacts.append((targets, min(hip_limits), bob))
    # The original slow walk used a much shorter stride. Fit one continuous pelvis arc
    # under *both* legs' reach instead of allowing the root to bounce between IK limits.
    floor = min(limit - bob for _, limit, bob in contacts)
    for frame, (targets, _, bob) in enumerate(contacts, 1):
        scene.frame_set(frame)
        root.location += local_up * (floor + bob - root.head.z)
        root.keyframe_insert("location", frame=frame, group="Root")
        bpy.context.view_layer.update()
        for side, leg in legs.items():
            _place_end(leg, targets[side], pole=Vector((0,-1,.05)), end_rotation=leg[-1].bone.matrix_local.to_quaternion())
            for bone in leg:
                bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
    _curve_interpolation(anim)
    anim.action = None


def build(raw_dir, threads):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    donor = motion_source(ID, raw_dir)
    bpy.ops.wm.open_mainfile(filepath=str(V2/"authoring/human-base-male.blend"), load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode, scene.render.threads = "FIXED", threads
    scene.render.fps = MOTION_FPS
    base = bpy.data.objects["Human base surface"]
    rig = base.parent
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    clips, hips = _read_clips(donor, scene, names=CLIPS, feet_only=True)
    clips["walk"] = resample_walk(clips["walk"])
    scene.frame_set(1)
    body = dress(base, rig)
    fit_rig(body, rig)
    # A hood is lower than the army's closed helm. Keep the relaxed hood crown in the
    # same 0.70–0.80-tile band as the village and other western infantry.
    scale = Matrix.Scale(1.055, 4)
    for obj in (body, rig):
        obj.data.transform(scale)
    for key in ("right_grip_point", "left_grip_point"):
        rig[key] = tuple(scale @ Vector(rig[key]))
    mask = raw_dir / "militia-ao.png"
    bake_scene_geometry(body, mask, resolution=512, ao_strength=.65)
    attach_geometry_ao(body, mask)
    rig.data.pose_position = "POSE"
    retarget_villager(rig, body, donor, clips=(clips,hips), names=CLIPS, feet_only=True)
    march(rig)
    select(body, rig)
    pack_png_textures(768)
    path = raw_dir / (ID + ".glb")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_vertex_color="NONE", export_tangents=True, export_yup=True, export_skins=True,
                              export_force_sampling=True, export_animation_mode="ACTIONS", export_anim_slide_to_zero=True)
    print("[militia]", verify(path, ID, CLIPS, "ShieldFace"), flush=True)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    build(args.raw_dir, args.threads)

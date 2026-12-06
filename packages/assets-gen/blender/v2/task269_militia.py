"""Aegis levy: a cross surcoat over quilt, a linen hood and a fitted short sword and shield."""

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
WALK_INTERVALS = 20
STANCE = .30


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


def strip_belt_lining(belt):
    # The fitted leather sits against the coat. Only the outer strap and its upper welt
    # read in a top-down view; remove the concealed return instead of thinning the figure.
    edit = bmesh.new()
    edit.from_mesh(belt.data)
    hidden = []
    for face in edit.faces:
        p = face.calc_center_median()
        outward = Vector((p.x, p.y-.03, 0)).normalized()
        if face.normal.dot(outward) < -.35 or face.normal.z < -.65:
            hidden.append(face)
    bmesh.ops.delete(edit, geom=hidden, context="FACES")
    edit.to_mesh(belt.data)
    edit.free()


def share_dyed_wool(coat, canvas):
    # Keep the shield UVs inside the same woven swatch. Its standalone fitted
    # face originally covers a whole image; using those UVs directly on the
    # garment atlas would paint streaks of neighbouring leather and steel on it.
    uv = coat.data.uv_layers.active.data
    wool = [uv[i].uv.copy() for f in coat.data.polygons if f.material_index == 1 for i in f.loop_indices]
    lo = Vector(tuple(min(p[i] for p in wool) for i in (0,1)))
    hi = Vector(tuple(max(p[i] for p in wool) for i in (0,1)))
    panel = canvas.data.uv_layers.active.data
    bounds = [(min(v.uv[i] for v in panel), max(v.uv[i] for v in panel)) for i in (0,1)]
    for v in panel:
        u,w = ((v.uv[i] - a) / (b-a) for i,(a,b) in enumerate(bounds))
        v.uv = (lo.x + (.33+.25*u)*(hi.x-lo.x), lo.y + (.30+.41*w)*(hi.y-lo.y))
    canvas.data.materials[0] = coat.data.materials[1]
    for face in coat.data.polygons:
        face.material_index = 1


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
    old_shell = surface_tree(coat)
    clothes.pad_tone("spearman", pads)
    cowl = village["01 Hood"][0]
    cowl.data.materials[0] = clothes.dyed_fabric(cowl.data.materials[0], "Levy hood · smoked russet", (.63,.50,.43))
    skin = clothes.visible_skin(base, "archer")
    arms = fitted_arms(crest.data.materials[0])
    compact_arms(arms)
    clothes.shortened(coat, .78, .08)
    clothes.seat_coat(coat, donor, chest, neck, pads)
    clothes.fit_split_hem(coat, rig)
    clothes.cinch_belt(belt, old_shell, surface_tree(coat))
    strip_belt_lining(belt)
    clothes.set_chest_cross(crest, coat)
    canvas = next(p for p in arms if "continuous dyed canvas" in p.name)
    share_dyed_wool(coat, canvas)
    clothes.seat_gear_grips(skin, rig, arms)
    # Only the collar and sleeve openings expose quilt. Don't draw another torso
    # or the seat of the trousers beneath the solid, vented surcoat.
    hose = soldier["04 Trousers"]
    hip = next(p for p in hose if "waist and seat" in p.name)
    clothes.prune_lining(hip, [jacket, coat], 1.05)
    for leg in (p for p in hose if p != hip):
        clothes.prune_lining(leg, [coat], .88)
    clothes.prune_lining(jacket, [coat], 1.50)
    bpy.data.objects.remove(base, do_unlink=True)
    objects = [*pads, coat, belt, crest, *hose, cowl, *village["06 Boots"], *arms, skin]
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
    # Match stance velocity at either end, rolling gently out of it during recovery.
    arch = sin(pi*swing)
    roll = travel*(1-STANCE) * sin(tau*swing)/tau * (1-arch)**4
    return reach*cos(pi*swing) + roll, .089 * arch**1.25


def carry_at_jog(rig, phase):
    """Hug the shield to the left flank; let the short sword arm counter the stride."""
    chest = rig.pose.bones["Chest"]
    bind_to_torso = chest.matrix @ chest.bone.matrix_local.inverted()
    for side, sign in (("L", 1), ("R", -1)):
        arm = tuple(rig.pose.bones[f"{name}.{side}"] for name in ("Arm", "Fore", "Hand"))
        hand = arm[-1].bone.head_local.copy()
        sway = sin(tau*phase) * (.006 if side == "L" else -.022)
        hand += Vector((-.021*sign, -.065+sway, .028 if side == "L" else .020))
        _place_end(arm, bind_to_torso @ hand, pole=Vector((.20*sign,.25,-1)))
        for bone in arm:
            bone.keyframe_insert("rotation_quaternion", frame=bpy.context.scene.frame_current, group=bone.name)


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
        bob = .007 * (1 - cos(2*tau*(tick/WALK_INTERVALS - STANCE/2)))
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
        carry_at_jog(rig, (frame-1)/WALK_INTERVALS)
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

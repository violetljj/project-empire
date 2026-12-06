"""Four authored ranged infantry; gameplay stats remain in the desktop content pack."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Vector

import task269_archer_west as west
import task269_core_archer as archer
from task269_b5_kit import field_kit, prune_weapon, royal_badge
from task269_b5_motion import cradle
from task269_militia import resample_walk, march as levy_march
from task269_skirmisher_motion import fit_walk
from villagers.aegis_infantry_gear import palm


IDS = {
    "v2_heavy_crossbowman_west_europe",
    "v2_heavy_crossbowman_steppe_nomad",
    "v2_hand_cannoneer_west_europe",
    "v2_royal_longbowman_west_europe",
}


def royal_dress(body, rig, identity, scratch):
    model = west.dress(body, rig, identity, scratch)
    bow = next(i for i,m in enumerate(model.data.materials) if m.name.startswith("Steppe composite bow"))
    points = {i for f in model.data.polygons if f.material_index == bow for i in f.vertices}
    strings = {model.vertex_groups[n].index for n in ("UpperString","LowerString")}
    center = Vector(rig["bow_grip_point"])
    for v in model.data.vertices:
        if v.index in points or any(g.group in strings for g in v.groups):
            v.co.z = center.z + (v.co.z-center.z)*1.115
    model.data.update()
    return model


def royal_livery(model, rig):
    return [*west.west_livery(model,rig), royal_badge(rig)]


def field_dress(body, rig, identity, scratch):
    steppe = identity.endswith("steppe_nomad")
    gun = "cannoneer" in identity
    if steppe:
        model = archer.steppe_infantry.dress(body,rig,archer.ID,scratch)
        added = archer.steppe_livery(model,rig)
    else:
        model = west.dress(body,rig,identity,scratch)
        added = []
    rig.data.pose_position = "REST"
    prune_weapon(model,steppe)
    for side,label in (("L","left"),("R","right")):
        if label+"_grip_point" not in rig:
            rig[label+"_grip_point"] = tuple(palm(side))
    for prop in ("bow_grip_point","bow_draw_point","arrow_rest_offset","arrow_nock_rise"):
        if prop in rig:
            del rig[prop]
    kit = field_kit(rig,steppe,gun)
    model = archer.merge([kit,*added,model])
    model.name = identity
    mesh = bmesh.new()
    mesh.from_mesh(model.data)
    bmesh.ops.triangulate(mesh,faces=[f for f in mesh.faces if len(f.verts)>3])
    mesh.to_mesh(model.data)
    mesh.free()
    model.data.update()
    for mat in model.data.materials:
        mat.use_backface_culling = True
    rig.data.pose_position = "POSE"
    return model


def build_unit(identity, raw_dir, threads=2):
    if identity not in IDS:
        raise ValueError(f"Not a fifth-batch ranged unit: {identity}")
    if "royal_longbowman" in identity:
        return archer.build_archer(raw_dir,threads,identity,royal_dress,royal_livery,"Surcoat")
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    path = raw_dir/(identity+".glb")
    gun = "cannoneer" in identity
    with TemporaryDirectory(dir=raw_dir,prefix="ranged-") as temp:
        scratch = Path(temp)
        source = archer.motion_source(identity,scratch)
        bpy.ops.wm.open_mainfile(filepath=str(archer.SOURCE),load_ui=False)
        scene = bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,30
        rig = bpy.data.objects["Human base rig"]
        rig.animation_data_clear()
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        clips,hips = archer._read_clips(source,scene,names=archer.CLIPS,feet_only=True)
        if not gun:
            clips["walk"] = resample_walk(clips["walk"])
        scene.frame_set(1)
        model = field_dress(bpy.data.objects["Human base surface"],rig,identity,scratch)
        archer.fit_rig(model,rig)
        mask = scratch/"geometry-ao.png"
        archer.bake_scene_geometry(model,mask,resolution=512,ao_strength=.65)
        archer.attach_geometry_ao(model,mask)
        archer.retarget_villager(rig,model,source,clips=(clips,hips),names=archer.CLIPS,feet_only=True)
        anim = rig.animation_data
        walk = anim.nla_tracks["walk"].strips[0]
        if gun:
            anim.action,anim.action_slot = walk.action,walk.action_slot
            fit_walk(rig,model,walk)
            anim.action = None
        else:
            levy_march(rig)
        cradle(rig,model,gun)
        scene.frame_set(1)
        archer.select(model,rig)
        archer.pack_png_textures(1024)
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,
                                  export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS",
                                  export_anim_slide_to_zero=True)
        archer.verify(path,identity,archer.CLIPS,"CoatBinding" if identity.endswith("nomad") else "Surcoat")
    return path

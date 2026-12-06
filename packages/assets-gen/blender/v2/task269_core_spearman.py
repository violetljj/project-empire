"""Keep the released Aegis kettle-hat infantry; fit the loose spear from the original hero model."""

from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_core_spearman_motion import march, retain_other_actions
from task269_militia import resample_walk
from task269_skirmisher import javelin, spear_skin
from task269_sources import _read_blob, motion_source
from villagers import aegis_infantry
from villagers.aegis_infantry_gear import palm
from villagers.body import merge, select
from villagers.build import fit_rig, mark_aegis_grips, verify
from villagers.motion import MOTION_FPS, _read_clips, retarget_villager


ID = "v2_spearman_west_europe"
THIN_MATERIALS = set()
PROTECTED = "50329d3d"
CLIPS = ("idle","walk","run","attack","death","brace")
SPEAR_AXIS = Vector((-.059,-.087,1)).normalized()


def issue_spear(model,rig):
    # The existing kit puts the kettle hat and pike in one material. Remove only the
    # rigid hand part; preserve the original brim, face, skin, and all garment weights.
    gear = next(i for i,mat in enumerate(model.data.materials) if mat.name.startswith("Aegis field equipment"))
    hand = model.vertex_groups["Hand.R"].index
    points = {v.index for v in model.data.vertices if any(g.group==hand and g.weight>.999 for g in v.groups)}
    edit = bmesh.new()
    edit.from_mesh(model.data)
    remove = [f for f in edit.faces if f.material_index==gear and all(v.index in points for v in f.verts)]
    if not remove:
        raise ValueError("Fitted Aegis equipment contains no right-hand spear")
    bmesh.ops.delete(edit,geom=remove,context="FACES")
    edit.to_mesh(model.data)
    edit.free()
    # The extracted 62-triangle component already has its own socket, steel tip, UVs
    # and PBR. Fit its endpoints to the service pike; do not rebuild the head as a cone.
    geometry = spear_skin()
    coords = geometry[0]
    coords[:,2] *= 2.087/coords[:,2].max()
    # Shorten the plain butt by three in-game centimetres. The old service pike
    # dipped below ground in run. Keep the leaf head, socket and both hand contacts.
    coords[:,2] += .084*np.maximum(0,1-coords[:,2]/1.70)
    spear = javelin(geometry,"Aegis long spear · original ash and socket",palm("R"),SPEAR_AXIS,"Hand.R",.801)
    spear.parent = rig
    return merge([spear,model])


def dress(base,rig,scratch):
    mark_aegis_grips(rig,ID)
    model = aegis_infantry.dress(base,rig,ID,scratch)
    rig.data.pose_position = "REST"
    model = issue_spear(model,rig)
    model.name = ID
    # Continue the approved central stripe to the lower edge of the belt. Its sides
    # and the split tabard skirts remain neutral; the ivory chest cross stays intact.
    team = next(i for i,mat in enumerate(model.data.materials) if mat.name=="MAT_TEAM_COLOR")
    for face in model.data.polygons:
        if not model.data.materials[face.material_index].name.startswith("Undyed grey-brown infantry wool"):
            continue
        x,y,z = face.center
        if .935<z<1.12 and abs(x)<.118 and abs(y-.03)>.09:
            face.material_index = team
    edit = bmesh.new()
    edit.from_mesh(model.data)
    # The fitted strap is two shells. Its wafer-thin turned lip folds through the
    # hidden backing at a gathered knee. Keep the outward leather face and remove
    # only the horizontal returns tucked into the wool, not the full belt.
    folded_lip = []
    for f in edit.faces:
        p = f.calc_center_median()
        if (model.data.materials[f.material_index].name == "Soldier fitted cloth and iron"
                and abs(p.x)<.26 and all(.995<v.co.z<1.088 for v in f.verts) and abs(f.normal.z)>.68):
            folded_lip.append(f)
    bmesh.ops.delete(edit,geom=folded_lip,context="FACES")
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()
    for material in model.data.materials:
        material.use_backface_culling = True
    return model


def build(raw_dir,threads=2):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    donor = motion_source(ID,raw_dir)
    reference = raw_dir/"released-core.glb"
    reference.write_bytes(_read_blob(PROTECTED,f"packages/assets-gen/blender/v2/authoring/desktop/{ID}.glb"))
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,MOTION_FPS
    base = bpy.data.objects["Human base surface"]
    rig = base.parent
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    motions,hips = _read_clips(donor,scene,names=("walk",),feet_only=True)
    motions["walk"] = resample_walk(motions["walk"])
    scene.frame_set(1)
    model = dress(base,rig,raw_dir)
    fit_rig(model,rig)
    mask = raw_dir/"spear-and-tabard-ao.png"
    bake_scene_geometry(model,mask,resolution=512,ao_strength=.65)
    attach_geometry_ao(model,mask)
    rig.data.pose_position = "POSE"
    retarget_villager(rig,model,donor,clips=(motions,hips),names=("walk",),feet_only=True)
    march(rig,model)
    select(model,rig)
    pack_png_textures(768)
    path = raw_dir/(ID+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                              export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,
                              export_force_sampling=True,export_animation_mode="ACTIONS",export_anim_slide_to_zero=True)
    retain_other_actions(path,reference)
    print("[core spearman]",verify(path,ID,CLIPS,"Surcoat"),flush=True)
    return path

"""Steppe levy in an open felt cap and a split field coat, carrying sabre and plank shield."""

from math import cos, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent)]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_militia import CLIPS, march, resample_walk, strip_belt_lining
from task269_militia_steppe_shield import insignia, shield
from task269_skirmisher_livery import cut_waistcoat, neutral_canvas, team_face
from task269_sources import motion_source
from unit_mesh import UnitMesh
from villagers import steppe_infantry as cloth, steppe_infantry_kit as kit
from villagers.body import head_proportions, merge, select, shell
from villagers.build import fit_rig, verify
from villagers.motion import MOTION_FPS, _read_clips, retarget_villager


ID = "v2_militia_steppe_nomad"
THIN_MATERIALS = set()


def sabre_sheath(equipment):
    # A stitched leather sheath hangs aft along the outside thigh, away from the shield.
    leg = equipment.brush("Thigh.L")
    centers = ((.197,.129,1.013), (.209,.168,.938), (.220,.217,.841),
               (.229,.279,.741), (.239,.336,.660))
    section = []
    for i,center in enumerate(centers):
        size = 1-.48*i/(len(centers)-1)
        section.append([Vector(center)+size*Vector((.014*cos(tau*j/8),.029*sin(tau*j/8),.013*sin(tau*j/8)))
                        for j in range(8)])
    leg.sections(section,"hide")
    for i,j in ((0,1),(3,4)):
        edge = section[i] if i == 0 else section[j]
        middle = [a.lerp(b,.34 if i == 0 else .70) for a,b in zip(section[i],section[j])]
        axis = Vector(centers[i] if i == 0 else centers[j])
        binding = [axis+(point-axis)*1.08 for point in edge]
        leg.sections((binding,middle) if i == 0 else (middle,binding),"bronze", (False,False))


def field_kit():
    equipment = UnitMesh("Levy · slouched cap and empty leather sabre case")
    kit.hat(equipment, "spearman")
    for i,point in enumerate(equipment.vertices):
        x,y,z = point
        fall = max(0., (z-1.733)/.10)
        equipment.vertices[i] = Vector((x-.040*fall*fall,y+.039*fall,z-.015*fall))
    sabre_sheath(equipment)
    gear = shell(equipment.name, equipment.vertices, equipment.faces)
    for name,indices in equipment.groups.items():
        gear.vertex_groups.new(name=name).add(indices,1,"REPLACE")
    kit.paint(equipment,gear,{})
    return gear


def riding_panels(coat,binding):
    """Continue the dyed doublet into two split flaps; leave the coat sides and welt visible."""
    dyed = len(coat.data.materials)
    coat.data.materials.append(binding.data.materials["MAT_TEAM_COLOR"])
    for f in coat.data.polygons:
        x,y,z = f.center
        if .786 < z < 1.050 and abs(x) < .190 and abs(y-.025) > .083:
            coords = [(.50+1.6*coat.data.vertices[i].co.x,
                       .20+2.1*(coat.data.vertices[i].co.z-.72)) for i in f.vertices]
            team_face(coat,f,dyed,binding,coords)


def dress(base,rig):
    rig.data.pose_position = "REST"
    for vertex in base.data.vertices:
        vertex.co = head_proportions(vertex.co)
    base.data.update()
    pieces, robe, boots = cloth.load_clothes(rig)
    coat = next(p for p in robe if "riding skirts" in p.name)
    binding = next(p for p in robe if "placket" in p.name)
    strip_belt_lining(next(p for p in robe if "waist strap" in p.name))
    for side in ("L","R"):
        leg = next(p for p in pieces if f"{side} tapered leg" in p.name)
        knee = rig.data.bones["Shin."+side].head_local
        # Give the soft panel behind the knee room to close at maximum knee flexion.
        for v in leg.data.vertices:
            fold = max(0.,1-abs(v.co.z-knee.z)/.105)
            back = min(1.,max(0.,(v.co.y-knee.y-.012)/.060))
            v.co.y -= .014*fold*back
        leg.data.update()
        # The board-lasted boot below the ankle is rigid; calf influence ends at
        # the shaft. This also keeps the shoe's folded vamp stable at foot pickup.
        boot = next(p for p in boots if f"leather {side}" in p.name)
        foot = boot.vertex_groups["Foot."+side]
        for v in boot.data.vertices:
            if v.co.z < .187:
                for g in list(v.groups):
                    boot.vertex_groups[g.group].remove([v.index])
                foot.add([v.index],1.,"REPLACE")
    sleeves = [p for p in robe if "sleeve" in p.name]
    neutral_canvas(binding)
    cloth.dyes([coat,*sleeves],"9b8162")
    cloth.gather_skirt(coat,"shield_swordsman")
    cloth.fit_riding_vents(coat)
    cloth.sewn_shoulders(base,coat,sleeves)
    left,right = kit.grip_centers(base,"shield_swordsman")
    rig["right_grip_point"],rig["left_grip_point"] = tuple(right),tuple(left)
    gear = field_kit()
    boards, shield_frame = shield(left,binding)
    cloth.widen_binding(binding,coat,gear,"spearman")
    collar = cloth.turned_neck(base,coat,binding)
    vest = cut_waistcoat(coat,binding)
    riding_panels(coat,binding)
    badge, chest = insignia(boards[1],shield_frame,vest)
    blade = kit.fitted_sabre(right)
    for v in blade.data.vertices:
        v.co = right + .89*(v.co-right)
    skin = cloth.visible_skin(base,"spearman")
    cloth.seat_sabre_fingers(skin,right)
    hip = next(p for p in pieces if "gathered waist and seat" in p.name)
    garments = [p for p in pieces if p != hip]
    bpy.data.objects.remove(hip,do_unlink=True)
    bpy.data.objects.remove(base,do_unlink=True)
    extra = [gear,*boards,collar,vest,badge,chest,blade,skin]
    for p in extra:
        p.parent = rig
        if not any(m.type == "ARMATURE" for m in p.modifiers):
            p.modifiers.new("Shared anatomical rig","ARMATURE").object = rig
    model = merge([*garments,*boots,*extra])
    model.name = ID
    edit = bmesh.new()
    edit.from_mesh(model.data)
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
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,MOTION_FPS
    base = bpy.data.objects["Human base surface"]
    rig = base.parent
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    clips,hips = _read_clips(donor,scene,names=CLIPS,feet_only=True)
    clips["walk"] = resample_walk(clips["walk"])
    scene.frame_set(1)
    model = dress(base,rig)
    fit_rig(model,rig)
    scale = Matrix.Scale(1.055,4)
    for obj in (model,rig):
        obj.data.transform(scale)
    for key in ("right_grip_point","left_grip_point"):
        rig[key] = tuple(scale @ Vector(rig[key]))
    occlusion = raw_dir/"steppe-militia-ao.png"
    bake_scene_geometry(model,occlusion,resolution=512,ao_strength=.65)
    attach_geometry_ao(model,occlusion)
    rig.data.pose_position = "POSE"
    retarget_villager(rig,model,donor,clips=(clips,hips),names=CLIPS,feet_only=True)
    march(rig)
    select(model,rig)
    pack_png_textures(768)
    path = raw_dir/(ID+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                              export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,
                              export_force_sampling=True,export_animation_mode="ACTIONS",export_anim_slide_to_zero=True)
    print("[steppe-levy]",verify(path,ID,CLIPS,"CoatBinding"),flush=True)
    return path

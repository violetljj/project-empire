"""The established Steppe field archer, with flexible bow limbs and a nocked arrow."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_archer_livery import quiver_flap, steppe_facing
from task269_core_archer_motion import shot
from task269_skirmisher_motion import fit_walk
from task269_sources import motion_source
from unit_mesh import UnitMesh
from villagers import steppe_infantry
from villagers.body import ease, merge, select, shell
from villagers.build import fit_rig, verify
from villagers.motion import _read_clips, retarget_villager
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_parts import surface_tree
from mesh import UV_SURFACE


ID = "v2_archer_steppe_nomad"
CLIPS = ("idle","walk","run","attack","death")
SOURCE = HERE/"authoring/human-base-male.blend"


def field_arrow(center,direction):
    kit = UnitMesh("Archer · nocked arrow")
    brush = kit.brush("NockedArrow")
    side = direction.cross(Vector((0,0,1))).normalized()
    up = side.cross(direction).normalized()
    tip = center+.745*direction
    brush.rod(center,tip,.0085,.0075,"ash",6)
    brush.rod(tip-.021*direction,tip+.031*direction,.014,.0006,"steel",5)
    for cross in (side,up):
        normal = cross.cross(direction)
        brush.plate([center+.015*direction,center+.026*direction+.021*cross,
                     center+.111*direction+.012*cross,center+.125*direction],
                    .005*normal,"linen")
    obj = shell(kit.name,kit.vertices,kit.faces,bone="NockedArrow")
    mat,cells = make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(mat)
    assign_atlas(obj,kit.face_materials,None,"gear",cells,[v.co for v in obj.data.vertices])
    return obj


def service_marks(model,rig):
    cloth = next(i for i,m in enumerate(model.data.materials) if m.name.startswith("Steppe fitted cloth"))
    team = next(i for i,m in enumerate(model.data.materials) if m.name=="MAT_TEAM_COLOR")
    loops = model.data.uv_layers[UV_SURFACE].data
    panel = [loops[i].uv.copy() for f in model.data.polygons if f.material_index==team for i in f.loop_indices]
    wool = sum(panel,Vector((0,0)))/len(panel)
    arm = rig.data.bones["Arm.L"]
    axis = arm.tail_local-arm.head_local
    for f in model.data.polygons:
        if f.material_index!=cloth:
            continue
        along = (f.center-arm.head_local).dot(axis)/axis.length_squared
        radius = (f.center-arm.head_local-along*axis).length
        if .30<along<.55 and radius<.115:
            f.material_index = team
            for i in f.loop_indices:
                p = model.data.vertices[model.data.loops[i].vertex_index].co
                loops[i].uv = wool + Vector((.19*p.y,.17*(p.z-arm.head_local.z)))
    # Repeat the front tamga on the upper back opposite the off-centre quiver.
    # Use the same embroidered swatch and follow the actual coat, not a flat sign.
    fabric = surface_tree(model)
    xyz = []
    for iz in range(5):
        for ix in range(5):
            x,z = .059-.032*(ix-2),1.354+.034*(iz-2)
            hit = fabric.ray_cast(Vector((x,.56,z)),Vector((0,-1,0)),.75)[0]
            xyz.append(hit+Vector((0,.014,0)))
    faces = [(i,i+1,i+6,i+5) for i in range(20) if i%5!=4]
    patch = shell("Steppe · shoulder-blade tamga",xyz,faces,bone="Chest")
    badge = next(m for m in model.data.materials if m.name.startswith("MAT_HERALDRY"))
    patch.data.materials.append(badge)
    uv = patch.data.uv_layers.new(name=UV_SURFACE)
    for loop in patch.data.loops:
        y,x = divmod(loop.vertex_index,5)
        uv.data[loop.index].uv = (x/4,y/4)
    patch.parent = rig
    return patch


def turn_collar_out(model):
    # This particular five-ring, folded neck strip was wound towards the wearer
    # in the double-sided release. Flip its winding instead of duplicating it.
    edit = bmesh.new()
    edit.from_mesh(model.data)
    marked = [f for f in edit.faces if model.data.materials[f.material_index].name=="MAT_TEAM_COLOR"]
    seen = set()
    for seed in marked:
        if seed in seen:
            continue
        faces,stack = set(),[seed]
        while stack:
            face = stack.pop()
            if face not in faces:
                faces.add(face)
                stack.extend(f for e in face.edges for f in e.link_faces if f not in faces)
        seen.update(faces)
        if len(faces)==72 and len({v for f in faces for v in f.verts})==90:
            bmesh.ops.reverse_faces(edit,faces=list(faces))
            edit.to_mesh(model.data)
            edit.free()
            model.data.update()
            return
    edit.free()
    raise ValueError("Could not locate the original 18-stitch, five-ring deel collar")


def steppe_livery(model,rig):
    turn_collar_out(model)
    badge=service_marks(model,rig)
    steppe_facing(model)
    flap=quiver_flap(model,rig,(-.158,.153,1.031),(-.239,.199,1.582),.076)
    return [badge,flap]


def fit_bow(rig,model,identity,decorate):
    rig.data.pose_position = "REST"
    palm = Vector(rig["bow_grip_point"])
    names = ("UpperString","LowerString")
    tips,mids = [],[]
    for name in names:
        group = model.vertex_groups[name].index
        points = [v.co for v in model.data.vertices if any(g.group==group for g in v.groups)]
        outer = [p for p in points if abs(p.z-palm.z)>.27]
        inner = [p for p in points if abs(p.z-palm.z)<.27]
        tips.append(sum(outer,Vector())/len(outer))
        mids.append(sum(inner,Vector())/len(inner))
    center = .5*(mids[0]+mids[1])
    direction = (palm+Vector((0,0,.057))-center).normalized()
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    for name,tip in zip(names,tips):
        # In the older rig the lower string bone's head reused the quiver base.
        # Place both pivots at the corresponding actual string mesh endpoints.
        bones[name].head,bones[name].tail = tip,center
        limb = bones.new(name.replace("String","Limb"))
        limb.parent = bones["Hand.L"]
        limb.head = palm.lerp(tip,.19)
        limb.tail = tip
    arrow = bones.new("NockedArrow")
    arrow.parent = bones["Hand.L"]
    arrow.head,arrow.tail = center,center+.745*direction
    bpy.ops.object.mode_set(mode="OBJECT")
    bow_mat = next(i for i,m in enumerate(model.data.materials) if m.name.startswith("Steppe composite bow"))
    bow = {i for f in model.data.polygons if f.material_index==bow_mat for i in f.vertices}
    hand = model.vertex_groups["Hand.L"]
    limbs = [model.vertex_groups.new(name=n.replace("String","Limb")) for n in names]
    for i in sorted(bow):
        z = model.data.vertices[i].co.z-palm.z
        side = 0 if z>0 else 1
        weight = ease(.12,.88,abs(z/(tips[side].z-palm.z)))
        if weight>0:
            hand.add([i],1-weight,"REPLACE")
            limbs[side].add([i],weight,"REPLACE")
    active = field_arrow(center,direction)
    active.parent = rig
    model = merge([active,*decorate(model,rig),model])
    model.name = identity
    edit = bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()
    for material in model.data.materials:
        material.use_backface_culling = True
    rig.data.pose_position = "POSE"
    return model


def build_archer(raw_dir,threads,identity,dress,decorate,team_region):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    path = raw_dir/(identity+".glb")
    with TemporaryDirectory(dir=raw_dir,prefix="archer-") as tmp:
        scratch = Path(tmp)
        source = motion_source(identity,scratch)
        bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
        scene = bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,30
        rig = bpy.data.objects["Human base rig"]
        rig.animation_data_clear()
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        clips = _read_clips(source,scene,names=CLIPS,feet_only=True)
        scene.frame_set(1)
        model = dress(bpy.data.objects["Human base surface"],rig,identity,scratch)
        model = fit_bow(rig,model,identity,decorate)
        fit_rig(model,rig)
        mask = scratch/"archer-ao.png"
        bake_scene_geometry(model,mask,resolution=512,ao_strength=.65)
        attach_geometry_ao(model,mask)
        retarget_villager(rig,model,source,clips=clips,names=CLIPS,feet_only=True)
        anim = rig.animation_data
        walk = anim.nla_tracks["walk"].strips[0]
        anim.action,anim.action_slot = walk.action,walk.action_slot
        fit_walk(rig,model,walk)
        anim.action = None
        shot(rig)
        scene.frame_set(1)
        select(model,rig)
        pack_png_textures(1024)
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,
                                  export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS",
                                  export_anim_slide_to_zero=True)
        verify(path,identity,CLIPS,team_region)
    return path


def build(raw_dir,threads=2):
    return build_archer(raw_dir,threads,ID,steppe_infantry.dress,steppe_livery,"CoatBinding")

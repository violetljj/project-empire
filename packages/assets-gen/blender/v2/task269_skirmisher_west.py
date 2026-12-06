"""Light Aegis javelin infantry: fitted service shield, cutaway cross tabard and three source spears."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_militia import share_dyed_wool, strip_belt_lining
from task269_skirmisher import CARRY_AXIS, CLIPS, javelin, spear_skin
from task269_skirmisher_motion import animate
from task269_sources import motion_source
from unit_mesh import UnitMesh
from villagers import aegis_infantry as clothes
from villagers.aegis_infantry_gear import SOURCES, war_hat
from villagers.body import head_proportions, merge, select, shell
from villagers.build import fit_rig, verify
from villagers.motion import _read_clips, retarget_villager
from villagers.mounted_workwear import reduce
from villagers.steppe_infantry_kit import grip_centers
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_parts import surface_tree


ID = "v2_skirmisher_west_europe"
AUTHORING = HERE / "authoring"
SPARES = ((-.085, .158, .865, .22), (.005, .168, .906, .29))


def strapped_equipment():
    kit = UnitMesh("Aegis crossbelt · open double frog and kettle cap")
    war_hat(kit)
    chest = kit.brush("Chest")
    for x, y, z, lean in SPARES:
        low = Vector((x,y,z))
        axis = Vector((lean,.042,1)).normalized()
        chest.rod(low,low+.205*axis,.026,.032,"hide",8)
        chest.rod(low+.170*axis,low+.196*axis,.035,.035,"fitting",8)
    # The diagonal strap is on the back; leave the white breast cross unobstructed.
    seam = ((-.14,-.05,1.43),(-.14,.015,1.49),(-.125,.105,1.40),
            (-.080,.158,1.26),(-.040,.172,1.09),(.016,.164,.987))
    chest.sections([[(x-.019,y-.003,z),(x+.019,y-.003,z),
                     (x+.019,y+.003,z),(x-.019,y+.003,z)] for x,y,z in seam],"hide")
    gear = shell(kit.name,kit.vertices,kit.faces)
    for bone, indices in kit.groups.items():
        gear.vertex_groups.new(name=bone).add(indices,1,"REPLACE")
    mat,cells = make_atlas(kit.name,kit.face_materials)
    gear.data.materials.append(mat)
    assign_atlas(gear,kit.face_materials,None,"gear",cells,[v.co for v in gear.data.vertices])
    gear.data.set_sharp_from_angle(angle=.95)
    return gear


def light_shield(crest):
    names = ["Rodin Aegis shield","Aegis shield · continuous dyed canvas",
             "Aegis shield armature fittings","Aegis shield cross"]
    with bpy.data.libraries.load(str(SOURCES/"aegis-shield/fitted.blend"),link=False) as (_,incoming):
        incoming.objects = names
    parts = incoming.objects
    grip = next(p for p in parts if "grip_side" in p)
    pivot = Vector(grip["grip_point"])
    for part in parts:
        bpy.context.scene.collection.objects.link(part)
        # A smaller, narrower example of the same captured service shield; keep
        # the fitted handle, canvas, cross and rim in register around the left fist.
        for vertex in part.data.vertices:
            vertex.co = pivot+.70*(vertex.co-pivot)
        part.data.update()
    grip["grip_radius"] *= .70
    parts[-1].data.materials[0] = crest.data.materials[0]
    return parts


def dress(rig,base):
    rig.data.pose_position = "REST"
    for vertex in base.data.vertices:
        vertex.co = head_proportions(vertex.co)
    base.data.update()
    soldier = clothes.wardrobe("soldier-workwear.blend",("01 Gambeson","03 Surcoat","04 Trousers"),rig)
    boots = clothes.wardrobe("aegis-villager-workwear.blend",("06 Boots",),rig)["06 Boots"]
    pads = soldier["01 Gambeson"]
    jacket = next(p for p in pads if "padded body" in p.name)
    coat,belt,crest = (next(p for p in soldier["03 Surcoat"] if name in p.name)
                       for name in ("slit dyed","waist strap","cross decal"))
    donor,chest,neck,rib = clothes.donor_stations(base,rig)
    old_shell = surface_tree(coat)
    clothes.pad_tone("spearman",pads)
    clothes.seat_sleeves(rig,donor,rib,[p for p in pads if p!=jacket],[])
    clothes.shortened(coat,.65,.11)
    clothes.seat_coat(coat,donor,chest,neck,pads)
    clothes.fit_split_hem(coat,rig)
    clothes.cinch_belt(belt,old_shell,surface_tree(coat))
    strip_belt_lining(belt)
    clothes.set_chest_cross(crest,coat)
    shield = light_shield(crest)
    canvas = next(p for p in shield if "continuous dyed canvas" in p.name)
    share_dyed_wool(coat,canvas)
    hose = soldier["04 Trousers"]
    for part in hose:
        if "waist and seat" in part.name:
            clothes.prune_lining(part,[jacket,coat],1.05)
        else:
            clothes.prune_lining(part,[coat],.88)
    clothes.prune_lining(jacket,[coat],1.50)
    skin = clothes.visible_skin(base,"spearman")
    _,right = grip_centers(base,"spearman")
    props = spear_skin()
    active = javelin(props,"Cast · right-hand source javelin",right,CARRY_AXIS,"Javelin",.66)
    active["grip_side"],active["grip_point"] = "R",tuple(right)
    active["grip_axis"],active["grip_radius"] = tuple(CARRY_AXIS),.017
    clothes.seat_gear_grips(skin,rig,[*shield,active])
    spare = [javelin(props,f"Open frog · reserve {i+1}",Vector((x,y,z+.018)),
                     Vector((lean,.042,1)),"Chest",.19) for i,(x,y,z,lean) in enumerate(SPARES)]
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    socket = rig.data.edit_bones.new("Javelin")
    socket.parent = rig.data.edit_bones["Hand.R"]
    socket.head,socket.tail = right,right+CARRY_AXIS*.105
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.objects.remove(base,do_unlink=True)
    for boot in boots:
        reduce(boot,200)
    items = [*pads,coat,belt,crest,*hose,*boots,*shield,strapped_equipment(),active,*spare,skin]
    for obj in items:
        obj.parent = rig
    model = merge(items)
    model.name = ID
    clothes.use_team_material(model)
    edit = bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.triangulate(edit,faces=[face for face in edit.faces if len(face.verts)>3])
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()
    for mat in model.data.materials:
        mat.use_backface_culling = True
    rig.data.pose_position = "POSE"
    return model


def build(raw_dir,threads=2):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    path = raw_dir/(ID+".glb")
    with TemporaryDirectory(dir=raw_dir,prefix="aegis-javelin-") as directory:
        scratch = Path(directory)
        source = motion_source(ID,scratch)
        bpy.ops.wm.open_mainfile(filepath=str(AUTHORING/"human-base-male.blend"),load_ui=False)
        scene = bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,30
        rig = bpy.data.objects["Human base rig"]
        rig.animation_data_clear()
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        clips = _read_clips(source,scene,names=CLIPS,feet_only=True)
        scene.frame_set(1)
        model = dress(rig,bpy.data.objects["Human base surface"])
        fit_rig(model,rig)
        ao = scratch/"aegis-skirmisher-ao.png"
        bake_scene_geometry(model,ao,resolution=512,ao_strength=.65)
        attach_geometry_ao(model,ao)
        retarget_villager(rig,model,source,clips=clips,names=CLIPS,feet_only=True)
        animate(rig,model,CARRY_AXIS)
        scene.frame_set(1)
        select(model,rig)
        pack_png_textures(1024)
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,
                                  export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS",
                                  export_anim_slide_to_zero=True)
        verify(path,ID,CLIPS,"ShieldFace")
    return path

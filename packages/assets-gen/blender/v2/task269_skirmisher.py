"""Dress the anatomical Steppe skirmisher, fit three source javelins and retarget its five actions."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from mesh import UV_SURFACE
from single_mesh import Glb
from unit_mesh import UnitMesh
from villagers import steppe_infantry as clothing
from villagers import steppe_infantry_kit as kit
from villagers.body import head_proportions, merge, select, shell
from villagers.build import fit_rig, verify
from villagers.motion import _read_clips, retarget_villager
from villagers.mounted_workwear import reduce
from task269_skirmisher_motion import animate
from task269_skirmisher_livery import cut_waistcoat, marks, neutral_canvas, team_face
from task269_sources import motion_source

ID = "v2_skirmisher_steppe_nomad"
AUTHORING = HERE / "authoring"
SOURCE = AUTHORING / "sources/west-europe-spearman/base_basic_pbr.glb"
CLIPS = ("idle", "walk", "run", "attack", "death")
CARRY_AXIS = Vector((-.20, -.48, .85)).normalized()


def spear_skin():
    """Read the lower loose spear; retain the source indices, UV seams and PBR maps."""
    src = Glb(SOURCE)
    part, = src.document["meshes"][0]["primitives"]
    attrs = part["attributes"]
    pos = src.array(attrs["POSITION"])
    uv = src.array(attrs["TEXCOORD_0"])
    faces = src.array(part["indices"]).reshape(-1, 3)
    # Two figures and two separate spears inhabit one primitive. Weld positions only for
    # connectivity, not for export: the latter must keep the source's UV seam vertices.
    welded, inverse = np.unique(pos, axis=0, return_inverse=True)
    inverse = inverse.ravel()
    edges = [[] for _ in welded]
    for a, b, c in inverse[faces]:
        edges[a].extend((b,c))
        edges[b].extend((c,a))
        edges[c].extend((a,b))
    tip, = np.flatnonzero(np.isclose(welded[:,1], .79242, atol=.00001))
    todo = [tip]
    seen = set()
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo.extend(edges[i])
    kept = faces[np.isin(inverse[faces[:,0]], list(seen))]
    if (len(seen), len(kept)) != (33,62):
        raise ValueError(f"Unexpected spear component: {len(seen)} points, {len(kept)} triangles")
    used, loops = np.unique(kept, return_inverse=True)
    points = pos[used]
    base = points[np.isclose(points[:,1], 0)].mean(axis=0)
    # Source +Y up becomes Blender +Z. Preserve shaft, socket and pointed original metal head.
    points = (points-base)[:,(0,2,1)].copy()
    points[:,1] *= -1
    points[:,:2] *= 1.88
    points[:,2] *= 1.78
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    donor, = [o for o in set(bpy.data.objects)-before if o.type == "MESH"]
    mat = donor.data.materials[0]
    mat.name = "Scavenged spear · source ash and leaf iron"
    bpy.data.objects.remove(donor,do_unlink=True)
    return points, loops.reshape(-1,3).tolist(), uv[used], mat


def javelin(skin, name, anchor, direction, bone, grip):
    points, faces, uv, mat = skin
    up = Vector((0,0,1))
    rot = up.rotation_difference(direction.normalized())
    base = anchor-grip*direction.normalized()
    obj = shell(name,[base+rot@Vector(p) for p in points],faces,bone=bone)
    obj.data.materials.append(mat)
    layer = obj.data.uv_layers.new(name=UV_SURFACE)
    for loop in obj.data.loops:
        u,v = uv[loop.vertex_index]
        layer.data[loop.index].uv = (u,1-v)
    return obj


def field_equipment(body,left,binding):
    brush = UnitMesh("Skirmisher · felt cap, reed buckler and open lance carrier")
    kit.hat(brush,"spearman")
    # The light convex buckler leaves both shoulders legible. Scale its existing wraps,
    # wooden rim and bosses together about the grip rather than substituting a plate.
    first = len(brush.vertices)
    charts, mark = kit.shield(brush,body,left)
    # The original wicker surface's sections fan outward then turn back at the rim.
    # Give that shallow dome its outward winding; the perimeter and rear stay leather.
    for face in charts:
        brush.faces[face] = tuple(reversed(brush.faces[face]))
        charts[face] = list(reversed(charts[face]))
    face_indices = list(charts)
    for i in range(first,len(brush.vertices)):
        brush.vertices[i] = left+.77*(brush.vertices[i]-left)
    chest = brush.brush("Chest")
    # Short leather sockets at the small of the back hold two loose, fanned spare shafts.
    for x in (-.070,.008):
        low = Vector((x,.161,.834))
        axis = Vector((x*.3+.15,.073,.99)).normalized()
        chest.rod(low,low+.24*axis,.033,.042,"hide",8)
        chest.rod(low+.212*axis,low+.245*axis,.044,.044,"linen",8)
    points = [(-.139,-.081,1.430),(-.137,-.023,1.495),(-.133,.068,1.447),
              (-.100,.153,1.354),(-.037,.167,1.164),(.022,.158,.960)]
    chest.sections([[(x-.021,y-.004,z),(x+.021,y-.004,z),
                     (x+.021,y+.004,z),(x-.021,y+.004,z)] for x,y,z in points],"hide")
    gear = shell(brush.name,brush.vertices,brush.faces)
    for bone, vertices in brush.groups.items():
        gear.vertex_groups.new(name=bone).add(vertices,1,"REPLACE")
    kit.paint(brush,gear,charts)
    gear.data.materials.append(binding.data.materials["MAT_TEAM_COLOR"])
    for index in face_indices:
        team_face(gear,gear.data.polygons[index],1,binding,charts[index])
    return gear,mark


def dress(rig,body,scratch):
    rig.data.pose_position = "REST"
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()
    clothes, robe, boots = clothing.load_clothes(rig)
    coat = next(o for o in robe if "riding skirts" in o.name)
    binding = next(o for o in robe if "placket" in o.name)
    neutral_canvas(binding)
    sleeves = [o for o in robe if "sleeve" in o.name]
    clothing.dyes([coat,*sleeves],"967862")
    clothing.gather_skirt(coat,"spearman")
    clothing.fit_riding_vents(coat)
    clothing.sewn_shoulders(body,coat,sleeves)
    left,right = kit.grip_centers(body,"spearman")
    rig["right_grip_point"],rig["left_grip_point"] = tuple(right),tuple(left)
    gear,mark = field_equipment(body,left,binding)
    clothing.widen_binding(binding,coat,gear,"spearman")
    collar = clothing.turned_neck(body,coat,binding)
    vest = cut_waistcoat(coat,binding)
    insignia = marks(mark,left,vest)
    skin = clothing.visible_skin(body,"spearman")
    donor = spear_skin()
    spears = [javelin(donor,"Right hand · fitted throwing spear",right,CARRY_AXIS,"Javelin",.66)]
    for index,x in enumerate((-.070,.008)):
        axis = Vector((.10+.105*index,.062,.99)).normalized()
        spears.append(javelin(donor,f"Carrier · reserve spear {index+1}",Vector((x,.161,.841+.034*index)),
                              axis,"Chest",.16))
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    socket = rig.data.edit_bones.new("Javelin")
    socket.parent = rig.data.edit_bones["Hand.R"]
    socket.head, socket.tail = right,right+CARRY_AXIS*.105
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.objects.remove(body,do_unlink=True)
    kept = [o for o in clothes if "gathered waist and seat" not in o.name]
    for o in set(clothes)-set(kept):
        bpy.data.objects.remove(o,do_unlink=True)
    for boot in boots:
        reduce(boot,200)
    for o in (skin,collar,vest,*insignia,gear,*spears):
        o.parent = rig
        if not any(m.type=="ARMATURE" for m in o.modifiers):
            o.modifiers.new("Fitted Steppe anatomy","ARMATURE").object = rig
    model = merge([*kept,*boots,collar,vest,*insignia,gear,*spears,skin])
    rig.data.pose_position = "POSE"
    model.name = ID
    edit = bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.triangulate(edit,faces=list(edit.faces))
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()
    # Cap/rim, coat, boot and source weapons have authored outside faces.
    # Do not pay for reverse copies of every solid after VAT atlas packing.
    for mat in model.data.materials:
        mat.use_backface_culling = True
    return model


def build(raw_dir,threads=2):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    path = raw_dir/(ID+".glb")
    with TemporaryDirectory(dir=raw_dir,prefix="skirmisher-") as temp:
        scratch = Path(temp)
        motion = motion_source(ID,scratch)
        bpy.ops.wm.open_mainfile(filepath=str(AUTHORING/"human-base-male.blend"),load_ui=False)
        scene = bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,30
        rig = bpy.data.objects["Human base rig"]
        rig.animation_data_clear()
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        donor = _read_clips(motion,scene,names=CLIPS,feet_only=True)
        scene.frame_set(1)
        model = dress(rig,bpy.data.objects["Human base surface"],scratch)
        fit_rig(model,rig)
        occlusion = scratch/"skirmisher-ao.png"
        bake_scene_geometry(model,occlusion,resolution=512,ao_strength=.65)
        attach_geometry_ao(model,occlusion)
        retarget_villager(rig,model,motion,clips=donor,names=CLIPS,feet_only=True)
        animate(rig,model,CARRY_AXIS)
        scene.frame_set(1)
        select(model,rig)
        pack_png_textures(1024)
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,
                                  export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS",
                                  export_anim_slide_to_zero=True)
        verify(path,ID,CLIPS,"CoatBinding")
    return path


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir",type=Path,required=True)
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    print(build(args.raw_dir,args.threads),flush=True)

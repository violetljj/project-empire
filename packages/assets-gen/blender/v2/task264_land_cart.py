"""Build the trade version of the reviewed TASK-250 felt wagon and working ox."""
import argparse
import json
from math import cos, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
import animal_ox
from author_land_animals import bind, import_body
from build_slice_vessels import surface_coordinates
from finish import attach_geometry_ao, bake_scene_geometry, bake_surface_repeats, pack_png_textures, verify_glb
from land_animal_motion import folded_leg, rest_motion
from mesh import UV_SURFACE, activate
from sheep_motion import clear_pose, eased
from single_mesh import combine
from task264_land_cart_goods import goods
from task264_land_output import publish
from units_build import bake_vat


ID="v2_trade_cart_steppe_nomad"
WAGON=HERE/"authoring/building-atlases/v2_ox_cart_steppe_nomad.glb"
CLIPS={"idle":60,"walk":130,"gather":66,"build":54,"attack":42,"death":72}
MOVES={"idle":"Rest under the yoke; ears flick and the ox breathes.",
       "walk":"Five grounded four-beat strides roll both wheels forwards through one revolution.",
       "gather":"Halt at a market and lower the head to chew.",
       "build":"Shift weight and lift the head as the cargo is secured.",
       "attack":"Flinch and draw the head back under the yoke.",
       "death":"Buckle at the knees and settle against the stopped shafts."}


def components(data):
    """Recover each manufactured part across the atlas UV and hard-normal splits."""
    parent=list(range(len(data.vertices)))
    def root(i):
        while i!=parent[i]:
            parent[i]=i=parent[parent[i]]
        return i
    positions={}
    for v in data.vertices:
        p=tuple(round(x,5) for x in v.co)
        parent[v.index]=positions.setdefault(p,v.index)
    for f in data.polygons:
        a,*other=f.vertices
        for i in other:
            parent[root(i)]=root(a)
    groups={}
    for v in data.vertices:
        groups.setdefault(root(v.index),[]).append(v.index)
    return sorted(groups.values(),key=len,reverse=True)


def rigid(obj,name,ids):
    group=obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    group.add(ids,1,"REPLACE")


def load_wagon(body):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(WAGON),merge_vertices=True)
    wagon,=(obj for obj in set(bpy.data.objects)-before if obj.type=="MESH")
    activate(wagon)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    mesh=wagon.data
    parts=components(mesh)
    ox=parts[0]
    cart_ox=[mesh.vertices[i].co for i in ox]
    source_min,source_max=min(v.y for v in cart_ox),max(v.y for v in cart_ox)
    assert source_min < -1.6 and source_max < .1
    native_ox=[v.co for v in body.data.vertices]
    low,high=min(v.y for v in native_ox),max(v.y for v in native_ox)
    scale=(high-low)/(source_max-source_min)
    transform=Matrix.Translation((0,low-source_min*scale,0))@Matrix.Scale(scale,4)
    axle_y=.994129
    for indices in parts[1:]:
        pts=[mesh.vertices[i].co for i in indices]
        x=sum(p.x for p in pts)/len(pts)
        y_min=min(p.y for p in pts)
        if abs(x)>.55 and all(.64<p.y<1.34 and p.z<.68 for p in pts):
            rigid(wagon,"WheelL" if x<0 else "WheelR",indices)
        elif max(p.y for p in pts)<-1.0:
            rigid(wagon,"Torso",indices)
        elif y_min<-1 and max(p.y for p in pts)>.25:
            chassis=wagon.vertex_groups.get("Cart") or wagon.vertex_groups.new(name="Cart")
            yoke=wagon.vertex_groups.get("Torso") or wagon.vertex_groups.new(name="Torso")
            for i in indices:
                t=max(0,min(1,(-mesh.vertices[i].co.y-.02)/1.09))
                if t<1:chassis.add([i],1-t,"REPLACE")
                if t>0:yoke.add([i],t,"REPLACE")
        else:
            rigid(wagon,"Cart",indices)
    edit=bmesh.new()
    edit.from_mesh(mesh)
    edit.verts.ensure_lookup_table()
    bmesh.ops.delete(edit,geom=[edit.verts[i] for i in ox],context="VERTS")
    edit.to_mesh(mesh)
    edit.free()
    for layer in list(mesh.color_attributes):mesh.color_attributes.remove(layer)
    for layer in list(mesh.uv_layers)[1:]:mesh.uv_layers.remove(layer)
    mesh.uv_layers[0].name=UV_SURFACE
    for mat in mesh.materials:
        for node in mat.node_tree.nodes:
            if node.type in ("UVMAP","NORMAL_MAP"):node.uv_map=UV_SURFACE
    return wagon,transform,axle_y,scale


def extend_rig(rig,transform,axle):
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones=rig.data.edit_bones
    for name,x in (("Cart",0),("WheelL",-.60),("WheelR",.60)):
        bone=bones.new(name)
        bone.head=transform@Vector((x,axle,.337))
        bone.tail=bone.head+Vector((0,.055,0))
        if name!="Cart":bone.parent=bones["Cart"]
    bpy.ops.object.mode_set(mode="OBJECT")


def lower(pose,legs,t):
    pose["Torso"].location.z=-.20*t
    pose["Neck"].rotation_euler.x=.39*t
    pose["Head"].rotation_euler.x=.12*t
    # As the hocks fold, swing the long tuft sideways clear of the ground.
    pose["Tail"].rotation_euler.y=.86*t
    for name,stance in legs.items():
        y,z=stance[-2:]
        shift=.059*t if name.startswith("Fore") else -.09*t
        folded_leg(pose,name,stance,y+shift,z+.20*t,.27*t)


def animate(rig,legs,body,sole,*,wheel_floor=None):
    pose=rig.pose.bones
    for bone in pose:bone.rotation_mode="XYZ"
    rig.animation_data_create()
    scene=bpy.context.scene
    for clip,steps in CLIPS.items():
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        for i in range(steps+1):
            clear_pose(pose)
            t=i/steps
            wave=sin(tau*t)
            if clip=="walk":
                animal_ox.walk(pose,(t*5)%1,legs,1.)
                # Forward is -Y. +X rotation moves the bottom spoke backwards (+Y).
                for name in ("WheelL","WheelR"):pose[name].rotation_euler.x=tau*t
            elif clip=="death":
                lower(pose,legs,eased(t/.83))
            else:
                rest_motion(pose,tau*t)
                swell=(1-cos(tau*t))*.5
                if clip=="gather":
                    pose["Neck"].rotation_euler.x+=.17*swell
                    pose["Nape"].rotation_euler.x=.26*swell
                    pose["Jaw"].rotation_euler.x=-.12*swell*(.5+.5*cos(tau*t*4))
                elif clip=="build":
                    pose["Neck"].rotation_euler.x-=.11*swell
                    pose["Head"].rotation_euler.z=.095*wave
                elif clip=="attack":
                    pose["Nape"].rotation_euler.x=-.25*swell
                    pose["Neck"].rotation_euler.x+=.15*swell
                    pose["EarR"].rotation_euler.z-=.27*swell
            if wheel_floor is not None:
                pose["Cart"].location.z=-wheel_floor(pose["WheelR"].rotation_euler.x)
            bpy.context.view_layer.update()
            evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            floor=(min(v.co.z for v in evaluated.vertices) if clip=="death"
                   else min(evaluated.vertices[j].co.z for j in sole))
            pose["Torso"].location.z-=floor
            for bone in pose:
                bone.keyframe_insert("rotation_euler",frame=i+1,group=bone.name)
                if bone.name=="Torso":
                    bone.keyframe_insert("location",frame=i+1,group=bone.name)
                    bone.keyframe_insert("scale",frame=i+1,group=bone.name)
                elif bone.name=="Cart" and wheel_floor is not None:
                    bone.keyframe_insert("location",frame=i+1,group=bone.name)
    rig.animation_data.action=None
    clear_pose(pose)
    scene.frame_set(1)


def build(output_dir: Path, *, threads=2):
    scratch=ROOT/"tmp/task-264/land/cart"
    scratch.mkdir(parents=True,exist_ok=True)
    output_dir=Path(output_dir)
    output_dir.mkdir(parents=True,exist_ok=True)
    body=import_body(HERE/"authoring/sources/ox/raw.glb",animal_ox)
    scene=bpy.context.scene
    scene.render.fps=30
    scene.render.threads_mode="FIXED"
    scene.render.threads=threads
    rig,legs,sole,_=bind(body,ID,animal_ox)
    wagon,transform,axle,scale=load_wagon(body)
    old=set(bpy.data.objects)
    goods()
    new=[o for o in set(bpy.data.objects)-old if o.type=="MESH"]
    for obj in sorted(new,key=lambda o:o.name):
        rigid(obj,"Cart",list(range(len(obj.data.vertices))))
    for obj in [wagon,*new]:obj.data.transform(transform)
    extend_rig(rig,transform,axle)
    publish_cart(ID,output_dir,scratch,body,rig,legs,sole,wagon,new,scale*.337)


def publish_cart(identity,output_dir,scratch,body,rig,legs,sole,wagon,new,wheel_radius,*,wheel_floor=None):
    animate(rig,legs,body,sole,wheel_floor=wheel_floor)
    # Join into the ox as the active object so the existing multiweight skin survives.
    activate(body,wagon,*sorted(new,key=lambda o:o.name))
    bpy.context.view_layer.objects.active=body
    bpy.ops.object.join()
    body.name=identity
    center_y=(min(v.co.y for v in body.data.vertices)+max(v.co.y for v in body.data.vertices))*.5
    shift=Matrix.Translation((0,-center_y,0))
    body.data.transform(shift)
    rig.data.transform(shift)
    activate(body)
    tri=body.modifiers.new("Stable export topology","TRIANGULATE")
    bpy.ops.object.modifier_move_to_index(modifier=tri.name,index=0)
    bpy.ops.object.modifier_apply(modifier=tri.name)
    for mat in body.data.materials:mat.use_backface_culling=True
    bake_surface_repeats(body)
    surface_coordinates(body)
    with TemporaryDirectory(dir=scratch) as folder:
        folder=Path(folder)
        mask=folder/"wagon-geometry.png"
        bake_scene_geometry(body,mask,resolution=512,ao_strength=.69)
        attach_geometry_ao(body,mask)
        pack_png_textures(1024)
        raw=folder/"multipart.glb"
        bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",export_yup=True,
            export_texcoords=True,export_normals=True,export_tangents=True,export_vertex_color="NONE",
            export_animation_mode="ACTIONS",export_force_sampling=True,export_skins=True)
        verify_glb(raw,6000)
        packed=folder/(identity+".glb")
        report=combine(raw,packed,density=.72)
        doc,_=verify_glb(packed,6000)
        prim,=doc["meshes"][0]["primitives"]
        if (set(CLIPS)!={a["name"] for a in doc["animations"]} or "TEXCOORD_1" not in prim["attributes"]
                or not report["teamTriangles"]):
            raise ValueError(f"{identity}: incomplete VAT, UV or team binding")
        bake=folder/"vat"
        bake_vat(packed,archive=bake,desktop=bake)
        metadata=json.loads((bake/identity/"vat.json").read_bytes())
        if metadata["bounds"]["min"][1] < -.001:
            raise ValueError(f"{identity}: a baked pose went below ground: {metadata['bounds']['min'][1]}")
        publish(packed, bake/identity, output_dir)
    print(f"TRADE CART {identity}: {report['triangles']} triangles, {report['teamTriangles']} team triangles, "
          f"wheel radius {wheel_radius:.5f} tiles",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,threads=args.threads)

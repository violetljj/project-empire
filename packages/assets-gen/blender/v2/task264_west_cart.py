"""Fit the original Aegis stake wagon to the supplied walking work ox."""
import argparse
from math import cos, sin
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
import animal_ox
from author_land_animals import bind, import_body
from mesh import UV_SURFACE, activate, beam, plain, tube
from single_mesh import Glb
from task264_land_cart import CLIPS, MOVES, components, publish_cart, rigid
from task264_west_cart_goods import cargo

ID="v2_trade_cart_west_europe"
CART=ROOT/"packages/client/public/assets/models/v2/v2_cart.glb"
SIZE=.77
WHEEL_X=.562
WHEEL_Y=.464169
WHEEL_Z=.371140


def prepare_wagon(tail_y,yoke_y,yoke_z):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(CART),merge_vertices=True)
    wagon,=(obj for obj in set(bpy.data.objects)-before if obj.type=="MESH")
    activate(wagon)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    data=wagon.data
    for layer in list(data.uv_layers)[1:]:data.uv_layers.remove(layer)
    data.uv_layers[0].name=UV_SURFACE
    # This older prop stores its plank grain crop as a glTF sampler transform.
    # Bake the crop into the surface coordinates before packing the animated atlas.
    source_mats={m['name']:m for m in Glb(CART).document['materials']}
    crops=[]
    for mat in data.materials:
        rec=source_mats[mat.name]
        crop=rec['pbrMetallicRoughness']['baseColorTexture']['extensions']['KHR_texture_transform']
        crops.append((crop['scale'],crop['offset']))
        tree=mat.node_tree
        uv_node=tree.nodes.new('ShaderNodeUVMap')
        uv_node.uv_map=UV_SURFACE
        for node in tree.nodes:
            if node.type=='TEX_IMAGE':tree.links.new(uv_node.outputs['UV'],node.inputs['Vector'])
            if node.type=='NORMAL_MAP':node.uv_map=UV_SURFACE
    for face in data.polygons:
        (su,sv),(du,dv)=crops[face.material_index]
        for i in face.loop_indices:
            uv=data.uv_layers[UV_SURFACE].data[i].uv
            uv[:]=(du+su*uv.x,1-dv-sv*(1-uv.y))
    # The front edge of the cart bed starts at -.214 in the centered asset.
    # Leave room for the animal's hindquarters, then fit its two existing shafts to the yoke.
    transform=Matrix.Translation((0,tail_y+.083+.214*SIZE,0))@Matrix.Scale(SIZE,4)
    endpoint=transform@Vector((0,-.898,.515))
    shift=Vector((0,yoke_y-endpoint.y,yoke_z-endpoint.z))
    spans=components(data)
    wheel_points={-1:[],1:[]}
    shafts=0
    for ids in spans:
        pts=[data.vertices[i].co.copy() for i in ids]
        sign=-1 if pts[0].x<0 else 1
        if all(sign*p.x>.49 for p in pts):
            rigid(wagon,"WheelL" if sign<0 else "WheelR",ids)
            wheel_points[sign].extend(pts)
        elif min(p.y for p in pts)<-.85:
            shafts+=1
            chassis=wagon.vertex_groups.get("Cart") or wagon.vertex_groups.new(name="Cart")
            harness=wagon.vertex_groups.get("Torso") or wagon.vertex_groups.new(name="Torso")
            for i,p in zip(ids,pts):
                blend=max(0,min(1,(-p.y-.128)/.770))
                data.vertices[i].co+=shift*(blend/SIZE)
                if blend<1:chassis.add([i],1-blend,"REPLACE")
                if blend>0:harness.add([i],blend,"REPLACE")
        else:
            rigid(wagon,"Cart",ids)
    for pts in wheel_points.values():
        if not pts or min(p.z for p in pts)>.001 or max(p.z for p in pts)<.74 or not any(
                (p.y-WHEEL_Y)**2+(p.z-WHEEL_Z)**2<.01 for p in pts):
            raise ValueError(f"{ID}: could not separate a full rim and hub from the original wagon")
    if shafts!=2:raise ValueError(f"{ID}: expected two original draught shafts, found {shafts}")
    # Lighten the fine bevel loops on the planks, preserving the actual wheel rims and hub outlines.
    data.transform(transform)
    reduce=wagon.modifiers.new("Reduce bevel loops on the original oak cart","DECIMATE")
    reduce.ratio=.45
    bpy.ops.object.modifier_apply(modifier=reduce.name)
    return wagon,transform


def wheel_rig(rig,transform):
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones=rig.data.edit_bones
    for name,x in (("Cart",0),("WheelL",-WHEEL_X),("WheelR",WHEEL_X)):
        bone=bones.new(name)
        bone.head=transform@Vector((x,WHEEL_Y,WHEEL_Z))
        bone.tail=bone.head+Vector((0,.055,0))
        if name!="Cart":bone.parent=bones["Cart"]
    bpy.ops.object.mode_set(mode="OBJECT")


def iron_tyre_floor(wagon,rig):
    # The decimated iron tyres are slightly out of round. Follow their lowest
    # actual vertex as each axle turns, keeping the plank body on its wheels.
    pivot=rig.data.bones['WheelR'].head_local
    wheels={wagon.vertex_groups[name].index for name in ('WheelL','WheelR')}
    points=[(v.co.y-pivot.y,v.co.z-pivot.z) for v in wagon.data.vertices
            if any(g.group in wheels and g.weight>.5 for g in v.groups)]
    def lowest(angle):
        sn,cs=sin(angle),cos(angle)
        return pivot.z+min(y*sn+z*cs for y,z in points)
    return lowest


def harness(y,z):
    hide=plain("Russet ox harness leather",(.202,.088,.041),.86)
    iron=plain("Worn draught fittings",(.151,.15,.13),.57,.48)
    ash=plain("Oiled ash shoulder yoke",(.402,.240,.112),.82)
    beam("Shaped ash yoke across the neck",(-.273,y,z),(.273,y,z),.071,.055,ash,bevel=.006)
    for side in (-1,1):
        # The bows embrace the shoulder either side of the neck and the shafts end at their seats.
        pts=[(side*.121,y-.005,z+.015),(side*.168,y-.014,z-.076),
             (side*.182,y+.013,z-.119),(side*.192,y+.034,z-.116),
             (side*.213,y+.033,z-.055),(side*.216,y+.018,z+.009)]
        tube("Dark oxbow beneath the ash timber",pts,.013,hide,sides=6)
        x=side*.221
        tube("Iron strap around the shaft seat",[(x-.014,y-.024,z-.019),(x+.014,y-.024,z-.019),
             (x+.014,y-.022,z+.031),(x-.014,y-.022,z+.031),(x-.014,y-.024,z-.019)],.006,iron,sides=4)


def build(output_dir: Path,*,threads=2):
    target=Path(output_dir)
    target.mkdir(parents=True,exist_ok=True)
    scratch=ROOT/"tmp/task-264/west-cart"
    scratch.mkdir(parents=True,exist_ok=True)
    body=import_body(HERE/"authoring/sources/ox/raw.glb",animal_ox)
    scene=bpy.context.scene
    scene.render.fps=30
    scene.render.threads_mode="FIXED"
    scene.render.threads=threads
    rig,legs,sole,_=bind(body,ID,animal_ox)
    neck=rig.data.bones["Neck"].head_local
    yoke_y=neck.y+.055
    yoke_z=animal_ox.SHOULDER_HEIGHT-.010
    wagon,transform=prepare_wagon(max(v.co.y for v in body.data.vertices),yoke_y,yoke_z)
    wheel_rig(rig,transform)
    current=set(bpy.data.objects)
    cargo()
    freight=sorted((o for o in set(bpy.data.objects)-current if o.type=="MESH"),key=lambda o:o.name)
    for obj in freight:
        obj.data.transform(transform)
        rigid(obj,"Cart",list(range(len(obj.data.vertices))))
    current=set(bpy.data.objects)
    harness(yoke_y,yoke_z)
    straps=sorted((o for o in set(bpy.data.objects)-current if o.type=="MESH"),key=lambda o:o.name)
    for obj in straps:rigid(obj,"Torso",list(range(len(obj.data.vertices))))
    publish_cart(ID,target,scratch,body,rig,legs,sole,wagon,freight+straps,SIZE*WHEEL_Z,
                 wheel_floor=iron_tyre_floor(wagon,rig))
    return target/(ID+".glb")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    parser.add_argument("--threads",type=int,default=2)
    flags=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(flags.output,threads=flags.threads)

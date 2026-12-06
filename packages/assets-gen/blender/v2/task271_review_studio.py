"""Fixed 37° review camera, source-faithful fallbacks and instancing of frozen VAT frames."""
from dataclasses import dataclass
import math
import os
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import task264_review as studio
from task264_land_review_vat import axes
import task269_review as unit_review
from task269_review_inspect import area24, load_image
from inspect_asset import GAME_DIRECTION, pbr_studio
from task271_review_data import SEATS


def linear(channel):
    return channel/12.92 if channel<=.04045 else ((channel+.055)/1.055)**2.4


def rgba(rgb):
    return (*map(linear,rgb),1)


def material(label,rgb,roughness=.84):
    mat=bpy.data.materials.new(label)
    node=mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=rgba(rgb)
    node.inputs["Roughness"].default_value=roughness
    return mat


def painted(mat,seat):
    """Match desktop VAT colour replacement / building colour times the neutral atlas tile."""
    name=mat.name.split(".")[0]
    rgb=rgba(SEATS[seat])
    if name in ("MAT_TEAM_COLOR","Placeholder seat"):
        return material("Seat "+seat,SEATS[seat],.75)
    if name not in ("MAT_BUILDING_ATLAS","MAT_VAT_ATLAS"):
        return mat
    out=mat.copy()
    tree=out.node_tree
    shader=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
    atlas=next(n for n in tree.nodes if n.type=="TEX_IMAGE" and n.image.name.startswith("VAT atlas base"))
    mask=tree.nodes.new("ShaderNodeVertexColor")
    mask.layer_name="Color"
    channel=tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(mask.outputs["Color"],channel.inputs[0])
    mix=tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(channel.outputs[0],mix.inputs[0])
    if name=="MAT_BUILDING_ATLAS":
        wear=tree.nodes.new("ShaderNodeVertexColor")
        wear.layer_name="Color.001"
        grey=tree.nodes.new("ShaderNodeRGBToBW")
        tree.links.new(wear.outputs["Color"],grey.inputs[0])
        tree.links.new(grey.outputs[0],mix.inputs[1])
        mix.inputs[2].default_value=(*(c/.807 for c in rgb[:3]),1)
        multiply=tree.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type="MULTIPLY"
        multiply.inputs[0].default_value=1
        tree.links.new(atlas.outputs["Color"],multiply.inputs[1])
        tree.links.new(mix.outputs[0],multiply.inputs[2])
        color=multiply.outputs[0]
    else:
        tree.links.new(atlas.outputs["Color"],mix.inputs[1])
        mix.inputs[2].default_value=rgb
        color=mix.outputs[0]
    tree.links.new(color,shader.inputs["Base Color"])
    return out


@dataclass
class Shape:
    parts:list
    points:np.ndarray


def geometry(obj):
    matrix=obj.matrix_world.copy()
    deps=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
    pts=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get("co",pts.ravel())
    m=np.asarray(matrix)
    return (mesh,matrix),pts@m[:3,:3].T+m[:3,3]


def static(path):
    library=bpy.data.scenes.new("Source "+path.stem)
    bpy.context.window.scene=library
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()),merge_vertices=False)
    return collected(library)


def collected(scene):
    bpy.context.view_layer.update()
    pieces,points=zip(*(geometry(o) for o in scene.objects if o.type=="MESH"),strict=True)
    return Shape(list(pieces),np.concatenate(points))


def animated(path,scratch):
    return unit_review.Model(path.stem,path.parent,scratch)


def pose(model,clip="idle",frame=0):
    _,points,normals=model.vat.pose(clip,frame)
    pieces=[]
    for source,ids in model.parts:
        mesh=source.copy()
        mesh.vertices.foreach_set("co",points[ids].ravel())
        mesh.update()
        mesh.normals_split_custom_set_from_vertices(normals[ids])
        pieces.append((mesh,Matrix.Identity(4)))
    return Shape(pieces,points)


def solid(scene,name,verts,faces,mat):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(mat)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    return obj


def box(scene,name,x,y,z,w,d,h,mat):
    v=[(x+sx*w/2,y+sy*d/2,z+sz*h/2) for sz in (-1,1) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return solid(scene,name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)


def hall(width,depth,tags=()):
    """The settled branch of the original placeholder::spawn, in Blender axes."""
    scene=bpy.data.scenes.new("Historical massing")
    bpy.context.window.scene=scene
    stone=material("Stone",(.30,.28,.26),.95); plaster=material("Plaster",(.50,.45,.37),.92)
    timber=material("Timber",(.26,.17,.10),.85);slate=material("Slate",(.20,.21,.24),.80)
    team=material("Placeholder seat",SEATS["blue"],.75)
    fw,fd=width*.86,depth*.86
    if {"stakes","trap"}.intersection(tags):
        for i in range(5):
            bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.03,depth=.6,location=((i/4-.5)*fw,0,.25),
                                                rotation=(.5,0,0))
            bpy.context.object.data.materials.append(timber)
        return collected(scene)
    tower=bool({"tower","outpost"}.intersection(tags))
    landmark=bool({"landmark","wonder"}.intersection(tags))
    w,d=(fw*.7,fd*.7) if tower else (fw,fd)
    base=.26
    wall=(1.6+.5*width if tower else .55+.22*max(width,depth))+(.6 if landmark else 0)
    roof=.5*w if tower else .42*max(1,min(w,d))
    top=base+wall+roof
    box(scene,"Stone plinth",0,0,base/2,fw+.12,fd+.12,base,stone)
    box(scene,"Plastered hall",0,0,base+wall/2,w,d,wall,plaster)
    box(scene,"Timber girt",0,0,base+wall*.88,w+.03,d+.03,wall*.08,team if landmark else timber)
    length,span=max(w,d),min(w,d)
    v=[(x,y,base+wall+z) if w>=d else (-y,x,base+wall+z) for x in (-(length+.16)/2,(length+.16)/2)
       for y,z in ((-(span+.16)/2,0),((span+.16)/2,0),(0,roof))]
    solid(scene,"Dark gable",v,[(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)],slate)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.025,depth=.7,location=(0,0,top+.35))
    bpy.context.object.data.materials.append(timber)
    box(scene,"Owner flag",.2,0,top+.55,.36,.02,.24,team)
    return collected(scene)


def attach(scene,shape,seat,transform=None):
    transform=transform if transform is not None else Matrix.Identity(4)
    materials={}
    for base,local in shape.parts:
        obj=bpy.data.objects.new(base.name,base)
        scene.collection.objects.link(obj)
        obj.matrix_world=transform@local
        for slot in obj.material_slots:
            m=slot.material
            if m not in materials:
                materials[m]=painted(m,seat)
            slot.link="OBJECT"
            slot.material=materials[m]


def view_frame(points,direction,width,height,padding=.86):
    ax=axes(direction)
    vp=np.concatenate(points)@np.asarray(ax).T
    lo,hi=vp.min(0),vp.max(0)
    centre=ax.transposed()@Vector((hi+lo)/2)
    side=max((hi[0]-lo[0])*max(1,height/width),(hi[1]-lo[1])*max(1,width/height))/padding
    return centre,float(side)


def shoot(scene,path,frame,width,height,direction=GAME_DIRECTION):
    centre,span=frame
    forward=Vector(direction).normalized()
    camera=bpy.data.objects.new("Fixed orthographic camera",bpy.data.cameras.new("Fixed lens"))
    scene.collection.objects.link(camera)
    camera.location=centre+forward*(span*2+12)
    camera.rotation_euler=(-forward).to_track_quat("-Z","Y").to_euler()
    camera.data.type,camera.data.ortho_scale="ORTHO",span
    camera.data.clip_end=span*5+80
    scene.camera=camera
    pbr_studio(scene)
    # The shared studio places its lights relative to a +Z camera. Rotate that rig
    # into the observer's world so that streets, units and borrowed shapes match.
    for obj in scene.objects:
        if obj.type=="LIGHT":
            obj.rotation_euler=(camera.rotation_euler.to_matrix()@obj.rotation_euler.to_matrix()).to_euler()
    scene.render.engine="CYCLES"
    scene.render.threads_mode,scene.render.threads="FIXED",2
    if os.environ.get("TASK271_REVIEW_GPU")=="1":
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type="OPTIX"
        prefs.refresh_devices()
        devices=[d for d in prefs.devices if d.type=="OPTIX"]
        if not devices:
            raise RuntimeError("No OptiX render device. Unset TASK271_REVIEW_GPU to run the same Cycles studio on CPU.")
        for device in prefs.devices:
            device.use=device.type=="OPTIX"
        scene.cycles.device="GPU"
    scene.cycles.samples,scene.cycles.max_bounces=12,3
    scene.cycles.use_denoising=True
    scene.render.film_transparent=True
    scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage=width,height,100
    scene.render.image_settings.file_format,scene.render.image_settings.color_mode="PNG","RGBA"
    scene.render.filepath=str(path.resolve())
    bpy.ops.render.render(write_still=True,scene=scene.name)


def portrait(shape,seat,path,frame,size=448,direction=GAME_DIRECTION):
    scene=bpy.data.scenes.new(path.stem)
    attach(scene,shape,seat)
    shoot(scene,path,frame,size,size,direction)
    image=load_image(path)
    if not np.any(image[:,:,3]>150):
        raise ValueError(f"Empty picture: {path}")
    studio.write_board(area24(image),[],path.with_stem(path.stem+"-24"))
    bpy.data.scenes.remove(scene)

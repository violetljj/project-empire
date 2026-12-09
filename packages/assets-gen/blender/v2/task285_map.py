"""Author the neutral TASK-285 map objectives, swimming schools and sand lion in Blender 5.3.

blender -b -P task285_map.py -- v2_sacred_site v2_relic v2_shore_fish v2_deep_fish v2_desert_lion
The two cliff variants use build_terrain_props.py and task285_map_cliffs.py.
"""
import argparse
from math import cos, sin, tau
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import bpy

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parent)]
from finish import pack_png_textures, verify_glb
from mesh import activate, box, material, mesh, plain, profile_z, tube

ANIMALS=("v2_shore_fish","v2_deep_fish","v2_desert_lion")
OBJECTIVES=("v2_sacred_site","v2_relic")
AUTHORING=HERE/"authoring/desktop"
LEGACY=ROOT/"packages/client/public/assets/models/nature"


def wedge(name,r0,r1,a0,a1,z,h,skin):
    points=[(r*cos(a),r*sin(a),level) for level in (z,z+h) for r,a in
            ((r0,a0),(r1,a0),(r1,a1),(r0,a1))]
    return mesh(name,points,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],skin)


def sacred():
    # The plan is the gameplay cue: a broken pale ring, four inward brass
    # arrowheads, then the altar. No ownership colour is painted into this map entity.
    paving=material("stone_ashlar")
    granite=material("stone_rough")
    bronze=material("metal_copper")
    ivory=plain("Sun-bleached limestone",(.59,.54,.40),.87)
    gilt=plain("Hammered votive brass",(.55,.34,.095),.37,.62)
    profile_z("Low octagonal ceremonial pavement",[(1.31,0),(1.31,.026),(1.26,.044)],paving,sides=24,cap=True)
    for i in range(24):
        angle=tau*i/24
        wedge("Dressed stones of the capture boundary",1.035,1.29,angle+.016,angle+tau/24-.016,.043,
              .055 if i%6 else .073,ivory)
        wedge("Inset metallic circuit",.990,1.017,angle+.012,angle+tau/24-.012,.045,.016,gilt)
    for i in range(4):
        a=tau*i/4
        points=[(r*cos(a)-side*sin(a),r*sin(a)+side*cos(a),.068) for r,side in
                ((.69,0),(.934,-.112),(.87,0),(.934,.112))]
        mesh("Brass compass mark pointing into contested ground",points,[(0,1,2),(0,2,3)],gilt)
    profile_z("Two worn altar steps",[(.598,.043),(.598,.12),(.53,.13),(.53,.196),
              (.399,.212)],granite,sides=8,cap=True)
    profile_z("Carved square-footed altar",[(.314,.208),(.344,.25),(.274,.292),
              (.247,.492),(.311,.524),(.335,.584)],paving,sides=8,cap=True)
    profile_z("Hammered foot and stem of the votive bowl",[(.243,.571),(.247,.61),(.124,.655),
              (.139,.714),(.275,.762)],gilt,sides=12,cap=True)
    profile_z("Dark bronze offering bowl",[(.169,.699),(.292,.775),(.333,.846),
              (.313,.868),(.263,.837),(.165,.782)],bronze,sides=16,cap=True)
    for j,(radius,height) in enumerate(((.127,.394),(.102,.306),(.086,.260))):
        a=.4+j*2.18
        x,y=.092*cos(a),.092*sin(a)
        amber=plain("Amber of the votive lamp",(.92,.35,.045),.37,.16)
        lamp=profile_z("Three crocus flames in chased bronze petals",[(radius*.65,.783),
                       (radius,.85),(radius*.65,.943),(.012,.801+height)],amber,center=(x,y),sides=7,cap=True)
        for v in lamp.data.vertices:
            v.co.x+=(v.co.z-.783)**2*.26
    for j in range(4):
        a=tau*(j+.5)/4
        x,y=1.15*cos(a),1.15*sin(a)
        profile_z("Short waystone on the radial approach",[(.116,.094),(.117,.156),
                  (.084,.341),(.10,.367),(.059,.409)],granite,center=(x,y),sides=6,cap=True)
        profile_z("Gilded survey point",[(.079,.366),(.062,.406),(.008,.460)],
                  gilt,center=(x,y),sides=6,cap=True)


def legacy(key):
    bpy.ops.import_scene.gltf(filepath=str(LEGACY/(key+".glb")),merge_vertices=True,disable_bone_shape=True)
    body,=(o for o in bpy.context.scene.objects if o.type=="MESH")
    return body


def reliquary():
    body=legacy("relic")
    # Preserve the worked enamel, gilt traceries and the cut ruby of the
    # earlier reliquary. Ring handles make its portable use clear against stone.
    bronze=plain("Worn bronze ring handles",(.37,.213,.064),.47,.56)
    for side in (-1,1):
        x=side*.36
        lug=box("Stirrup lug on the travelling casket",(x,0,.265),(.107,.112,.096),bronze,bevel=.013)
        points=[(x+side*.062,.135*cos(i*tau/14),.227+.102*sin(i*tau/14)) for i in range(15)]
        handle=tube("Cast carrying ring",points,.024,bronze,sides=7)
        for fitting in (lug,handle):
            fitting.data.uv_layers[0].name=body.data.uv_layers[0].name
    return body


def reduce_lion(body):
    # Keep the authored mane/cub strands and silhouette of the rig while removing
    # subpixel tessellation. Apply before the skin rather than freezing a pose.
    activate(body)
    reduce=body.modifiers.new("RTS fur and body LOD","DECIMATE")
    body.data.calc_loop_triangles()
    reduce.ratio=4100/len(body.data.loop_triangles)
    bpy.ops.object.modifier_move_to_index(modifier=reduce.name,index=0)
    bpy.ops.object.modifier_apply(modifier=reduce.name)


def bake_lion_coat(body):
    # Neutral animals have one draw with no COLOR_0 mask. Reproject the two
    # original materials, including their painted paws and tail, onto a single
    # UV0: the native VAT vertex shader emits only this UV channel.
    from material_library import gltf_occlusion

    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=1
    mesh=body.data
    original=mesh.uv_layers.active.name
    coat=mesh.uv_layers.new(name="Coat paint")
    paint_uv=coat.name
    mesh.uv_layers.active=coat
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=.90,island_margin=.012)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.uv_layers[paint_uv].active_render=True
    passes=[]
    for mat in mesh.materials:
        tree=mat.node_tree
        shader=tree.nodes.get("Principled BSDF")
        coords=tree.nodes.new("ShaderNodeUVMap")
        coords.uv_map=original
        for tex in [node for node in tree.nodes if node.type=="TEX_IMAGE"]:
            if not tex.inputs["Vector"].is_linked:
                tree.links.new(coords.outputs["UV"],tex.inputs["Vector"])
        shader.inputs["Normal"].links[0].from_node.uv_map=original
        color=shader.inputs["Base Color"].links[0].from_socket
        orm=shader.inputs["Roughness"].links[0].from_node.inputs[0].links[0].from_socket
        surface=tree.nodes.get("Material Output").inputs["Surface"]
        emit=tree.nodes.new("ShaderNodeEmission")
        baked=tree.nodes.new("ShaderNodeTexImage")
        tree.nodes.active=baked
        passes.append((tree,shader,surface,emit,baked,color,orm))
    textures={}
    for channel in ("Albedo","ORM","Normal"):
        atlas=bpy.data.images.new("Desert lion "+channel,1024,1024,alpha=False,is_data=channel!="Albedo")
        textures[channel]=atlas
        for tree,shader,surface,emit,baked,color,orm in passes:
            baked.image=atlas
            if channel=="Normal":
                tree.links.new(shader.outputs[0],surface)
            else:
                tree.links.new(color if channel=="Albedo" else orm,emit.inputs["Color"])
                tree.links.new(emit.outputs[0],surface)
        bpy.ops.object.bake(type="NORMAL" if channel=="Normal" else "EMIT",
                            normal_space="TANGENT",uv_layer=paint_uv,margin=5,use_clear=True)
    # The final coat includes the original occlusion, roughness and metal
    # channels. Keep normal detail for static/GLB viewers despite VAT using its
    # baked animated vertex normals in the game.
    fur=bpy.data.materials.new("Desert lion · sand coat and guard hair")
    fur.use_nodes=True
    tree=fur.node_tree
    shader=tree.nodes.get("Principled BSDF")
    outputs={}
    for channel,atlas in textures.items():
        tex=tree.nodes.new("ShaderNodeTexImage")
        tex.image=atlas
        outputs[channel]=tex.outputs["Color"]
    tree.links.new(outputs["Albedo"],shader.inputs["Base Color"])
    rgb=tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(outputs["ORM"],rgb.inputs[0])
    tree.links.new(rgb.outputs["Green"],shader.inputs["Roughness"])
    tree.links.new(rgb.outputs["Blue"],shader.inputs["Metallic"])
    gltf_occlusion(tree,rgb.outputs["Red"])
    normal=tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(outputs["Normal"],normal.inputs["Color"])
    tree.links.new(normal.outputs[0],shader.inputs["Normal"])
    mesh.materials.clear()
    mesh.materials.append(fur)
    for face in mesh.polygons:
        face.material_index=0
    mesh.uv_layers.remove(mesh.uv_layers[original])

def build(identity,output=AUTHORING,model_only=False):
    from vat_bake import run as bake
    key=identity.removeprefix("v2_")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if key=="sacred_site":
        sacred()
    elif key=="relic":
        body=reliquary()
    else:
        body=legacy(key)
        if key=="desert_lion":
            reduce_lion(body)
            bake_lion_coat(body)
        else:
            # Map actors sit on the river bed (-.12 shallow, -.42 deep).
            # Their school swims at the waterline (+.29), with the dorsal
            # fins breaking the sheet rather than disappearing below it.
            body.location.z=.365 if key=="shore_fish" else .665
    animated=identity in ANIMALS
    objects=[o for o in bpy.context.scene.objects if o.type in {"MESH","ARMATURE"}]
    activate(*objects)
    if not animated:
        # Keep the imported reliquary as the active object so UV0/UV1 retain
        # their original order when the new hardware joins it.
        if key=="relic":
            bpy.context.view_layer.objects.active=body
        bpy.ops.object.join()
        bpy.context.object.name=identity
    pack_png_textures(512 if key=="sacred_site" else 1024)
    output.mkdir(parents=True,exist_ok=True)
    scratch=ROOT/"tmp/task-285/map"
    scratch.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=identity+"-",dir=scratch) as temp:
        folder=Path(temp)
        path=folder/(identity+".glb")
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
            export_yup=True,export_texcoords=True,export_normals=True,export_tangents=True,
            export_vertex_color="NONE" if animated else "ACTIVE",
            export_animations=animated,export_animation_mode="NLA_TRACKS",
            export_frame_range=False,export_morph=animated,export_morph_normal=True,
            export_skins=animated,export_image_format="AUTO",export_draco_mesh_compression_enable=False)
        doc,stats=verify_glb(path,4500)
        clips={clip["name"] for clip in doc.get("animations",[])}
        expected={"idle","walk","attack","death"} if key=="desert_lion" else {"idle"} if animated else set()
        if clips!=expected:
            raise ValueError(f"{identity}: expected {expected}, actually {clips}")
        if animated and not model_only:
            baked=folder/"bake"
            bake(path,baked,30,False)
            vat=output/"vat"/identity
            vat.mkdir(parents=True,exist_ok=True)
            for name in ("positions.png","normals.png","vat.json"):
                shutil.copyfile(baked/name,vat/name)
        shutil.copyfile(path,output/path.name)
        print(f"{identity}: {stats['triangles']} triangles, {sorted(clips)}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=AUTHORING)
    parser.add_argument("ids",nargs="+",choices=ANIMALS+OBJECTIVES)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for identity in args.ids:
        build(identity,args.output)

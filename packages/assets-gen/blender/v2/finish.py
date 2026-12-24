"""Apply the two-UV contract, bake geometry data, and export uncompressed GLB."""

import math
import struct
import json

import bpy
import numpy as np
from mathutils import Vector

from mesh import UV_BAKE, UV_SURFACE, activate
from material_library import channels, gltf_occlusion, image_node, texture_coordinate


def join_architecture(name, *, keep_origin=False):
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    activate(*parts)
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    triangulate = obj.modifiers.new("Stable export triangles", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    low = [min(v.co[axis] for v in obj.data.vertices) for axis in range(3)]
    high = [max(v.co[axis] for v in obj.data.vertices) for axis in range(3)]
    # A rooted tree is authored at its collar. Centring the crown would
    # move a leaning trunk sideways and lift buried roots into the air.
    pivot = Vector() if keep_origin else Vector(((low[0]+high[0])/2,(low[1]+high[1])/2,low[2]))
    wear = obj.data.color_attributes.new(name="SurfaceWear", type="FLOAT_COLOR", domain="POINT")
    height = high[2]-low[2]
    for vertex, color in zip(obj.data.vertices, wear.data, strict=True):
        vertex.co -= pivot
        x,y,z = vertex.co
        splash = max(0.0, 1-z/min(.52,height*.21))
        variation = .5+.5*math.sin(2.8*x+3.4*y+7.1*z)
        dirt = .21*splash*(.72+.28*variation)
        color.color = (.96-dirt*.87,.96-dirt,.96-dirt*1.09,1)
    obj.data.update()
    return obj


def bake_surface_repeats(obj):
    """Keep PBR repeats in Surface UVs so Bevy can sample the Bake UV independently."""
    mesh = obj.data
    repeats = {}
    for index, surface in enumerate(mesh.materials):
        if (repeat := surface.get("repeat_tiles")) is None:
            continue
        tree = surface.node_tree
        mapping = next(node for node in tree.nodes if node.type == "MAPPING")
        coordinates = mapping.inputs["Vector"].links[0].from_socket
        for link in list(mapping.outputs["Vector"].links):
            tree.links.new(coordinates, link.to_socket)
        tree.nodes.remove(mapping)
        repeats[index] = repeat
    uv = mesh.uv_layers[UV_SURFACE]
    for face in mesh.polygons:
        if (repeat := repeats.get(face.material_index)) is None:
            continue
        for loop in face.loop_indices:
            u, v = uv.data[loop].uv
            uv.data[loop].uv = (u / repeat[0], v / repeat[1])


def pack_bake_uv(obj):
    mesh = obj.data
    bake = mesh.uv_layers.new(name=UV_BAKE)
    mesh.uv_layers.active = bake
    activate(obj)
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.005, area_weight=.10)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    mesh.uv_layers.active = mesh.uv_layers[UV_SURFACE]


def bake_scene_geometry(obj, output, *, resolution=1024, ao_strength=1.0):
    pack_bake_uv(obj)
    scene = bpy.context.scene
    image = bpy.data.images.new(output.stem, width=resolution, height=resolution, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    local_material = bpy.data.materials.new("AO and curvature receiver")
    local_material.use_nodes = True
    tree = local_material.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    image_bake = tree.nodes.new("ShaderNodeTexImage")
    image_bake.image = image
    tree.nodes.active = image_bake
    occlusion = tree.nodes.new("ShaderNodeAmbientOcclusion")
    occlusion.inputs["Distance"].default_value = .35
    occlusion.samples = 24
    curvature = tree.nodes.new("ShaderNodeNewGeometry").outputs["Pointiness"]
    rgb = tree.nodes.new("ShaderNodeCombineColor")
    ao = occlusion.outputs["AO"]
    if ao_strength < 1.0:
        # Leave ambient light in deep joints and padding texels at RTS mip levels.
        image.generated_color = (1.0, .5, 0.0, 1.0)
        contrast = tree.nodes.new("ShaderNodeMath")
        contrast.operation = "MULTIPLY_ADD"
        contrast.inputs[1].default_value = ao_strength
        contrast.inputs[2].default_value = 1.0 - ao_strength
        tree.links.new(ao, contrast.inputs[0])
        ao = contrast.outputs[0]
    tree.links.new(ao,rgb.inputs["Red"])
    tree.links.new(curvature,rgb.inputs["Green"])
    rgb.inputs["Blue"].default_value = 0.0
    emit = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(rgb.outputs[0],emit.inputs["Color"])
    tree.links.new(emit.outputs[0],out.inputs["Surface"])
    carrier = obj.copy()
    carrier.data = obj.data.copy()
    carrier.name = "Geometry mask bake copy"
    bpy.context.collection.objects.link(carrier)
    carrier.data.materials.clear()
    carrier.data.materials.append(local_material)
    carrier.data.uv_layers.active = carrier.data.uv_layers[UV_BAKE]
    carrier.data.uv_layers[UV_BAKE].active_render = True
    for poly in carrier.data.polygons:
        poly.material_index = 0
    obj.hide_render = True
    try:
        activate(carrier)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 1
        result = bpy.ops.object.bake(type="EMIT", uv_layer=UV_BAKE, margin=6, use_clear=ao_strength == 1.0)
        if result != {"FINISHED"}:
            raise RuntimeError(f"{obj.name}: AO and curvature bake failed")
        image.filepath_raw = str(output)
        image.file_format = "PNG"
        image.save()
    finally:
        bpy.data.objects.remove(carrier, do_unlink=True)
        obj.hide_render = False
        activate(obj)
    return image


def attach_geometry_ao(obj, filename):
    for surface in obj.data.materials:
        tree = surface.node_tree
        uv = texture_coordinate(tree, uv_name=UV_BAKE)
        packed = image_node(tree,filename,uv,"Non-Color","Baked mesh AO and curvature")
        ao = channels(tree,packed)[0]
        group = next((node for node in tree.nodes if node.type == "GROUP" and
                      node.node_tree.name == "glTF Material Output"),None)
        if group is None:
            gltf_occlusion(tree,ao)
        else:
            tree.links.new(ao,group.inputs["Occlusion"])


def pack_png_textures(max_resolution):
    images = {}
    for surface in (material for material in bpy.data.materials if material.users > 0):
        if not surface.use_nodes:
            continue
        for node in surface.node_tree.nodes:
            if node.type != "TEX_IMAGE" or node.image is None:
                continue
            image = node.image
            if image in images:
                node.image = images[image]
                continue
            width,height = image.size
            max_px = max(width,height)
            if max_px > max_resolution:
                image.scale(round(width * max_resolution/max_px),round(height * max_resolution/max_px))
            if image.file_format != "PNG":
                width,height = image.size
                pixels = np.empty(width*height*4,np.float32)
                image.pixels.foreach_get(pixels)
                target = bpy.data.images.new(image.name.rsplit('.',1)[0]+"_PNG",width,height)
                target.colorspace_settings.name = image.colorspace_settings.name
                target.pixels.foreach_set(pixels)
            else:
                target = image
            target.file_format = "PNG"
            target.pack()
            images[image] = target
            node.image = target


def export_glb(destination, *, tangents=True, max_resolution=1024):
    pack_png_textures(max_resolution)
    bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB", export_yup=True,
                              export_draco_mesh_compression_enable=False, export_texcoords=True,
                              export_normals=True, export_tangents=tangents, export_vertex_color="ACTIVE")


def glb_document(filename):
    with filename.open("rb") as stream:
        magic, version, length, size, kind = struct.unpack("<4sIIII", stream.read(20))
        if (magic,version,length,kind) != (b"glTF",2,filename.stat().st_size,0x4e4f534a):
            raise ValueError(f"Invalid GLB: {filename}")
        return json.loads(stream.read(size))


def verify_glb(filename, triangle_budget, *, has_baked_geometry=False):
    glb = glb_document(filename)
    if any(ext in glb.get("extensionsUsed",[]) for ext in ("KHR_draco_mesh_compression","EXT_texture_webp")):
        raise ValueError(f"Unexpected compression: {filename.name}")
    if any(asset["mimeType"] != "image/png" for asset in glb.get("images",[])):
        raise ValueError(f"Expected only embedded PNG: {filename.name}")
    triangles = 0
    uv_count = 0
    for entry in glb["meshes"]:
        for p in entry["primitives"]:
            attrs = p["attributes"]
            sets = sorted(key for key in attrs if key.startswith("TEXCOORD_"))
            if sets not in (["TEXCOORD_0"],["TEXCOORD_0","TEXCOORD_1"]):
                raise ValueError(f"{filename.name}: invalid UV layout {sets}")
            if has_baked_geometry and (len(sets) != 2 or "COLOR_0" not in attrs):
                raise ValueError(f"{filename.name}: expected two UV sets and vertex wear on architecture")
            if has_baked_geometry and "normalTexture" in glb["materials"][p["material"]] and "TANGENT" not in attrs:
                raise ValueError(f"{filename.name}: mapped material is missing export tangents")
            uv_count = max(uv_count,len(sets))
            count = glb["accessors"][p["indices"]]["count"]
            if p.get("mode", 4) != 4 or count <= 0 or count % 3:
                raise ValueError(f"{filename.name}: invalid triangle index count {count}")
            triangles += count//3
    if not triangles:
        raise ValueError(f"{filename.name}: empty geometry")
    if triangles > triangle_budget:
        print(f"[art-review] {filename.name}: {triangles} triangles vs {triangle_budget} reference")
    if has_baked_geometry:
        for surface in glb["materials"]:
            if surface.get("occlusionTexture",{}).get("texCoord") != 1:
                raise ValueError(f"{filename.name}: missing AO on second UV for {surface['name']}")
    return glb, {"id": filename.stem, "triangles": triangles, "triangleLimit": triangle_budget, "uvSets": uv_count}

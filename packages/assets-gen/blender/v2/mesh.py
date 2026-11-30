"""Mesh primitives and UVs for the desktop vertical-slice assets."""

import json
import math
from functools import lru_cache
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

LIBRARY = Path(__file__).resolve().parents[2] / "materials"
sys.path.insert(0, str(LIBRARY / "blender"))
from material_library import material

UV_SURFACE = "Surface"
UV_BAKE = "Bake"


@lru_cache(maxsize=None)
def trim_layout(style):
    document = json.loads((LIBRARY / "trims" / style / "layout.json").read_text(encoding="utf-8"))
    return {band["id"]: band for band in document["bands"]}


def trim_uv(obj, style, band_name, *, closed=False):
    band = trim_layout(style)[band_name]
    uv = obj.data.uv_layers[UV_SURFACE]
    points = [value.uv.copy() for value in uv.data]
    min_u, max_u = min(p.x for p in points), max(p.x for p in points)
    min_v, max_v = min(p.y for p in points), max(p.y for p in points)
    bottom, top = band["uv_v_range_blender_bottom_up"]
    repeat = band["repeat_u_tiles"]
    width = max_u - min_u
    u_scale = max(1,round(width/repeat))/width if closed else 1/repeat
    for value, p in zip(uv.data, points, strict=True):
        value.uv = ((p.x-min_u)*u_scale,bottom+(top-bottom)*(p.y-min_v)/(max_v-min_v))


def activate(*objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]


def surface_uv(obj):
    mesh = obj.data
    uv = mesh.uv_layers.new(name=UV_SURFACE)
    for polygon in mesh.polygons:
        normal = polygon.normal
        if abs(normal.z) > 0.92:
            u, v = Vector((1, 0, 0)), Vector((0, 1 if normal.z > 0 else -1, 0))
        else:
            u = Vector((0, 0, 1)).cross(normal).normalized()
            v = normal.cross(u).normalized()
        for index in polygon.loop_indices:
            p = mesh.vertices[mesh.loops[index].vertex_index].co
            uv.data[index].uv = (p.dot(u), p.dot(v))
    return uv


def apply_bevel(obj, radius):
    modifier = obj.modifiers.new("Crafted edge", "BEVEL")
    modifier.width = radius
    modifier.segments = 2
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def mesh(name, vertices, faces, surface, *, bevel=0, smooth=False, auto_uv=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    edit = bmesh.new()
    edit.from_mesh(data)
    bmesh.ops.recalc_face_normals(edit, faces=list(edit.faces))
    edit.to_mesh(data)
    edit.free()
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(material(surface) if isinstance(surface, str) else surface)
    if bevel:
        apply_bevel(obj, bevel)
    if smooth:
        for face in obj.data.polygons:
            face.use_smooth = True
    if auto_uv:
        surface_uv(obj)
    return obj


def box(name, center, size, surface, *, bevel=.012, rotation=None):
    x, y, z = (length/2 for length in size)
    vertices = [Vector(p) for p in ((-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                                   (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z))]
    if rotation is not None:
        vertices = [rotation @ p for p in vertices]
    offset = Vector(center)
    faces = [(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
    return mesh(name, [p+offset for p in vertices], faces, surface, bevel=bevel)


def beam(name, a, b, width, depth, surface, *, bevel=.011):
    a, b = Vector(a), Vector(b)
    delta = b - a
    return box(name, (a+b)/2, (width, depth, delta.length), surface,
               bevel=bevel, rotation=delta.to_track_quat("Z", "Y"))


def tube(name, points, radius, surface, *, sides=8):
    vertices = []
    for i, point in enumerate(points):
        p = Vector(point)
        tangent = (Vector(points[min(i+1,len(points)-1)]) - Vector(points[max(0,i-1)])).normalized()
        helper = Vector((0,0,1)) if abs(tangent.z) < .89 else Vector((1,0,0))
        side = tangent.cross(helper).normalized()
        up = tangent.cross(side)
        vertices.extend(p + radius*(side*math.cos(math.tau*j/sides)+up*math.sin(math.tau*j/sides)) for j in range(sides))
    count = len(points)
    faces = [tuple(range(sides))[::-1], tuple(range(sides*(count-1),sides*count))]
    for i in range(count-1):
        for j in range(sides):
            k = (j+1) % sides
            faces.append((i*sides+j, i*sides+k, (i+1)*sides+k, (i+1)*sides+j))
    return mesh(name, vertices, faces, surface, smooth=True)


def profile_z(name, rings, surface, *, center=(0,0), sides=48, omit=None, cap=False):
    """Revolve (radius, z) rings. U and V are circumferential and profile distances."""
    vertices = [(center[0]+r*math.cos(math.tau*i/sides), center[1]+r*math.sin(math.tau*i/sides), z)
                for r,z in rings for i in range(sides)]
    faces = []
    for ring in range(len(rings)-1):
        for i in range(sides):
            if omit and omit(i):
                continue
            j = (i+1) % sides
            faces.append((ring*sides+i, ring*sides+j, (ring+1)*sides+j, (ring+1)*sides+i))
    if cap:
        faces.append(tuple(range(sides))[::-1])
        faces.append(tuple(range((len(rings)-1)*sides,len(rings)*sides)))
    obj = mesh(name, vertices, faces, surface, smooth=True, auto_uv=False)
    uv = obj.data.uv_layers.new(name=UV_SURFACE)
    v_coords = [0.0]
    for first, second in zip(rings, rings[1:]):
        v_coords.append(v_coords[-1]+math.hypot(second[0]-first[0],second[1]-first[1]))
    circumference = math.tau * rings[0][0]
    for p in obj.data.polygons:
        loops = obj.data.loops
        ids = [loops[index].vertex_index for index in p.loop_indices]
        turns = [index % sides for index in ids]
        if p.loop_total == sides:
            for index, vertex_id in zip(p.loop_indices, ids, strict=True):
                x, y, _ = vertices[vertex_id]
                uv.data[index].uv = (x,y)
            continue
        wrap = 0 in turns and sides-1 in turns
        for index, vertex_id, turn in zip(p.loop_indices, ids, turns, strict=True):
            if wrap and turn == 0:
                turn = sides
            uv.data[index].uv = (circumference*turn/sides, v_coords[vertex_id//sides])
    return obj


def plain(name, rgb, rough=.80, metallic=0):
    found = bpy.data.materials.get(name)
    if found is not None:
        return found
    surface = bpy.data.materials.new(name)
    surface.use_nodes = True
    shader = surface.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb,1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metallic
    return surface

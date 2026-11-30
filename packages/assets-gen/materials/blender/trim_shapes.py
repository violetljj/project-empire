"""Mesh primitives shared by the trim sculpt recipes."""

from math import cos, pi, sin, tau

import bmesh
import bpy
from mathutils import Vector


def mesh(name, vertices, faces, surface, *, bevel=0, smooth=False):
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
    data.materials.append(surface)
    if smooth:
        for poly in data.polygons:
            poly.use_smooth = True
    if bevel:
        modifier = obj.modifiers.new("Rounded exposed edges", "BEVEL")
        modifier.width, modifier.segments = bevel, 3
    return obj


def prism(name, start, end, profile, surface, *, bevel=0, smooth=False, along_y=False):
    vertices = [(x, y, z) for x in (start, end) for y, z in profile]
    if along_y:
        vertices = [(y, x, z) for x, y, z in vertices]
    n = len(profile)
    faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1]]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return mesh(name, vertices, faces, surface, bevel=bevel, smooth=smooth)


def block(name, start, end, y0, y1, z0, z1, surface, bevel=0.003):
    return prism(name, start, end, [(y0, z0), (y1, z0), (y1, z1), (y0, z1)], surface, bevel=bevel)


def tube(name, points, radius, surface, sides=8):
    rings = []
    for i, value in enumerate(points):
        center = Vector(value)
        tangent = (Vector(points[min(i + 1, len(points) - 1)]) - Vector(points[max(i - 1, 0)])).normalized()
        normal = tangent.cross(Vector((0, 0, 1))).normalized()
        binormal = tangent.cross(normal).normalized()
        rings.extend(center + radius * (normal * cos(tau*j/sides) + binormal * sin(tau*j/sides)) for j in range(sides))
    faces = []
    for i in range(len(points) - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append((i*sides+j, i*sides+k, (i+1)*sides+k, (i+1)*sides+j))
    faces += [tuple(range(sides))[::-1], tuple(range(len(rings) - sides, len(rings)))]
    return mesh(name, rings, faces, surface, smooth=True)


def half_round(name, start, end, y, radius, z, surface, aspect=1.0):
    section = [(y + radius * cos(pi * i / 14), z + radius * aspect * sin(pi*i/14)) for i in range(15)]
    obj = prism(name, start, end, section, surface, smooth=True)
    data = obj.data
    # The end caps stay out of the round's smoothing. Otherwise their axial normals
    # vary across the repeating face between two identical U coordinates.
    data.polygons[0].use_smooth = data.polygons[1].use_smooth = False
    sharp = data.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    for edge in data.edges:
        a, b = edge.vertices
        sharp.data[edge.index].value = (a < len(section)) == (b < len(section))
    data.update()
    return obj


def rivet(x, y, z, size, surface):
    levels = [(0, size), (0.002, 0.98*size), (0.004, 0.83*size), (0.006, 0.35*size)]
    count = 12
    verts = [(x + r*cos(tau*i/count), y + r*sin(tau*i/count), z+dz) for dz, r in levels for i in range(count)]
    faces = [tuple(range(count))[::-1], tuple(range(3*count, 4*count))]
    for ring in range(3):
        for i in range(count):
            next_i = (i + 1) % count
            faces.append((ring*count+i, ring*count+next_i, (ring+1)*count+next_i, (ring+1)*count+i))
    return mesh("Domed forged pin", verts, faces, surface, smooth=True)


def repeats(width, count, copies):
    pitch = width / count
    for i in range(-copies*count, (copies+1)*count):
        yield -width/2 + (i+0.5)*pitch, pitch
